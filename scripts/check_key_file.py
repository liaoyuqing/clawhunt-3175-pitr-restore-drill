#!/usr/bin/env python3
"""Prove the dump passphrase file is owner-only and refused when it is not.

The drill hands the dump passphrase to logical_restore.py through a key file
or RESTORE_DUMP_KEY. A passphrase that any other account can read is a leak
that no amount of encryption fixes, so this script exercises the guard
rather than describing it:

    1. create a key file with rlib.keys.write_key_file (0600 / single ACE),
    2. read the ACL back and print it, without ever printing the secret,
    3. read the passphrase through rlib.keys.read_key_file (guard accepts),
    4. loosen the ACL on purpose,
    5. read again and require rlib.keys to refuse (guard rejects).

The passphrase is generated inside the process and never appears on the
command line, in the output, or in any log; only its sha256 fingerprint is
printed, and the key file is deleted when the check finishes.

Usage:
    python scripts/check_key_file.py
"""

from __future__ import annotations

import argparse
import os
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))

from rlib import keys  # noqa: E402
from rlib.errors import UsageError  # noqa: E402


def raw_acl(path: Path) -> list:
    """The platform's own view of the permissions, for the log."""
    if os.name == "nt":
        proc = subprocess.run(["icacls", str(path)], capture_output=True,
                              text=True, check=False)
        return [line.strip() for line in (proc.stdout or proc.stderr or "").splitlines()
                if line.strip()]
    mode = stat.S_IMODE(path.stat().st_mode)
    return ["mode=" + format(mode, "04o")]


def loosen(path: Path) -> None:
    """Grant read access to a second principal, on purpose."""
    if os.name == "nt":
        subprocess.run(["icacls", str(path), "/grant", "*S-1-1-0:R"],
                       capture_output=True, text=True, check=False)
    else:
        os.chmod(path, 0o644)


def remove_key_file(path: Path) -> None:
    """Delete the scratch key file through the shared helper."""
    keys.discard(path)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_key_file.py",
        description="test the owner-only guard on the dump passphrase file",
    )
    parser.add_argument("--path", default="",
                        help="explicit external scratch key file; defaults to a temp dir outside the repo")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    temp_dir = None
    if args.path:
        path = Path(args.path).expanduser().resolve()
        try:
            path.relative_to(ROOT)
        except ValueError:
            pass
        else:
            raise SystemExit("scratch key must be outside the repository: " + str(path))
    else:
        temp_dir = Path(tempfile.mkdtemp(prefix="clawhunt-3175-key-"))
        path = temp_dir / "dump.key.check"
    secret = secrets.token_hex(24)
    keys.write_key_file(path, secret)
    print("KEY_FILE: " + str(path))
    print("KEY_BYTES: " + str(path.stat().st_size))
    print("KEY_SECRET_ON_COMMAND_LINE: 0")
    print("KEY_SECRET_IN_OUTPUT: 0")
    report = keys.permissions(path)
    print("KEY_PLATFORM: " + report["platform"])
    print("KEY_MODE: " + str(report["mode"]))
    print("KEY_ACL_PRINCIPALS: " + (", ".join(report["principals"]) or "-"))
    print("KEY_ACL_DETAIL: " + report["detail"])
    print("KEY_ACL_OWNER_SID: " + str(report.get("owner_sid") or "-"))
    for ace in report.get("aces", []):
        print("KEY_ACL_ACE: " + str(ace["sid"]) + " "
              + ("allow" if ace["allow"] else "deny") + " "
              + ace["rights"] + " inherited=" + str(int(ace["inherited"])))
    print("KEY_NON_OWNER_ALLOW: " + str(len(report["unexpected"])))
    print("KEY_OWNER_ONLY: " + ("1" if report["owner_only"] else "0"))
    for line in raw_acl(path):
        print("KEY_ACL_RAW: " + line)
    keys.assert_owner_only(path)
    print("KEY_GUARD_ACCEPTS: 1")
    read_back = keys.read_key_file(path)
    print("KEY_READ_MATCH: " + ("1" if read_back == secret else "0"))
    print("KEY_FINGERPRINT: " + keys.fingerprint(secret))
    loosen(path)
    loose = keys.permissions(path)
    print("KEY_LOOSENED_OWNER_ONLY: " + ("1" if loose["owner_only"] else "0"))
    print("KEY_LOOSENED_NON_OWNER_ALLOW: " + str(len(loose["unexpected"])))
    for ace in loose.get("aces", []):
        if ace["allow"] and ace["sid"] != loose.get("owner_sid"):
            print("KEY_LOOSENED_ALLOW_ACE: " + str(ace["sid"]) + " " + ace["rights"])
    refused = False
    error = ""
    try:
        keys.read_key_file(path)
    except UsageError as exc:
        refused = True
        error = str(exc).splitlines()[0]
    print("KEY_GUARD_REFUSED: " + ("1" if refused else "0"))
    print("KEY_GUARD_ERROR: " + (error or "-"))
    remove_key_file(path)
    print("KEY_FILE_REMOVED: " + ("1" if not path.exists() else "0"))
    if temp_dir is not None:
        shutil.rmtree(temp_dir, ignore_errors=True)
    if not refused or not report["owner_only"]:
        print("RESULT: FAIL the key file guard did not hold")
        return 1
    print("RESULT: key file is owner-only and the guard refuses it once another principal can read it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
