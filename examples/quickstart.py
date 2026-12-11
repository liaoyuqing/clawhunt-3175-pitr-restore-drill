#!/usr/bin/env python3
"""Zero-prerequisite quickstart for the restore drill kit.

Runs with the Python standard library plus the code in this repository: no
PostgreSQL, no cloud account, no pre-existing var/ state. It builds a small
SQLite source database with one row in every table listed in tables.yml, or
in rlib's built-in copy of the same 8 tables when tables.yml is absent
(source_rows=8 and TABLES_CHECKED=8, never a hard-coded 4-table list),
captures a snapshot with the same builder the drill uses, verifies a copy
(expected PASS), deletes one audit_events row, verifies again (expected FAIL
naming the table), then removes every temporary directory it created.

Print contract (fixed, in this order):
  QUICKSTART source_rows=8 snapshot_ok=1 verdict_pass=PASS verdict_fail=FAIL failed_table=audit_events cleanup=1
  QUICKSTART_EXIT=0

Cleanup is deterministic, not lucky: every SQLite handle is closed explicitly,
the temporary tree is removed through rlib.fsutil.remove_tree (which retries
while Windows still holds a file), and the run fails loudly if anything is
left behind. Without that, a still open handle keeps instance.db locked and
the cleanup fails with PermissionError [WinError 32] -- the race this sample
must not have.
"""

from __future__ import annotations

import contextlib
import io
import json
import sqlite3
import sys
import tempfile
import time
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "ops" / "restore"))

import verify_restore  # noqa: E402  (the shipped CLI entry point)
from rlib.adapters import quote_ident  # noqa: E402
from rlib.config import load_settings  # noqa: E402
from rlib.fsutil import release_handles, remove_tree  # noqa: E402
from rlib.providers import get_provider  # noqa: E402
from rlib.snapshot import build_snapshot  # noqa: E402
from rlib.tables import DEFAULT_TABLES_FILE, builtin_tables, load_tables  # noqa: E402

SOURCE = "source"
RESTORED = "restored"
BREAK_TABLE = "audit_events"
EXPECTED_TABLE = "audit_events"
SEED_TIME = "2026-12-01T00:00:00Z"


def schema_sql(specs) -> str:
    """One small table per entry of tables.yml, never a hard-coded list."""
    parts = []
    for spec in specs:
        parts.append(
            "CREATE TABLE " + quote_ident(spec.name) + " ("
            + quote_ident(spec.pk) + " INTEGER PRIMARY KEY, "
            + quote_ident(spec.updated_at_column) + " TEXT NOT NULL, "
            + quote_ident("name") + " TEXT NOT NULL)")
    return ";\n".join(parts) + ";\n"


def seed(adapter, specs) -> int:
    """Insert one row per table; returns how many tables were filled."""
    for spec in specs:
        adapter.execute(
            "INSERT INTO " + quote_ident(spec.name) + " (" + quote_ident(spec.pk)
            + ", " + quote_ident(spec.updated_at_column) + ", " + quote_ident("name")
            + ") VALUES (?, ?, ?)",
            (1, SEED_TIME, "row-" + spec.name))
    return len(specs)


