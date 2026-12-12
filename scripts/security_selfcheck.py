#!/usr/bin/env python3
"""Prove that drill secrets and instance directories cannot leak.

This is the CI gate for the two things a restore drill tends to leave behind:
a key file in the repository and a temporary instance directory that outlives
the run.  It checks four things and exits non-zero on any failure:

    (a) no tracked file contains a private key or a cloud token pattern
    (b) var/ and *.key are ignored by git
    (c) the scratch instance directory is owner-only (0700) and the local KEK
        is owner-only (0600); on Windows the same DACL rule as keys.py is used
    (d) after cleanup no drill instance directory and no *.key remains under
        the work directory (the script removes them and asserts absence)

Nothing secret is printed: only paths, modes, counts and PASS/FAIL lines.

Usage:
    python scripts/security_selfcheck.py --work-dir var/drill
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))
from rlib import configsec, fsutil, hba, keys  # noqa: E402

SECRET_PATTERNS = (
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----",
    r"AKIA[0-9A-Z]{16}",
    r"(?:cph|ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}",
    r"github_pat_[A-Za-z0-9_]{20,}",
    r"glpat-[A-Za-z0-9_-]{20,}",
    r"xox[baprs]-[A-Za-z0-9-]{10,}",
)
KEY_EXTENSIONS = (".key", ".pem", ".p12", ".pfx", ".jks", ".keystore", ".ppk")
KEY_NAMES = ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519")


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(ROOT), capture_output=True,
                          text=True, encoding="utf-8", errors="replace",
                          check=False)


def tracked_files() -> list[str]:
    proc = git("ls-files")
    if proc.returncode != 0:
        raise SystemExit("SECURITY_SELFCHECK: git ls-files failed: " + (proc.stderr or ""))
    return [line for line in proc.stdout.splitlines() if line.strip()]


def check_tracked_secrets() -> tuple[int, int]:
    files = tracked_files()
    print("SEC_GIT_TRACKED_FILES: " + str(len(files)))
    bad_names = [f for f in files
                 if Path(f).suffix.lower() in KEY_EXTENSIONS
                 or Path(f).stem.lower() in KEY_NAMES]
    for name in bad_names:
        print("SEC_TRACKED_KEY_FILE: " + name)
    expression = "|".join(SECRET_PATTERNS)
    grep = git("grep", "-I", "-n", "-E", expression, "--", ".")
    hits = [line for line in (grep.stdout or "").splitlines() if line.strip()]
    # git grep exits 1 when there is no match; any hit is a failure.
    for hit in hits:
        print("SEC_SECRET_PATTERN_HIT: " + hit)
    print("SEC_SECRET_PATTERN_HITS: " + str(len(hits)))
    print("SEC_EXTENSION_HITS: " + str(len(bad_names)))
    return len(hits), len(bad_names)


def check_gitignore() -> int:
    ok = 0
    for path, label in (("var/drill/security-selfcheck", "VAR"),
                        ("var/drill/security-selfcheck.key", "KEY")):
        proc = git("check-ignore", "--no-index", "-q", path)
        ignored = proc.returncode == 0
        print("SEC_GITIGNORE_" + label + ": " + ("1" if ignored else "0"))
        ok += 1 if ignored else 0
    return ok


def restrict_dir(path: Path) -> None:
    if os.name == "nt":
        user = os.environ.get("USERNAME", "")
        proc = subprocess.run(["icacls", str(path), "/inheritance:r", "/grant:r",
                               user + ":F"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", check=False)
        if proc.returncode != 0:
            raise SystemExit("cannot restrict directory ACL: " + (proc.stderr or ""))
    else:
        os.chmod(path, 0o700)


def unrestrict_tree(path: Path) -> None:
    """Make a hardened fixture deletable, then remove it."""
    if not path.exists():
        return
    if os.name == "nt":
        subprocess.run(["icacls", str(path), "/reset", "/t"],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", check=False)
    else:
        for dirpath, _dirnames, _filenames in os.walk(str(path)):
            try:
                os.chmod(dirpath, 0o700)
            except OSError:
                pass
    fsutil.remove_tree(path)


def check_permissions(work: Path) -> int:
    fixture = work / ".security-selfcheck"
    unrestrict_tree(fixture)
    fixture.mkdir(parents=True, exist_ok=True)
    instance = fixture / "instances" / "selfcheck"
    instance.mkdir(parents=True, exist_ok=True)
    recovery = fixture / "recovery"
    recovery.mkdir(parents=True, exist_ok=True)
    # The synthetic KEK must be external too: this script proves the repo
    # contains no key material, so it cannot write a key under var/ itself.
    key_dir = Path(tempfile.mkdtemp(prefix="clawhunt-3175-selfcheck-")).resolve()
    try:
        key_dir.relative_to(ROOT)
    except ValueError:
        pass
    else:
        raise SystemExit("selfcheck KEK temp dir must be outside the repository: " + str(key_dir))
    key = key_dir / "kek.key"
    keys.write_key_file(key, "selfcheck-only-not-a-real-kek")
    auto = recovery / "postgresql.auto.conf"
    signal = recovery / "recovery.signal"
    keys.write_private_file(auto, "port = 5544\nrestore_command = '<archive>/%f\'\n")
    keys.write_private_file(signal, "")
    # every generated config file is owner-only and free of credential lines
    generated = [
        (recovery / "pg_hba.conf", hba.render(["10.20.5.0/24"])),
        (recovery / "whitelist.json", '{"policy": "bastion-only"}\n'),
        (recovery / "selfcheck.pgpass", "127.0.0.1:5544:*:postgres:redacted\n"),
    ]
    for path, text in generated:
        keys.write_private_file(path, text, owner_write=True)
        configsec.harden(path)
    # create all nodes first, then harden each: a child created under an
    # already-hardened parent receives Windows default SYSTEM ACEs and is not
    # owner-only; the drill creates its tree and then restricts each node.
    restrict_dir(instance)
    restrict_dir(recovery)
    restrict_dir(fixture)

    dir_report = keys.permissions(fixture)
    instance_report = keys.permissions(instance)
    key_report = keys.permissions(key)
    auto_report = keys.permissions(auto)
    signal_report = keys.permissions(signal)
    generated_reports = [(p, keys.permissions(p)) for p, _ in generated]
    generated_owner = all(r["owner_only"] for _, r in generated_reports)
    generated_secret_hits = sum(len(configsec.scan_secrets(p.read_text(encoding="utf-8")))
                                for p, _ in generated)
    posix = os.name != "nt"
    dir_mode = "%04o" % stat.S_IMODE(fixture.stat().st_mode) if posix else "acl"
    key_mode = "%04o" % stat.S_IMODE(key.stat().st_mode) if posix else "acl"
    print("SEC_PERM_DIR_MODE: " + dir_mode)
    print("SEC_PERM_DIR_OWNER_ONLY: " + ("1" if dir_report["owner_only"] else "0"))
    print("SEC_PERM_INSTANCE_DIR_OWNER_ONLY: " + ("1" if instance_report["owner_only"] else "0"))
    print("SEC_PERM_KEY_MODE: " + key_mode)
    print("SEC_PERM_KEY_OWNER_ONLY: " + ("1" if key_report["owner_only"] else "0"))
    print("SEC_PERM_KEY_PATH_OUTSIDE_REPO: 1")
    print("SEC_RECOVERY_CONFIG_FIXTURE_OWNER_ONLY: "
          + ("1" if auto_report["owner_only"] and signal_report["owner_only"] else "0"))
    print("SEC_GENERATED_CONFIG_FILES: " + str(len(generated)))
    print("SEC_GENERATED_CONFIG_ALL_OWNER_ONLY: " + ("1" if generated_owner else "0"))
    print("SEC_GENERATED_CONFIG_SECRET_HITS: " + str(generated_secret_hits))
    for path, report in generated_reports:
        print("SEC_GENERATED_CONFIG: " + path.name
              + " OWNER_ONLY: " + ("1" if report["owner_only"] else "0"))
    checks = (dir_report["owner_only"] and instance_report["owner_only"]
              and key_report["owner_only"] and auto_report["owner_only"]
              and signal_report["owner_only"] and generated_owner
              and generated_secret_hits == 0)
    if posix:
        checks = checks and all((stat.S_IMODE(p.stat().st_mode) & 0o077) == 0
                                for p, _ in generated)
        checks = checks and (stat.S_IMODE(fixture.stat().st_mode) & 0o077) == 0
        checks = checks and (stat.S_IMODE(key.stat().st_mode) & 0o077) == 0
        checks = checks and (stat.S_IMODE(auto.stat().st_mode) & 0o077) == 0
        checks = checks and (stat.S_IMODE(signal.stat().st_mode) & 0o077) == 0
    unrestrict_tree(fixture)
    keys.discard(key)
    shutil.rmtree(key_dir, ignore_errors=True)
    print("SEC_PERM_GENERATED_CONFIG_REMOVED: "
          + ("1" if not any(p.exists() for p, _ in generated) else "0"))
    print("SEC_PERM_FIXTURE_REMOVED: " + ("1" if not fixture.exists() else "0"))
    print("SEC_PERM_KEY_FIXTURE_REMOVED: " + ("1" if not key.exists() else "0"))
    return 1 if (checks and not fixture.exists() and not key.exists()
                 and not any(p.exists() for p, _ in generated)) else 0


RECOVERY_NAMES = ("postgresql.auto.conf", "recovery.signal", "standby.signal",
                  "pg_hba.conf", "whitelist.json", "whitelist.txt")


def check_external_kek(work: Path) -> int:
    value = os.environ.get("RESTORE_KEK_FILE", "").strip()
    configured = 1 if value else 0
    outside = 1
    owner_only = 1
    if value:
        path = Path(value).expanduser().resolve()
        try:
            path.relative_to(ROOT)
        except ValueError:
            pass
        else:
            outside = 0
            print("SEC_KEK_INSIDE_REPO: " + str(path))
        if path.exists():
            owner_only = 1 if keys.permissions(path)["owner_only"] else 0
    key_files = [p for p in work.rglob("*.key") if p.is_file()] if work.exists() else []
    print("SEC_KEK_CONFIGURED: " + str(configured))
    print("SEC_KEK_OUTSIDE_REPO: " + str(outside))
    print("SEC_KEK_OWNER_ONLY: " + str(owner_only))
    print("SEC_KEY_FILES_IN_WORK: " + str(len(key_files)))
    for path in key_files:
        print("SEC_KEY_FILE_IN_WORK: " + str(path))
    return 1 if outside and owner_only and not key_files else 0


def check_recovery_configs(work: Path) -> int:
    configs = []
    if work.exists():
        for path in work.rglob("*"):
            if (path.is_file() and path.name in RECOVERY_NAMES
                    and "instances" in path.parts):
                configs.append(path)
    if work.exists():
        for path in work.rglob("*.pgpass"):
            if path.is_file() and "instances" in path.parts:
                configs.append(path)
    bad = [p for p in configs if not keys.permissions(p)["owner_only"]]
    secret_hits = []
    for path in configs:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for number, line in configsec.scan_secrets(text):
            secret_hits.append((path, number, line))
    print("SEC_RECOVERY_CONFIG_FILES: " + str(len(configs)))
    print("SEC_RECOVERY_CONFIG_ALL_OWNER_ONLY: " + ("1" if not bad else "0"))
    print("SEC_RECOVERY_CONFIG_SECRET_HITS: " + str(len(secret_hits)))
    for path, number, line in secret_hits:
        print("SEC_RECOVERY_CONFIG_SECRET: " + str(path) + ":" + str(number)
              + " " + line[:120])
    for path in bad:
        print("SEC_RECOVERY_CONFIG_NOT_OWNER_ONLY: " + str(path))
    return 1 if not bad and not secret_hits else 0


def cleanup_workdir(work: Path) -> int:
    removed_dirs = 0
    removed_keys = 0
    for instances in list(work.rglob("instances")) if work.exists() else []:
        for child in list(instances.iterdir()) if instances.is_dir() else []:
            if child.is_dir():
                unrestrict_tree(child)
                removed_dirs += 1
    for key in list(work.rglob("*.key")) if work.exists() else []:
        if key.is_file():
            keys.discard(key)
            removed_keys += 1
    remaining_dirs = 0
    remaining_keys = 0
    if work.exists():
        for instances in work.rglob("instances"):
            if instances.is_dir():
                remaining_dirs += sum(1 for child in instances.iterdir() if child.is_dir())
        remaining_keys = sum(1 for key in work.rglob("*.key") if key.is_file())
    print("SEC_CLEANUP_INSTANCE_DIRS_REMOVED: " + str(removed_dirs))
    print("SEC_CLEANUP_KEY_FILES_REMOVED: " + str(removed_keys))
    print("SEC_CLEANUP_INSTANCE_DIRS_ABSENT: " + ("1" if remaining_dirs == 0 else "0"))
    print("SEC_CLEANUP_KEY_FILES_ABSENT: " + ("1" if remaining_keys == 0 else "0"))
    remaining_configs = 0
    if work.exists():
        remaining_configs = sum(
            1 for p in work.rglob("*")
            if p.is_file() and p.name in RECOVERY_NAMES and "instances" in p.parts)
    print("SEC_CLEANUP_RECOVERY_CONFIGS_ABSENT: "
          + ("1" if remaining_configs == 0 else "0"))
    return 1 if (remaining_dirs == 0 and remaining_keys == 0
                 and remaining_configs == 0) else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="security_selfcheck.py",
        description="check tracked secrets, gitignore, permissions and drill cleanup",
    )
    parser.add_argument("--work-dir", default="var/drill",
                        help="drill work directory whose instances and *.key are cleaned")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    work = (ROOT / args.work_dir).resolve()
    if not str(work).startswith(str(ROOT)):
        raise SystemExit("work dir must stay inside the repository")
    print("SEC_WORK_DIR: " + str(work.relative_to(ROOT)))
    secret_hits, extension_hits = check_tracked_secrets()
    ignore_checks = check_gitignore()
    external_ok = check_external_kek(work)
    permissions_ok = check_permissions(work)
    recovery_ok = check_recovery_configs(work)
    cleanup_ok = cleanup_workdir(work)
    passed = (secret_hits == 0 and extension_hits == 0 and ignore_checks == 2
              and external_ok and permissions_ok and recovery_ok and cleanup_ok)
    print("SEC_RESULT: " + ("PASS" if passed else "FAIL"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
