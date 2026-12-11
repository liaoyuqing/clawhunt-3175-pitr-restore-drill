"""Envelope encryption for logical dumps.

Container produced by default (version 4, envelope encryption)::

    b"RSTOR4\n" | key_id_len(1) | key_id(n) | wrapped_len(4) |
        wrapped_dek(m) | nonce(12) | AES-256-GCM ciphertext+tag(16)

A random 32-byte DEK encrypts the payload with AES-256-GCM. The DEK is
wrapped by a KEK: by default a local owner-only KEK file, or by an external
KMS command when RESTORE_KMS_WRAP_CMD / RESTORE_KMS_UNWRAP_CMD are set. The
header carries the key_id and the wrapped DEK; the header itself is the AEAD
associated data, so changing the key_id, wrapped DEK or nonce fails closed.

Version 3 (b"RSTOR3\n", salt(16) | nonce(12) | AES-256-GCM ciphertext+tag)
stays readable. It derives the AES key from the dump passphrase with
PBKDF2-HMAC-SHA256 (200000 iterations). Version 2 (b"RSTOR2\n",
salt|iv(16)|AES-256-CBC|HMAC-SHA256 tag(32)) and version 1
(b"RSTOR1\n", salt|iv|ciphertext, no tag) are still decrypted for old dumps.

``openssl enc -aes-256-cbc -pbkdf2`` output (a ``Salted__`` header) is also
accepted on decrypt so the kit interoperates with dumps produced by the
backup job itself. The passphrase never appears on the command line or in
a log; RSTOR4 never needs the passphrase at all.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import shutil
import subprocess
from pathlib import Path

from .errors import BackendError

MAGIC = b"RSTOR2\n"
LEGACY_MAGIC = b"RSTOR1\n"
AEAD_MAGIC = b"RSTOR3\n"
ENVELOPE_MAGIC = b"RSTOR4\n"
SALT_LEN = 16
IV_LEN = 16
NONCE_LEN = 12
GCM_TAG_LEN = 16
TAG_LEN = 32
ITERATIONS = 200_000
ENC_KEY_LEN = 32
MAC_KEY_LEN = 32
DEK_LEN = 32
KEY_ID_MAX = 255
LOCAL_WRAP_PREFIX = b"L1"
LOCAL_KEK_ENV = "RESTORE_KEK_FILE"
REPO_ROOT = Path(__file__).resolve().parents[3]
KMS_KEY_ID_ENV = "RESTORE_KMS_KEY_ID"
KMS_WRAP_ENV = "RESTORE_KMS_WRAP_CMD"
KMS_UNWRAP_ENV = "RESTORE_KMS_UNWRAP_CMD"


class DecryptError(BackendError):
    code = "decrypt_failed"


def is_sealed(blob: bytes) -> bool:
    """True when the bytes are an RSTOR4/RSTOR3/RSTOR2/RSTOR1 envelope."""
    return (blob.startswith(ENVELOPE_MAGIC) or blob.startswith(AEAD_MAGIC)
            or blob.startswith(MAGIC) or blob.startswith(LEGACY_MAGIC))


def is_rstor4(blob: bytes) -> bool:
    return blob.startswith(ENVELOPE_MAGIC)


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


def _b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _b64decode_text(text: str, what: str) -> bytes:
    try:
        return base64.b64decode(text.strip(), validate=True)
    except (ValueError, base64.binascii.Error) as exc:
        raise BackendError(what + " did not produce valid base64 on stdout") from exc


def _kek_path() -> Path:
    """Return the explicit, external local KEK path or fail closed.

    There is deliberately no default: a KEK inside the repository (even in
    gitignored ``var/``) is copied by a careless archive or shared checkout.
    Operators must point ``RESTORE_KEK_FILE`` at an owner-only path outside
    the repository, or configure a KMS command.
    """
    value = os.environ.get(LOCAL_KEK_ENV, "").strip()
    if not value:
        raise BackendError(
            "RSTOR4 has no KEK configured: set " + LOCAL_KEK_ENV
            + " to an explicit owner-only path OUTSIDE the repository, or set "
            + KMS_WRAP_ENV + "/" + KMS_UNWRAP_ENV
            + " for a KMS/HSM. There is no default KEK path.")
    path = Path(value).expanduser().resolve()
    try:
        path.relative_to(REPO_ROOT)
    except ValueError:
        return path
    raise BackendError(
        LOCAL_KEK_ENV + " must point outside the repository: " + str(path)
        + " is inside " + str(REPO_ROOT)
        + "; use %USERPROFILE% or a temporary directory outside the repo. "
        + "Repositories and work directories must never contain KEK material.")


def _local_kek(create: bool) -> bytes:
    """Read the local owner-only KEK, creating it only at an explicit external path."""
    from . import keys
    path = _kek_path()
    if not path.exists():
        if not create:
            raise BackendError(
                "local KEK file not found: " + str(path)
                + "; set " + LOCAL_KEK_ENV + " to an external owner-only path "
                + "or provide " + KMS_UNWRAP_ENV)
        keys.write_key_file(path, _b64encode(os.urandom(DEK_LEN)))
    text = keys.read_key_file(path).strip()
    raw = _b64decode_text(text, "local KEK file " + str(path))
    if len(raw) != DEK_LEN:
        raise BackendError("local KEK file must hold a base64 32-byte key: " + str(path))
    return raw


def _local_key_id(kek: bytes) -> bytes:
    return b"local:" + hashlib.sha256(kek).hexdigest()[:8].encode("ascii")


def _wrap_aad(key_id: bytes) -> bytes:
    return b"RSTOR4-wrap:" + key_id


def _wrap_local(dek: bytes, key_id: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    kek = _local_kek(True)
    nonce = os.urandom(NONCE_LEN)
    body = AESGCM(kek).encrypt(nonce, dek, _wrap_aad(key_id))
    return LOCAL_WRAP_PREFIX + nonce + body


def _unwrap_local(wrapped: bytes, key_id: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
    if not wrapped.startswith(LOCAL_WRAP_PREFIX):
        raise DecryptError("cannot decrypt dump: unknown local wrapped-DEK format")
    body = wrapped[len(LOCAL_WRAP_PREFIX):]
    if len(body) < NONCE_LEN + DEK_LEN + GCM_TAG_LEN:
        raise DecryptError("cannot decrypt dump: truncated wrapped local DEK")
    nonce = body[:NONCE_LEN]
    encrypted = body[NONCE_LEN:]
    kek = _local_kek(False)
    try:
        dek = AESGCM(kek).decrypt(nonce, encrypted, _wrap_aad(key_id))
    except InvalidTag as exc:
        raise DecryptError("cannot decrypt dump: local KEK cannot unwrap the DEK") from exc
    if len(dek) != DEK_LEN:
        raise DecryptError("cannot decrypt dump: wrapped DEK has the wrong length")
    return dek


def _kms_command(env_name: str) -> str:
    value = os.environ.get(env_name, "").strip()
    if not value:
        raise BackendError(
            "RSTOR4 envelope needs " + env_name
            + " for the key_id in the header; local KEK only opens local: key ids")
    return value


def _run_kms(env_name: str, command: str, payload: bytes, what: str) -> bytes:
    """Run the operator-supplied KMS command with base64 on stdin/stdout."""
    input_text = _b64encode(payload) + "\n"
    # The command comes from the operator environment and is allowed to be a
    # full shell command (aws/vault wrappers); the DEK itself only travels on
    # stdin and stdout, never on the command line.
    proc = subprocess.run(command, shell=True, input=input_text,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=False)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise BackendError(
            what + " failed with exit " + str(proc.returncode)
            + (": " + detail[-1] if detail else ""))
    output = (proc.stdout or "").strip()
    if not output:
        raise BackendError(what + " produced no base64 output")
    # Commands such as aws may print warnings on stderr; stdout is one base64
    # value by contract. Accept the last non-empty line for wrappers that print
    # a banner, but never multiple values.
    return _b64decode_text(output.splitlines()[-1], what)


def _kms_wrap(dek: bytes, key_id: bytes) -> bytes:
    return _run_kms(KMS_WRAP_ENV, _kms_command(KMS_WRAP_ENV), dek,
                     "KMS wrap command (" + KMS_WRAP_ENV + ")")


def _kms_unwrap(wrapped: bytes, key_id: bytes) -> bytes:
    command = _kms_command(KMS_UNWRAP_ENV)
    dek = _run_kms(KMS_UNWRAP_ENV, command, wrapped,
                   "KMS unwrap command (" + KMS_UNWRAP_ENV + ")")
    if len(dek) != DEK_LEN:
        raise BackendError("KMS unwrap command returned a DEK of the wrong length")
    return dek


def _pack_header(key_id: bytes, wrapped: bytes, nonce: bytes) -> bytes:
    if not key_id or len(key_id) > KEY_ID_MAX:
        raise BackendError("RSTOR4 key_id must be 1..255 bytes")
    if not wrapped or len(wrapped) >= 2 ** 32:
        raise BackendError("RSTOR4 wrapped DEK has an unsupported length")
    return (ENVELOPE_MAGIC + bytes([len(key_id)]) + key_id
            + len(wrapped).to_bytes(4, "big") + wrapped + nonce)


def _parse_rstor4(blob: bytes) -> dict:
    if not blob.startswith(ENVELOPE_MAGIC):
        raise DecryptError("not an RSTOR4 container")
    pos = len(ENVELOPE_MAGIC)
    if len(blob) < pos + 1:
        raise DecryptError("cannot decrypt dump: truncated RSTOR4 header")
    key_len = blob[pos]
    pos += 1
    if key_len == 0 or len(blob) < pos + key_len + 4:
        raise DecryptError("cannot decrypt dump: truncated RSTOR4 key_id")
    key_id = blob[pos:pos + key_len]
    pos += key_len
    wrapped_len = int.from_bytes(blob[pos:pos + 4], "big")
    pos += 4
    if wrapped_len == 0 or len(blob) < pos + wrapped_len + NONCE_LEN + GCM_TAG_LEN:
        raise DecryptError("cannot decrypt dump: truncated RSTOR4 wrapped DEK")
    wrapped = blob[pos:pos + wrapped_len]
    pos += wrapped_len
    nonce = blob[pos:pos + NONCE_LEN]
    pos += NONCE_LEN
    ciphertext = blob[pos:]
    if len(ciphertext) < GCM_TAG_LEN:
        raise DecryptError("cannot decrypt dump: truncated RSTOR4 ciphertext")
    return {
        "key_id": key_id,
        "wrapped_dek": wrapped,
        "nonce": nonce,
        "ciphertext": ciphertext,
        "header": blob[:pos],
        "header_end": pos,
    }


def describe_envelope(blob: bytes) -> dict:
    """Public metadata for evidence logs; never returns key material."""
    parts = _parse_rstor4(blob)
    return {
        "magic": "RSTOR4",
        "layout": "magic(7)|key_id_len(1)|key_id(n)|wrapped_len(4)|wrapped_dek(m)|nonce(12)|ciphertext+tag",
        "key_id": parts["key_id"].decode("utf-8", "replace"),
        "wrapped_dek_bytes": len(parts["wrapped_dek"]),
        "nonce_bytes": len(parts["nonce"]),
        "ciphertext_bytes": len(parts["ciphertext"]),
        "header_bytes": parts["header_end"],
    }


def _encrypt_rstor4(data: bytes) -> bytes:
    if not _cryptography():
        raise BackendError("RSTOR4 needs the python cryptography package")
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    dek = os.urandom(DEK_LEN)
    wrap_cmd = os.environ.get(KMS_WRAP_ENV, "").strip()
    unwrap_cmd = os.environ.get(KMS_UNWRAP_ENV, "").strip()
    # KMS mode is all-or-nothing: a blob wrapped by a KMS must stay unwrappable
    # by the same deployment, so a half-configured pair fails before writing.
    if bool(wrap_cmd) != bool(unwrap_cmd):
        raise BackendError(
            "RSTOR4 KMS mode needs both " + KMS_WRAP_ENV + " and "
            + KMS_UNWRAP_ENV + "; only one is set")
    if wrap_cmd:
        key_id = (os.environ.get(KMS_KEY_ID_ENV, "").strip() or "kms").encode("utf-8")
        wrapped = _kms_wrap(dek, key_id)
    else:
        kek = _local_kek(True)
        key_id = _local_key_id(kek)
        wrapped = _wrap_local(dek, key_id)
    nonce = os.urandom(NONCE_LEN)
    header = _pack_header(key_id, wrapped, nonce)
    ciphertext = AESGCM(dek).encrypt(nonce, data, header)
    return header + ciphertext


def _decrypt_rstor4(blob: bytes) -> bytes:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
    parts = _parse_rstor4(blob)
    key_id = parts["key_id"]
    if key_id.startswith(b"local:"):
        kek = _local_kek(False)
        expected = _local_key_id(kek)
        if not hmac.compare_digest(key_id, expected):
            raise DecryptError(
                "cannot decrypt dump: local KEK does not match the container key_id")
        dek = _unwrap_local(parts["wrapped_dek"], key_id)
    else:
        if not os.environ.get(KMS_UNWRAP_ENV, "").strip():
            raise BackendError(
                "RSTOR4 container was wrapped by key_id="
                + key_id.decode("utf-8", "replace")
                + "; set " + KMS_UNWRAP_ENV + " (local KEK only opens local: key ids)")
        dek = _kms_unwrap(parts["wrapped_dek"], key_id)
    try:
        return AESGCM(dek).decrypt(parts["nonce"], parts["ciphertext"], parts["header"])
    except InvalidTag as exc:
        raise DecryptError(
            "cannot decrypt dump: wrong KEK/KMS key, or the header/ciphertext was tampered with") from exc


def encrypt_bytes(data: bytes, passphrase: str = "", envelope: str = "RSTOR4") -> bytes:
    """Seal data. Default is the RSTOR4 envelope; RSTOR3 is legacy-compatible."""
    name = (envelope or "RSTOR4").upper().replace("V", "").strip()
    if name in ("4", "RSTOR4"):
        return _encrypt_rstor4(data)
    if name in ("3", "RSTOR3"):
        if not passphrase:
            raise BackendError("RSTOR3 needs a dump passphrase; set RESTORE_DUMP_KEY or --key-file")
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
    raise BackendError("unsupported dump envelope: " + str(envelope))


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


def decrypt_bytes(blob: bytes, passphrase: str = "") -> bytes:
    if blob.startswith(ENVELOPE_MAGIC):
        if not _cryptography():
            raise BackendError("this dump needs the python cryptography package to decrypt")
        return _decrypt_rstor4(blob)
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
    raise DecryptError("unrecognised dump container: no RSTOR4, RSTOR3, RSTOR2, RSTOR1 or Salted__ header")
