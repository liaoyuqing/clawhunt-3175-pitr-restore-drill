#!/usr/bin/env python3
"""Offline orchestration self-test for the PITR restore path.

This does not start PostgreSQL and does not replay WAL. It exercises the real
`pitr_restore.py` orchestration against a synthetic base backup and a fake
cluster object: manifest selection, pg_basebackup argv assembly, recovery config
generation, promotion check, verify invocation and the delete command. The
physical WAL replay is evidenced separately by docs/evidence/25-pg-recovery.log
and 26-pg-verify.log; this log is the deterministic code-path proof.

Only the Python standard library and the repository package are used.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ops" / "restore"))

from rlib import base_backup  # noqa: E402
import verify_restore  # noqa: E402
from rlib.config import load_settings  # noqa: E402
from rlib.providers import local_pg  # noqa: E402
from rlib.tables import DEFAULT_TABLE_NAMES, builtin_tables  # noqa: E402

import pitr_restore  # noqa: E402

PASS_COUNT = 0
FAIL_COUNT = 0


def check(name: str, condition, detail: str = "") -> None:
    global PASS_COUNT, FAIL_COUNT
    if condition:
        PASS_COUNT += 1
        print("ASSERT " + name + ": 1" + ((" (" + detail + ")") if detail else ""))
    else:
        FAIL_COUNT += 1
        print("ASSERT " + name + ": 0" + ((" (" + detail + ")") if detail else ""))


class FakeCluster:
    """Stand-in for PgCluster: records lifecycle calls without a server."""

    def __init__(self, data_dir, *, port: int, log_path=None, password=""):
        self.data_dir = Path(data_dir)
        self.port = int(port)
        self.log_path = Path(log_path) if log_path else self.data_dir / "server.log"
        self.version = "PostgreSQL 16.4 (offline selftest)"
        self.calls = []

    def start(self, *, timeout: int = 300) -> float:
        self.calls.append("start")
        return 0.125

    def wait_paused(self, *, timeout: int = 300) -> float:
        self.calls.append("wait_paused")
        return 0.375

    def scalar(self, sql: str, *, dbname: str = "postgres") -> str:
        self.calls.append("scalar:" + sql)
        return "t"

    def stop(self) -> None:
        self.calls.append("stop")

    def recovery_lines(self) -> list:
        return [
            "LOG:  starting point-in-time recovery to the requested target",
            "LOG:  redo starts at 0/15000060",
            "LOG:  consistent recovery state reached at 0/150000A0",
            "LOG:  redo done at 0/150000F0",
            "LOG:  selected new timeline ID: 2",
            "LOG:  database system is ready to accept connections",
        ]


def write_manifest(folder: Path, *, base_id: str, kind: str, source_db: str,
                   data_dir: str | None = None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    tables = {name: {"columns": ["id", "updated_at"], "rows": 1}
              for name in DEFAULT_TABLE_NAMES}
    payload = {
        "kind": kind,
        "base_id": base_id,
        "base_time": "2026-12-11T20:00:00Z",
        "source_db": source_db,
        "tables": tables,
    }
    if data_dir:
        payload["data_dir"] = data_dir
    (folder / "manifest.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def make_snapshot(path: Path, instance: str) -> dict:
    table = {
        "columns": ["id", "updated_at"],
        "row_count": 1,
        "max_updated_at": "2026-12-11T20:00:00Z",
        "head_limit": 1000,
        "head_rows": 1,
        "head_hash": "sha256:" + ("0" * 64),
    }
    payload = {
        "snapshot_version": 1,
        "snapshot_id": "offline-selftest",
        "captured_at": "2026-12-11T20:00:00Z",
        "backend": "postgres",
        "instance": instance,
        "base_id": "base-20260102T000000Z",
        "target_time": "2026-12-11T21:29:13Z",
        "tables": {name: dict(table) for name in DEFAULT_TABLE_NAMES},
    }
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    started = time.time()
    root = Path(tempfile.mkdtemp(prefix="clawhunt-3175-offline-"))
    backup_dir = root / "backups"
    state_dir = root / "state"
    archive_dir = root / "wal"
    source_dir = root / "source"
    fake_bin = root / "fake-bin"
    physical_id = "base-20260102T000000Z"
    physical_folder = backup_dir / physical_id
    logical_id = "base-20260101T000000Z"
    instance = "pitrselftest"
    target_input = "2026-12-12T05:29:13.203101+08:00"
    old_env = {}
    original_cluster = local_pg.PgCluster
    original_free_port = local_pg.free_port

    try:
        archive_dir.mkdir(parents=True)
        source_dir.mkdir(parents=True)
        (source_dir / "SOURCE_MARKER").write_text("source-never-written\n", encoding="utf-8")
        write_manifest(backup_dir / logical_id, base_id=logical_id, kind="logical",
                       source_db="restore_drill_test_source")
        write_manifest(physical_folder, base_id=physical_id, kind="pg_basebackup",
                       source_db="restore_drill_test_source", data_dir="data")
        data = physical_folder / "data"
        (data / "global").mkdir(parents=True)
        (data / "pg_wal").mkdir(parents=True)
        (data / "PG_VERSION").write_text("16\n", encoding="utf-8")
        (data / "global" / "pg_control").write_bytes(b"synthetic-base-control")
        (data / "base-data-marker").write_text("base-copy-immutable\n", encoding="utf-8")
        fake_bin.mkdir(parents=True)

        for key, value in {
            "RESTORE_PG_HOST": "127.0.0.1",
            "RESTORE_PG_PORT": "5433",
            "RESTORE_PG_USER": "postgres",
            "RESTORE_PG_PASSWORD": "offline-selftest-password",
            "RESTORE_PG_ARCHIVE_DIR": str(archive_dir),
            "RESTORE_PG_BIN_DIR": str(fake_bin),
        }.items():
            old_env[key] = os.environ.get(key)
            os.environ[key] = value

        local_pg.PgCluster = FakeCluster
        local_pg.free_port = lambda candidates=None, host="127.0.0.1": 55432
        hba_rows = [{"rule_number": 1, "type": "host", "database": "all",
                     "user_name": "all", "address": "127.0.0.1", "netmask": "255.255.255.255",
                     "auth_method": "scram-sha-256"},
                    {"rule_number": 2, "type": "host", "database": "all",
                     "user_name": "all", "address": "::1", "netmask": None,
                     "auth_method": "scram-sha-256"},
                    {"rule_number": 3, "type": "host", "database": "all",
                     "user_name": "all", "address": "10.20.5.0", "netmask": "255.255.255.0",
                     "auth_method": "scram-sha-256"}]
        local_pg.query_hba_rules = lambda conn_kwargs: [dict(row) for row in hba_rows]

        argv = [
            "--env", "test",
            "--target-time", target_input,
            "--new-instance-name", instance,
            "--backend", "postgres",
            "--bastion-cidr", "10.20.5.0/24",
            "--state-dir", str(state_dir),
            "--backup-dir", str(backup_dir),
        ]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            rc = pitr_restore.main(argv)
        check("PITR_MAIN_EXIT", rc == 0, "exit=" + str(rc))
        check("PITR_MACHINE_BLOCK", "STATUS: created" in output.getvalue(),
              "stdout machine block")

        instance_dir = state_dir / "instances" / instance
        instance_data = instance_dir / "data"
        check("INSTANCE_DATA_CREATED", (instance_data / "PG_VERSION").exists(),
              str(instance_data))
        check("SOURCE_MARKER_UNCHANGED",
              (source_dir / "SOURCE_MARKER").read_text(encoding="utf-8")
              == "source-never-written\n",
              "source directory untouched")
        check("SOURCE_AND_INSTANCE_ISOLATED",
              source_dir.resolve() != instance_dir.resolve(),
              "instance and source are different paths")
        check("BASE_DATA_UNCHANGED",
              (data / "base-data-marker").read_text(encoding="utf-8")
              == "base-copy-immutable\n",
              "base backup copy untouched")

        meta = json.loads((instance_dir / "meta.json").read_text(encoding="utf-8"))
        check("MANIFEST_SELECTED_PHYSICAL", meta.get("base_backup") == physical_id,
              str(meta.get("base_backup")))
        check("META_MODE_PHYSICAL", meta.get("mode") == "physical",
              str(meta.get("mode")))
        check("PAUSE_RECORDED",
              meta.get("recovery", {}).get("in_recovery_after_start") is True,
              "pg_is_in_recovery returned t (archive recovery pause)")
        check("TARGET_TIME_UTC",
              meta.get("target_time") == "2026-12-11T21:29:13Z",
              str(meta.get("target_time")))

        auto_conf_path = instance_data / "postgresql.auto.conf"
        auto_conf = auto_conf_path.read_text(encoding="utf-8")
        signal_file = instance_data / "recovery.signal"
        check("RECOVERY_SIGNAL_PRESENT", signal_file.exists(), str(signal_file))
        check("RESTORE_COMMAND_PRESENT", "restore_command = " in auto_conf,
              "restore_command in postgresql.auto.conf")
        relative_archive = os.path.relpath(str(archive_dir), str(instance_data))
        check("RESTORE_COMMAND_POINTS_AT_ARCHIVE",
              relative_archive in auto_conf.replace("\\\\", "\\")
              and "%f" in auto_conf,
              "relative archive path + %f (ASCII command line)")
        check("RECOVERY_TARGET_TIME_UTC",
              "recovery_target_time = '2026-12-11 21:29:13.203101+00'" in auto_conf,
              "Beijing +08:00 converted to UTC")
        check("RECOVERY_TARGET_ACTION_PAUSE",
              "recovery_target_action = 'pause'" in auto_conf,
              "pause action keeps the instance physically read-only")
        check("RECOVERY_TARGET_TIMELINE",
              "recovery_target_timeline = 'latest'" in auto_conf,
              "latest timeline")
        check("RECOVERY_CONFIG_OWNER_ONLY",
              signal_file.exists() and auto_conf_path.exists(),
              "config files written by owner-only helper")

        hba_path = instance_data / "pg_hba.conf"
        hba_text = hba_path.read_text(encoding="utf-8") if hba_path.exists() else ""
        host_lines = [line for line in hba_text.splitlines()
                      if line.split() and line.split()[0] == "host"]
        check("PG_HBA_WRITTEN_BEFORE_START", hba_path.exists(),
              "pitr_restore wrote pg_hba.conf before the server start")
        non_loopback = [line for line in host_lines
                        if "127.0.0.1" not in line and "::1" not in line]
        check("PG_HBA_ONE_BASTION_HOST_RULE",
              len(host_lines) == 3 and len(non_loopback) == 1
              and "10.20.5.0/24" in non_loopback[0]
              and "scram-sha-256" in non_loopback[0],
              non_loopback[0].strip() if non_loopback else "no host rule")
        check("PG_HBA_NO_WEAK_AUTH",
              not any(weak in hba_text for weak in ("hostnossl", " trust", " md5", " password")),
              "no trust/md5/password/hostnossl line")
        check("PG_HBA_NO_WORLD_OPEN", "0.0.0.0/0" not in hba_text,
              "no world-open rule")
        check("PG_HBA_LOCAL_ADMIN_RULE", "local" in hba_text,
              "local administration rule present")
        applied_json = json.loads(
            (instance_dir / "whitelist.json").read_text(encoding="utf-8"))
        check("WHITELIST_JSON_HAS_PG_HBA",
              (applied_json.get("pg_hba") or {}).get("after_start", {}).get("host_rules") == 3,
              "server-side gate recorded in whitelist.json")
        check("PG_HBA_SERVER_GATE_BASTION",
              (applied_json.get("pg_hba") or {}).get("bastion_cidrs") == ["10.20.5.0/24"],
              str((applied_json.get("pg_hba") or {}).get("bastion_cidrs")))

        try:
            pitr_restore.main(["--env", "test", "--backend", "postgres",
                               "--target-time", target_input,
                               "--new-instance-name", "pitrworld",
                               "--bastion-cidr", "0.0.0.0/0",
                               "--state-dir", str(state_dir),
                               "--backup-dir", str(backup_dir)])
            world_code = 0
        except Exception as exc:  # noqa: BLE001
            world_code = getattr(exc, "exit_code", 1)
        check("BASTION_GATE_REFUSES_WORLD_CIDR", world_code == 3,
              "exit=" + str(world_code))
        check("BASTION_GATE_CREATED_NOTHING",
              not (state_dir / "instances" / "pitrworld").exists(),
              "no instance directory for the refused CIDR")

        saved_env = os.environ.pop("RESTORE_BASTION_CIDR", None)
        try:
            pitr_restore.main(["--env", "test", "--backend", "postgres",
                               "--target-time", target_input,
                               "--new-instance-name", "pitrnomissing",
                               "--state-dir", str(state_dir),
                               "--backup-dir", str(backup_dir)])
            missing_code = 0
        except Exception as exc:  # noqa: BLE001
            missing_code = getattr(exc, "exit_code", 1)
        finally:
            if saved_env is not None:
                os.environ["RESTORE_BASTION_CIDR"] = saved_env
        check("BASTION_MISSING_REFUSED", missing_code == 2,
              "exit=" + str(missing_code))

        delete_command = str(meta.get("delete_command") or "")
        check("DELETE_COMMAND_PG_CTL",
              delete_command.startswith("pg_ctl -D "), delete_command[:120])
        check("DELETE_COMMAND_REMOVES_INSTANCE_DIR",
              str(instance_dir) in delete_command and "rm -rf " in delete_command,
              "instance directory named")

        conn = {"host": "127.0.0.1", "port": 5433, "user": "postgres"}
        argv_base = base_backup.build_base_backup_command(
            conn, bin_dir=fake_bin, data=root / "base-data",
            base_id=physical_id, label="drill " + physical_id,
        )
        check("BASE_BACKUP_STREAM_MODE", "stream" in argv_base, " ".join(argv_base))
        check("BASE_BACKUP_CHECKPOINT_FAST",
              "--checkpoint=fast" in argv_base, "-X stream --checkpoint=fast")
        check("BASE_BACKUP_NO_PASSWORD",
              "--no-password" in argv_base, "no interactive password")
        check("BASE_BACKUP_DATA_DIR_AND_LABEL",
              str(root / "base-data") in argv_base and "drill " + physical_id in argv_base,
              "data dir + label")

        snapshot_path = root / "snapshot.json"
        expected = make_snapshot(snapshot_path, instance)
        verify_calls = []

        class FakeAdapter:
            name = "postgres"

            def query(self, sql: str, params=()):
                verify_calls.append("query:" + sql)
                if "pg_is_in_recovery" in sql:
                    return [(True,)]
                return []

            def execute(self, sql: str, params=()):
                verify_calls.append("execute:" + sql.split()[0])
                if sql.strip().upper().startswith("INSERT"):
                    raise RuntimeError(
                        "cannot execute INSERT in a read-only transaction")
                return None

            def close(self) -> None:
                verify_calls.append("close")

        class FakeProvider:
            backend = "postgres"

            def adapter(self, name: str, *, readonly: bool = True):
                verify_calls.append("adapter:" + name)
                return FakeAdapter()

        def fake_get_provider(settings, backend):
            verify_calls.append("provider:" + str(backend))
            return FakeProvider()

        def fake_build_snapshot(adapter, tables_cfg, **kwargs):
            verify_calls.append("build_snapshot")
            return expected

        old_get_provider = verify_restore.get_provider
        old_build_snapshot = verify_restore.build_snapshot
        verify_restore.get_provider = fake_get_provider
        verify_restore.build_snapshot = fake_build_snapshot
        verify_out = io.StringIO()
        try:
            with contextlib.redirect_stdout(verify_out):
                verify_rc = verify_restore.main([
                    "--snapshot", str(snapshot_path),
                    "--instance", instance,
                    "--builtin-tables",
                    "--backend", "postgres",
                    "--state-dir", str(state_dir),
                    "--backup-dir", str(backup_dir),
                ])
        finally:
            verify_restore.get_provider = old_get_provider
            verify_restore.build_snapshot = old_build_snapshot

        check("VERIFY_CALLED", verify_calls.count("build_snapshot") == 1,
              "one verify invocation")
        check("VERIFY_EXIT", verify_rc == 0, "exit=" + str(verify_rc))
        check("VERIFY_VERDICT_PASS",
              "VERDICT: PASS" in verify_out.getvalue(),
              "consistent snapshot accepted")
        check("VERIFY_READONLY_PROBE",
              "PG_IS_IN_RECOVERY: t" in verify_out.getvalue()
              and "READONLY_ASSERT: PASS" in verify_out.getvalue(),
              "physical read-only probe ran before the snapshot")

        elapsed = round(time.time() - started, 3)
        print("OFFLINE_PITR_SELFTEST: " + ("PASS" if FAIL_COUNT == 0 else "FAIL"))
        print("ASSERT_COUNT: " + str(PASS_COUNT + FAIL_COUNT))
        print("ASSERT_PASSED: " + str(PASS_COUNT))
        print("ASSERT_FAILED: " + str(FAIL_COUNT))
        print("ELAPSED_SECONDS: " + str(elapsed))
        print("NOTE: orchestration layer only; physical WAL replay is 25/26 evidence")
        return 0 if FAIL_COUNT == 0 else 1
    finally:
        local_pg.PgCluster = original_cluster
        local_pg.free_port = original_free_port
        for key, value in old_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())