#!/usr/bin/env python3
"""Run the PostgreSQL 16 native PITR drill and log every step as evidence.

The drill uses a real second cluster: pg_basebackup copies the source, then a
new server replays archived WAL with recovery_target_time and promotes. The
target instant is captured after the source snapshot; four rows are committed
afterwards, so a PASS can only happen if the recovery stopped at the target.

Defaults are reproducible on a clean machine:

* work dir       var/drill/native (RESTORE_PG_DRILL_WORK)
* source cluster var/drill/native/source
* WAL archive    var/drill/native/wal (RESTORE_PG_ARCHIVE_DIR), auto-created
* instances      var/drill/native/state/instances
* PostgreSQL bin auto-detected (RESTORE_PG_BIN_DIR, PATH, C:\\pgsql16\\bin,
  /usr/lib/postgresql/16/bin); when it is missing preflight_pg.py explains
  what to install and the drill exits non-zero instead of replaying a dump.

The native path never falls back silently: a logical replay is only run when
the operator asks for it with --allow-logical (or RESTORE_DRILL_ALLOW_LOGICAL=1)
or with --backend sqlite; that log is titled as a non-AC1 demo.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).absolute().parents[2]
sys.path.insert(0, str(ROOT / "ops" / "restore"))

from rlib import keys  # noqa: E402
from rlib.pgcluster import locate_bin_dir  # noqa: E402

EVID = ROOT / "docs" / "evidence"
BASTION_CIDR = "10.20.5.0/24"
PY = sys.executable
ALLOW_LOGICAL_ENV = "RESTORE_DRILL_ALLOW_LOGICAL"


def exe(name: str) -> str:
    return name + ".exe" if os.name == "nt" else name


def truthy(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def relative(path: Path) -> str:
    """Display repo-relative paths in logs, never a local absolute path."""
    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def absolute(value) -> Path:
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


class Runner:
    def __init__(self, env):
        self.env = env
        self.steps = []

    def run(self, log_name, argv, expect=0, timeout=900, extra_env=None, title=None):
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
        body = []
        if title:
            body.extend([title, ""])
        body.extend(["$ " + display, "", output.rstrip("\n"), "",
                     "ELAPSED_SECONDS=" + str(elapsed), "EXIT=" + str(proc.returncode), ""])
        (EVID / log_name).write_text("\n".join(body), encoding="utf-8")
        if proc.returncode != expect:
            raise SystemExit("step " + log_name + " exited " + str(proc.returncode)
                             + " (expected " + str(expect) + ")\n" + output)
        self.steps.append({"log": log_name, "command": display,
                           "elapsed": elapsed, "exit": proc.returncode})
        return output


def run_preflight(bin_dir: Path | None) -> Path | None:
    cmd = [PY, "scripts/preflight_pg.py"]
    if bin_dir is not None:
        cmd += ["--bin-dir", str(bin_dir)]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)
    output = (proc.stdout or "") + (proc.stderr or "")
    print(output.rstrip())
    if proc.returncode != 0:
        return None
    for line in output.splitlines():
        if line.startswith("PG_BIN_DIR: "):
            return Path(line.split(":", 1)[1].strip())
    return bin_dir


def logical_demo(reason: str) -> int:
    """Explicit non-AC1 fallback; never reached unless the operator asked."""
    EVID.mkdir(parents=True, exist_ok=True)
    title = ("# 逻辑演示，非 AC1 证据（SQLite，无 PostgreSQL）\n"
             "# reason: " + reason)
    Runner({}).run("00-quickstart-sqlite.log", ["examples/quickstart.py"], title=title)
    print("BACKEND: sqlite")
    print("AC1_EVIDENCE: NO")
    print("REASON: " + reason)
    return 0


def cloud_demo() -> int:
    """Explicit control-plane demo; the data plane is not simulated."""
    EVID.mkdir(parents=True, exist_ok=True)
    title = "# 云控制面接口桩（非 AC1 数据面，未做 WAL 回放）"
    Runner({}).run("00-cloud-api-demo.log", ["scripts/cloud_api_demo.py"], title=title)
    print("BACKEND: cloud")
    print("AC1_EVIDENCE: NO")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pg_native_drill.py",
        description="Run a real PostgreSQL 16 base-backup + WAL PITR drill.",
    )
    parser.add_argument("--work", default=None,
                        help="work dir (default var/drill/native, env RESTORE_PG_DRILL_WORK)")
    parser.add_argument("--archive-dir", default=None,
                        help="WAL archive (default <work>/wal, env RESTORE_PG_ARCHIVE_DIR; auto-created)")
    parser.add_argument("--bin-dir", default=None,
                        help="PG16 bin dir; auto-detected when omitted")
    parser.add_argument("--port", type=int, default=None,
                        help="explicit source port; default: auto-select a free port "
                             "(initdb source, starts at 5434, not 5433)")
    parser.add_argument("--bastion-cidr", default=BASTION_CIDR, metavar="CIDR",
                        help="bastion subnet passed to pitr_restore --bastion-cidr;"
                             " the auto-whitelist step writes pg_hba and gates it"
                             " (default " + BASTION_CIDR + ")")
    parser.add_argument("--reuse-source", action="store_true",
                        help="explicitly reuse an existing <work>/source cluster instead "
                             "of running initdb; the default always creates a new source")
    parser.add_argument("--backend", choices=("sqlite", "postgres", "cloud"),
                        default="postgres",
                        help="postgres (default, native AC1) / sqlite or cloud explicit demo")
    parser.add_argument("--allow-logical", action="store_true",
                        help="if PG16 is unavailable, run the SQLite demo instead of failing")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.backend == "sqlite":
        return logical_demo("backend=sqlite (explicit request)")
    if args.backend == "cloud":
        return cloud_demo()

    allow_logical = args.allow_logical or truthy(ALLOW_LOGICAL_ENV)
    work = absolute(args.work or os.environ.get("RESTORE_PG_DRILL_WORK") or "var/drill/native")
    archive = absolute(args.archive_dir or os.environ.get("RESTORE_PG_ARCHIVE_DIR")
                       or (work / "wal"))
    source = work / "source"
    state = work / "state"
    instances = state / "instances"
    backups = work / "backups"
    requested_port = args.port
    work.mkdir(parents=True, exist_ok=True)
    archive.mkdir(parents=True, exist_ok=True)
    EVID.mkdir(parents=True, exist_ok=True)

    print("NATIVE_BACKEND: postgres")
    print("NATIVE_WORK_DIR: " + relative(work))
    print("NATIVE_SOURCE_DIR: " + relative(source))
    print("NATIVE_ARCHIVE_DIR: " + relative(archive))
    print("NATIVE_INSTANCE_DIR: " + relative(instances))

    explicit = None
    if args.bin_dir:
        explicit = Path(args.bin_dir)
        if not (explicit / exe("pg_ctl")).is_file():
            print("PG_BIN_DIR: " + str(explicit) + " (missing pg_ctl)")
            print("NATIVE_PG_PREFLIGHT: FAIL")
            if allow_logical:
                return logical_demo("explicit --bin-dir has no pg_ctl")
            return 2
    else:
        found = locate_bin_dir()
        if found is None:
            print("PG_BIN_DIR: (auto-detect failed; PATH, C:\\pgsql16\\bin, /usr/lib/postgresql/16/bin)")
            run_preflight(None)
            print("NATIVE_PG_PREFLIGHT: FAIL")
            if allow_logical:
                return logical_demo("PostgreSQL 16 binaries not found")
            return 2
        explicit = found

    bin_dir = run_preflight(explicit)
    if bin_dir is None:
        print("NATIVE_PG_PREFLIGHT: FAIL")
        if allow_logical:
            return logical_demo("PostgreSQL 16 preflight failed")
        return 2

    os.environ["RESTORE_PG_BIN_DIR"] = str(bin_dir)
    os.environ["RESTORE_PG_ARCHIVE_DIR"] = str(archive)
    env = {
        "RESTORE_PG_ARCHIVE_DIR": str(archive),
        "RESTORE_PG_SOURCE_DB": "restore_drill_test_source",
        "RESTORE_PG_BIN_DIR": str(bin_dir),
    }

    runner = Runner(env)
    work_arg = relative(work)
    archive_arg = relative(archive)
    state_arg = relative(state)
    backups_arg = relative(backups)
    source_data = source / "data"

    if args.reuse_source:
        info_path = work / "source.json"
        if not info_path.exists():
            print("REUSE_SOURCE: FAIL (missing " + relative(info_path)
                  + "; run once without --reuse-source)")
            return 2
        print("REUSE_SOURCE: 1")
        print("INITDB_SOURCE: reusing " + relative(source_data))
        (EVID / "20-pg-source.log").write_text("\n".join([
            "# backend=postgres", "# reuse-source=1", "# source=" + relative(source), "",
            "INITDB_REUSED: 1", "INITDB_SOURCE: " + relative(source_data), "",
        ]), encoding="utf-8")
    else:
        if source_data.exists():
            subprocess.run([str(bin_dir / exe("pg_ctl")), "-D", str(source_data),
                            "-m", "immediate", "stop"], capture_output=True, text=True)
        dir_header = ("# backend=postgres\n"
                      "# work=" + work_arg + "\n"
                      "# source=" + relative(source) + "\n"
                      "# archive=" + relative(archive) + "\n"
                      "# instances=" + relative(instances) + "\n"
                      "# port=auto (initdb picks a free port, not 5433)")
        cmd = ["scripts/pg_native_source.py", "--work", work_arg,
               "--bin-dir", str(bin_dir), "--archive-dir", archive_arg]
        if requested_port:
            cmd += ["--port", str(requested_port)]
        runner.run("20-pg-source.log", cmd, title=dir_header)

    source_info = json.loads((work / "source.json").read_text(encoding="utf-8"))
    port = int(source_info["port"])
    pgpass = work.parent / "pgpass" / "source.pgpass"
    if source_info.get("pgpass"):
        pgpass = Path(source_info["pgpass"])
        pgpass = pgpass if pgpass.is_absolute() else ROOT / pgpass
    password = keys.read_pgpass(pgpass)
    if not password:
        print("NATIVE_PG_PREFLIGHT: FAIL (empty source.pgpass)")
        return 2
    env.update({
        "RESTORE_PG_HOST": "127.0.0.1",
        "RESTORE_PG_PORT": str(port),
        "RESTORE_PG_USER": "postgres",
        "RESTORE_PG_PASSWORD": password,
        "PGPASSFILE": str(pgpass),
    })
    print("INITDB_SOURCE: " + relative(source_data))
    print("PORT: " + str(port))
    print("SOURCE_PGPASS_FILE: " + relative(pgpass) + " (0600, value not logged)")
    runner.run("21-pg-base-backup.log", [
        "ops/restore/base_backup.py", "--env", "test",
        "--backup-dir", backups_arg, "--json", "docs/evidence/pg-base-backup.json",
    ])
    runner.run("22-pg-snapshot-source.log", [
        "ops/restore/snapshot_source.py", "--instance", "source",
        "--backend", "postgres", "--out", work_arg + "/snapshot.json",
        "--state-dir", state_arg, "--backup-dir", backups_arg,
    ])
    runner.run("23-pg-target-and-drift.log", [
        "scripts/pg_native_drift.py", "--work", work_arg, "--port", str(port),
        "--archive-dir", archive_arg,
    ])

    target = json.loads((work / "target.json").read_text(encoding="utf-8"))
    instance = "pgdrill-" + datetime.now(timezone.utc).strftime("%H%M%S")
    bastion_cidr = args.bastion_cidr or BASTION_CIDR
    # The bastion whitelist is a restore step, not a manual edit: pitr_restore
    # writes pg_hba.conf before the instance starts and gates it (exit 3 on drift).
    runner.run("24-pg-pitr-restore.log", [
        "ops/restore/pitr_restore.py", "--env", "test", "--backend", "postgres",
        "--target-time", target["beijing"], "--new-instance-name", instance,
        "--bastion-cidr", bastion_cidr,
        "--whitelist-out", "docs/evidence/whitelist-postgres.json",
        "--json", "docs/evidence/pg-pitr-summary.json",
        "--state-dir", state_arg, "--backup-dir", backups_arg,
    ])
    summary = json.loads((EVID / "pg-pitr-summary.json").read_text(encoding="utf-8"))
    recovery_log = state / "instances" / instance / "recovery.log"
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
        "# INITDB_SOURCE: " + relative(source_data),
        "# PORT: " + str(port), "",
        ] + lines + ["", "RECOVERY_EVIDENCE_LINES=" + str(len(lines)), ""]),
        encoding="utf-8")
    print("RECOVERY_LINES: " + str(len(lines)))

    folder = state / "instances" / instance
    shutil.copyfile(folder / "whitelist.txt", EVID / "whitelist-postgres.txt")

    # step apply-whitelist: read back what the restore itself wrote, from inside
    # the running server -- no hand edit and no reload anywhere in this path
    runner.run("78-ac3-live-whitelist.log", [
        "scripts/capture_live_whitelist.py", "--instance", instance,
        "--state-dir", state_arg, "--work", work_arg,
        "--backup-dir", backups_arg, "--archive-dir", archive_arg,
        "--bin-dir", str(bin_dir),
    ], title="# step apply-whitelist: pitr_restore --bastion-cidr "
             + bastion_cidr + " wrote pg_hba.conf before start; the running server"
             + " reports pg_hba_file_rules (no manual edit, no reload)")

    runner.run("26-pg-verify.log", [
        "ops/restore/verify_restore.py", "--snapshot", work_arg + "/snapshot.json",
        "--instance", instance, "--backend", "postgres",
        "--out-json", "docs/evidence/pg-verify.json",
        "--out-md", "docs/evidence/pg-verify.md",
        "--state-dir", state_arg, "--backup-dir", backups_arg,
    ])
    runner.run("27-pg-break.log", [
        "ops/restore/drill_break.py", "--instance", instance,
        "--backend", "postgres", "--table", "audit_events",
        "--mode", "delete-row", "--state-dir", state_arg,
        "--backup-dir", backups_arg,
    ])
    runner.run("28-pg-verify-fail.log", [
        "ops/restore/verify_restore.py", "--snapshot", work_arg + "/snapshot.json",
        "--instance", instance, "--backend", "postgres",
        "--out-json", "docs/evidence/pg-verify-fail.json",
        "--out-md", "docs/evidence/pg-verify-fail.md",
        "--state-dir", state_arg, "--backup-dir", backups_arg,
    ], expect=1)
    runner.run("29-pg-delete.log", [
        "ops/restore/delete_instance.py", "--instance", instance,
        "--backend", "postgres", "--state-dir", state_arg,
        "--backup-dir", backups_arg,
    ])
    runner.run("30-pg-stop-source.log", [
        "scripts/pg_native_stop.py", "--work", work_arg, "--port", str(port),
    ])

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
        "initdb_source": relative(source_data),
        "initdb": True,
        "reuse_source": bool(args.reuse_source),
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
        "work_dir": relative(work),
        "source_dir": relative(source),
        "archive_dir": relative(archive),
        "instance_dir": relative(instances),
        "steps": runner.steps,
    }
    (EVID / "pg-native-summary.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("INITDB_SOURCE: " + relative(source_data))
    print("PORT: " + str(port))
    print("NATIVE_DRILL: " + passed["verdict"] + " / " + failed["verdict"]
          + " / total=" + str(rec.get("total_seconds")) + "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
