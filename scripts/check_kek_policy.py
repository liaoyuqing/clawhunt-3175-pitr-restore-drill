#!/usr/bin/env python3
"""Exercise the RSTOR4 KEK policy: no default, external-only, explicit KMS."""

from __future__ import annotations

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


def first_line(exc: Exception) -> str:
    text = str(exc).strip().splitlines()[0]
    return text.replace(str(ROOT), "<repo>")


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="clawhunt-3175-kek-policy-")).resolve()
    try:
        work.relative_to(ROOT)
    except ValueError:
        pass
    else:
        print("KEK_POLICY_RESULT: FAIL temp dir inside repo")
        return 1
    print("KEK_POLICY_WORK_OUTSIDE_REPO: 1")
    old = {name: os.environ.get(name) for name in (
        "RESTORE_KEK_FILE", "RESTORE_KMS_KEY_ID",
        "RESTORE_KMS_WRAP_CMD", "RESTORE_KMS_UNWRAP_CMD")}
    checks = []
    try:
        for name in ("RESTORE_KEK_FILE", "RESTORE_KMS_WRAP_CMD", "RESTORE_KMS_UNWRAP_CMD"):
            os.environ.pop(name, None)
        try:
            crypto.encrypt_bytes(b"no-kek")
            unset_refused = 0
            unset_error = "-"
        except BackendError as exc:
            unset_refused = 1
            unset_error = first_line(exc)
        print("KEK_UNSET_REFUSED: " + str(unset_refused))
        print("KEK_UNSET_ERROR: " + unset_error)
        print("KEK_DEFAULT_PATH_ABSENT: " + ("1" if not (ROOT / "var" / "drill" / "kek.key").exists() else "0"))
        checks.append(unset_refused == 1)

        inside = ROOT / "var" / "drill" / "kek-inside-repo.key"
        os.environ["RESTORE_KEK_FILE"] = str(inside)
        try:
            crypto.encrypt_bytes(b"inside")
            inside_refused = 0
            inside_error = "-"
        except BackendError as exc:
            inside_refused = 1
            inside_error = first_line(exc)
        print("KEK_REPO_PATH_REFUSED: " + str(inside_refused))
        print("KEK_REPO_PATH_ERROR: " + inside_error)
        print("KEK_REPO_PATH_CREATED: " + ("1" if inside.exists() else "0"))
        checks.append(inside_refused == 1 and not inside.exists())

        external = work / "kek.key"
        os.environ["RESTORE_KEK_FILE"] = str(external)
        blob = crypto.encrypt_bytes(b"external")
        info = crypto.describe_envelope(blob)
        print("KEK_EXTERNAL_CREATED: " + ("1" if external.exists() else "0"))
        print("KEK_EXTERNAL_KEY_ID: " + info["key_id"])
        print("KEK_EXTERNAL_OWNER_ONLY: " + ("1" if keys.permissions(external)["owner_only"] else "0"))
        print("KEK_EXTERNAL_ROUNDTRIP: " + ("1" if crypto.decrypt_bytes(blob) == b"external" else "0"))
        checks.append(external.exists() and keys.permissions(external)["owner_only"])

        kms_key = work / "kms.key"
        script = ROOT / "scripts" / "mock_kms.py"
        wrap = command([script, "wrap", "--key-file", kms_key])
        unwrap = command([script, "unwrap", "--key-file", kms_key])
        os.environ.pop("RESTORE_KEK_FILE", None)
        os.environ["RESTORE_KMS_KEY_ID"] = "mock-kms"
        os.environ["RESTORE_KMS_WRAP_CMD"] = wrap
        os.environ["RESTORE_KMS_UNWRAP_CMD"] = unwrap
        kms_blob = crypto.encrypt_bytes(b"kms")
        kms_info = crypto.describe_envelope(kms_blob)
        print("KEK_KMS_PRIORITY_KEY_ID: " + kms_info["key_id"])
        print("KEK_KMS_ROUNDTRIP: " + ("1" if crypto.decrypt_bytes(kms_blob) == b"kms" else "0"))
        checks.append(kms_info["key_id"] == "mock-kms" and crypto.decrypt_bytes(kms_blob) == b"kms")

        os.environ.pop("RESTORE_KMS_WRAP_CMD", None)
        try:
            crypto.encrypt_bytes(b"unwrap-only")
            partial_refused = 0
        except BackendError:
            partial_refused = 1
        print("KEK_KMS_PARTIAL_REFUSED: " + str(partial_refused))
        checks.append(partial_refused == 1)
    finally:
        for name in ("kek.key", "kms.key"):
            keys.discard(work / name)
        shutil.rmtree(work, ignore_errors=True)
        for name, value in old.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
    good = all(checks)
    print("RESULT: " + ("PASS" if good else "FAIL"))
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())