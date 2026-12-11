"""Envelope encryption for logical dumps.

Container produced here (version 3, AEAD)::

    b"RSTOR3\n" | salt(16) | nonce(12) | AES-256-GCM ciphertext+tag(16)

key = PBKDF2-HMAC-SHA256(passphrase, salt, 200000 iterations), 32 bytes.
AES-256-GCM authenticates the whole ciphertext and the nonce; a wrong
passphrase, a corrupted nonce or a flipped tag fails closed instead of
depending on PKCS7 padding luck.

Version 2 (b"RSTOR2\n", salt|iv(16)|AES-256-CBC|HMAC-SHA256 tag(32)) and
version 1 (b"RSTOR1\n", salt|iv|ciphertext, no tag) are still decrypted, so
older dumps stay readable. The v2 path keeps the 64-byte PBKDF2 split
(32 encrypt + 32 MAC); it is legacy input only.

``openssl enc -aes-256-cbc -pbkdf2`` output (a ``Salted__`` header) is also
accepted on decrypt so the kit interoperates with dumps produced by the
backup job itself. The passphrase never appears on the command line or in
a log.

Version 1 containers (b"RSTOR1\n", salt|iv|ciphertext, no tag) are still
decrypted, so an older dump stays readable.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import shutil
import subprocess

from .errors import BackendError

MAGIC = b"RSTOR2\n"
LEGACY_MAGIC = b"RSTOR1\n"
AEAD_MAGIC = b"RSTOR3\n"
SALT_LEN = 16
IV_LEN = 16
NONCE_LEN = 12
GCM_TAG_LEN = 16
TAG_LEN = 32
ITERATIONS = 200_000
ENC_KEY_LEN = 32
MAC_KEY_LEN = 32


class DecryptError(BackendError):
    code = "decrypt_failed"


def is_sealed(blob: bytes) -> bool:
    """True when the bytes are an RSTOR3/RSTOR2/RSTOR1 envelope."""
    return (blob.startswith(AEAD_MAGIC) or blob.startswith(MAGIC)
            or blob.startswith(LEGACY_MAGIC))


def _cryptography():
    try:
        from cryptography.hazmat.primitives import hashes, padding  # noqa: F401
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes  # noqa: F401
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC  # noqa: F401
        return True
    except ImportError:
        return False


def _derive(passphrase: str, salt: bytes, length: int = ENC_KEY_LEN) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=length, salt=salt,
                     iterations=ITERATIONS)
    return kdf.derive(passphrase.encode("utf-8"))


def _split_keys(passphrase: str, salt: bytes) -> tuple:
    material = _derive(passphrase, salt, ENC_KEY_LEN + MAC_KEY_LEN)
    return material[:ENC_KEY_LEN], material[ENC_KEY_LEN:]


def encrypt_bytes(data: bytes, passphrase: str) -> bytes:
    if not passphrase:
        raise BackendError("no dump passphrase supplied; set RESTORE_DUMP_KEY or --key-file")
    if _cryptography():
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        salt = os.urandom(SALT_LEN)
        nonce = os.urandom(NONCE_LEN)
        key = _derive(passphrase, salt)
        body = AESGCM(key).encrypt(nonce, data, None)
        return AEAD_MAGIC + salt + nonce + body
    openssl = shutil.which("openssl")
    if not openssl:
        raise BackendError("neither python cryptography nor the openssl CLI is available")
    env = dict(os.environ)
    env["RESTORE_DUMP_SECRET"] = passphrase
    proc = subprocess.run(
        [openssl, "enc", "-aes-256-cbc", "-pbkdf2", "-iter", str(ITERATIONS),
         "-md", "sha256", "-salt", "-pass", "env:RESTORE_DUMP_SECRET"],
        input=data, capture_output=True, env=env, check=False,
    )
    if proc.returncode != 0:
        raise BackendError("openssl encryption failed: " + proc.stderr.decode("utf-8", "replace")[:200])
    return proc.stdout


def _decrypt_tagged(body: bytes, passphrase: str) -> bytes:
    """Decrypt a version 2 container and verify its authentication tag."""
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    salt = body[:SALT_LEN]
    iv = body[SALT_LEN:SALT_LEN + IV_LEN]
    ciphertext = body[SALT_LEN + IV_LEN:-TAG_LEN]
    tag = body[-TAG_LEN:]
    enc_key, mac_key = _split_keys(passphrase, salt)
    expected = hmac.new(mac_key, body[:-TAG_LEN], hashlib.sha256).digest()
    if not hmac.compare_digest(expected, tag):
        raise DecryptError("cannot decrypt dump: wrong passphrase or corrupt file")
    decryptor = Cipher(algorithms.AES(enc_key), modes.CBC(iv)).decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    try:
        return unpadder.update(padded) + unpadder.finalize()
    except ValueError as exc:
        raise DecryptError("cannot decrypt dump: wrong passphrase or corrupt file") from exc


def _decrypt_aead(body: bytes, passphrase: str) -> bytes:
    """Decrypt a version 3 AES-256-GCM container."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
    if len(body) < SALT_LEN + NONCE_LEN + GCM_TAG_LEN:
        raise DecryptError("cannot decrypt dump: truncated RSTOR3 container")
    salt = body[:SALT_LEN]
    nonce = body[SALT_LEN:SALT_LEN + NONCE_LEN]
    ciphertext = body[SALT_LEN + NONCE_LEN:]
    key = _derive(passphrase, salt)
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, None)
    except InvalidTag as exc:
        raise DecryptError("cannot decrypt dump: wrong passphrase, corrupt nonce or tag") from exc


