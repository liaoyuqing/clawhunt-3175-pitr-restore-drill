#!/usr/bin/env python3
"""Print the RSTOR4 envelope facts used by the drill record.

The command exercises the local KEK, the operator KMS command contract,
tamper refusal, and legacy RSTOR3 readability. It never prints a key or a
DEK: only the header layout and byte counts are evidence.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))

from rlib import crypto, keys  # noqa: E402
from rlib.errors import BackendError  # noqa: E402


def command(args) -> str:
    return subprocess.list2cmdline([sys.executable] + list(args))


def tamper_offset(blob: bytes) -> int:
    info = crypto.describe_envelope(blob)
    # Flip a byte inside the wrapped ciphertext, past any local L1 prefix and
    # the wrapped-DEK nonce; the header is AEAD associated data.
    return len(blob) - info["ciphertext_bytes"] - 12 - info["wrapped_dek_bytes"] + 2 + 12


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="check_envelope.py")
    parser.add_argument("--work-dir", default="",
                        help="explicit external scratch directory; defaults to a temp dir outside the repo")
    args = parser.parse_args(argv)
    if args.work_dir:
        work = Path(args.work_dir).expanduser().resolve()
        try:
            work.relative_to(ROOT)
        except ValueError:
            pass
        else:
            raise SystemExit("KEK scratch dir must be outside the repository: " + str(work))
        work.mkdir(parents=True, exist_ok=True)
    else:
        work = Path(tempfile.mkdtemp(prefix="clawhunt-3175-envelope-"))
    print("KEK_WORK_DIR_OUTSIDE_REPO: 1")
    os.environ["RESTORE_KEK_FILE"] = str(work / "kek.key")
    os.environ.pop("RESTORE_KMS_WRAP_CMD", None)
    os.environ.pop("RESTORE_KMS_UNWRAP_CMD", None)
    payload = b"RSTOR4 envelope evidence payload\n"
    local = crypto.encrypt_bytes(payload)
    info = crypto.describe_envelope(local)
    print("ENVELOPE_MAGIC: RSTOR4")
    print("ENVELOPE_LAYOUT: " + info["layout"])
    print("KEY_ID: " + info["key_id"])
    print("WRAPPED_DEK_BYTES: " + str(info["wrapped_dek_bytes"]))
    print("CIPHERTEXT_BYTES: " + str(info["ciphertext_bytes"]))
    print("HEADER_BYTES: " + str(info["header_bytes"]))
    local_ok = crypto.decrypt_bytes(local) == payload
    print("LOCAL_ROUNDTRIP: " + ("1" if local_ok else "0"))
    tampered = bytearray(local)
    tampered[tamper_offset(local)] ^= 0x01
    try:
        crypto.decrypt_bytes(bytes(tampered))
        local_refused = 0
    except Exception:
        local_refused = 1
    print("LOCAL_WRAPPED_DEK_TAMPER_REFUSED: " + str(local_refused))

    script = ROOT / "scripts" / "mock_kms.py"
    kms_key = work / "kms.key"
    wrap = command([script, "wrap", "--key-file", kms_key])
    unwrap = command([script, "unwrap", "--key-file", kms_key])
    os.environ["RESTORE_KMS_KEY_ID"] = "mock-kms"
    os.environ["RESTORE_KMS_WRAP_CMD"] = wrap
    os.environ["RESTORE_KMS_UNWRAP_CMD"] = unwrap
    kms_payload = b"KMS envelope evidence payload\n"
    kms = crypto.encrypt_bytes(kms_payload)
    kinfo = crypto.describe_envelope(kms)
    print("KMS_KEY_ID: " + kinfo["key_id"])
    print("KMS_WRAPPED_DEK_BYTES: " + str(kinfo["wrapped_dek_bytes"]))
    kms_ok = crypto.decrypt_bytes(kms) == kms_payload
    print("KMS_ROUNDTRIP: " + ("1" if kms_ok else "0"))
    kt = bytearray(kms)
    kt[tamper_offset(kms)] ^= 0x01
    try:
        crypto.decrypt_bytes(bytes(kt))
        kms_refused = 0
    except Exception:
        kms_refused = 1
    print("KMS_WRAPPED_DEK_TAMPER_REFUSED: " + str(kms_refused))
    os.environ.pop("RESTORE_KMS_UNWRAP_CMD", None)
    try:
        crypto.decrypt_bytes(kms)
        missing_refused = 0
    except BackendError:
        missing_refused = 1
    print("KMS_MISSING_UNWRAP_REFUSED: " + str(missing_refused))
    os.environ["RESTORE_KMS_UNWRAP_CMD"] = unwrap

    legacy = crypto.encrypt_bytes(payload, "legacy-passphrase", envelope="RSTOR3")
    legacy_ok = crypto.decrypt_bytes(legacy, "legacy-passphrase") == payload
    print("LEGACY_RSTOR3_ROUNDTRIP: " + ("1" if legacy_ok else "0"))
    good = (local_ok and local_refused == 1 and kms_ok
            and kms_refused == 1 and missing_refused == 1 and legacy_ok)
    for name in ("kek.key", "kms.key"):
        keys.discard(work / name)
    shutil.rmtree(work, ignore_errors=True)
    print("RESULT: " + ("PASS" if good else "FAIL"))
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
