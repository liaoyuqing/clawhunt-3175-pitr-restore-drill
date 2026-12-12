#!/usr/bin/env python3
"""Compatibility wrapper (kept so old commands keep working).

The implementation moved to ops/restore/offline_pitr_selftest.py so that the
one-command drill and the offline self-test live under ops/restore/, matching
the requested delivery layout. Both paths run exactly the same code.
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "ops" / "restore" / "offline_pitr_selftest.py"

if __name__ == "__main__":
    sys.argv[0] = str(TARGET)
    runpy.run_path(str(TARGET), run_name="__main__")
