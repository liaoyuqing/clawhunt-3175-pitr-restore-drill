#!/usr/bin/env python3
"""Compatibility wrapper (kept so old commands keep working).

The implementation moved to ops/restore/pg_native_drill.py so that the
one-command drill and the offline self-test live under ops/restore/, matching
the requested delivery layout. Both paths run exactly the same code.
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

# absolute() keeps a subst drive (X:) intact; resolve() would expand it to the
# real E:\... path, which breaks PostgreSQL archive_command on non-ASCII paths.
TARGET = Path(__file__).absolute().parents[1] / "ops" / "restore" / "pg_native_drill.py"

if __name__ == "__main__":
    sys.argv[0] = str(TARGET)
    runpy.run_path(str(TARGET), run_name="__main__")
