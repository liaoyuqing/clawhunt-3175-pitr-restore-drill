#!/usr/bin/env python3
"""Run the PostgreSQL 16 native PITR drill and log every step as evidence.

The drill uses a real second cluster: pg_basebackup copies the source, then a
new server replays archived WAL with recovery_target_time and promotes. The
target instant is captured after the source snapshot; four rows are committed
afterwards, so a PASS can only happen if the recovery stopped at the target.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
EVID = ROOT / "docs" / "evidence"
PY = sys.executable


class Runner:
    def __init__(self, env):
        self.env = env
        self.steps = []

    def run(self, log_name, argv, expect=0, timeout=900, extra_env=None):
        display = "python " + " ".join(argv)
        started = time.time()
        env = dict(os.environ)
        env.update(self.env)
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run([PY] + argv, cwd=str(ROOT), capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=env)
        elapsed = round(time.time() - started, 3)
        output = (proc.stdout or "") + (proc.stderr or "")
        body = ["$ " + display, "", output.rstrip("\n"), "",
                "ELAPSED_SECONDS=" + str(elapsed), "EXIT=" + str(proc.returncode), ""]
        (EVID / log_name).write_text("\n".join(body), encoding="utf-8")
        if proc.returncode != expect:
            raise SystemExit("step " + log_name + " exited " + str(proc.returncode)
                             + " (expected " + str(expect) + ")\n" + output)
        self.steps.append({"log": log_name, "command": display,
                           "elapsed": elapsed, "exit": proc.returncode})
        return output


def main(argv=None) -> int:
    work = os.environ.get("RESTORE_PG_DRILL_WORK", "var/drill/native")
    bin_dir = os.environ.get("RESTORE_PG_BIN_DIR") or os.environ.get("RESTORE_PG_BIN") or "C:/pgsql16/bin"
    port = int(os.environ.get("RESTORE_PG_PORT", "5433"))
    state = work + "/state"
    backups = work + "/backups"
    if (ROOT / work / "source" / "data").exists():
        subprocess.run([str(Path(bin_dir) / ("pg_ctl.exe" if os.name == "nt" else "pg_ctl")), "-D", str(ROOT / work / "source" / "data"),
                        "-m", "immediate", "stop"], capture_output=True,
                       text=True)
    env = {
        "RESTORE_PG_HOST": os.environ.get("RESTORE_PG_HOST", "127.0.0.1"),
        "RESTORE_PG_PORT": str(port),
        "RESTORE_PG_USER": os.environ.get("RESTORE_PG_USER", "postgres"),
        "RESTORE_PG_PASSWORD": os.environ.get("RESTORE_PG_PASSWORD", "drill-local"),
        "RESTORE_PG_ARCHIVE_DIR": os.environ.get("RESTORE_PG_ARCHIVE_DIR", work + "/wal"),
        "RESTORE_PG_SOURCE_DB": "restore_drill_test_source",
        "RESTORE_PG_BIN_DIR": bin_dir,
    }
    runner = Runner(env)
    EVID.mkdir(parents=True, exist_ok=True)

    runner.run("20-pg-source.log", ["scripts/pg_native_source.py",
                                    "--work", work, "--port", str(port)])
    runner.run("21-pg-base-backup.log", ["ops/restore/base_backup.py",
                                         "--env", "test", "--backup-dir", backups,
                                         "--json", "docs/evidence/pg-base-backup.json"])
    runner.run("22-pg-snapshot-source.log", [
        "ops/restore/snapshot_source.py", "--instance", "source",
        "--backend", "postgres", "--out", work + "/snapshot.json",
        "--state-dir", state, "--backup-dir", backups])
    runner.run("23-pg-target-and-drift.log", ["scripts/pg_native_drift.py",
                                             "--work", work, "--port", str(port)])

    target = json.loads((ROOT / work / "target.json").read_text(encoding="utf-8"))
    instance = "pgdrill-" + datetime.now(timezone.utc).strftime("%H%M%S")
    out = runner.run("24-pg-pitr-restore.log", [
        "ops/restore/pitr_restore.py", "--env", "test", "--backend", "postgres",
        "--target-time", target["beijing"], "--new-instance-name", instance,
        "--json", "docs/evidence/pg-pitr-summary.json",
        "--state-dir", state, "--backup-dir", backups])
    summary = json.loads((EVID / "pg-pitr-summary.json").read_text(encoding="utf-8"))
    recovery_log = ROOT / state / "instances" / instance / "recovery.log"
    wanted = ("redo starts at", "redo done", "consistent recovery state",
              "recovery stopping", "recovery target", "selected new timeline",
              "database system is ready", "restored log file", "promoted")
    lines = []
    if recovery_log.exists():
        for line in recovery_log.read_text(encoding="utf-8", errors="replace").splitlines():
            if any(token in line for token in wanted):
                lines.append(line.replace("127.0.0.1", "<local>").strip())
    (EVID / "25-pg-recovery.log").write_text("\n".join([
        "$ native recovery log " + str(recovery_log.relative_to(ROOT)), "",
        ] + lines + ["", "RECOVERY_EVIDENCE_LINES=" + str(len(lines)), ""]),
        encoding="utf-8")
    print("RECOVERY_LINES: " + str(len(lines)))

    folder = ROOT / state / "instances" / instance
    shutil.copyfile(folder / "whitelist.txt", EVID / "whitelist-postgres.txt")
    shutil.copyfile(folder / "whitelist.json", EVID / "whitelist-postgres.json")

    runner.run("26-pg-verify.log", [
        "ops/restore/verify_restore.py", "--snapshot", work + "/snapshot.json",
        "--instance", instance, "--backend", "postgres",
        "--out-json", "docs/evidence/pg-verify.json",
        "--out-md", "docs/evidence/pg-verify.md",
        "--state-dir", state, "--backup-dir", backups])
    runner.run("27-pg-break.log", [
        "ops/restore/drill_break.py", "--instance", instance,
        "--backend", "postgres", "--table", "audit_events",
        "--mode", "delete-row", "--state-dir", state,
        "--backup-dir", backups])
    runner.run("28-pg-verify-fail.log", [
        "ops/restore/verify_restore.py", "--snapshot", work + "/snapshot.json",
        "--instance", instance, "--backend", "postgres",
        "--out-json", "docs/evidence/pg-verify-fail.json",
        "--out-md", "docs/evidence/pg-verify-fail.md",
        "--state-dir", state, "--backup-dir", backups], expect=1)
    runner.run("29-pg-delete.log", [
        "ops/restore/delete_instance.py", "--instance", instance,
        "--backend", "postgres", "--state-dir", state,
        "--backup-dir", backups])
    runner.run("30-pg-stop-source.log", ["scripts/pg_native_stop.py",
                                          "--work", work, "--port", str(port)])

    passed = json.loads((EVID / "pg-verify.json").read_text(encoding="utf-8"))
    failed = json.loads((EVID / "pg-verify-fail.json").read_text(encoding="utf-8"))
    base = json.loads((EVID / "pg-base-backup.json").read_text(encoding="utf-8"))
    rec = summary.get("recovery", {})
    result = {
        "instance": instance,
        "source_port": port,
        "target": target["beijing"],
        "target_utc": target["utc"],
        "base_id": base["base_id"],
        "base_backup_seconds": base["elapsed_seconds"],
        "base_backup_bytes": base["bytes"],
        "base_backup_files": base["file_count"],
        "server_version": base["server_version"],
        "copy_seconds": rec.get("copy_seconds"),
        "start_seconds": rec.get("start_seconds"),
        "promote_wait_seconds": rec.get("promote_wait_seconds"),
        "replay_seconds": rec.get("replay_seconds"),
        "total_seconds": rec.get("total_seconds"),
        "recovery_lines": len(lines),
        "verify": passed["verdict"],
        "verify_tables": passed["summary"]["tables"],
        "verify_failed_demo": failed["verdict"],
        "verify_failed_tables": failed["failed_tables"],
        "steps": runner.steps,
    }
    (EVID / "pg-native-summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("NATIVE_DRILL: " + passed["verdict"] + " / " + failed["verdict"]
          + " / total=" + str(rec.get("total_seconds")) + "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())