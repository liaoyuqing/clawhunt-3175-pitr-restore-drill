"""Base backup and change-log artifacts.

A managed PostgreSQL service produces a base backup plus a stream of WAL that
lets you stop at an arbitrary instant. The local drill providers reproduce that
shape with portable artifacts:

  backups/<base_id>/schema.sql      CREATE TABLE statements
  backups/<base_id>/rows/*.jsonl    the base backup, one row per line
  backups/<base_id>/manifest.json   base time, tables, row counts
backups/<base_id>/changelog.jsonl ordered insert/update/delete events

A physical base backup (pg_basebackup) has the same manifest shape but
``kind = pg_basebackup`` and a ``data_dir`` that points at the copied cluster;
its recovery is real WAL replay, not the change-log replay described below.

Replaying every event whose ``changed_at`` is not after the target time gives
the state of the database at that instant -- exactly what a PITR restore does.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .errors import BackendError, UsageError


def _parse_iso(text: str) -> datetime:
    raw = str(text).strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    value = datetime.fromisoformat(raw)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@dataclass
class BackupManifest:
    base_id: str
    base_time: str
    schema_file: Path
    rows_dir: Path
    changelog_file: Path
    tables: dict = field(default_factory=dict)
    root: Path = Path(".")
    kind: str = "logical"
    data_dir: str | None = None
    source_db: str | None = None

    def rows_for(self, table: str):
        path = self.rows_dir / f"{table}.jsonl"
        if not path.exists():
            raise BackendError(f"base backup has no rows for table {table}")
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    yield json.loads(line)

    def schema_sql(self) -> str:
        if not self.schema_file.exists():
            raise BackendError(f"base backup has no schema file: {self.schema_file}")
        return self.schema_file.read_text(encoding="utf-8")


def list_base_ids(backup_dir) -> list:
    root = Path(backup_dir)
    if not root.exists():
        return []
    ids = [p.name for p in root.iterdir() if p.is_dir() and (p / "manifest.json").exists()]
    return sorted(ids)


def latest_base_id(backup_dir) -> str:
    ids = list_base_ids(backup_dir)
    if not ids:
        raise BackendError(
            f"no base backup under {backup_dir}; run ops/restore/make_demo_data.py first")
    return ids[-1]


def manifest_kind(folder) -> str:
    path = Path(folder) / "manifest.json"
    if not path.exists():
        return "logical"
    try:
        return str(json.loads(path.read_text(encoding="utf-8")).get("kind") or "logical")
    except ValueError:
        return "logical"


def load_manifest(backup_dir, base_id: str | None = None, *,
                  kind: str | None = None) -> BackupManifest:
    root = Path(backup_dir)
    if base_id is None and kind is not None:
        matching = [i for i in list_base_ids(root) if manifest_kind(root / i) == kind]
        if not matching:
            raise BackendError("no " + kind + " base backup under " + str(root)
                               + "; run ops/restore/base_backup.py first")
        base_id = matching[-1]
    chosen = base_id or latest_base_id(root)
    folder = root / chosen
    manifest_path = folder / "manifest.json"
    if not manifest_path.exists():
        raise BackendError(f"base backup manifest not found: {manifest_path}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    found_kind = str(data.get("kind") or "logical")
    if kind is not None and found_kind != kind:
        raise BackendError("base backup " + chosen + " is a " + found_kind
                           + " backup, expected " + kind)
    return BackupManifest(
        base_id=chosen,
        base_time=data["base_time"],
        schema_file=folder / data.get("schema_file", "schema.sql"),
        rows_dir=folder / data.get("rows_dir", "rows"),
        changelog_file=folder / data.get("changelog_file", "changelog.jsonl"),
        tables=data.get("tables", {}),
        root=folder,
        kind=found_kind,
        data_dir=data.get("data_dir"),
        source_db=data.get("source_db"),
    )


def load_changelog(manifest: BackupManifest) -> list:
    if not manifest.changelog_file.exists():
        raise BackendError(f"changelog not found: {manifest.changelog_file}")
    events = []
    with manifest.changelog_file.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                events.append(json.loads(line))
    events.sort(key=lambda e: (e.get("changed_at", ""), e.get("seq", 0)))
    return events


def select_events(events, target) -> list:
    """Keep every event that happened at or before the target instant."""
    if isinstance(target, str):
        target = _parse_iso(target)
    if target.tzinfo is None:
        target = target.replace(tzinfo=timezone.utc)
    target = target.astimezone(timezone.utc)
    selected = []
    for event in events:
        if _parse_iso(event["changed_at"]) <= target:
            selected.append(event)
    return selected


def summarize_events(events) -> dict:
    counts = {"insert": 0, "update": 0, "delete": 0}
    for event in events:
        op = event.get("op")
        if op in counts:
            counts[op] += 1
    return counts


def require_tables_known(manifest: BackupManifest, names) -> None:
    unknown = [n for n in names if n not in manifest.tables]
    if unknown:
        raise UsageError(f"tables.yml lists tables missing from the base backup: {unknown}")
