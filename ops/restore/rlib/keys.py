"""Dump passphrases: owner-only on disk, never echoed and never logged.

The passphrase reaches logical_restore.py through either --key-file or the
RESTORE_DUMP_KEY environment variable. Neither route may put the value on a
command line (it shows up in the process list and in shell history) or in a
log line, so every message in this module describes the *source* of the
passphrase and a truncated fingerprint, never the value itself:

    KEY_SOURCE: file:%USERPROFILE%/drill-secrets/dump.key (owner-only, sha256:5f1c2a90b7e4d316)

On POSIX the file mode must leave group and other without any bit (0600). On
Windows an inherited ACE would grant read access to every account that
inherits from the parent directory, so the file is created with inheritance
disabled and a single explicit ACE for the current user, and the ACL is read
back before the file is used.
"""

from __future__ import annotations

import hashlib
import os
import stat
import subprocess
from pathlib import Path

from .errors import UsageError

# Well-known principals that already hold system-wide rights on Windows;
# an ACE for them is not a leak of the passphrase to another user account.
WINDOWS_SYSTEM_PRINCIPALS = ("system", "administrators", "trustedinstaller")


def _exe(name: str) -> str:
    return name + ".exe" if os.name == "nt" else name


def _short_principal(name: str) -> str:
    """Drop the machine or domain prefix so comparisons are portable."""
    return name.split("\\")[-1].strip()


def restrict(path, *, owner_write: bool = False) -> None:
    """Drop every permission bit except the owner's access.

    ``owner_write`` is needed for recovery configs: PostgreSQL starts as the
    same user and must delete ``recovery.signal`` during promotion. Key files
    stay read-only (owner can still delete them through the discard helper).
    """
    path = Path(path)
    if os.name == "nt":
        user = os.environ.get("USERNAME", "")
        rights = ":F" if owner_write else ":R"
        proc = subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r", user + rights],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            check=False)
        if proc.returncode != 0:
            detail = (proc.stdout or proc.stderr or "").strip().splitlines()
            raise UsageError(
                "cannot restrict the key file ACL: "
                + (detail[-1] if detail else "icacls failed"))
    else:
        os.chmod(path, 0o600)


