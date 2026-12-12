#!/usr/bin/env python3
"""Stop the throw-away source cluster once the drill has been verified."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))

from rlib import keys  # noqa: E402
from rlib.pgcluster import PgCluster  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pg_native_stop.py")
    parser.add_argument("--work", default="var/drill/native")
    parser.add_argument("--port", type=int, default=None,
                        help="source port; default: read it from <work>/source.json")
    args = parser.parse_args(argv)
    work = Path(args.work)
    work = work if work.is_absolute() else ROOT / work
    port = args.port
    if port is None:
        info = json.loads((work / "source.json").read_text(encoding="utf-8"))
        port = int(info["port"])
    cluster = PgCluster(work / "source" / "data", port=port)
    was_running = cluster.is_running()
    cluster.stop()
    info_path = work / "source.json"
    pgpass = work.parent / "pgpass" / "source.pgpass"
    if info_path.exists():
        info = json.loads(info_path.read_text(encoding="utf-8"))
        if info.get("pgpass"):
            pgpass = Path(info["pgpass"])
            pgpass = pgpass if pgpass.is_absolute() else ROOT / pgpass
    removed = False
    if pgpass.exists():
        # 0600 owner-only files also deny the owner delete on Windows, so use
        # the same ACL-aware removal helper as the rest of the kit.
        keys.discard(pgpass)
        removed = not pgpass.exists()
    print("SOURCE_WAS_RUNNING: " + ("1" if was_running else "0"))
    print("SOURCE_STOPPED: 1")
    print("SOURCE_PGPASS_FILE_REMOVED: " + ("1" if removed else "0"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
