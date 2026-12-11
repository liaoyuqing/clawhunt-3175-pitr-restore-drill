"""Materialize a point-in-time instance from a base backup plus change log.

This is the part that actually implements "recover to an instant": build the
schema, load the base backup, then replay every change that happened at or
before the target time. Both local providers call straight into here.
"""

from __future__ import annotations

from .adapters import quote_ident
from .backup import (BackupManifest, load_changelog, select_events,
                     summarize_events)
from .errors import BackendError


def _columns_for(manifest: BackupManifest, table: str) -> list:
    entry = manifest.tables.get(table) or {}
    columns = entry.get("columns")
    if not columns:
        raise BackendError(f"base backup manifest has no columns for table {table}")
    return list(columns)


def _insert_sql(table: str, columns, param: str) -> str:
    cols = ", ".join(quote_ident(c) for c in columns)
    placeholders = ", ".join([param] * len(columns))
    return f"INSERT INTO {quote_ident(table)} ({cols}) VALUES ({placeholders})"


def load_base(adapter, manifest: BackupManifest) -> int:
    """Insert every base-backup row; returns the number of rows loaded."""
    loaded = 0
    for table in manifest.tables:
        columns = _columns_for(manifest, table)
        sql = _insert_sql(table, columns, adapter.param)
        batch = []
        for row in manifest.rows_for(table):
            batch.append(tuple(row.get(c) for c in columns))
            if len(batch) >= 500:
                adapter.executemany(sql, batch)
                loaded += len(batch)
                batch = []
        if batch:
            adapter.executemany(sql, batch)
            loaded += len(batch)
    return loaded


def apply_event(adapter, event, *, pk_default: str = "id") -> None:
    table = event["table"]
    op = event["op"]
    pk_column = event.get("pk_column") or pk_default
    pk_value = event.get("pk")
    if op in ("update", "delete"):
        adapter.execute(
            f"DELETE FROM {quote_ident(table)} WHERE {quote_ident(pk_column)} = {adapter.param}",
            (pk_value,),
        )
    if op == "delete":
        return
    if op not in ("insert", "update"):
        raise BackendError(f"unknown changelog op {op!r} for table {table}")
    row = event.get("row") or {}
    columns = list(row.keys())
    adapter.execute(_insert_sql(table, columns, adapter.param),
                    tuple(row.get(c) for c in columns))


def replay(adapter, manifest: BackupManifest, target) -> dict:
    """Replay every change up to ``target``; returns replay statistics."""
    events = load_changelog(manifest)
    selected = select_events(events, target)
    for event in selected:
        apply_event(adapter, event)
    stats = summarize_events(selected)
    stats["total"] = len(selected)
    stats["available"] = len(events)
    return stats


def materialize(adapter, manifest: BackupManifest, target,
                *, schema_sql: str | None = None) -> dict:
    """Create the instance body and return a summary of what was applied."""
    adapter.exec_script(schema_sql if schema_sql is not None else manifest.schema_sql())
    base_rows = load_base(adapter, manifest)
    stats = replay(adapter, manifest, target)
    stats["base_rows"] = base_rows
    stats["base_id"] = manifest.base_id
    return stats
