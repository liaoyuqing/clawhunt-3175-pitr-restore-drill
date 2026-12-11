#!/usr/bin/env python3
"""Point-in-time restore into a brand-new temporary instance.

Never touches the source instance: the target is always a fresh instance whose
name the operator supplies, and a name that already exists is refused.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlib import cli  # noqa: E402
from rlib.config import BACKENDS, ENVS  # noqa: E402
from rlib.errors import BackendError, UsageError  # noqa: E402
from rlib.providers import get_provider  # noqa: E402
from rlib.tables import load_tables  # noqa: E402
from rlib.timeutil import parse_target_time, utc_now  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pitr_restore.sh",
        description="restore the database to a point in time in a new temporary instance",
    )
    parser.add_argument("--env", required=True, choices=list(ENVS),
                        help="target environment label (test, staging, prod)")
    parser.add_argument("--target-time", required=True,
                        help="ISO 8601 recovery point in Beijing time, e.g. 2026-12-11T16:00:00+08:00")
    parser.add_argument("--new-instance-name", required=True,
                        help="name of the temporary instance to create")
    parser.add_argument("--base-id", default=None,
                        help="base backup id to start from (default: newest)")
    parser.add_argument("--tables", default=None, help="tables.yml path")
    parser.add_argument("--whitelist-cidr", action="append", dest="cidrs", default=None,
                        help="allowed CIDR; repeatable; defaults to the bastion subnet")
    parser.add_argument("--json", dest="json_path", default=None,
                        help="write the JSON summary here")
    parser.add_argument("--dry-run", action="store_true",
                        help="validate and print the plan without creating anything")
    parser.add_argument("--allow-future", action="store_true",
                        help="permit a target time slightly ahead of now (tests only)")
    parser.add_argument("--allow-simulated", action="store_true",
                        help="permit the cloud stub backend, which has no data plane")
    parser.add_argument("--confirm-prod", action="store_true",
                        help="required together with --env prod")
    cli.add_settings_args(parser, backend_choices=BACKENDS, env_choices=ENVS)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.env == "prod" and not args.confirm_prod:
        raise UsageError("restoring into prod requires --confirm-prod")
    name = cli.validate_instance_name(args.new_instance_name)
    settings = cli.settings_from(args)
    if settings.backend == "cloud" and not args.allow_simulated:
        print("STUB_GUARD require_allow_simulated=1 without_flag_exit="
              + str(BackendError.exit_code))
        raise BackendError(
            "the cloud backend is an interface stub with no data plane;"
            " pass --allow-simulated to exercise the API shape only",
        )
    target = parse_target_time(
        args.target_time,
        now=utc_now(),
        retention_days=settings.retention_days,
        allow_future=args.allow_future,
    )
    tables_cfg = load_tables(args.tables or None)
    provider = get_provider(settings, settings.backend)
    summary = provider.create(
        name, target, args.cidrs,
        dry_run=args.dry_run,
        tables_cfg=tables_cfg,
        base_id=args.base_id,
    )
    summary["target_time"]["input"] = args.target_time
    if args.json_path:
        cli.emit(summary, args.json_path)
    for line in cli.machine_block(summary, title="PITR_RESTORE",
                                  json_path=args.json_path):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
