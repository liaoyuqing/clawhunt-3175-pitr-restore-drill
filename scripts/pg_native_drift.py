#!/usr/bin/env python3
"""Pick the recovery target on the source, then commit post-target changes.

The target instant is read from the running source server after the pre-drill
snapshot was taken. The rows committed afterwards exist only in WAL: a true
PITR restore must stop before them, which is what the next verify step proves.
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

from rlib.pgcluster import PgCluster  # noqa: E402

NAMESPACE = uuid.UUID("6f1f6d2e-0f0a-4d3c-9a5e-7c1b2d3e4f50")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pg_native_drift.py")
    parser.add_argument("--work", default="var/drill/native")
    parser.add_argument("--port", type=int, default=None,
                        help="source port; default: read it from <work>/source/source.json")
    parser.add_argument("--archive-dir", default=None,
                        help="WAL archive (default <work>/wal; env RESTORE_PG_ARCHIVE_DIR)")
    args = parser.parse_args(argv)
    work = Path(args.work)
    work = work if work.is_absolute() else ROOT / work
    archive = Path(args.archive_dir) if args.archive_dir else work / "wal"
    port = args.port
    if port is None:
        info = json.loads((work / "source.json").read_text(encoding="utf-8"))
        port = int(info["port"])
    password = os.environ.get("RESTORE_PG_PASSWORD")
    if not password:
        raise SystemExit("RESTORE_PG_PASSWORD must be set for the native source; "
                         "the drill forwards it from var/drill/pgpass/source.pgpass")
    cluster = PgCluster(work / "source" / "data", port=port, password=password)
    db = "restore_drill_test_source"

    raw = cluster.query("SELECT to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS.US')",
                        dbname=db)[0][0]
    target = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=timezone.utc)
    (work / "target.json").write_text(json.dumps({
        "utc": target.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "beijing": target.astimezone(timezone(timedelta(hours=8))).isoformat(),
        "db": db,
    }, indent=2) + "\n", encoding="utf-8")
    print("TARGET_UTC: " + target.strftime("%Y-%m-%dT%H:%M:%SZ"))

    # commit rows strictly after the target; they will exist in WAL but must
    # not appear in the restored instance
    conn = {"host": "127.0.0.1", "port": port, "user": "postgres",
            "password": password, "dbname": db, "connect_timeout": 10}
    import psycopg
    with psycopg.connect(**conn) as handle:
        handle.autocommit = True
        with handle.cursor() as cur:
            for index in range(1, 4):
                member = str(uuid.uuid5(NAMESPACE, "drift-member/" + str(index)))
                cur.execute(
                    "INSERT INTO members (id, org_id, site_id, created_at, created_by,"
                    " updated_at, deleted_at, name, phone_masked, status, joined_at)"
                    " VALUES (%s, %s, %s, now(), %s, now(), NULL, %s, %s, %s, now())",
                    (member, str(uuid.uuid5(NAMESPACE, "orgs/1")),
                     str(uuid.uuid5(NAMESPACE, "sites/1")), "drill-drift",
                     "Drift Member " + str(index), "139****900" + str(index), "active"))
            cur.execute("INSERT INTO audit_events (id, org_id, site_id, created_at,"
                        " created_by, updated_at, deleted_at, actor, action, object_type,"
                        " object_id) VALUES (%s, %s, %s, now(), %s, now(), NULL, %s,"
                        " %s, %s, %s)",
                        (str(uuid.uuid5(NAMESPACE, "drift-audit/1")),
                         str(uuid.uuid5(NAMESPACE, "orgs/1")),
                         str(uuid.uuid5(NAMESPACE, "sites/1")), "drill-drift",
                         "drill-drift", "create", "member",
                         str(uuid.uuid5(NAMESPACE, "drift-member/1"))))
    print("POST_TARGET_ROWS: 4")

    cluster.switch_wal(dbname=db)
    time.sleep(1.2)
    cluster.switch_wal(dbname=db)
    archived = cluster.query("SELECT archived_count, failed_count, last_archived_wal"
                             " FROM pg_stat_archiver", dbname=db)[0]
    print("ARCHIVER: count=" + archived[0] + " failed=" + archived[1]
          + " last=" + archived[2])
    archive_dir = archive
    deadline = time.time() + 30
    while time.time() < deadline:
        files = [p for p in archive_dir.iterdir() if p.is_file()]
        if len(files) >= 2:
            break
        time.sleep(1)
    files = sorted(p.name for p in archive_dir.iterdir() if p.is_file())
    print("WAL_FILES: " + str(len(files)))
    print("WAL_LAST: " + (files[-1] if files else "missing"))
    print("TARGET_STATUS: captured")
    return 0


if __name__ == "__main__":
    sys.exit(main())