def copy_instance(src_db: Path, dst_db: Path) -> None:
    """SQLite backup API: the restored instance is a real, independent file.

    Both connections are closed explicitly: `with sqlite3.connect(...)` only
    ends the transaction, it does not close the handle, and a still open
    Windows file handle keeps instance.db locked -- the cleanup below would
    then fail with PermissionError [WinError 32].
    """
    dst_db.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(str(src_db))
    dst = sqlite3.connect(str(dst_db))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def run_verify(snapshot_path: Path, state_dir: Path) -> tuple:
    """Call the shipped verify_restore.py exactly as an operator would."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = verify_restore.main([
            "--snapshot", str(snapshot_path),
            "--instance", RESTORED,
            "--backend", "sqlite",
            "--state-dir", str(state_dir),
            "--builtin-tables",
        ])
    lines = [line.strip() for line in buffer.getvalue().splitlines() if line.strip()]
    verdict = "-"
    failed_table = "-"
    for line in lines:
        if line.startswith("VERDICT: "):
            verdict = line.split(": ", 1)[1]
        elif line.startswith("FAILED_TABLES: "):
            failed_table = line.split(": ", 1)[1]
    return int(code), verdict, failed_table, lines


def main() -> int:
    started = time.time()
    # tables.yml is optional for this sample: when absent, use the built-in
    # eight-table list so quickstart needs only the Python standard library
    # (no PyYAML, no config file). If the file exists, it wins.
    tables_cfg = load_tables() if DEFAULT_TABLES_FILE.exists() else builtin_tables()
    specs = tables_cfg.tables
    rows = 0
    snapshot_ok = 0
    pass_verdict = "-"
    fail_verdict = "-"
    failed_table = "-"
    cleanup_ok = 0
    pass_code = -1
    fail_code = -1
    fail_lines = []
    error_lines = []
    instances_gone = 0

    tmp_dir = Path(tempfile.mkdtemp(prefix="quickstart-"))
    try:
        state_dir = tmp_dir / "state"
        snapshot_path = tmp_dir / "snapshot.json"
        settings = load_settings(backend="sqlite", env="test",
                                 state_dir=state_dir, environ={})
        provider = get_provider(settings, "sqlite")

        provider.create_empty(SOURCE, meta={"kind": "quickstart"})
        adapter = provider.adapter(SOURCE, readonly=False)
        try:
            for statement in schema_sql(specs).split(";"):
                text = statement.strip()
                if text:
                    adapter.execute(text)
            rows = seed(adapter, specs)
            snapshot = build_snapshot(adapter, tables_cfg, backend="sqlite",
                                      instance=SOURCE)
        finally:
            adapter.close()
        snapshot_path.write_text(json.dumps(snapshot, indent=2) + "\n",
                                 encoding="utf-8")
        snapshot_ok = int(len(snapshot.get("tables") or {}) == len(specs))

        provider.create_empty(RESTORED, meta={"kind": "quickstart"})
        copy_instance(provider.db_path(SOURCE), provider.db_path(RESTORED))

        pass_code, pass_verdict, _, _ = run_verify(snapshot_path, state_dir)

        breaker = provider.adapter(RESTORED, readonly=False)
        try:
            breaker.execute("DELETE FROM " + quote_ident(BREAK_TABLE)
                            + " WHERE " + quote_ident("id")
                            + " = (SELECT MAX(" + quote_ident("id") + ") FROM "
                            + quote_ident(BREAK_TABLE) + ")")
        finally:
            breaker.close()

        fail_code, fail_verdict, failed_table, fail_lines = run_verify(
            snapshot_path, state_dir)

        provider.delete(SOURCE)
        provider.delete(RESTORED)
        instances_gone = int(not provider.exists(SOURCE)
                             and not provider.exists(RESTORED))
    except Exception:
        error_lines = traceback.format_exc().splitlines()[-8:]
    finally:
        # every handle above is closed; release the remaining cycles and
        # remove the tree (retried while Windows still holds a file)
        release_handles()
        try:
            remove_tree(tmp_dir)
        except Exception as exc:
            error_lines.append("CLEANUP_ERROR: " + str(exc))
        cleanup_ok = int(instances_gone and not tmp_dir.exists())

    elapsed = round(time.time() - started, 3)
    ok = (snapshot_ok == 1 and rows == len(specs)
          and pass_verdict == "PASS" and pass_code == 0
          and fail_verdict == "FAIL" and fail_code == 1
          and failed_table == EXPECTED_TABLE and cleanup_ok == 1)
    code = 0 if ok else 1
    print("QUICKSTART source_rows=" + str(rows) + " snapshot_ok=" + str(snapshot_ok)
          + " verdict_pass=" + pass_verdict + " verdict_fail=" + fail_verdict
          + " failed_table=" + failed_table + " cleanup=" + str(cleanup_ok))
    print("QUICKSTART_EXIT=" + str(code))
    if code != 0:
        for line in fail_lines:
            print("  " + line)
        for line in error_lines:
            print("  " + line)
    print("QUICKSTART_ELAPSED_SECONDS=" + str(elapsed))
    return code


if __name__ == "__main__":
    sys.exit(main())
