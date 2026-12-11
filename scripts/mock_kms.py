#!/usr/bin/env python3
"""A tiny local KMS stand-in for the RSTOR4 envelope tests and demos.

Usage::

    python scripts/mock_kms.py wrap   --key-file %TEMP%/clawhunt-kms.key < dek.b64
    python scripts/mock_kms.py unwrap --key-file %TEMP%/clawhunt-kms.key < wrapped.b64

Both directions read one base64 value on stdin and write one base64 value on
stdout, matching the RESTORE_KMS_WRAP_CMD / RESTORE_KMS_UNWRAP_CMD contract.
This is *not* a KMS: the KEK is another local file, protected by the same
owner-only ACL as the dump key. It exists so the envelope path can be
exercised offline; production deployments point the two environment variables
at AWS KMS, Vault Transit, or an HSM-backed command instead.
"""

from __future__ import annotations

import argparse
import base64
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))

from rlib import keys  # noqa: E402

DEK_LEN = 32


def b64decode(text: str, what: str) -> bytes:
    try:
        return base64.b64decode(text.strip(), validate=True)
    except Exception as exc:
        raise SystemExit(what + ": invalid base64 on stdin") from exc


def load_kek(path: Path, create: bool) -> bytes:
    if not path.exists():
        if not create:
            raise SystemExit("mock KMS KEK file not found: " + str(path))
        keys.write_key_file(path, base64.b64encode(os.urandom(DEK_LEN)).decode("ascii"))
    raw = b64decode(keys.read_key_file(path), "mock KMS KEK file")
    if len(raw) != DEK_LEN:
        raise SystemExit("mock KMS KEK file must hold a base64 32-byte key")
    return raw


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="mock_kms.py",
                                     description="local stand-in for a KMS wrap/unwrap command")
    parser.add_argument("action", choices=["wrap", "unwrap"])
    parser.add_argument("--key-file", required=True,
                        help="explicit external KEK file; repositories must not contain key material")
    args = parser.parse_args(argv)
    text = sys.stdin.read()
    if not text.strip():
        raise SystemExit("mock KMS expects one base64 value on stdin")
    value = b64decode(text, "mock KMS input")
    kek = load_kek(Path(args.key_file), create=(args.action == "wrap"))
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
    if args.action == "wrap":
        nonce = os.urandom(12)
        blob = nonce + AESGCM(kek).encrypt(nonce, value, b"mock-kms")
        print(base64.b64encode(blob).decode("ascii"))
        return 0
    if len(value) < 12 + 16:
        raise SystemExit("mock KMS wrapped value is truncated")
    nonce, body = value[:12], value[12:]
    try:
        plain = AESGCM(kek).decrypt(nonce, body, b"mock-kms")
    except InvalidTag as exc:
        raise SystemExit("mock KMS cannot unwrap: wrong KEK or tampered value") from exc
    print(base64.b64encode(plain).decode("ascii"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
