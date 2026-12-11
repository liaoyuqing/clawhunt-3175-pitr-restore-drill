#!/usr/bin/env python3
"""Generate the fictional drill dataset: base backup, change log, source instance.

Everything is deterministic (seeded) and entirely fictional. The script also
creates the "source" instance the drill restores away from, and can emit an
encrypted logical dump into the local bucket mirror.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import subprocess
import sys
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlib import cli, pgbin  # noqa: E402
from rlib.config import BACKENDS, ENVS  # noqa: E402
from rlib.crypto import encrypt_bytes  # noqa: E402
from rlib.errors import BackendError, UsageError  # noqa: E402
from rlib.providers import get_provider  # noqa: E402
from rlib.timeutil import parse_target_time, utc_now  # noqa: E402

NAMESPACE = uuid.UUID("6f1f6d2e-0f0a-4d3c-9a5e-7c1b2d3e4f50")
INTEGER_COLUMNS = {"member_count", "capacity", "amount_cents", "body_chars", "enabled"}

TABLE_SPECS = [
    ("orgs", ["id", "org_id", "site_id", "created_at", "created_by", "updated_at",
              "deleted_at", "name", "tier", "member_count"]),
    ("sites", ["id", "org_id", "site_id", "created_at", "created_by", "updated_at",
               "deleted_at", "name", "city", "capacity"]),
    ("members", ["id", "org_id", "site_id", "created_at", "created_by", "updated_at",
                 "deleted_at", "name", "phone_masked", "status", "joined_at"]),
    ("resources", ["id", "org_id", "site_id", "created_at", "created_by", "updated_at",
                   "deleted_at", "title", "kind", "status"]),
    ("deals", ["id", "org_id", "site_id", "created_at", "created_by", "updated_at",
               "deleted_at", "title", "amount_cents", "stage"]),
    ("knowledge_docs", ["id", "org_id", "site_id", "created_at", "created_by",
                        "updated_at", "deleted_at", "title", "version", "body_chars"]),
    ("audit_events", ["id", "org_id", "site_id", "created_at", "created_by",
                      "updated_at", "deleted_at", "actor", "action",
                      "object_type", "object_id"]),
    ("ai_tools", ["id", "org_id", "site_id", "created_at", "created_by", "updated_at",
                  "deleted_at", "name", "vendor", "enabled"]),
]

TIERS = ["basic", "growth", "partner"]
CITIES = ["Hangzhou", "Suzhou", "Ningbo", "Hefei", "Wuxi", "Jiaxing"]
MEMBER_STATUS = ["active", "active", "trial", "paused"]
RESOURCE_KIND = ["fund", "policy", "service", "channel"]
DEAL_STAGE = ["lead", "qualified", "proposal", "won"]


def ts(value: datetime) -> str:
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def uid(table: str, key) -> str:
    return str(uuid.uuid5(NAMESPACE, table + "/" + str(key)))


def schema_sql() -> str:
    statements = []
    for table, columns in TABLE_SPECS:
        defs = []
        for column in columns:
            sql_type = "INTEGER" if column in INTEGER_COLUMNS else "TEXT"
            if column == "id":
                defs.append("id TEXT PRIMARY KEY")
            else:
                defs.append(column + " " + sql_type)
        statements.append("CREATE TABLE " + table + " (\n  "
                          + ",\n  ".join(defs) + "\n);\n")
    return "\n".join(statements)


def _org_ids() -> list:
    return [uid("orgs", i) for i in range(1, 7)]


def build_base(now: datetime, base_time: datetime) -> dict:
    rng = random.Random(20261211)
    orgs = _org_ids()
    sites = [uid("sites", i) for i in range(1, 9)]
    site_by_org = {org: sites[i % len(sites)] for i, org in enumerate(orgs)}
    rows = {name: [] for name, _ in TABLE_SPECS}

    def created(days_back: int) -> str:
        return ts(base_time - timedelta(days=days_back, hours=rng.randint(0, 20)))

    for index, org in enumerate(orgs, start=1):
        rows["orgs"].append({
            "id": org, "org_id": org, "site_id": site_by_org[org],
            "created_at": created(120), "created_by": "seed",
            "updated_at": created(30), "deleted_at": None,
            "name": "Demo Org " + str(index).zfill(2),
            "tier": TIERS[index % len(TIERS)],
            "member_count": rng.randint(3, 12),
        })
    for index, site in enumerate(sites, start=1):
        org = orgs[(index - 1) % len(orgs)]
        rows["sites"].append({
            "id": site, "org_id": org, "site_id": site,
            "created_at": created(110), "created_by": "seed",
            "updated_at": created(20), "deleted_at": None,
            "name": "Demo Site " + str(index).zfill(2),
            "city": CITIES[(index - 1) % len(CITIES)],
            "capacity": rng.randint(20, 120),
        })
    for index in range(1, 41):
        org = orgs[index % len(orgs)]
        rows["members"].append({
            "id": uid("members", index), "org_id": org, "site_id": site_by_org[org],
            "created_at": created(90), "created_by": "seed",
            "updated_at": created(10), "deleted_at": None,
            "name": "Member " + str(index).zfill(3),
            "phone_masked": "138****" + str(1000 + index)[-4:],
            "status": MEMBER_STATUS[index % len(MEMBER_STATUS)],
            "joined_at": created(60),
        })
    for index in range(1, 26):
        org = orgs[index % len(orgs)]
        rows["resources"].append({
            "id": uid("resources", index), "org_id": org, "site_id": site_by_org[org],
            "created_at": created(70), "created_by": "seed",
            "updated_at": created(8), "deleted_at": None,
            "title": "Resource " + str(index).zfill(3),
            "kind": RESOURCE_KIND[index % len(RESOURCE_KIND)],
            "status": "published" if index % 3 else "draft",
        })
    for index in range(1, 31):
        org = orgs[index % len(orgs)]
        rows["deals"].append({
            "id": uid("deals", index), "org_id": org, "site_id": site_by_org[org],
            "created_at": created(50), "created_by": "seed",
            "updated_at": created(6), "deleted_at": None,
            "title": "Deal " + str(index).zfill(3),
            "amount_cents": rng.randint(10_000, 900_000),
            "stage": DEAL_STAGE[index % len(DEAL_STAGE)],
        })
    for index in range(1, 21):
        org = orgs[index % len(orgs)]
        rows["knowledge_docs"].append({
            "id": uid("knowledge_docs", index), "org_id": org,
            "site_id": site_by_org[org],
            "created_at": created(80), "created_by": "seed",
            "updated_at": created(5), "deleted_at": None,
            "title": "SOP " + str(index).zfill(3),
            "version": str(1 + index % 4),
            "body_chars": rng.randint(800, 12_000),
        })
    for index in range(1, 1201):
        org = orgs[index % len(orgs)]
        rows["audit_events"].append({
            "id": uid("audit_events", index), "org_id": org,
            "site_id": site_by_org[org],
            "created_at": created(40), "created_by": "system",
            "updated_at": created(4), "deleted_at": None,
            "actor": "user-" + str(index % 17).zfill(2),
            "action": ["create", "update", "export", "login"][index % 4],
            "object_type": ["member", "deal", "resource"][index % 3],
            "object_id": uid("members", index % 40 + 1),
        })
    for index in range(1, 9):
        rows["ai_tools"].append({
            "id": uid("ai_tools", index), "org_id": orgs[0],
            "site_id": sites[0],
            "created_at": created(65), "created_by": "seed",
            "updated_at": created(3), "deleted_at": None,
            "name": "Tool " + str(index).zfill(2),
            "vendor": "internal",
            "enabled": 1 if index % 2 else 0,
        })
    return rows


def build_events(base_rows: dict, now: datetime, base_time: datetime) -> list:
    """Change log between the base backup and "now" (the WAL equivalent)."""
    rng = random.Random(777)
    span = max(int((now - base_time).total_seconds()) - 900, 1800)
    events = []
    seq = 0

    def stamp(offset_ratio=None) -> str:
        offset = int(span * (offset_ratio if offset_ratio is not None else rng.random()))
        return ts(base_time + timedelta(seconds=offset))

    def add(table, op, pk, row, when=None):
        nonlocal seq
        seq += 1
        event = {"seq": seq, "table": table, "op": op, "pk": pk,
                 "changed_at": when or stamp()}
        if row is not None:
            event["row"] = row
        events.append(event)

    orgs = _org_ids()
    for index in range(41, 53):
        org = orgs[index % len(orgs)]
        add("members", "insert", uid("members", index), {
            "id": uid("members", index), "org_id": org,
            "site_id": uid("sites", index % 8 + 1),
            "created_at": stamp(0.0), "created_by": "crm-sync",
            "updated_at": stamp(),
            "deleted_at": None,
            "name": "Member " + str(index).zfill(3),
            "phone_masked": "139****" + str(2000 + index)[-4:],
            "status": "active",
            "joined_at": stamp(),
        })
    for index in range(1, 7):
        row = dict(base_rows["deals"][index - 1])
        row["stage"] = ["qualified", "proposal", "won"][index % 3]
        row["amount_cents"] = row["amount_cents"] + 50_000
        row["updated_at"] = stamp()
        add("deals", "update", row["id"], row)
    for index in range(1, 5):
        row = dict(base_rows["resources"][index - 1])
        row["status"] = "published"
        row["updated_at"] = stamp()
        add("resources", "update", row["id"], row)
    for index in range(1201, 1231):
        org = orgs[index % len(orgs)]
        add("audit_events", "insert", uid("audit_events", index), {
            "id": uid("audit_events", index), "org_id": org,
            "site_id": uid("sites", index % 8 + 1),
            "created_at": stamp(), "created_by": "system",
            "updated_at": stamp(), "deleted_at": None,
            "actor": "user-" + str(index % 17).zfill(2),
            "action": "update",
            "object_type": "deal",
            "object_id": uid("deals", index % 30 + 1),
        })
    tail_ids = sorted(row["id"] for row in base_rows["audit_events"])[-3:]
    for pk in tail_ids:
        add("audit_events", "delete", pk, None)
    for index in range(1, 4):
        row = dict(base_rows["members"][index])
        row["deleted_at"] = stamp()
        row["status"] = "paused"
        row["updated_at"] = stamp()
        add("members", "update", row["id"], row)
    events.sort(key=lambda item: (item["changed_at"], item["seq"]))
    for position, event in enumerate(events, start=1):
        event["seq"] = position
    return events


def write_backup(root: Path, base_time: datetime, rows: dict, events: list) -> str:
    base_id = base_time.strftime("%Y%m%dT%H%M%SZ")
    folder = root / base_id
    (folder / "rows").mkdir(parents=True, exist_ok=True)
    (folder / "schema.sql").write_text(schema_sql(), encoding="utf-8")
    tables_meta = {}
    for table, columns in TABLE_SPECS:
        path = folder / "rows" / (table + ".jsonl")
        with path.open("w", encoding="utf-8") as handle:
            for row in rows[table]:
                handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        tables_meta[table] = {"columns": columns, "rows": len(rows[table])}
    with (folder / "changelog.jsonl").open("w", encoding="utf-8") as handle:
        for event in events:
            handle.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    manifest = {
        "base_id": base_id,
        "base_time": ts(base_time),
        "schema_file": "schema.sql",
        "rows_dir": "rows",
        "changelog_file": "changelog.jsonl",
        "tables": tables_meta,
        "change_events": len(events),
    }
    (folder / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return base_id


def sql_literal(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def render_insert_sql(adapter) -> str:
    statements = []
    for table, columns in TABLE_SPECS:
        col_sql = ", ".join(columns)
        for row in adapter.query("SELECT " + col_sql + " FROM " + table + " ORDER BY id"):
            values = ", ".join(sql_literal(value) for value in row)
            statements.append("INSERT INTO " + table + " (" + col_sql + ") VALUES ("
                              + values + ");")
    return "\n".join(statements) + "\n"


def pg_dump_custom(provider, source: str) -> bytes:
    """Produce a real ``pg_dump -Fc`` archive of the source database.

    The archive is the inner payload the bucket object carries: it is a
    stock PostgreSQL custom-format archive, byte for byte, so the restore
    path can hand the decrypted bytes straight to ``pg_restore``.
    """
    pg_dump = pgbin.find_tool("pg_dump")
    pg = provider.conn_kwargs(provider.db_name(source))
    env = dict(os.environ)
    env["PGPASSWORD"] = pg["password"]
    handle = tempfile.NamedTemporaryFile(suffix=".dump", delete=False)
    temp_path = Path(handle.name)
    handle.close()
    try:
        cmd = [pg_dump, "--format=custom", "--compress=0", "--no-owner",
               "--no-acl", "-h", pg["host"], "-p", str(pg["port"]),
               "-U", pg["user"], "-f", str(temp_path), pg["dbname"]]
        proc = subprocess.run(cmd, capture_output=True, env=env, check=False)
        if proc.returncode != 0:
            raise BackendError("pg_dump failed: "
                               + proc.stderr.decode("utf-8", "replace")[:300])
        payload = temp_path.read_bytes()
    finally:
        temp_path.unlink(missing_ok=True)
    if not payload.startswith(b"PGDMP"):
        raise BackendError("pg_dump did not produce a custom-format archive")
    return payload


def emit_dump(settings, provider, source: str, day: str, passphrase: str,
              dump_format: str = "sql", envelope: str = "RSTOR4") -> dict:
    bucket = settings.backup_dir / "bucket" / settings.env
    bucket.mkdir(parents=True, exist_ok=True)
    inner = "sqlite"
    if provider.backend == "sqlite":
        payload = provider.db_path(source).read_bytes()
        target = bucket / ("logical-" + day + ".sqlite.enc")
    elif dump_format == "custom":
        payload = pg_dump_custom(provider, source)
        inner = "custom"
        target = bucket / ("pg-dump-" + day + ".dump.enc")
    else:
        adapter = provider.adapter(source)
        try:
            payload = render_insert_sql(adapter).encode("utf-8")
        finally:
            adapter.close()
        inner = "sql"
        target = bucket / ("pg-dump-" + day + ".sql.enc")
    blob = encrypt_bytes(payload, passphrase, envelope=envelope)
    target.write_bytes(blob)
    return {"object": str(target), "plaintext_bytes": len(payload),
            "object_bytes": len(blob), "inner_format": inner,
            "plaintext_sha256": hashlib.sha256(payload).hexdigest()}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="make_demo_data.py",
        description="build the fictional base backup, change log and source instance",
    )
    parser.add_argument("--env", default="test", choices=list(ENVS))
    parser.add_argument("--now", default=None, help="override the current instant (ISO 8601)")
    parser.add_argument("--reset", action="store_true", help="drop an existing source instance")
    parser.add_argument("--emit-dump", action="store_true",
                        help="also write an encrypted logical dump for today")
    parser.add_argument("--dump-key", default=None,
                        help="passphrase for the emitted dump (default RESTORE_DUMP_KEY)")
    parser.add_argument("--dump-format", default="sql", choices=["sql", "custom"],
                         help="inner payload of the emitted object: plain INSERT "
                              "SQL, or a real pg_dump -Fc archive (postgres only)")
    parser.add_argument("--envelope", default="RSTOR4", choices=["RSTOR4", "RSTOR3"],
                        help="outer envelope (default RSTOR4; RSTOR3 keeps the "
                             "passphrase-based legacy format)")
    cli.add_settings_args(parser, backend_choices=BACKENDS, env_choices=ENVS)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    settings = cli.settings_from(args)
    now = parse_target_time(args.now) if args.now else utc_now()
    base_time = (now - timedelta(days=2)).replace(minute=0, second=0, microsecond=0)
    rows = build_base(now, base_time)
    events = build_events(rows, now, base_time)
    base_id = write_backup(settings.backup_dir, base_time, rows, events)
    print("BASE_BACKUP: " + base_id)
    print("BASE_TIME: " + ts(base_time))
    print("BASE_ROWS: " + str(sum(len(v) for v in rows.values())))
    print("CHANGE_EVENTS: " + str(len(events)))

    provider = get_provider(settings, settings.backend)
    if args.reset and provider.exists("source"):
        provider.delete("source")
    if provider.exists("source"):
        raise UsageError("source instance already exists; pass --reset to rebuild it")
    provider.create("source", now, settings.bastion_cidrs)
    print("SOURCE_INSTANCE: source (" + provider.backend + ")")

    if args.emit_dump:
        passphrase = args.dump_key or __import__("os").environ.get("RESTORE_DUMP_KEY", "")
        if args.envelope == "RSTOR3" and not passphrase:
            raise UsageError("--emit-dump needs --dump-key or RESTORE_DUMP_KEY")
        info = emit_dump(settings, provider, "source", now.strftime("%Y-%m-%d"),
                         passphrase, args.dump_format, args.envelope)
        print("DUMP_OBJECT: " + info["object"])
        print("DUMP_INNER_FORMAT: " + info["inner_format"])
        print("DUMP_PLAINTEXT_BYTES: " + str(info["plaintext_bytes"]))
        print("DUMP_OBJECT_BYTES: " + str(info["object_bytes"]))
        print("DUMP_PLAINTEXT_SHA256: " + info["plaintext_sha256"])
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