def _decrypt_legacy(body: bytes, passphrase: str) -> bytes:
    """Decrypt a version 1 container (no authentication tag)."""
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    salt = body[:SALT_LEN]
    iv = body[SALT_LEN:SALT_LEN + IV_LEN]
    ciphertext = body[SALT_LEN + IV_LEN:]
    key = _derive(passphrase, salt)
    decryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    try:
        return unpadder.update(padded) + unpadder.finalize()
    except ValueError as exc:
        raise DecryptError("cannot decrypt dump: wrong passphrase or corrupt file") from exc


def decrypt_bytes(blob: bytes, passphrase: str) -> bytes:
    if not passphrase:
        raise BackendError("no dump passphrase supplied; set RESTORE_DUMP_KEY or --key-file")
    if blob.startswith(AEAD_MAGIC):
        if not _cryptography():
            raise BackendError("this dump needs the python cryptography package to decrypt")
        return _decrypt_aead(blob[len(AEAD_MAGIC):], passphrase)
    if blob.startswith(MAGIC):
        if not _cryptography():
            raise BackendError("this dump needs the python cryptography package to decrypt")
        return _decrypt_tagged(blob[len(MAGIC):], passphrase)
    if blob.startswith(LEGACY_MAGIC):
        if not _cryptography():
            raise BackendError("this dump needs the python cryptography package to decrypt")
        return _decrypt_legacy(blob[len(LEGACY_MAGIC):], passphrase)
    if blob.startswith(b"Salted__"):
        openssl = shutil.which("openssl")
        if not openssl:
            raise DecryptError("Salted__ dump needs the openssl CLI to decrypt")
        env = dict(os.environ)
        env["RESTORE_DUMP_SECRET"] = passphrase
        proc = subprocess.run(
            [openssl, "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", str(ITERATIONS),
             "-md", "sha256", "-pass", "env:RESTORE_DUMP_SECRET"],
            input=blob, capture_output=True, env=env, check=False,
        )
        if proc.returncode != 0:
            raise DecryptError("openssl could not decrypt the dump (wrong passphrase?)")
        return proc.stdout
    raise DecryptError("unrecognised dump container: no RSTOR3, RSTOR2, RSTOR1 or Salted__ header")
