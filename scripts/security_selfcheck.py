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
import stat
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))
from rlib import fsutil, keys  # noqa: E402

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
    key = fixture / "kek.key"
    keys.write_key_file(key, "selfcheck-only-not-a-real-kek")
    # create all three first, then harden each: a child created under an
    # already-hardened parent receives Windows default SYSTEM ACEs and is not
    # owner-only; the drill creates its tree and then restricts each node.
    restrict_dir(instance)
    restrict_dir(fixture)

    dir_report = keys.permissions(fixture)
    instance_report = keys.permissions(instance)
    key_report = keys.permissions(key)
    posix = os.name != "nt"
    dir_mode = "%04o" % stat.S_IMODE(fixture.stat().st_mode) if posix else "acl"
    key_mode = "%04o" % stat.S_IMODE(key.stat().st_mode) if posix else "acl"
    print("SEC_PERM_DIR_MODE: " + dir_mode)
    print("SEC_PERM_DIR_OWNER_ONLY: " + ("1" if dir_report["owner_only"] else "0"))
    print("SEC_PERM_INSTANCE_DIR_OWNER_ONLY: " + ("1" if instance_report["owner_only"] else "0"))
    print("SEC_PERM_KEY_MODE: " + key_mode)
    print("SEC_PERM_KEY_OWNER_ONLY: " + ("1" if key_report["owner_only"] else "0"))
    checks = (dir_report["owner_only"] and instance_report["owner_only"]
              and key_report["owner_only"])
    if posix:
        checks = checks and (stat.S_IMODE(fixture.stat().st_mode) & 0o077) == 0
        checks = checks and (stat.S_IMODE(key.stat().st_mode) & 0o077) == 0
    unrestrict_tree(fixture)
    print("SEC_PERM_FIXTURE_REMOVED: " + ("1" if not fixture.exists() else "0"))
    return 1 if checks and not fixture.exists() else 0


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
    return 1 if remaining_dirs == 0 and remaining_keys == 0 else 0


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
    print("SEC_WORK_DIR: " + str(work))
    secret_hits, extension_hits = check_tracked_secrets()
    ignore_checks = check_gitignore()
    permissions_ok = check_permissions(work)
    cleanup_ok = cleanup_workdir(work)
    passed = (secret_hits == 0 and extension_hits == 0 and ignore_checks == 2
              and permissions_ok and cleanup_ok)
    print("SEC_RESULT: " + ("PASS" if passed else "FAIL"))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
