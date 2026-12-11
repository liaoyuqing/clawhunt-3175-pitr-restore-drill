"""Dump passphrases: owner-only on disk, never echoed and never logged.

The passphrase reaches logical_restore.py through either --key-file or the
RESTORE_DUMP_KEY environment variable. Neither route may put the value on a
command line (it shows up in the process list and in shell history) or in a
log line, so every message in this module describes the *source* of the
passphrase and a truncated fingerprint, never the value itself:

    KEY_SOURCE: file:var/drill/dump.key (owner-only, sha256:5f1c2a90b7e4d316)

On POSIX the file mode must leave group and other without any bit (0600). On
Windows an inherited ACE would grant read access to every account that
inherits from the parent directory, so the file is created with inheritance
disabled and a single explicit ACE for the current user, and the ACL is read
back before the file is used.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
import subprocess
from pathlib import Path

from .errors import UsageError

# Well-known principals that already hold system-wide rights on Windows;
# an ACE for them is not a leak of the passphrase to another user account.
WINDOWS_SYSTEM_PRINCIPALS = ("system", "administrators", "trustedinstaller")
_ACE_LINE = re.compile(r"^\s*(?P<principal>.+?):\((?P<rights>[A-Z,]+)\)\s*$")


def _exe(name: str) -> str:
    return name + ".exe" if os.name == "nt" else name


def _short_principal(name: str) -> str:
    """Drop the machine or domain prefix so comparisons are portable."""
    return name.split("\\")[-1].strip()


def restrict(path) -> None:
    """Drop every permission bit except the owner's read access."""
    path = Path(path)
    if os.name == "nt":
        user = os.environ.get("USERNAME", "")
        proc = subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r", user + ":R"],
            capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            detail = (proc.stdout or proc.stderr or "").strip().splitlines()
            raise UsageError(
                "cannot restrict the key file ACL: "
                + (detail[-1] if detail else "icacls failed"))
    else:
        os.chmod(path, 0o600)


def write_key_file(path, secret: str) -> Path:
    """Create a passphrase file that only the owner can read."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            path.unlink()
        except PermissionError:
            # a key file that only grants owner read access also denies the
            # owner the right to replace it; widen just enough to unlink
            if os.name == "nt":
                subprocess.run(["icacls", str(path), "/grant:r",
                                os.environ.get("USERNAME", "") + ":F"],
                               capture_output=True, text=True, check=False)
            path.unlink()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    # create with 0600 from the start: there is never a window with wide access
    handle = os.open(str(path), flags, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(secret + "\n")
    restrict(path)
    return path


def discard(path) -> None:
    """Delete a restricted scratch file.

    A key or dump copy that only grants the owner read access also denies the
    owner the delete right, so removal first hands the delete right back.
    """
    path = Path(path)
    if not path.exists():
        return
    try:
        path.unlink()
        return
    except PermissionError:
        if os.name == "nt":
            subprocess.run(["icacls", str(path), "/grant:r",
                            os.environ.get("USERNAME", "") + ":F"],
                           capture_output=True, text=True, check=False)
        path.unlink()


def permissions(path) -> dict:
    """Report who can read the key file; owner_only must be True before use."""
    path = Path(path)
    if not path.exists():
        raise UsageError("key file not found: " + str(path))
    if os.name == "nt":
        proc = subprocess.run(["icacls", str(path)], capture_output=True,
                              text=True, check=False)
        text = (proc.stdout or "") + (proc.stderr or "")
        principals = []
        # icacls prints "<path> <principal>:(R)" on the first ACE line, so the
        # file name has to come off before the principal is compared
        prefixes = (str(path), path.name, str(path.resolve()))
        for line in text.splitlines():
            match = _ACE_LINE.match(line)
            if not match:
                continue
            principal = match.group("principal").strip()
            for prefix in prefixes:
                if principal.startswith(prefix):
                    principal = principal[len(prefix):].strip()
                    break
            if principal and principal not in principals:
                principals.append(principal)
        me = _short_principal(os.environ.get("USERNAME", "")).lower()
        strangers = [p for p in principals
                     if _short_principal(p).lower() != me
                     and _short_principal(p).lower() not in WINDOWS_SYSTEM_PRINCIPALS]
        return {"platform": "windows", "mode": None,
                "principals": principals, "unexpected": strangers,
                "owner_only": not strangers and bool(principals),
                "detail": ", ".join(principals) or "empty ACL"}
    mode = stat.S_IMODE(path.stat().st_mode)
    return {"platform": "posix", "mode": "0o%03o" % mode,
            "principals": [], "unexpected": [],
            "owner_only": (mode & 0o077) == 0, "detail": "0o%03o" % mode}


def assert_owner_only(path) -> dict:
    """Fail closed when the key file is readable by anyone but the owner."""
    report = permissions(path)
    if not report["owner_only"]:
        raise UsageError(
            "key file " + str(path) + " is readable by "
            + (", ".join(report["unexpected"]) or "group/other")
            + "; run chmod 600 on it (Windows: icacls <file> /inheritance:r "
            "/grant:r %USERNAME%:R) before running the drill")
    return report


def read_key_file(path) -> str:
    """Read the passphrase after proving the file is owner-only."""
    assert_owner_only(path)
    secret = Path(path).read_text(encoding="utf-8").strip()
    if not secret:
        raise UsageError("key file " + str(path) + " is empty")
    return secret


def fingerprint(secret: str) -> str:
    """A short digest that identifies a passphrase without revealing it."""
    return "sha256:" + hashlib.sha256(secret.encode("utf-8")).hexdigest()[:16]


def source_label(key_file) -> str:
    return ("file:" + str(key_file)) if key_file else "env:RESTORE_DUMP_KEY"
