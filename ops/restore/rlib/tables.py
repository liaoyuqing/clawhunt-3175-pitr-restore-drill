"""``tables.yml``: the tables that take part in the consistency check."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .errors import UsageError

IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")
CHECKS = ("row_count", "max_updated_at", "head_hash")
DEFAULT_TABLES_FILE = Path(__file__).resolve().parents[1] / "tables.yml"
DEFAULT_TABLE_NAMES = ("orgs", "sites", "members", "resources", "deals",
                       "knowledge_docs", "audit_events", "ai_tools")


def _identifier(value, what: str) -> str:
    text = str(value or "").strip()
    if not IDENT_RE.match(text):
        raise UsageError(f"{what} must be a plain SQL identifier, got {value!r}")
    return text


@dataclass(frozen=True)
class TableSpec:
    name: str
    pk: str = "id"
    updated_at_column: str = "updated_at"
    head_rows: int = 1000
    checks: tuple = CHECKS


@dataclass
class TablesConfig:
    tables: list = field(default_factory=list)
    path: Path | None = None

    def names(self) -> list:
        return [t.name for t in self.tables]

    def get(self, name: str) -> TableSpec | None:
        for spec in self.tables:
            if spec.name == name:
                return spec
        return None


def builtin_tables(*, head_rows: int = 1000) -> TablesConfig:
    """The same eight tables as the shipped tables.yml, without reading a file.

    Used by examples/quickstart.py when tables.yml is absent: the sample must
    run with only the Python standard library, no PyYAML and no repository
    config file. Production paths still call load_tables().
    """
    specs = [TableSpec(name=name, head_rows=int(head_rows))
             for name in DEFAULT_TABLE_NAMES]
    return TablesConfig(tables=specs, path=None)


def load_tables(path=None, *, head_rows_override: int | None = None) -> TablesConfig:
    """Read and validate ``tables.yml``."""
    target = Path(path) if path else DEFAULT_TABLES_FILE
    if not target.exists():
        raise UsageError(f"tables file not found: {target}")
    # Imported lazily so importing rlib.tables (and the zero-prerequisite
    # quickstart when it uses builtin_tables) does not require PyYAML.
    import yaml

    try:
        raw = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise UsageError(f"tables file is not valid YAML: {exc}") from exc

    defaults = raw.get("defaults") or {}
    default_head = int(defaults.get("head_rows", 1000))
    default_pk = _identifier(defaults.get("pk", "id"), "defaults.pk")
    default_updated = _identifier(defaults.get("updated_at_column", "updated_at"),
                                  "defaults.updated_at_column")

    entries = raw.get("tables")
    if not isinstance(entries, list) or not entries:
        raise UsageError("tables.yml must define a non-empty list under 'tables'")

    specs: list[TableSpec] = []
    seen = set()
    for item in entries:
        if isinstance(item, str):
            item = {"name": item}
        if not isinstance(item, dict):
            raise UsageError(f"every tables.yml entry must be a mapping, got {item!r}")
        name = _identifier(item.get("name"), "tables[].name")
        if name in seen:
            raise UsageError(f"duplicate table in tables.yml: {name}")
        seen.add(name)
        pk = _identifier(item.get("pk", default_pk), f"{name}.pk")
        updated = _identifier(item.get("updated_at_column", default_updated),
                              f"{name}.updated_at_column")
        head = item.get("head_rows", default_head)
        if head_rows_override is not None:
            head = head_rows_override
        head = int(head)
        if head < 1 or head > 100000:
            raise UsageError(f"{name}.head_rows must be between 1 and 100000")
        checks = item.get("checks", list(CHECKS))
        checks = tuple(str(c).strip() for c in checks)
        unknown = [c for c in checks if c not in CHECKS]
        if unknown:
            raise UsageError(f"{name}.checks has unknown entries: {unknown}")
        specs.append(TableSpec(name=name, pk=pk, updated_at_column=updated,
                               head_rows=head, checks=checks))
    return TablesConfig(tables=specs, path=target)
