#!/usr/bin/env python3
"""Bootstrap the PostgreSQL 16 source cluster for a native PITR drill.

Creates a throw-away cluster in var/drill/native: initdb, WAL archiving to a
local archive directory, the source database with the fictional rows, and it
leaves the server running so pg_basebackup can read it. The source is only
read by the backup; all writes here happen before the drill starts.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))
sys.path.insert(0, str(ROOT / "ops" / "restore" / "rlib"))
sys.path.insert(0, str(ROOT / "scripts"))

from rlib.adapters import PgAdapter  # noqa: E402
from rlib.config import Settings  # noqa: E402
from rlib.fsutil import remove_tree  # noqa: E402
from rlib.pgcluster import PgCluster, archive_command, free_port  # noqa: E402
from rlib.tables import load_tables  # noqa: E402

import make_demo_data  # noqa: E402


def utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pg_native_source.py")
    parser.add_argument("--work", default="var/drill/native")
    parser.add_argument("--port", type=int, default=5433)
    parser.add_argument("--bin-dir", default=None)
    parser.add_argument("--archive-dir", default=None,
                        help="WAL archive (default <work>/wal; env RESTORE_PG_ARCHIVE_DIR)")
    parser.add_argument("--reset", action="store_true", default=True)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    work = ROOT / args.work
    if work.exists():
        remove_tree(work)
    work.mkdir(parents=True)
    archive = Path(args.archive_dir) if args.archive_dir else work / "wal"
    if archive.exists():
        remove_tree(archive)
    archive.mkdir(parents=True, exist_ok=True)
    data = work / "source" / "data"
    port = args.port or free_port([5433, 5434, 5435])
    cluster = PgCluster(data, port=port, bin_dir=args.bin_dir,
                        log_path=work / "source" / "source.log")
    started = time.time()
    cluster.initdb()
    cluster.append_config([
        "listen_addresses = '127.0.0.1'",
        "port = " + str(port),
        "wal_level = replica",
        "archive_mode = on",
        "archive_command = '" + archive_command(archive, data).replace(chr(92), chr(92) * 2) + "'",
        "max_wal_senders = 5",
        "wal_keep_size = 256MB",
        "archive_timeout = 10s",
    ])
    cluster.start(timeout=120)
    print("SOURCE_PORT: " + str(port))
    print("SOURCE_DATA: " + str(data))
    print("WAL_ARCHIVE: " + str(archive))
    print("SERVER: " + cluster.version)

    cluster.query("CREATE DATABASE restore_drill_test_source", dbname="postgres")

    now = datetime.now(timezone.utc).replace(microsecond=0)
    base_time = now - timedelta(hours=2)
    rows = make_demo_data.build_base(now, base_time)
    conn = {"host": "127.0.0.1", "port": port, "user": "postgres",
            "password": "drill-local", "dbname": "restore_drill_test_source",
            "connect_timeout": 10}
    adapter = PgAdapter(conn)
    try:
        adapter.exec_script(make_demo_data.schema_sql())
        for table, columns in make_demo_data.TABLE_SPECS:
            placeholders = ", ".join(["%s"] * len(columns))
            sql = ("INSERT INTO " + table + " (" + ", ".join(columns)
                   + ") VALUES (" + placeholders + ")")
            adapter.executemany(sql, [[row[c] for c in columns]
                                      for row in rows[table]])
    finally:
        adapter.close()

    cluster.query("CHECKPOINT", dbname="restore_drill_test_source")
    total = sum(len(v) for v in rows.values())
    print("SOURCE_DB: restore_drill_test_source")
    print("SOURCE_ROWS: " + str(total))
    print("BOOTSTRAP_SECONDS: " + str(round(time.time() - started, 3)))
    print("SOURCE_STATUS: started")
    info = {"port": port, "work": str(work), "archive": str(archive),
            "db": "restore_drill_test_source", "rows": total,
            "server": cluster.version, "started_at": utc(now)}
    (work / "source.json").write_text(json.dumps(info, indent=2) + "\n",
                                      encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
