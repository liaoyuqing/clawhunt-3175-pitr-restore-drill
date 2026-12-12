#!/usr/bin/env python3
"""Bootstrap a brand-new PostgreSQL 16 source cluster for a native PITR drill.

The source is never a pre-existing server: every run removes the old work
directory, runs initdb in var/drill/native/source, chooses a free loopback
port (starting at 5434, so a cluster already on 5433 is not reused), and
writes a random superuser password to an owner-only file under var/drill.
The password is only handed to child processes through the
RESTORE_PG_PASSWORD environment variable; it is never printed.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))
sys.path.insert(0, str(ROOT / "ops" / "restore" / "rlib"))
sys.path.insert(0, str(ROOT / "scripts"))

from rlib import keys  # noqa: E402
from rlib.adapters import PgAdapter  # noqa: E402
from rlib.fsutil import remove_tree  # noqa: E402
from rlib.pgcluster import PgCluster, archive_command, free_port  # noqa: E402

import make_demo_data  # noqa: E402


def relative(path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pg_native_source.py")
    parser.add_argument("--work", default="var/drill/native")
    parser.add_argument("--port", type=int, default=None,
                        help="explicit source port; default: auto-select a free "
                             "port (starts at 5434, never the common 5433)")
    parser.add_argument("--bin-dir", default=None)
    parser.add_argument("--archive-dir", default=None,
                        help="WAL archive (default <work>/wal; env RESTORE_PG_ARCHIVE_DIR)")
    parser.add_argument("--reset", action="store_true", default=True,
                        help="rebuild the source cluster from scratch (the default)")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    work = Path(args.work)
    work = work if work.is_absolute() else ROOT / work
    if work.exists():
        remove_tree(work)
    work.mkdir(parents=True)
    archive = Path(args.archive_dir) if args.archive_dir else work / "wal"
    if archive.exists():
        remove_tree(archive)
    archive.mkdir(parents=True, exist_ok=True)
    data = work / "source" / "data"
    # The password lives only in a 0600 libpq pgpass file (deleted by the stop
    # step); initdb gets a one-shot 0600 pwfile that is removed immediately.
    pgpass_dir = work.parent / "pgpass"
    pgpass_dir.mkdir(parents=True, exist_ok=True)
    pgpass = pgpass_dir / "source.pgpass"
    pwfile = work / "source" / "initdb.pw"
    port = args.port or free_port(range(5434, 5460))
    password = secrets.token_urlsafe(24)
    keys.write_private_file(pwfile, password + "\n")
    keys.write_pgpass(pgpass, host="127.0.0.1", port=port, user="postgres",
                      password=password, dbname="*")

    cluster = PgCluster(data, port=port, bin_dir=args.bin_dir,
                        log_path=work / "source" / "source.log",
                        password=password)
    started = time.time()
    try:
        cluster.initdb(auth="scram-sha-256", pwfile=pwfile)
    finally:
        keys.discard(pwfile)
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
    print("INITDB_SOURCE: " + relative(data))
    print("INITDB_MODE: fresh")
    print("PORT: " + str(port))
    print("PGPASS_FILE: " + relative(pgpass) + " (0600 libpq pgpass, value never logged)")
    print("INITDB_PWFILE_REMOVED: " + ("1" if not pwfile.exists() else "0"))
    print("SOURCE_PORT: " + str(port))
    print("SOURCE_DATA: " + relative(data))
    print("WAL_ARCHIVE: " + relative(archive))
    print("SERVER: " + cluster.version)

    cluster.query("CREATE DATABASE restore_drill_test_source", dbname="postgres")

    now = datetime.now(timezone.utc).replace(microsecond=0)
    base_time = now - timedelta(hours=2)
    rows = make_demo_data.build_base(now, base_time)
    conn = {"host": "127.0.0.1", "port": port, "user": "postgres",
            "password": password, "dbname": "restore_drill_test_source",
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
    info = {"port": port, "initdb": True,
            "initdb_source": relative(data), "pgpass": relative(pgpass),
            "work": relative(work), "archive": relative(archive),
            "db": "restore_drill_test_source", "rows": total,
            "server": cluster.version, "started_at": utc(now)}
    (work / "source.json").write_text(json.dumps(info, indent=2) + "\n",
                                        encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
