#!/usr/bin/env python3
"""Re-assert that a generated whitelist admits the bastion subnet only."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlib import cli  # noqa: E402
from rlib.config import load_settings  # noqa: E402
from rlib.whitelist import assert_bastion_only, load_artifact  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="whitelist_check.py",
        description="assert a whitelist artifact contains only bastion subnets",
    )
    parser.add_argument("--file", required=True, help="whitelist.json produced by the drill")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    artifact = load_artifact(args.file)
    settings = load_settings()
    cidrs = assert_bastion_only(artifact["allowed_cidrs"], settings.bastion_cidrs)
    assert_bastion_only([rule["source"] for rule in
                         artifact.get("security_group", {}).get("ingress", [])],
                        settings.bastion_cidrs)
    print("WHITELIST: OK")
    print("INSTANCE: " + str(artifact.get("instance")))
    print("POLICY: " + str(artifact.get("policy")))
    print("ALLOWED_CIDRS: " + ", ".join(cidrs))
    print("INGRESS_RULES: " + str(len(artifact.get("security_group", {}).get("ingress", []))))
    print("RESULT: bastion-only whitelist verified")
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
