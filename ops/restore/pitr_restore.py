#!/usr/bin/env python3
"""Point-in-time restore into a brand-new temporary instance.

Never touches the source instance: the target is always a fresh instance whose
name the operator supplies, and a name that already exists is refused.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlib import cli, hba  # noqa: E402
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
    parser.add_argument("--bastion-cidr", default=None, metavar="CIDR",
                        help="bastion subnet allowed to reach the instance; required,"
                             " or set RESTORE_BASTION_CIDR. Written into pg_hba.conf"
                             " before the instance starts and gated before/after start")
    parser.add_argument("--whitelist-out", default=None, metavar="PATH",
                        help="copy the applied whitelist here (default: the instance's"
                             " own var/.../whitelist.json)")
    parser.add_argument("--whitelist-cidr", action="append", dest="cidrs", default=None,
                        help="deprecated alias of --bastion-cidr")
    parser.add_argument("--json", dest="json_path", default=None,
                        help="write the JSON summary here")
    parser.add_argument("--dry-run", action="store_true",
                        help="validate and print the plan without creating anything")
    parser.add_argument("--allow-future", action="store_true",
                        help="permit a target time slightly ahead of now (tests only)")
    parser.add_argument("--allow-simulated", action="store_true",
                        help="permit the cloud control-plane stub; with"
                             " RESTORE_CLOUD_UNDERLYING=postgres the restore itself is a"
                             " real PostgreSQL 16 WAL replay, with =sqlite it is the same"
                             " CLI chain on the bundled SQLite data plane (zero external"
                             " dependencies)")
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
    bastion = (args.bastion_cidr or os.environ.get("RESTORE_BASTION_CIDR") or "").strip()
    if not bastion:
        raise UsageError(
            "--bastion-cidr is required (or set RESTORE_BASTION_CIDR): the drill"
            " instance is created with a bastion-only pg_hba.conf, and there is"
            " no implicit default",
        )
    bastion_cidrs = hba.assert_bastion_gate([bastion])
    # the operator supplied subnet is the policy for this instance; reusing the
    # environment default here would validate the whitelist against itself
    settings.bastion_cidrs = bastion_cidrs
    if settings.backend == "cloud" and not args.allow_simulated:
        print("STUB_GUARD require_allow_simulated=1 without_flag_exit="
              + str(BackendError.exit_code))
        raise BackendError(
            "the cloud control plane is an interface stub; pass --allow-simulated."
            " Set RESTORE_CLOUD_UNDERLYING=postgres to attach the real PostgreSQL 16"
            " data plane (RECOMMENDED), =sqlite for the zero-dependency CLI chain,"
            " or use --backend local for a direct host restore",
        )
    target = parse_target_time(
        args.target_time,
        now=utc_now(),
        retention_days=settings.retention_days,
        allow_future=args.allow_future,
    )
    tables_cfg = load_tables(args.tables or None)
    provider = get_provider(settings, settings.backend)
    requested = list(args.cidrs or []) + bastion_cidrs
    summary = provider.create(
        name, target, bastion_cidrs,
        dry_run=args.dry_run,
        tables_cfg=tables_cfg,
        base_id=args.base_id,
    )
    summary["target_time"]["input"] = args.target_time
    if not args.dry_run:
        whitelist_file = Path(summary["whitelist_file"])
        applied = json.loads(whitelist_file.read_text(encoding="utf-8"))
        gate = (applied.get("pg_hba") or {})
        print("WHITELIST_WRITTEN_BY: pitr_restore --bastion-cidr (before instance start)")
        print("WHITELIST_FILE: " + str(whitelist_file))
        print("WHITELIST_BASTION: " + ", ".join(gate.get("bastion_cidrs") or bastion_cidrs))
        if gate:
            print("PG_HBA_HOST_RULES: " + str((gate.get("after_start") or {}).get("host_rules"))
                  + " (the only host rule is the bastion subnet)")
        else:
            print("WHITELIST_SOURCE: " + str(applied.get("security_group_source")
                                            or "control-plane response (no host pg_hba)"))
        if args.whitelist_out:
            out = Path(args.whitelist_out)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(applied, indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8")
            text_path = whitelist_file.with_suffix(".txt")
            if text_path.exists():
                out.with_suffix(".txt").write_text(
                    text_path.read_text(encoding="utf-8"), encoding="utf-8")
            print("WHITELIST_OUT: " + str(out))
        if requested and args.cidrs:
            print("WHITELIST_EXTRA_CIDRS_IGNORED: " + str(len(args.cidrs))
                  + " (the bastion gate is the single source of truth)")
    if args.json_path:
        cli.emit(summary, args.json_path)
    for line in cli.machine_block(summary, title="PITR_RESTORE",
                                  json_path=args.json_path):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
