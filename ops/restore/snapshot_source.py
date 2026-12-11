#!/usr/bin/env python3
"""Capture the consistency snapshot of the source instance before a drill."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlib import cli  # noqa: E402
from rlib.config import BACKENDS, ENVS  # noqa: E402
from rlib.providers import get_provider  # noqa: E402
from rlib.snapshot import build_snapshot  # noqa: E402
from rlib.tables import load_tables  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="snapshot_source.py",
        description="record row counts, max updated_at and head hashes of the source",
    )
    parser.add_argument("--instance", required=True, help="source instance name")
    parser.add_argument("--out", required=True, help="snapshot JSON output path")
    parser.add_argument("--tables", default=None, help="tables.yml path")
    parser.add_argument("--env", default="test", choices=list(ENVS))
    parser.add_argument("--head-rows", type=int, default=None)
    cli.add_settings_args(parser, backend_choices=BACKENDS, env_choices=ENVS)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    tables_cfg = load_tables(args.tables or None,
                             head_rows_override=args.head_rows)
    settings = cli.settings_from(args)
    provider = get_provider(settings, settings.backend)
    adapter = provider.adapter(args.instance)
    try:
        snapshot = build_snapshot(adapter, tables_cfg,
                                  backend=provider.backend,
                                  instance=args.instance)
    finally:
        adapter.close()
    cli.emit(snapshot, args.out)
    print("SNAPSHOT_WRITTEN: " + str(args.out))
    print("SNAPSHOT_ID: " + snapshot["snapshot_id"])
    print("SNAPSHOT_CAPTURED_AT: " + snapshot["captured_at"])
    for name, entry in snapshot["tables"].items():
        print("TABLE " + name + " rows=" + str(entry["row_count"])
              + " max_updated_at=" + str(entry["max_updated_at"])
              + " head_hash=" + str(entry["head_hash"])[:23])
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
