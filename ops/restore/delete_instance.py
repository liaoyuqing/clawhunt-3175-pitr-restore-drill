#!/usr/bin/env python3
"""Delete a temporary drill instance and print the equivalent operator command."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlib import cli  # noqa: E402
from rlib.config import BACKENDS, ENVS  # noqa: E402
from rlib.providers import get_provider  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="delete_instance.sh",
        description="drop the temporary instance created by a drill",
    )
    parser.add_argument("--instance", required=True, help="temporary instance name")
    parser.add_argument("--env", default="test", choices=list(ENVS))
    parser.add_argument("--json", dest="json_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    cli.add_settings_args(parser, backend_choices=BACKENDS, env_choices=ENVS)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    settings = cli.settings_from(args)
    provider = get_provider(settings, settings.backend)
    result = provider.delete(args.instance, dry_run=args.dry_run)
    if args.json_path:
        cli.emit(result, args.json_path)
    print("DELETE_INSTANCE instance=" + result["instance"]
          + " backend=" + result["backend"]
          + " existed=" + str(result["existed"]).lower()
          + " status=" + result["status"])
    print("COMMAND: " + result["command"])
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
