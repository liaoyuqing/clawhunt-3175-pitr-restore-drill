"""Locate the PostgreSQL client executables the kit shells out to.

Two tools matter: pg_restore for the custom-format (-Fc) branch and pg_dump
when a drill wants to produce a fresh custom-format dump. Neither is imported
as a library; both are executables, and the kit never assumes a particular
installation layout. Lookup order:

  1. RESTORE_PG_BIN -- a directory holding the client binaries
  2. PATH

Both lookups are explicit so an operator on a machine with several PostgreSQL
versions can pin the client that matches the server, instead of silently
picking whichever binary happens to be first on PATH.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .errors import BackendError


def _exe(name: str) -> str:
    return name + ".exe" if os.name == "nt" else name


def find_tool(name: str) -> str:
    """Return the absolute path of a PostgreSQL client tool or raise."""
    override = os.environ.get("RESTORE_PG_BIN", "").strip()
    if override:
        candidate = Path(override) / _exe(name)
        if candidate.is_file():
            return str(candidate)
        raise BackendError(name + " not found in RESTORE_PG_BIN=" + override)
    found = shutil.which(name)
    if found:
        return found
    raise BackendError(
        name + " is required for a custom-format pg_dump archive; install the "
        "PostgreSQL client and put it on PATH, or set RESTORE_PG_BIN to the "
        "directory that holds " + _exe(name))


def version(path: str) -> str:
    """Return the tool's own version banner, e.g. pg_restore (PostgreSQL) 10.7."""
    proc = subprocess.run([path, "--version"], capture_output=True, text=True,
                          check=False)
    text = (proc.stdout or proc.stderr or "").strip()
    return text.splitlines()[0] if text else "unknown"
