#!/usr/bin/env python3
"""Produce the cloud-API-default restore evidence chain (83-87).

The default restore entry point is the managed-service API: pitr_restore.sh
POSTs a restore-to-point-in-time request, the service returns a new temporary
instance and the security group that admits only the bastion subnet.  This
checkout has no cloud credentials, so the control plane is the documented
interface stub (scripts/mock_cloud_api.py has the same contract) and
RESTORE_CLOUD_UNDERLYING=postgres attaches the real PostgreSQL 16 data plane.

``create`` bootstraps a disposable source cluster with an archived WAL stream,
takes a base backup, writes four rows after the snapshot, then restores through
the cloud backend and verifies PASS.  ``finish`` deletes one row, proves the
independent verification now FAILs, and deletes the instance.  The API record
(request/response, including security_group) is copied to docs/evidence.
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
sys.path.insert(0, str(ROOT / "scripts"))

from rlib import keys  # noqa: E402
from rlib.pgcluster import locate_bin_dir  # noqa: E402

EVID = ROOT / "docs" / "evidence"
BASTION = "10.20.5.0/24"
PY = sys.executable
CLOUD_STATE = "cloud-evidence.json"


def exe(name: str) -> str:
    return name + ".exe" if os.name == "nt" else name


def relative(path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def absolute(value) -> Path:
    path = Path(value)
    return path if path.is_absolute() else ROOT / path


def run(argv, *, env=None, expect=0) -> str:
    print("$ python " + " ".join(argv))
    proc = subprocess.run([PY] + argv, cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=1200,
                          env=env or dict(os.environ))
    output = ((proc.stdout or "") + (proc.stderr or "")).rstrip()
    if output:
        print(output)
    if proc.returncode != expect:
        raise SystemExit("command exited " + str(proc.returncode)
                         + " (expected " + str(expect) + "): " + " ".join(argv))
    return proc.stdout or ""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cloud_pitr_evidence.py",
        description="cloud-API-default PITR evidence: create/PASS/FAIL/delete",
    )
    parser.add_argument("command", choices=("create", "finish"),
                        help="create the cloud restore and verify PASS; finish proves FAIL and deletes")
    parser.add_argument("--work", default="var/drill/cloud-native",
                        help="disposable source/archive work dir (default var/drill/cloud-native)")
    parser.add_argument("--bin-dir", default=None, help="PG16 bin dir; auto-detected when omitted")
    parser.add_argument("--bastion-cidr", default=BASTION, help="bastion subnet (default " + BASTION + ")")
    parser.add_argument("--cloud-endpoint", default="https://rds.example.invalid",
                        help="vendor control-plane URL recorded in the API request")
    return parser


def pg_env(source_info, work: Path) -> dict:
    env = dict(os.environ)
    pgpass = source_info.get("pgpass") or ""
    pgpass_path = absolute(pgpass) if pgpass else work.parent / "pgpass" / "source.pgpass"
    password = keys.read_pgpass(pgpass_path)
    if not password:
        raise SystemExit("empty source pgpass: " + str(pgpass_path))
    env.update({
        "RESTORE_PG_HOST": "127.0.0.1",
        "RESTORE_PG_PORT": str(source_info["port"]),
        "RESTORE_PG_USER": "postgres",
        "RESTORE_PG_PASSWORD": password,
        "RESTORE_PG_ARCHIVE_DIR": str(work / "wal"),
        "RESTORE_PG_BIN_DIR": str(source_info["bin_dir"]),
        "PGPASSFILE": str(pgpass_path),
        "RESTORE_CLOUD_UNDERLYING": "postgres",
        "RESTORE_CLOUD_ENDPOINT": source_info["cloud_endpoint"],
    })
    return env


def create(args) -> int:
    started = time.time()
    bin_dir = Path(args.bin_dir) if args.bin_dir else locate_bin_dir()
    if bin_dir is None or not (bin_dir / exe("pg_ctl")).is_file():
        print("CLOUD_PITR_PREFLIGHT: FAIL (PostgreSQL 16 binaries not found)")
        return 2
    work = absolute(args.work)
    work.mkdir(parents=True, exist_ok=True)
    source_data = work / "source" / "data"
    if source_data.exists():
        subprocess.run([str(bin_dir / exe("pg_ctl")), "-D", str(source_data),
                        "-m", "immediate", "stop"], capture_output=True, text=True)
    EVID.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["RESTORE_PG_BIN_DIR"] = str(bin_dir)
    run(["scripts/pg_native_source.py", "--work", relative(work),
         "--bin-dir", str(bin_dir), "--archive-dir", relative(work / "wal")], env=env)
    info = json.loads((work / "source.json").read_text(encoding="utf-8"))
    info["bin_dir"] = str(bin_dir)
    info["cloud_endpoint"] = args.cloud_endpoint
    env = pg_env(info, work)
    run(["ops/restore/base_backup.py", "--env", "test",
         "--backup-dir", relative(work / "backups"),
         "--json", "docs/evidence/cloud-base-backup.json"], env=env)
    run(["ops/restore/snapshot_source.py", "--instance", "source",
         "--backend", "local", "--out", relative(work / "snapshot.json"),
         "--state-dir", relative(work / "state"),
         "--backup-dir", relative(work / "backups")], env=env)
    run(["scripts/pg_native_drift.py", "--work", relative(work),
         "--port", str(info["port"]), "--archive-dir", relative(work / "wal")], env=env)
    target = json.loads((work / "target.json").read_text(encoding="utf-8"))
    instance = "cloud-" + datetime.now(timezone.utc).strftime("%H%M%S")
    run(["ops/restore/pitr_restore.py", "--env", "test", "--backend", "cloud",
         "--allow-simulated",
         "--target-time", target["beijing"], "--new-instance-name", instance,
         "--bastion-cidr", args.bastion_cidr,
         "--whitelist-out", "docs/evidence/cloud-whitelist.json",
         "--json", "docs/evidence/cloud-pitr-summary.json",
         "--state-dir", relative(work / "state"),
         "--backup-dir", relative(work / "backups")], env=env)
    record_src = work / "state" / "cloud" / (instance + ".json")
    record = json.loads(record_src.read_text(encoding="utf-8"))
    (EVID / "cloud-api.json").write_text(
        json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    folder = work / "state" / "instances" / instance
    shutil.copyfile(folder / "whitelist.txt", EVID / "cloud-whitelist.txt")
    summary = json.loads((EVID / "cloud-pitr-summary.json").read_text(encoding="utf-8"))
    run(["ops/restore/verify_restore.py", "--snapshot", relative(work / "snapshot.json"),
         "--instance", instance, "--backend", "cloud",
         "--out-json", "docs/evidence/cloud-verify.json",
         "--out-md", "docs/evidence/cloud-verify.md",
         "--state-dir", relative(work / "state"),
         "--backup-dir", relative(work / "backups")], env=env)
    report = json.loads((EVID / "cloud-verify.json").read_text(encoding="utf-8"))
    state = {"instance": instance, "work": relative(work), "port": info["port"],
             "target": target["beijing"], "target_utc": target["utc"],
             "base_id": summary.get("base_backup"),
             "elapsed_seconds": round(time.time() - started, 3)}
    (work / CLOUD_STATE).write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    print("CLOUD_RESTORE_ENTRY: pitr_restore.py --backend cloud (default)")
    print("CLOUD_API: " + str(record.get("api")))
    print("CLOUD_API_ENDPOINT: " + str(record["request"].get("api_endpoint")))
    print("CLOUD_API_REQUEST: " + json.dumps(record.get("request"), ensure_ascii=False))
    print("CLOUD_API_RESPONSE: " + json.dumps(record.get("response"), ensure_ascii=False))
    print("CLOUD_API_BASTION_CIDR: " + ",".join(record["request"].get("bastion_cidr") or []))
    print("CLOUD_SG_INGRESS: " + json.dumps(
        record["response"]["security_group"]["ingress"], ensure_ascii=False))
    print("CLOUD_UNDERLYING: " + str(record["response"].get("data_plane")))
    print("INSTANCE: " + instance)
    print("TARGET_TIME_BEIJING: " + target["beijing"])
    print("VERDICT: " + report["verdict"] + " (" + str(report["summary"]["passed"])
          + "/" + str(report["summary"]["tables"]) + " tables)")
    print("CREATE_ELAPSED_SECONDS: " + str(state["elapsed_seconds"]))
    print("CLOUD_CREATE_EXIT=0")
    return 0


def finish(args) -> int:
    started = time.time()
    work = absolute(args.work)
    state = json.loads((work / CLOUD_STATE).read_text(encoding="utf-8"))
    info = json.loads((work / "source.json").read_text(encoding="utf-8"))
    env = pg_env({**info, "bin_dir": args.bin_dir or locate_bin_dir() or info.get("bin_dir"),
                  "cloud_endpoint": args.cloud_endpoint}, work)
    instance = state["instance"]
    run(["ops/restore/drill_break.py", "--instance", instance,
         "--backend", "cloud", "--table", "audit_events", "--mode", "delete-row",
         "--state-dir", relative(work / "state"),
         "--backup-dir", relative(work / "backups")], env=env)
    run(["ops/restore/verify_restore.py", "--snapshot", relative(work / "snapshot.json"),
         "--instance", instance, "--backend", "cloud",
         "--out-json", "docs/evidence/cloud-verify-fail.json",
         "--out-md", "docs/evidence/cloud-verify-fail.md",
         "--state-dir", relative(work / "state"),
         "--backup-dir", relative(work / "backups")], env=env, expect=1)
    failed = json.loads((EVID / "cloud-verify-fail.json").read_text(encoding="utf-8"))
    run(["ops/restore/delete_instance.py", "--instance", instance,
         "--backend", "cloud",
         "--state-dir", relative(work / "state"),
         "--backup-dir", relative(work / "backups")], env=env)
    subprocess.run([PY, "scripts/pg_native_stop.py", "--work", relative(work),
                    "--port", str(state["port"])], cwd=str(ROOT), env=env,
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("FAILED_TABLES: " + ",".join(failed.get("failed_tables") or []))
    print("CLOUD_VERIFY_FAIL_EXIT: 1 (expected)")
    print("CLOUD_DELETE_EXIT: 0")
    print("FINISH_ELAPSED_SECONDS: " + str(round(time.time() - started, 3)))
    print("RESULT: PASS")
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return create(args) if args.command == "create" else finish(args)


if __name__ == "__main__":
    sys.exit(main())