def restrict_dir(path) -> None:
    """Create an owner-only directory whose children inherit the same ACL.

    On Windows the inheritable (OI)(CI) grant matters: without it a file
    created inside the directory falls back to the process default DACL and
    picks up SYSTEM/logon-session ACEs again.
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        user = os.environ.get("USERNAME", "")
        proc = subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r",
             user + ":(OI)(CI)F"],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            check=False)
        if proc.returncode != 0:
            detail = (proc.stdout or proc.stderr or "").strip().splitlines()
            raise UsageError("cannot restrict the directory ACL: "
                             + (detail[-1] if detail else "icacls failed"))
    else:
        os.chmod(path, 0o700)

def write_private_file(path, text: str, *, owner_write: bool = False) -> Path:
    """Create an owner-only file (0600) for a key or a recovery config.

    The file is created with 0600 from the start and the ACL is restricted
    before the caller can use it. Recovery configs can contain the archive
    path and target timestamp, so they get the same treatment as key files.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            path.unlink()
        except PermissionError:
            if os.name == "nt":
                subprocess.run(["icacls", str(path), "/grant:r",
                                os.environ.get("USERNAME", "") + ":F"],
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", check=False)
            path.unlink()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_BINARY"):
        flags |= os.O_BINARY
    handle = os.open(str(path), flags, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(text)
    restrict(path, owner_write=owner_write)
    return path


def write_key_file(path, secret: str) -> Path:
    """Create a passphrase file that only the owner can read."""
    return write_private_file(path, secret + "\n")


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
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", check=False)
        path.unlink()


def _windows_security(path: Path) -> dict:
    """Enumerate the real owner SID and every allow ACE via Win32."""
    import ctypes
    from ctypes import wintypes

    class AceHeader(ctypes.Structure):
        _fields_ = [("AceType", ctypes.c_ubyte), ("AceFlags", ctypes.c_ubyte),
                    ("AceSize", ctypes.c_ushort)]

    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32.GetSecurityInfo.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(ctypes.c_void_p)]
    advapi32.GetSecurityInfo.restype = wintypes.DWORD
    advapi32.GetAce.argtypes = [ctypes.c_void_p, wintypes.DWORD,
                                ctypes.POINTER(ctypes.c_void_p)]
    advapi32.GetAce.restype = ctypes.c_int
    advapi32.ConvertSidToStringSidW.argtypes = [
        ctypes.c_void_p, ctypes.POINTER(ctypes.c_wchar_p)]
    advapi32.ConvertSidToStringSidW.restype = ctypes.c_int
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    def sid_to_text(psid):
        out = ctypes.c_wchar_p()
        if not advapi32.ConvertSidToStringSidW(psid, ctypes.byref(out)):
            return None
        try:
            return out.value
        finally:
            kernel32.LocalFree(ctypes.cast(out, ctypes.c_void_p))

    handle = kernel32.CreateFileW(
        str(path), 0x80000000, 0x00000001 | 0x00000002, None, 3,
        0x02000000, None)
    if not handle or handle == wintypes.HANDLE(-1).value:
        raise OSError(ctypes.get_last_error(), "CreateFileW failed")
    owner = ctypes.c_void_p()
    group = ctypes.c_void_p()
    dacl = ctypes.c_void_p()
    sacl = ctypes.c_void_p()
    sd = ctypes.c_void_p()
    try:
        rc = advapi32.GetSecurityInfo(
            handle, 1, 0x00000001 | 0x00000004, ctypes.byref(owner),
            ctypes.byref(group), ctypes.byref(dacl), ctypes.byref(sacl),
            ctypes.byref(sd))
        if rc != 0:
            raise OSError(rc, "GetSecurityInfo failed")
        owner_sid = sid_to_text(owner)
        aces = []
        if dacl.value:
            index = 0
            while True:
                ace = ctypes.c_void_p()
                if not advapi32.GetAce(dacl, index, ctypes.byref(ace)):
                    break
                header = ctypes.cast(ace, ctypes.POINTER(AceHeader)).contents
                mask = ctypes.cast(ace.value + 4,
                                   ctypes.POINTER(ctypes.c_uint32)).contents.value
                sid = sid_to_text(ctypes.c_void_p(ace.value + 8))
                allow = header.AceType == 0
                aces.append({"sid": sid, "allow": allow,
                             "rights": "0x%08x" % mask,
                             "inherited": bool(header.AceFlags & 0x10)})
                index += 1
        return {"owner_sid": owner_sid, "aces": aces, "dacl_present": bool(dacl.value)}
    finally:
        kernel32.CloseHandle(handle)
        if sd.value:
            kernel32.LocalFree(sd)


def permissions(path) -> dict:
    """Report who can read the key file; owner_only must be True before use."""
    path = Path(path)
    if not path.exists():
        raise UsageError("key file not found: " + str(path))
    if os.name == "nt":
        try:
            info = _windows_security(path)
        except Exception as exc:  # fail closed: an unreadable ACL is not owner-only
            return {"platform": "windows", "mode": None, "principals": [],
                    "aces": [], "owner_sid": None, "unexpected": [],
                    "owner_only": False,
                    "detail": "cannot read ACL: " + str(exc)}
        aces = info["aces"]
        principals = []
        for ace in aces:
            name = ace["sid"] or "unknown"
            if name not in principals:
                principals.append(name)
        strangers = [a["sid"] for a in aces
                     if a["allow"] and a["sid"] != info["owner_sid"]]
        owner_only = (info["owner_sid"] is not None and info["dacl_present"]
                      and any(a["allow"] for a in aces) and not strangers)
        return {"platform": "windows", "mode": None,
                "principals": principals, "aces": aces,
                "owner_sid": info["owner_sid"], "unexpected": strangers,
                "owner_only": owner_only,
                "detail": (("owner=" + (info["owner_sid"] or "-") + "; ")
                           + ("; ".join((a["sid"] or "unknown") + ":"
                                        + ("allow" if a["allow"] else "deny")
                                        + ":" + a["rights"] for a in aces)
                              or "empty ACL"))}
    mode = stat.S_IMODE(path.stat().st_mode)
    owner_ok = (not hasattr(os, "geteuid")) or path.stat().st_uid == os.geteuid()
    return {"platform": "posix", "mode": "0o%03o" % mode,
            "principals": [], "aces": [],
            "unexpected": [] if owner_ok else ["uid:" + str(path.stat().st_uid)],
            "owner_only": (mode & 0o077) == 0 and owner_ok,
            "detail": "0o%03o" % mode + (" owner_ok=1" if owner_ok else " owner_ok=0")}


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


def read_pgpass(path) -> str:
    """Read the password field of a libpq pgpass file (owner-only, 0600)."""
    assert_owner_only(path)
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.split(":")
        if len(fields) >= 5:
            return ":".join(fields[4:])
    raise UsageError("pgpass file " + str(path) + " has no host:port:db:user:password line")


def write_pgpass(path, *, host: str, port: int, user: str, password: str,
                 dbname: str = "*") -> Path:
    """Write a 0600 libpq pgpass entry: host:port:db:user:password."""
    text = str(host) + ":" + str(port) + ":" + dbname + ":" + user + ":" + password
    return write_private_file(path, text + "\n")


def fingerprint(secret: str) -> str:
    """A short digest that identifies a passphrase without revealing it."""
    return "sha256:" + hashlib.sha256(secret.encode("utf-8")).hexdigest()[:16]


def source_label(key_file) -> str:
    return ("file:" + str(key_file)) if key_file else "env:RESTORE_DUMP_KEY"
