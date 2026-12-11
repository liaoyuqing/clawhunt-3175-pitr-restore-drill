"""Consistency snapshot: row counts, max updated_at, head-row hash.

The same builder runs against the source instance before the drill and against
the restored instance afterwards, so the only difference that can show up in a
comparison is the data itself.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from .adapters import quote_ident
from .errors import BackendError, UsageError

CHECK_ORDER = ("row_count", "max_updated_at", "head_hash")


def normalize_value(value):
    """Make a cell value JSON-stable so hashes match across engines."""
    if value is None:
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (int, float, str)):
        return value
    return str(value)


def canonical_hash(rows) -> str:
    payload = [[normalize_value(cell) for cell in row] for row in rows]
    blob = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(blob.encode("utf-8")).hexdigest()


def capture_table(adapter, spec, *, head_rows: int | None = None) -> dict:
    """Read one table and return its snapshot entry."""
    table = spec.name
    limit = head_rows or spec.head_rows
    columns = adapter_columns(adapter, table)
    if not columns:
        raise BackendError(f"table {table} does not exist on the instance")
    row_count = adapter.row_count(table)
    max_updated = adapter.max_value(table, spec.updated_at_column)
    head = adapter.head_rows(table, columns, spec.pk, limit)
    return {
        "columns": columns,
        "row_count": int(row_count),
        "max_updated_at": normalize_value(max_updated),
        "head_limit": int(limit),
        "head_rows": len(head),
        "head_hash": canonical_hash(head),
    }


def adapter_columns(adapter, table: str) -> list:
    """Column names in a stable order (engine specific queries live here)."""
    if adapter.name == "sqlite":
        rows = adapter.query(f"PRAGMA table_info({quote_ident(table)})")
        return [r[1] for r in rows]
    rows = adapter.query(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND table_name = %s "
        "ORDER BY ordinal_position",
        (table,),
    )
    return [r[0] for r in rows]


def build_snapshot(adapter, tables_cfg, *, backend: str, instance: str,
                   captured_at: datetime | None = None,
                   base_id: str | None = None,
                   target_time: str | None = None) -> dict:
    """Capture the full snapshot for every table in ``tables.yml``."""
    stamp = captured_at or datetime.now(timezone.utc)
    snapshot = {
        "snapshot_version": 1,
        "snapshot_id": uuid.uuid4().hex[:16],
        "captured_at": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "backend": backend,
        "instance": instance,
        "base_id": base_id,
        "target_time": target_time,
        "tables": {},
    }
    for spec in tables_cfg.tables:
        snapshot["tables"][spec.name] = capture_table(adapter, spec)
    return snapshot


def _check_status(expected, actual) -> str:
    return "PASS" if expected == actual else "FAIL"


def compare_snapshots(expected: dict, actual: dict, tables_cfg) -> dict:
    """Compare two snapshots table by table and check by check."""
    if not isinstance(expected, dict) or "tables" not in expected:
        raise UsageError("snapshot file is not a consistency snapshot")
    entries = []
    failed_tables = []
    for spec in tables_cfg.tables:
        exp = (expected.get("tables") or {}).get(spec.name)
        act = (actual.get("tables") or {}).get(spec.name)
        checks = {}
        for check in spec.checks:
            if exp is None:
                checks[check] = {"expected": None, "actual": None,
                                 "status": "MISSING_IN_SNAPSHOT"}
                continue
            if act is None:
                checks[check] = {"expected": exp.get(check), "actual": None,
                                 "status": "MISSING_ON_INSTANCE"}
                continue
            checks[check] = {
                "expected": exp.get(check),
                "actual": act.get(check),
                "status": _check_status(exp.get(check), act.get(check)),
            }
        statuses = [c["status"] for c in checks.values()]
        table_status = "PASS" if all(s == "PASS" for s in statuses) else "FAIL"
        if table_status == "FAIL":
            failed_tables.append(spec.name)
        entries.append({"name": spec.name, "status": table_status,
                        "checks": checks})
    failed = len(failed_tables)
    report = {
        "report_version": 1,
        "verdict": "PASS" if failed == 0 else "FAIL",
        "summary": {
            "tables": len(entries),
            "passed": len(entries) - failed,
            "failed": failed,
        },
        "failed_tables": failed_tables,
        "tables": entries,
    }
    return report
