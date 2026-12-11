#!/usr/bin/env python3
"""Take a physical base backup of the PostgreSQL source instance."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from rlib import cli  # noqa: E402
from rlib.base_backup import source_db_name, take_base_backup  # noqa: E402
from rlib.config import BACKENDS, ENVS  # noqa: E402
from rlib.errors import UsageError  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="base_backup.py",
        description="take a physical pg_basebackup of the source instance",
    )
    parser.add_argument("--env", default="test", choices=list(ENVS))
    parser.add_argument("--source-instance", default="source")
    parser.add_argument("--source-db", default=None,
                        help="database to back up (default: the source instance database)")
    parser.add_argument("--base-id", default=None)
    parser.add_argument("--bin-dir", default=None,
                        help="PostgreSQL bin directory (default RESTORE_PG_BIN_DIR)")
    parser.add_argument("--json", dest="json_path", default=None)
    cli.add_settings_args(parser, backend_choices=BACKENDS, env_choices=ENVS)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    settings = cli.settings_from(args)
    dbname = args.source_db or source_db_name(settings, args.source_instance)
    result = take_base_backup(settings, source_db=dbname, base_id=args.base_id,
                              bin_dir=args.bin_dir)
    if args.json_path:
        cli.emit({"operation": "base_backup", "backend": "postgres",
                  **result, "archive_commands": result.pop("archive_wal", [])},
                  args.json_path)
    print("BASE_BACKUP: " + result["base_id"])
    print("BASE_BACKUP_SECONDS: " + str(result["elapsed_seconds"]))
    print("BASE_BACKUP_BYTES: " + str(result["bytes"]))
    print("BASE_BACKUP_FILES: " + str(result["file_count"]))
    print("BASE_BACKUP_SERVER: " + str(result["server_version"]))
    print("BASE_BACKUP_METHOD: physical pg_basebackup -X stream")
    print("BASE_BACKUP_DATA: " + str(Path(result["folder"]) / "data"))
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
