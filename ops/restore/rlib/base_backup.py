"""Physical base backups for native PostgreSQL point-in-time recovery.

A managed PostgreSQL service keeps a base backup plus archived WAL. The local
kit reproduces the same shape with pg_basebackup: the backup is a real physical
copy of the source cluster (data directory, tablespaces, WAL up to the backup
end), and recovery replays the archived WAL from that LSN forward. That is
what makes the restore a WAL redo instead of a change-log replay.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

from .adapters import PgAdapter
from .errors import BackendError, UsageError
from .pgcluster import exe, require_bin_dir
from .tables import IDENT_RE, load_tables
from .timeutil import iso_utc


def source_db_name(settings, instance: str = "source") -> str:
    """Database name the source instance uses (same rule as the provider)."""
    prefix = settings.pg.get("db_prefix") or "restore_drill_"
    return (prefix + settings.env + "_" + instance.replace("-", "_"))[:63]


def source_conn(settings, dbname=None, *, host=None, port=None) -> dict:
    pg = settings.pg
    if not pg.get("host"):
        raise BackendError(
            "RESTORE_PG_HOST is not set; the postgres backend reads its endpoint "
            "from the environment",
        )
    if not pg.get("password"):
        raise BackendError("RESTORE_PG_PASSWORD is not set; credentials are environment-only")
    target = dbname or pg.get("admin_db") or "postgres"
    if not IDENT_RE.match(str(target)):
        raise UsageError("source database name must be a plain SQL identifier: " + repr(target))
    return {
        "host": host or pg["host"],
        "port": int(port or pg.get("port") or 5432),
        "user": pg.get("user") or "postgres",
        "password": pg["password"],
        "dbname": target,
        "connect_timeout": 10,
    }


def new_base_id(moment: datetime | None = None) -> str:
    moment = moment or datetime.now(timezone.utc)
    return "base-" + moment.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _tree_size(root: Path) -> tuple:
    total = 0
    files = 0
    for dirpath, _dirs, names in os.walk(str(root)):
        for name in names:
            path = Path(dirpath) / name
            try:
                total += path.stat().st_size
                files += 1
            except OSError:
                continue
    return total, files


def _introspect(settings, dbname: str) -> dict:
    tables = load_tables()
    adapter = PgAdapter(source_conn(settings, dbname), readonly=True)
    info = {}
    try:
        for spec in tables.tables:
            columns = adapter.query(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = current_schema() AND table_name = %s "
                "ORDER BY ordinal_position", (spec.name,))
            if not columns:
                raise BackendError("source database has no table " + spec.name)
            info[spec.name] = {
                "columns": [row[0] for row in columns],
                "rows": adapter.row_count(spec.name),
            }
    finally:
        adapter.close()
    return info


def build_base_backup_command(conn: dict, *, bin_dir, data, base_id: str,
                              label: str | None = None) -> list:
    """Assemble the pg_basebackup argv without running it (selftest hook)."""
    pg_basebackup = str(Path(bin_dir) / exe("pg_basebackup"))
    return [pg_basebackup, "-h", conn["host"], "-p", str(conn["port"]),
            "-U", conn["user"], "-D", str(data), "-X", "stream",
            "--checkpoint=fast", "--no-password",
            "-l", label or ("drill " + base_id)]


def take_base_backup(settings, *, source_db: str | None = None, base_id: str | None = None,
                     bin_dir=None, label: str | None = None) -> dict:
    """Run pg_basebackup against the configured source and write a manifest.

    The command reads the source cluster; it never writes to it. The archive
    (WAL) directory is a property of the running source server, not of this
    call, so restoring verifies archiving separately.
    """
    dbname = source_db or source_db_name(settings, "source")
    base_id = base_id or new_base_id()
    if not IDENT_RE.match(str(base_id)) and not str(base_id).startswith("base-"):
        raise UsageError("base id must be a safe identifier")
    folder = Path(settings.backup_dir) / base_id
    if folder.exists():
        raise BackendError("base backup already exists: " + str(folder))
    folder.mkdir(parents=True)
    data = folder / "data"
    conn = source_conn(settings, dbname)
    bin_dir = Path(bin_dir) if bin_dir else require_bin_dir()
    env = dict(os.environ)
    env["PGPASSWORD"] = conn["password"]
    cmd = build_base_backup_command(conn, bin_dir=bin_dir, data=data,
                                    base_id=base_id, label=label)
    started = time.monotonic()
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, timeout=3600)
    elapsed = round(time.monotonic() - started, 3)
    if proc.returncode != 0:
        raise BackendError("pg_basebackup failed: "
                           + ((proc.stderr or proc.stdout or "").strip()[-400:]))
    server_version = ""
    version_proc = subprocess.run([str(bin_dir / exe("postgres")), "--version"],
                                  capture_output=True, text=True, check=False)
    if version_proc.returncode == 0:
        server_version = (version_proc.stdout or "").strip().splitlines()[0]
    total_bytes, file_count = _tree_size(data)
    tables = _introspect(settings, dbname)
    now = datetime.now(timezone.utc)
    manifest = {
        "kind": "pg_basebackup",
        "base_id": base_id,
        "base_time": iso_utc(now),
        "data_dir": "data",
        "source_db": dbname,
        "wal_method": "archive",
        "server_version": server_version,
        "bytes": total_bytes,
        "file_count": file_count,
        "tables": tables,
    }
    (folder / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"base_id": base_id, "folder": str(folder), "elapsed_seconds": elapsed,
            "bytes": total_bytes, "file_count": file_count,
            "server_version": server_version, "tables": tables,
            "archive_wal": (proc.stderr or "").strip().splitlines()[-1:] or [""]}
