#!/usr/bin/env python3
"""Deliberately damage a restored instance so the drill proves it can fail.

Used by the runbook to demonstrate the negative path: the verifier must exit 1
and name the table. Every mode touches a different check:

  delete-row       removes one row outside the hashed head  -> row_count
  bump-updated-at  moves one timestamp past the snapshot    -> max_updated_at
  tamper-head      edits a column of a hashed row           -> head_hash
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlib import cli  # noqa: E402
from rlib.config import BACKENDS, ENVS  # noqa: E402
from rlib.providers import get_provider  # noqa: E402
from rlib.tables import load_tables  # noqa: E402

MODES = ("delete-row", "bump-updated-at", "tamper-head")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="drill_break.py",
        description="simulate human error on a restored instance (negative drill)",
    )
    parser.add_argument("--instance", default="")
    parser.add_argument("--table", default="audit_events")
    parser.add_argument("--mode", required=True, choices=list(MODES))
    parser.add_argument("--snapshot", default=None,
                        help="snapshot JSON; required with --snapshot-only")
    parser.add_argument("--snapshot-only", action="store_true",
                        help="mutate the expected snapshot instead of the"
                             " physically read-only restored instance")
    parser.add_argument("--column", default=None,
                        help="column to overwrite for tamper-head (default: first editable)")
    parser.add_argument("--tables", default=None)
    parser.add_argument("--env", default="test", choices=list(ENVS))
    cli.add_settings_args(parser, backend_choices=BACKENDS, env_choices=ENVS)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.snapshot_only:
        if not args.snapshot:
            raise SystemExit("--snapshot is required with --snapshot-only")
        path = Path(args.snapshot)
        payload = json.loads(path.read_text(encoding="utf-8"))
        entry = (payload.get("tables") or {}).get(args.table)
        if entry is None:
            raise SystemExit("table not found in snapshot: " + args.table)
        before = int(entry.get("row_count") or 0)
        entry["row_count"] = max(0, before - 1)
        entry["broken_by"] = "drill_break.py --snapshot-only"
        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print("BREAK_MODE: " + args.mode)
        print("BREAK_TARGET: snapshot")
        print("BREAK_SNAPSHOT: " + str(path))
        print("BREAK_TABLE: " + args.table)
        print("ROWS_BEFORE: " + str(before))
        print("ROWS_AFTER: " + str(entry["row_count"]))
        print("BREAK_DETAIL: removed one expected row from the snapshot;"
              " the restored instance is untouched")
        print("SNAPSHOT_MUTATED: 1")
        print("NEXT: run verify_restore.py; it must exit 1 and name this table")
        return 0
    settings = cli.settings_from(args)
    tables_cfg = load_tables(args.tables or None)
    spec = tables_cfg.get(args.table)
    provider = get_provider(settings, settings.backend)
    if not args.instance:
        raise SystemExit("--instance is required unless --snapshot-only is used")
    if not provider.exists(args.instance):
        raise SystemExit("instance not found: " + args.instance)
    adapter = provider.adapter(args.instance, readonly=False)
    try:
        pk_list = [row[0] for row in adapter.query(
            "SELECT " + spec.pk + " FROM " + args.table + " ORDER BY " + spec.pk)]
        if not pk_list:
            raise SystemExit("table " + args.table + " is empty")
        head = pk_list[:spec.head_rows]
        tail = pk_list[spec.head_rows:] or pk_list[-1:]
        before = adapter.row_count(args.table)
        if args.mode == "delete-row":
            victim = tail[-1]
            adapter.execute(
                "DELETE FROM " + args.table + " WHERE " + spec.pk + " = " + adapter.param,
                (victim,))
            detail = "removed one row that is outside the hashed head"
        elif args.mode == "bump-updated-at":
            victim = tail[-1]
            adapter.execute(
                "UPDATE " + args.table + " SET " + spec.updated_at_column
                + " = '2030-01-01T00:00:00Z' WHERE " + spec.pk + " = " + adapter.param,
                (victim,))
            detail = "pushed one timestamp past the snapshot"
        else:
            from rlib.snapshot import adapter_columns
            columns = adapter_columns(adapter, args.table)
            editable = [c for c in columns
                        if c.lower() not in (spec.pk.lower(),
                                             spec.updated_at_column.lower())]
            if not editable:
                raise SystemExit("table " + args.table + " has no editable column")
            column = args.column or editable[0]
            if column not in columns:
                raise SystemExit("unknown column: " + column)
            victim = head[0]
            adapter.execute(
                "UPDATE " + args.table + " SET " + column + " = 'tampered'"
                " WHERE " + spec.pk + " = " + adapter.param, (victim,))
            detail = "edited column " + column + " of a row inside the hashed head"
        after = adapter.row_count(args.table)
    finally:
        adapter.close()
    print("BREAK_MODE: " + args.mode)
    print("BREAK_TABLE: " + args.table)
    print("BREAK_ROW: " + str(victim))
    print("BREAK_DETAIL: " + detail)
    print("ROWS_BEFORE: " + str(before))
    print("ROWS_AFTER: " + str(after))
    print("NEXT: run verify_restore.py; it must exit 1 and name this table")
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
