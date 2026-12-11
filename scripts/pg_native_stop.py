#!/usr/bin/env python3
"""Stop the throw-away source cluster once the drill has been verified."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))

from rlib.pgcluster import PgCluster  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pg_native_stop.py")
    parser.add_argument("--work", default="var/drill/native")
    parser.add_argument("--port", type=int, default=5433)
    args = parser.parse_args(argv)
    cluster = PgCluster(ROOT / args.work / "source" / "data", port=args.port)
    was_running = cluster.is_running()
    cluster.stop()
    print("SOURCE_WAS_RUNNING: " + ("1" if was_running else "0"))
    print("SOURCE_STOPPED: 1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
