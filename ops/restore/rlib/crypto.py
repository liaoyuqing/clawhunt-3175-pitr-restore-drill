"""Envelope encryption for logical dumps.

Container produced here::

    b"RSTOR1\n" | salt(16) | iv(16) | AES-256-CBC ciphertext (PKCS7)

key = PBKDF2-HMAC-SHA256(passphrase, salt, 200000 iterations, 32 bytes).

``openssl enc -aes-256-cbc -pbkdf2`` output (a ``Salted__`` header) is also
accepted on decrypt so the kit interoperates with dumps produced by the backup
job itself. The passphrase never appears on the command line or in a log.
"""

from __future__ import annotations

import os
import shutil
import subprocess

from .errors import BackendError

MAGIC = b"RSTOR1\n"
SALT_LEN = 16
IV_LEN = 16
ITERATIONS = 200_000


class DecryptError(BackendError):
    code = "decrypt_failed"


def _cryptography():
    try:
        from cryptography.hazmat.primitives import hashes, padding  # noqa: F401
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes  # noqa: F401
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC  # noqa: F401
        return True
    except ImportError:
        return False


def _derive(passphrase: str, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=ITERATIONS)
    return kdf.derive(passphrase.encode("utf-8"))


def encrypt_bytes(data: bytes, passphrase: str) -> bytes:
    if not passphrase:
        raise BackendError("no dump passphrase supplied; set RESTORE_DUMP_KEY or --key-file")
    if _cryptography():
        from cryptography.hazmat.primitives import padding
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        salt = os.urandom(SALT_LEN)
        iv = os.urandom(IV_LEN)
        key = _derive(passphrase, salt)
        padder = padding.PKCS7(128).padder()
        padded = padder.update(data) + padder.finalize()
        encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
        body = encryptor.update(padded) + encryptor.finalize()
        return MAGIC + salt + iv + body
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


def decrypt_bytes(blob: bytes, passphrase: str) -> bytes:
    if not passphrase:
        raise BackendError("no dump passphrase supplied; set RESTORE_DUMP_KEY or --key-file")
    if blob.startswith(MAGIC):
        if not _cryptography():
            raise BackendError("this dump needs the python cryptography package to decrypt")
        from cryptography.hazmat.primitives import padding
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        body = blob[len(MAGIC):]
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
    raise DecryptError("unrecognised dump container: no RSTOR1 or Salted__ header")
