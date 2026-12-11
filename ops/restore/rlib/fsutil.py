"""Filesystem helpers that behave the same on every platform.

Windows refuses to delete a file that still has an open handle and raises
PermissionError [WinError 32]; a directory that still holds such a file
cannot be removed either (WinError 145). A restore drill deletes its own
temporary instances right after it used them, so the removal must be
deterministic: close the handles first, then retry the removal while the OS
releases the file, instead of failing the whole run on the first try.
"""

from __future__ import annotations

import gc
import os
import stat
import subprocess
import time
from pathlib import Path

REMOVE_ATTEMPTS = 8
RETRY_SLEEP = 0.05


def _make_writable(path) -> None:
    try:
        os.chmod(path, stat.S_IWRITE)
    except OSError:
        pass


def _reset_acl(path) -> None:
    """Restore inherited permissions; a hardened key file has no DELETE bit.

    The passphrase file is created owner-only (read, no delete) on purpose, so
    a plain unlink fails until the ACL is reset. That is an expected step of
    cleaning up a drill, not an error worth failing the run over.
    """
    if os.name != "nt":
        return
    try:
        subprocess.run(["icacls", str(path), "/reset"],
                       capture_output=True, check=False)
    except OSError:
        pass


def _remove_entries(root: Path) -> None:
    """Remove every file and then every directory below root, bottom up.

    A PermissionError (file still open) is propagated so that remove_tree
    can retry once the handle is released.
    """
    for dirpath, dirnames, filenames in os.walk(str(root), topdown=False):
        for name in filenames:
            target = os.path.join(dirpath, name)
            _make_writable(target)
            try:
                os.unlink(target)
            except FileNotFoundError:
                pass
            except PermissionError:
                _reset_acl(target)
                _make_writable(target)
                os.unlink(target)
        for name in dirnames:
            target = os.path.join(dirpath, name)
            _make_writable(target)
            try:
                os.rmdir(target)
            except FileNotFoundError:
                pass
    _make_writable(str(root))
    try:
        os.rmdir(str(root))
    except FileNotFoundError:
        pass


def remove_tree(path) -> None:
    """Remove a directory tree, retrying while Windows still holds a file.

    The tree is gone when this returns; the last error is raised otherwise.
    """
    path = Path(path)
    if not path.exists():
        return
    last_error = None
    for attempt in range(REMOVE_ATTEMPTS):
        try:
            _remove_entries(path)
        except PermissionError as exc:
            last_error = exc
        except OSError as exc:
            last_error = exc
        if not path.exists():
            return
        gc.collect()
        time.sleep(RETRY_SLEEP * (attempt + 1))
    if path.exists():
        raise last_error if last_error is not None else OSError("cannot remove " + str(path))


def release_handles() -> None:
    """Close SQLite handles that are only kept alive by reference cycles."""
    gc.collect()
