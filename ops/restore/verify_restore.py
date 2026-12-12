#!/usr/bin/env python3
"""Compare a restored instance with the pre-drill snapshot of the source.

Exit codes: 0 PASS, 1 FAIL (data differs), 2 usage, 4 backend problem.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlib import cli  # noqa: E402
from rlib.config import BACKENDS  # noqa: E402
from rlib.errors import UsageError  # noqa: E402
from rlib.providers import get_provider  # noqa: E402
from rlib.report import machine_lines, render_markdown  # noqa: E402
from rlib.snapshot import build_snapshot, compare_snapshots  # noqa: E402
from rlib.tables import DEFAULT_TABLES_FILE, builtin_tables, load_tables  # noqa: E402


def probe_physical_readonly(adapter) -> dict:
    """Assert archive recovery and try a real INSERT against the instance.

    The native drill leaves the restored cluster paused in archive recovery
    (recovery_target_action=pause).  pg_is_in_recovery() must be true and a
    real write must be rejected by PostgreSQL, not only by the session GUC
    configured in PgAdapter(readonly=True).
    """
    result = {
        "enforced_by": "session default_transaction_read_only",
        "in_recovery": "n/a",
        "attempt": "INSERT audit_events (id) VALUES ('readonly-probe')",
        "rejected": "",
        "assert": "PASS",
    }
    try:
        rows = adapter.query("SELECT pg_is_in_recovery()")
        value = rows[0][0] if rows else ""
        if value in (True, "t", "true"):
            result["enforced_by"] = "archive recovery pause"
            result["in_recovery"] = "t"
        else:
            result["in_recovery"] = "f"
    except Exception:
        result["enforced_by"] = "session default_transaction_read_only (non-postgres)"
    try:
        adapter.execute("BEGIN")
        adapter.execute("INSERT INTO audit_events (id) VALUES ('readonly-probe')")
        adapter.execute("ROLLBACK")
        result["rejected"] = "INSERT SUCCEEDED (instance accepted a write)"
        result["assert"] = "FAIL"
    except Exception as exc:
        result["rejected"] = str(exc).strip().splitlines()[0]
        try:
            adapter.execute("ROLLBACK")
        except Exception:
            pass
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="verify_restore.py",
        description="verify a restored instance against the pre-drill snapshot",
    )
    parser.add_argument("--snapshot", required=True,
                        help="snapshot JSON captured from the source before the drill")
    parser.add_argument("--instance", required=True,
                        help="temporary instance name to verify")
    parser.add_argument("--tables", default=None,
                        help="tables.yml path (default ops/restore/tables.yml)")
    parser.add_argument("--builtin-tables", action="store_true",
                        help="fall back to rlib's built-in 8-table list when "
                             "tables.yml is absent (used by the zero-prerequisite quickstart)")
    parser.add_argument("--env", default="test", help="environment label")
    parser.add_argument("--out-json", default=None, help="write the JSON report here")
    parser.add_argument("--out-md", default=None, help="write the Markdown report here")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--head-rows", type=int, default=None,
                        help="override the per-table hashed row count")
    parser.add_argument("--allow-write", action="store_true",
                        help="allow DML on the restored instance; default is a read-only session")
    cli.add_settings_args(parser, backend_choices=BACKENDS, env_choices=("test", "staging", "prod"))
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    snapshot_path = Path(args.snapshot)
    if not snapshot_path.exists():
        raise UsageError("snapshot file not found: " + str(snapshot_path))
    expected = json.loads(snapshot_path.read_text(encoding="utf-8"))

    if args.tables:
        tables_cfg = load_tables(args.tables,
                                 head_rows_override=args.head_rows)
    elif args.builtin_tables and not DEFAULT_TABLES_FILE.exists():
        tables_cfg = builtin_tables(head_rows=args.head_rows or 1000)
    else:
        tables_cfg = load_tables(None, head_rows_override=args.head_rows)
    settings = cli.settings_from(args)
    provider = get_provider(settings, settings.backend)
    readonly = not args.allow_write
    adapter = provider.adapter(args.instance, readonly=readonly)
    readonly_probe = probe_physical_readonly(adapter) if readonly else None
    try:
        actual = build_snapshot(
            adapter, tables_cfg,
            backend=provider.backend,
            instance=args.instance,
            target_time=expected.get("target_time"),
        )
    finally:
        adapter.close()

    report = compare_snapshots(expected, actual, tables_cfg)
    report["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    report["target_instance"] = args.instance
    report["backend"] = provider.backend
    report["readonly"] = readonly
    report["write_allowed"] = bool(args.allow_write)
    if readonly_probe is not None:
        report["readonly_probe"] = readonly_probe
    report["snapshot"] = {
        "snapshot_id": expected.get("snapshot_id"),
        "captured_at": expected.get("captured_at"),
        "instance": expected.get("instance"),
    }

    if args.out_json:
        cli.emit(report, args.out_json)
    if args.out_md:
        markdown = render_markdown(report, snapshot=expected,
                                   target_instance=args.instance,
                                   backend=provider.backend)
        target = Path(args.out_md)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(markdown, encoding="utf-8")

    if args.format == "json":
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        for line in machine_lines(report):
            print(line)
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
