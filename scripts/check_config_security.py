#!/usr/bin/env python3
"""Prove that generated config files are owner-only and carry no credentials.

Two evidence modes:

  * --focus perms   -- every generated config (postgresql.auto.conf,
    recovery.signal, pg_hba.conf, whitelist.json, *.pgpass) is created
    owner-only (0600 on POSIX, owner-only DACL on Windows) and the check
    re-reads the permissions back;
  * --focus secrets -- the same files are scanned for credential assignments
    (password/passwd/passphrase/secret/token/api_key followed by : or =).
    A deliberately bad fixture is scanned too, so a 0 on the real files means
    the pattern works, not that it never ran.

Nothing here starts PostgreSQL: the script builds the same files the drill
writes, checks them, and removes the scratch tree.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))
sys.path.insert(0, str(ROOT / "ops" / "restore" / "rlib"))

from rlib import configsec, hba, keys  # noqa: E402
from rlib.whitelist import DEFAULT_BASTION, build_artifact  # noqa: E402

CONFIG_PAYLOAD = {
    "postgresql.auto.conf": (
        "# drill native point-in-time recovery\n"
        "listen_addresses = '127.0.0.1'\n"
        "port = 5434\n"
        "restore_command = 'copy \"X:/wal/%f\" \"%p\"'\n"
        "recovery_target_time = '2026-12-12 03:45:44.137500+00'\n"
        "recovery_target_action = 'promote'\n"),
    "recovery.signal": "",
    "instance.pgpass": "127.0.0.1:5434:*:postgres:redacted\n",
}


def write_fixture(work: Path) -> list[Path]:
    paths = []
    bastion = [DEFAULT_BASTION]
    files = dict(CONFIG_PAYLOAD)
    files["pg_hba.conf"] = hba.render(bastion)
    files["whitelist.json"] = (
        json.dumps(build_artifact("config-check", bastion, backend="sqlite"),
                   indent=2) + "\n")
    for name, text in files.items():
        path = work / name
        keys.write_private_file(path, text, owner_write=True)
        configsec.harden(path)
        paths.append(path)
    return paths


def focus_perms(work: Path, paths: list[Path]) -> int:
    print("# generated config permissions (owner-only 0600 / owner-only DACL)")
    print("WORK_DIR: " + work.relative_to(ROOT).as_posix())
    weak = 0
    for path in paths:
        ok = configsec.owner_only(path)
        mode = configsec.stat_mode(path) if os.name != "nt" else 0
        print("CONFIG_FILE: " + path.name
              + " OWNER_ONLY: " + ("1" if ok else "0")
              + " POSIX_MODE: " + (oct(mode) if os.name != "nt" else "n/a"))
        if not ok:
            weak += 1
    print("CONFIG_FILES: " + str(len(paths)))
    print("WEAK_PERM_FILES: " + str(weak))
    result = 0 if weak == 0 else 1
    print("RESULT: " + ("PASS" if result == 0 else "FAIL"))
    return result


def focus_secrets(work: Path, paths: list[Path]) -> int:
    print("# generated config files carry no credential assignment")
    print("PATTERN: " + configsec.SECRET_RE.pattern)
    total = 0
    for path in paths:
        hits = configsec.scan_secrets(path.read_text(encoding="utf-8", errors="replace"))
        total += len(hits)
        print("SCAN_FILE: " + path.name + " SECRET_HITS: " + str(len(hits)))
        for number, line in hits:
            print("  HIT line " + str(number) + ": " + line[:120])
    # negative control: the scanner must flag a credential assignment
    bad = work / "negative-control.conf"
    keys.write_private_file(bad, "password = hunter2-not-a-real-secret\n", owner_write=True)
    negative = len(configsec.scan_secrets(bad.read_text(encoding="utf-8")))
    print("NEGATIVE_CONTROL_HITS: " + str(negative))
    print("CONFIG_FILES: " + str(len(paths)))
    print("SECRET_HITS_TOTAL: " + str(total))
    print("GREP_PASSWORD_HITS: " + str(total))
    result = 0 if total == 0 and negative == 1 else 1
    print("RESULT: " + ("PASS" if result == 0 else "FAIL"))
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="check_config_security.py",
        description="check generated config permissions and scan them for credentials")
    parser.add_argument("--focus", choices=("perms", "secrets"), default="perms",
                        help="perms: 0600/owner-only; secrets: no credential assignments")
    parser.add_argument("--work-dir", default="var/drill/config-security",
                        help="scratch dir (default var/drill/config-security)")
    args = parser.parse_args(argv)
    work = Path(args.work_dir)
    if not work.is_absolute():
        work = ROOT / work
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)
    try:
        paths = write_fixture(work)
        if args.focus == "perms":
            result = focus_perms(work, paths)
        else:
            result = focus_secrets(work, paths)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("EXIT=" + str(result))
    return result


if __name__ == "__main__":
    sys.exit(main())
