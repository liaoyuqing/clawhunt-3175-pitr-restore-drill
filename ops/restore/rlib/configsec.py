"""Owner-only, secret-free config files generated during a drill.

Every file the drill writes for the restore target (postgresql.auto.conf,
recovery.signal, pg_hba.conf, whitelist.json, *.pgpass) is created owner-only
(0600 on POSIX, an owner-only DACL on Windows) and is scanned for credential
assignments before the instance may start:

    password = ...
    PGPASSWORD=...
    passphrase: ...

The drill never stores a password in a config file: the temporary instance
password travels through PGPASSWORD in the child process environment, and a
temporary pgpass file (when used) is 0600 and removed at the end.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from . import keys
from .errors import BackendError

SECRET_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|passphrase|secret|token|api[_-]?key)\b\s*[:=]\s*\S")
CONFIG_NAMES = ("postgresql.auto.conf", "recovery.signal", "standby.signal",
                "pg_hba.conf", "pgpass")
CONFIG_SUFFIXES = (".pgpass", ".conf", ".signal")


def harden(path) -> Path:
    """Force 0600 (POSIX) / owner-only DACL (Windows) on a generated file."""
    path = Path(path)
    if os.name != "nt":
        os.chmod(path, 0o600)
    keys.restrict(path, owner_write=True)
    return path


def owner_only(path) -> bool:
    path = Path(path)
    if not path.exists():
        return False
    if os.name != "nt":
        return (stat_mode(path) & 0o077) == 0
    perms = keys.permissions(path)
    return bool(perms.get("owner_only"))


def stat_mode(path) -> int:
    return Path(path).stat().st_mode & 0o777


def scan_secrets(text: str) -> list[tuple[int, str]]:
    """Return (line number, line) for every credential assignment found."""
    hits = []
    for number, line in enumerate(str(text).splitlines(), 1):
        if SECRET_RE.search(line):
            hits.append((number, line.strip()))
    return hits


def assert_no_secrets(path) -> None:
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    hits = scan_secrets(text)
    if hits:
        first = hits[0]
        raise BackendError("credential assignment found in generated config "
                           + str(path) + " line " + str(first[0]) + ": "
                           + first[1][:120])


def assert_owner_only(path) -> None:
    if not owner_only(path):
        raise BackendError("generated config is not owner-only: " + str(path))


def enforce(path) -> Path:
    """Harden a generated config, then assert it is owner-only and secret-free."""
    path = harden(path)
    assert_owner_only(path)
    assert_no_secrets(path)
    return path


def instance_configs(instance_dir) -> list[Path]:
    """Every generated config under one instance directory."""
    root = Path(instance_dir)
    found = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        name = path.name
        if name in CONFIG_NAMES or name.endswith(CONFIG_SUFFIXES):
            found.append(path)
    return sorted(found)
