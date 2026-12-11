#!/usr/bin/env python3
"""Check the PostgreSQL 16 toolchain needed by the native PITR drill.

The native AC1 evidence is produced by a real PostgreSQL 16 cluster: initdb,
pg_basebackup, pg_ctl and psql/pg_restore. This preflight refuses to start the
drill when any of them is missing or older than 16, and prints the exact
environment contract instead of failing halfway through a backup.

Usage:
    python scripts/preflight_pg.py [--bin-dir DIR] [--json FILE]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ("initdb", "pg_ctl", "pg_basebackup", "psql", "pg_dump", "pg_restore")


def exe(name: str) -> str:
    return name + ".exe" if os.name == "nt" else name


def resolve_bin_dir(explicit) -> Path | None:
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("RESTORE_PG_BIN_DIR")
    if env:
        candidates.append(Path(env))
    candidates.append(Path("C:/pgsql16/bin"))
    for name in REQUIRED:
        found = shutil.which(exe(name))
        if found:
            candidates.append(Path(found).parent)
            break
    for candidate in candidates:
        if candidate.is_dir() and (candidate / exe("pg_ctl")).exists():
            return candidate
    return None


def version_of(binary: Path) -> tuple:
    proc = subprocess.run([str(binary), "--version"], capture_output=True,
                          text=True, encoding="utf-8", errors="replace",
                          check=False)
    text = (proc.stdout or "") + (proc.stderr or "")
    match = re.search(r"(\d+)(?:\.\d+)?", text)
    return (int(match.group(1)) if match else -1, text.strip())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="preflight_pg.py")
    parser.add_argument("--bin-dir", default=None,
                        help="directory holding initdb/pg_ctl/pg_basebackup")
    parser.add_argument("--json", default=None, help="write a JSON report")
    args = parser.parse_args(argv)
    bin_dir = resolve_bin_dir(args.bin_dir)
    checks = []
    errors = []
    if bin_dir is None:
        errors.append("PostgreSQL 16 binaries not found")
        print("INSTALL: install PostgreSQL 16 (EDB or postgresql.org), then set")
        print("  RESTORE_PG_BIN_DIR=C:\\pgsql16\\bin   # or pass --bin-dir")
    else:
        print("PG_BIN_DIR: " + str(bin_dir))
        for name in REQUIRED:
            binary = bin_dir / exe(name)
            if not binary.exists():
                checks.append({"tool": name, "path": str(binary), "ok": False,
                                "version": None, "detail": "missing"})
                errors.append(name + " missing")
                continue
            major, detail = version_of(binary)
            ok = major >= 16
            checks.append({"tool": name, "path": str(binary), "ok": ok,
                            "version": major, "detail": detail})
            print(("OK   " if ok else "FAIL ") + name + ": " + detail)
            if not ok:
                errors.append(name + " is not PostgreSQL 16+")
    for var in ("RESTORE_PG_HOST", "RESTORE_PG_PORT", "RESTORE_PG_USER",
                "RESTORE_PG_BIN_DIR", "RESTORE_PG_ARCHIVE_DIR"):
        print("ENV " + var + ": " + (os.environ.get(var) or "(unset)"))
    report = {"ok": not errors, "bin_dir": str(bin_dir) if bin_dir else None,
              "checks": checks, "errors": errors,
              "contract": {
                  "source_cluster": "scripts/pg_native_source.py creates it under var/drill/native/source",
                  "wal_archive": "var/drill/native/wal (or RESTORE_PG_ARCHIVE_DIR)",
                  "instances": "var/drill/native/state/instances",
                  "required_env": ["RESTORE_PG_BIN_DIR"],
                  "optional_env": ["RESTORE_PG_HOST", "RESTORE_PG_PORT", "RESTORE_PG_ARCHIVE_DIR"],
              }}
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                   encoding="utf-8")
    if errors:
        print("PREFLIGHT: FAIL")
        for error in errors:
            print("ERROR: " + error)
        return 1
    print("PREFLIGHT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
