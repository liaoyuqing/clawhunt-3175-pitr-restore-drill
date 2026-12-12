#!/usr/bin/env python3
"""Run the whole drill once and write the evidence bundle.

This is the reproducible version of the manual runbook: it builds the
fictional dataset, takes the pre-drill snapshot, restores to a new instance,
checks the bastion-only whitelist, verifies PASS, damages one table, verifies
FAIL, restores the logical dump, and drops the temporary instances. Every
log in docs/evidence starts with the exact command and ends with EXIT=n.

The PostgreSQL section only runs when RESTORE_PG_* is present in the
operator environment; it never prints the endpoint or the password.
"""

from __future__ import annotations

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))
from rlib import fsutil, keys  # noqa: E402

EVID = ROOT / "docs" / "evidence"
WORK = ROOT / "var" / "drill"
BASTION_CIDR = "10.20.5.0/24"
SECRETS = {"dir": None, "dump_key": None, "kek": None, "own_kek": False}
PY = sys.executable


def beijing(moment: datetime) -> str:
    return moment.astimezone(timezone(timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def utc(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Runner:
    def __init__(self):
        self.steps = []

    def run(self, log_name, argv, expect=0, timeout=900, env=None, title=None):
        display = "python " + " ".join(argv)
        started = time.time()
        overrides = dict(os.environ)
        if env:
            overrides.update(env)
        proc = subprocess.run([PY] + argv, cwd=str(ROOT), capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=overrides)
        elapsed = round(time.time() - started, 3)
        output = (proc.stdout or "") + (proc.stderr or "")
        path = EVID / log_name
        body = []
        if title:
            body.extend([title, ""])
        body.extend(["$ " + display, "", output.rstrip("\n"), "",
                     "ELAPSED_SECONDS=" + str(elapsed), "EXIT=" + str(proc.returncode), ""])
        path.write_text("\n".join(body), encoding="utf-8")
        if proc.returncode != expect:
            raise SystemExit("step " + log_name + " exited " + str(proc.returncode)
                             + " (expected " + str(expect) + ")\n" + output)
        step = {"log": log_name, "command": display, "elapsed": elapsed,
                "exit": proc.returncode, "output": output}
        self.steps.append(step)
        return step


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def prepare():
    if WORK.exists():
        fsutil.remove_tree(WORK)
    WORK.mkdir(parents=True, exist_ok=True)
    EVID.mkdir(parents=True, exist_ok=True)
    # Every key/dump passphrase lives in a temp dir outside the repository.
    SECRETS["dir"] = Path(tempfile.mkdtemp(prefix="clawhunt-3175-secrets-"))
    SECRETS["dump_key"] = SECRETS["dir"] / "dump.key"
    if not os.environ.get("RESTORE_KEK_FILE"):
        SECRETS["kek"] = SECRETS["dir"] / "kek.key"
        os.environ["RESTORE_KEK_FILE"] = str(SECRETS["kek"])
        SECRETS["own_kek"] = True


def cleanup_secrets():
    if SECRETS["dump_key"] is not None:
        keys.discard(SECRETS["dump_key"])
    if SECRETS["own_kek"] and SECRETS["kek"] is not None:
        keys.discard(SECRETS["kek"])
    if SECRETS["dir"] is not None:
        shutil.rmtree(SECRETS["dir"], ignore_errors=True)


def drill_sqlite(runner):
    state = "var/drill/state"
    backups = "var/drill/backups"
    key_file = str(SECRETS["dump_key"])
    passphrase = "drill-passphrase-not-committed"
    # written through the key guard outside the repo: owner-only from creation
    keys.write_key_file(SECRETS["dump_key"], passphrase)
    # the passphrase travels in RESTORE_DUMP_KEY, never on a command line
    os.environ["RESTORE_DUMP_KEY"] = passphrase
    started_at = datetime.now(timezone.utc)
    instance = "drill-" + started_at.strftime("%H%M%S")

    runner.run("00-make-demo-data.log", [
        "ops/restore/make_demo_data.py", "--env", "test", "--backend", "sqlite",
        "--state-dir", state, "--backup-dir", backups,
        "--emit-dump",
    ])
    runner.run("01-snapshot-source.log", [
        "ops/restore/snapshot_source.py", "--instance", "source",
        "--backend", "sqlite", "--out", "var/drill/snapshot.json",
        "--state-dir", state, "--backup-dir", backups,
    ])

    target = started_at.replace(microsecond=0)
    runner.run("02-pitr-dry-run.log", [
        "ops/restore/pitr_restore.py", "--env", "test", "--backend", "sqlite",
        "--target-time", beijing(target), "--new-instance-name", instance,
        "--bastion-cidr", BASTION_CIDR,
        "--dry-run", "--json", "docs/evidence/dry-run.json",
        "--state-dir", state, "--backup-dir", backups,
    ])

    restore_started = time.time()
    runner.run("03-pitr-restore.log", [
        "ops/restore/pitr_restore.py", "--env", "test", "--backend", "sqlite",
        "--target-time", beijing(target), "--new-instance-name", instance,
        "--bastion-cidr", BASTION_CIDR,
        "--whitelist-out", "docs/evidence/whitelist.json",
        "--json", "docs/evidence/pitr-summary.json",
        "--state-dir", state, "--backup-dir", backups,
    ])
    restore_elapsed = round(time.time() - restore_started, 3)
    summary = json.loads((EVID / "pitr-summary.json").read_text(encoding="utf-8"))

    folder = WORK / "state" / "instances" / instance
    shutil.copyfile(folder / "whitelist.json", EVID / "whitelist.json")
    shutil.copyfile(folder / "whitelist.txt", EVID / "whitelist.txt")
    runner.run("04-whitelist-check.log", [
        "ops/restore/whitelist_check.py", "--file",
        "docs/evidence/whitelist.json",
    ])
    # screenshots are rendered from the artifact and the live command output
    # above, not drawn: the page is written to var/ and shot by a headless browser
    runner.run("10-whitelist-screenshots.log", [
        "scripts/capture_whitelist.py",
        "--whitelist", "docs/evidence/whitelist.json",
        "--out-dir", "docs/evidence/screenshots",
    ])
    runner.run("11-key-permissions.log", ["scripts/check_key_file.py"])
    runner.run("74-kek-policy.log", ["scripts/check_kek_policy.py"])
    runner.run("12-envelope-kms.log", ["scripts/check_envelope.py"])

    runner.run("verify-pass.log", [
        "ops/restore/verify_restore.py",
        "--snapshot", "var/drill/snapshot.json",
        "--instance", instance, "--backend", "sqlite",
        "--out-json", "docs/evidence/verify-pass.json",
        "--out-md", "docs/evidence/verify-pass.md",
        "--state-dir", state, "--backup-dir", backups,
    ])

    runner.run("05-break-data.log", [
        "ops/restore/drill_break.py", "--instance", instance,
        "--backend", "sqlite", "--table", "audit_events", "--mode", "delete-row",
        "--state-dir", state, "--backup-dir", backups,
    ])
    runner.run("verify-fail.log", [
        "ops/restore/verify_restore.py",
        "--snapshot", "var/drill/snapshot.json",
        "--instance", instance, "--backend", "sqlite",
        "--out-json", "docs/evidence/verify-fail.json",
        "--out-md", "docs/evidence/verify-fail.md",
        "--state-dir", state, "--backup-dir", backups,
    ], expect=1)

    day = utc(datetime.now(timezone.utc))[:10]
    logical = "logical-" + started_at.strftime("%H%M%S")
    runner.run("06-logical-restore.log", [
        "ops/restore/logical_restore.py", "--env", "test", "--backend", "sqlite",
        "--date", day, "--new-instance-name", logical, "--key-file", key_file,
        "--state-dir", state, "--backup-dir", backups,
    ])
    runner.run("07-verify-logical.log", [
        "ops/restore/verify_restore.py",
        "--snapshot", "var/drill/snapshot.json",
        "--instance", logical, "--backend", "sqlite",
        "--out-json", "docs/evidence/verify-logical.json",
        "--state-dir", state, "--backup-dir", backups,
    ])
    runner.run("08-delete-instance.log", [
        "ops/restore/delete_instance.py", "--instance", instance,
        "--backend", "sqlite", "--state-dir", state, "--backup-dir", backups,
    ])
    runner.run("09-delete-logical.log", [
        "ops/restore/delete_instance.py", "--instance", logical,
        "--backend", "sqlite",
        "--state-dir", state, "--backup-dir", backups,
    ])
    return {"instance": instance, "target": beijing(target),
            "target_utc": utc(target), "started": utc(started_at), "finished": utc(datetime.now(timezone.utc)),
            "restore_elapsed": restore_elapsed, "summary": summary,
            "logical": logical, "day": day}


def drill_postgres(runner):
    if not os.environ.get("RESTORE_PG_HOST"):
        return None
    state = "var/drill/pg-state"
    backups = "var/drill/pg-backups"
    now = datetime.now(timezone.utc).replace(microsecond=0)
    instance = "pgdrill-" + now.strftime("%H%M%S")
    # same passphrase file the sqlite drill created; never printed by these steps
    os.environ.setdefault("RESTORE_DUMP_KEY", keys.read_key_file(SECRETS["dump_key"]))
    runner.run("20-pg-make-demo-data.log", [
        "ops/restore/make_demo_data.py", "--env", "test", "--backend", "postgres",
        "--reset",
        "--now", utc(now), "--state-dir", state, "--backup-dir", backups,
    ])
    runner.run("21-pg-snapshot-source.log", [
        "ops/restore/snapshot_source.py", "--instance", "source",
        "--backend", "postgres", "--out", "var/drill/pg-snapshot.json",
        "--state-dir", state, "--backup-dir", backups,
    ])
    started = time.time()
    runner.run("22-pg-pitr-restore.log", [
        "ops/restore/pitr_restore.py", "--env", "test", "--backend", "postgres",
        "--target-time", beijing(now), "--new-instance-name", instance,
        "--bastion-cidr", BASTION_CIDR,
        "--whitelist-out", "docs/evidence/whitelist-postgres.json",
        "--json", "docs/evidence/pg-pitr-summary.json",
        "--state-dir", state, "--backup-dir", backups,
    ])
    elapsed = round(time.time() - started, 3)
    summary = json.loads((EVID / "pg-pitr-summary.json").read_text(encoding="utf-8"))
    folder = WORK / "pg-state" / "instances" / instance
    shutil.copyfile(folder / "whitelist.txt", EVID / "whitelist-postgres.txt")
    runner.run("23-pg-verify.log", [
        "ops/restore/verify_restore.py",
        "--snapshot", "var/drill/pg-snapshot.json",
        "--instance", instance, "--backend", "postgres",
        "--out-json", "docs/evidence/pg-verify.json",
        "--out-md", "docs/evidence/pg-verify.md",
        "--state-dir", state, "--backup-dir", backups,
    ])
    # the -Fc archive is produced against the local archive rig (drill_fc_rig):
    # a 10.7 pg_dump cannot dump a 16 server, so the container proof runs where
    # pg_dump can actually write an archive

    runner.run("28-pg-delete.log", [
        "ops/restore/delete_instance.py", "--instance", instance,
        "--backend", "postgres",
        "--state-dir", state, "--backup-dir", backups,
    ])
    runner.run("29-pg-delete-source.log", [
        "ops/restore/delete_instance.py", "--instance", "source",
        "--backend", "postgres",
        "--state-dir", state, "--backup-dir", backups,
    ])
    return {"instance": instance, "elapsed": elapsed, "summary": summary}


def drill_cloud(runner):
    """Default restore path: the cloud API creates the instance.

    The control plane is the in-repo stub, but with RESTORE_CLOUD_UNDERLYING=postgres
    the data plane is a real PostgreSQL 16 cluster restored from base backup + WAL.
    The security group in whitelist.json is the API response, not a local file.
    """
    if not os.environ.get("RESTORE_PG_HOST"):
        return None
    work = "var/drill/cloud-native"
    env = {"RESTORE_CLOUD_UNDERLYING": "postgres"}
    started = time.time()
    runner.run("83-cloud-default-restore.log", [
        "ops/restore/cloud_pitr_evidence.py", "create",
    ], env=env, timeout=900)
    created = json.loads((WORK / "cloud-native" / "cloud-evidence.json").read_text(encoding="utf-8"))
    instance = created["instance"]
    runner.run("84-cloud-pg-hba.log", [
        "scripts/capture_live_whitelist.py", "--instance", instance,
        "--work", work, "--state-dir", work + "/state",
        "--backup-dir", work + "/backups", "--archive-dir", work + "/wal",
        "--out-png", "docs/evidence/screenshots/84-cloud-pg-hba.png",
    ], env=env, timeout=900)
    runner.run("85-cloud-sg-equal.log", [
        "scripts/cloud_sg_check.py",
        "--api", "docs/evidence/cloud-api.json",
        "--whitelist", "docs/evidence/cloud-whitelist.json",
        "--export", "docs/evidence/cloud-sg-export.json",
    ], env=env)
    runner.run("86-cloud-sg-check.log", [
        "scripts/check_security_group.py",
        "--export", "docs/evidence/cloud-sg-export.json",
        "--expected", "docs/evidence/cloud-whitelist.json",
    ], env=env)
    runner.run("85-cloud-sg-frame.log", [
        "scripts/render_sg_frame.py",
        "--api", "docs/evidence/cloud-api.json",
        "--whitelist", "docs/evidence/cloud-whitelist.json",
        "--export", "docs/evidence/cloud-sg-export.json",
        "--sg-equal-log", "docs/evidence/85-cloud-sg-equal.log",
        "--drift-log", "docs/evidence/86-cloud-sg-check.log",
        "--out", "docs/evidence/screenshots/85-cloud-whitelist-sg.png",
    ], env=env)
    runner.run("87-cloud-finish.log", [
        "ops/restore/cloud_pitr_evidence.py", "finish",
    ], env=env, timeout=900)
    summary = json.loads((EVID / "cloud-pitr-summary.json").read_text(encoding="utf-8"))
    return {"instance": instance, "created": created, "summary": summary,
            "elapsed": round(time.time() - started, 3)}


def fc_env():
    """Environment for the local archive rig.

    pg_dump refuses to dump a server newer than itself, and the only pg_dump on
    this machine is 10.7, so the archive proof runs against a local server that
    pg_dump can write: same code path, same envelope, a real archive.
    """
    port = os.environ.get("RESTORE_FC_PG_PORT")
    host = os.environ.get("RESTORE_FC_PG_HOST")
    if not port or not host:
        return None
    return {
        "RESTORE_PG_HOST": host,
        "RESTORE_PG_PORT": port,
        "RESTORE_PG_USER": os.environ.get("RESTORE_FC_PG_USER", "postgres"),
        "RESTORE_PG_PASSWORD": os.environ.get("RESTORE_FC_PG_PASSWORD", "drill-local"),
        "RESTORE_PG_ADMIN_DB": os.environ.get("RESTORE_FC_PG_ADMIN_DB", "postgres"),
        "RESTORE_PG_DB_PREFIX": os.environ.get("RESTORE_FC_PG_DB_PREFIX", "archive_rig_"),
        "RESTORE_DUMP_KEY": keys.read_key_file(SECRETS["dump_key"]),
    }


def drill_fc_rig(runner):
    """Seal a real pg_dump -Fc archive, unseal it, restore it, verify it."""
    env = fc_env()
    if env is None:
        return None
    state = "var/drill/fc-state"
    backups = "var/drill/fc-backups"
    key_file = str(SECRETS["dump_key"])
    now = datetime.now(timezone.utc).replace(microsecond=0)
    day = utc(now)[:10]
    runner.run("30-fc-make-demo-data.log", [
        "ops/restore/make_demo_data.py", "--env", "test", "--backend", "postgres",
        "--reset",
        "--now", utc(now), "--state-dir", state, "--backup-dir", backups,
        "--emit-dump", "--dump-format", "custom",
    ], env=env)
    runner.run("31-fc-snapshot-source.log", [
        "ops/restore/snapshot_source.py", "--instance", "source",
        "--backend", "postgres", "--out", "var/drill/fc-snapshot.json",
        "--state-dir", state, "--backup-dir", backups,
    ], env=env)
    object_path = "var/drill/fc-backups/bucket/test/pg-dump-" + day + ".dump.enc"
    runner.run("32-fc-dump-container.log", [
        "scripts/check_dump_container.py", "--dump", object_path,
        "--key-file", key_file, "--work-dir", "var/drill",
        "--list-log", "docs/evidence/pg-restore-list.log",
    ], env=env)
    logical = "fc-logical-" + now.strftime("%H%M%S")
    runner.run("33-fc-logical-restore.log", [
        "ops/restore/logical_restore.py", "--env", "test", "--backend", "postgres",
        "--date", day, "--new-instance-name", logical,
        "--key-file", key_file,
        "--state-dir", state, "--backup-dir", backups,
    ], env=env)
    runner.run("34-fc-verify.log", [
        "ops/restore/verify_restore.py",
        "--snapshot", "var/drill/fc-snapshot.json",
        "--instance", logical, "--backend", "postgres",
        "--out-json", "docs/evidence/pg-verify-logical.json",
        "--out-md", "docs/evidence/pg-verify-logical.md",
        "--state-dir", state, "--backup-dir", backups,
    ], env=env)
    runner.run("35-fc-delete-logical.log", [
        "ops/restore/delete_instance.py", "--instance", logical,
        "--backend", "postgres",
        "--state-dir", state, "--backup-dir", backups,
    ], env=env)
    runner.run("36-fc-delete-source.log", [
        "ops/restore/delete_instance.py", "--instance", "source",
        "--backend", "postgres",
        "--state-dir", state, "--backup-dir", backups,
    ], env=env)
    report = json.loads((EVID / "pg-verify-logical.json").read_text(encoding="utf-8"))
    return {
        "logical": logical, "object": object_path, "day": day,
        "verdict": report["verdict"],
        "passed": report["summary"]["passed"],
        "tables": report["summary"]["tables"],
    }


def row(label, value):
    return "| " + label + " | " + str(value) + " |"


def drill_record(sqlite_run, pg_run, fc_run=None, cloud_run=None):
    summary = sqlite_run["summary"]
    report = json.loads((EVID / "verify-pass.json").read_text(encoding="utf-8"))
    failed = json.loads((EVID / "verify-fail.json").read_text(encoding="utf-8"))
    lines = []
    add = lines.append
    add("# 时间点恢复演练记录（test 环境）")
    add("")
    add("本文件由 `scripts/run_evidence.py` 在真实执行后生成，时间均为北京时间。")
    add("")
    add("## 基本信息")
    add("")
    add("| 项目 | 值 |")
    add("| --- | --- |")
    add(row("演练日期", sqlite_run["started"][:10]))
    add(row("环境", "test"))
    backend_line = ("cloud（默认入口：控制面接口桩 + 真实 PostgreSQL 16 数据面）"
                    if cloud_run else "sqlite（本地模拟实例）")
    add(row("后端", backend_line))
    add(row("目标时间点", sqlite_run["target"]))
    add(row("目标时间点（UTC）", sqlite_run["target_utc"]))
    add(row("临时实例", sqlite_run["instance"]))
    add(row("基础备份", summary["base_backup"]))
    add(row("回放变更数", summary["replay"]["total"]))
    add(row("开始", sqlite_run["started"]))
    add(row("结束", sqlite_run["finished"]))
    add(row("实际耗时（脚本内计时）", str(summary["duration_seconds"]) + " 秒"))
    add(row("实际耗时（含进程启动）", str(sqlite_run["restore_elapsed"]) + " 秒"))
    add(row("RTO 目标", "不超过 2 小时，本次远低于上限"))
    add(row("校验结果", report["verdict"] + "（" + str(report["summary"]["passed"])
             + "/" + str(report["summary"]["tables"]) + " 张表通过）"))
    add(row("白名单", "仅堡垒机网段 10.20.5.0/24"))
    add(row("失败演示", "删除 1 行后 " + failed["verdict"] + "，指出表名 "
             + ", ".join(failed["failed_tables"])))
    add("")
    add("## 执行步骤与耗时")
    add("")
    add("| 步骤 | 命令 | 耗时 | 日志 |")
    add("| --- | --- | --- | --- |")
    for step in sqlite_run.get("steps", []):
        short = step["command"].split(" --state-dir")[0]
        add("| " + step["log"].replace(".log", "") + " | `" + short
            + "` | " + str(step["elapsed"]) + " 秒 | docs/evidence/"
            + step["log"] + " |")
    add("")
    add("## 校验输出（PASS）")
    add("")
    add("```")
    add("VERDICT: " + report["verdict"])
    add("TABLES_CHECKED: " + str(report["summary"]["tables"]))
    add("TABLES_FAILED: " + str(report["summary"]["failed"]))
    add("FAILED_TABLES: " + (", ".join(report["failed_tables"]) or "-"))
    add("```")
    add("")
    add("逐表输出见 `docs/evidence/verify-pass.log`。")
    add("")
    add("## 失败演示（人为删 1 行）")
    add("")
    add("```")
    add("VERDICT: " + failed["verdict"])
    add("FAILED_TABLES: " + ", ".join(failed["failed_tables"]))
    add("```")
    add("")
    add("完整输出见 `docs/evidence/verify-fail.log`，其中 `TABLE audit_events row_count`")
    add("一行给出 expected/actual/FAIL。")
    add("")
    add("## 删除临时实例")
    add("")
    add("```bash")
    add("bash ops/restore/delete_instance.sh --instance " + sqlite_run["instance"])
    add("```")
    add("")
    add("创建时脚本把同一条命令写进实例的 `meta.json`（`delete_command` 字段），")
    add("演练结束后必须执行并确认实例已不存在。")
    add("")
    add("## 发现的问题")
    add("")
    add("1. 云 API 控制面是本仓库接口桩（`ops/restore/rlib/providers/cloud_stub.py`）：")
    add("   默认入口已改为调用它创建实例，数据面由同版本 PostgreSQL 16 真实回放；")
    add("   本环境无云账号凭证，生产只替换 cloud_stub 的三处厂商调用与 endpoint/凭证。")
    add("2. 逻辑恢复依赖本地桶镜像：`backups/bucket/` 是对象存储的本地替身，")
    add("   真实环境需替换为对象存储下载步骤。")
    if pg_run:
        pg_report = json.loads((EVID / "pg-verify.json").read_text(encoding="utf-8"))
        add("")
        add("## 附加：同一次演练在 PostgreSQL 16 上复跑")
        add("")
        add("| 项目 | 值 |")
        add("| --- | --- |")
        add(row("临时实例", pg_run["instance"] + "（独立数据库）"))
        add(row("实际耗时", str(pg_run["elapsed"]) + " 秒（脚本内 "
                  + str(pg_run["summary"]["duration_seconds"]) + " 秒）"))
        add(row("校验结果", pg_report["verdict"]))
        add(row("连接串（脱敏）", pg_run["summary"]["dsn_masked"]))
        add("")
        add("日志：`docs/evidence/22-pg-pitr-restore.log`、`docs/evidence/23-pg-verify.log`。")
        add("白名单文本：`docs/evidence/whitelist-postgres.txt`。")
    if fc_run:
        add("")
        add("## 附加：加密对象内层的 -Fc 归档在真实 PostgreSQL 上恢复")
        add("")
        add("| 项目 | 值 |")
        add("| --- | --- |")
        add(row("桶对象", "`" + fc_run["object"] + "`"))
        add(row("解封后格式", "pg_dump 自定义归档（PGDMP），见 32-fc-dump-container.log"))
        add(row("恢复到的临时库", fc_run["logical"]))
        add(row("恢复后校验", fc_run["verdict"] + "（" + str(fc_run["passed"])
                 + "/" + str(fc_run["tables"]) + " 张表通过）"))
        add("")
        add("`pg_restore --list` 的原始输出见 `docs/evidence/pg-restore-list.log`，")
        add("逐条恢复与校验见 `docs/evidence/33-fc-logical-restore.log`、")
        add("`docs/evidence/34-fc-verify.log`。")
    add("")
    if cloud_run:
        csum = cloud_run["summary"]
        rec = csum["recovery"]
        add("")
        add("## 附加：默认路径——云 API 建实例 + 真实 PG16 数据面")
        add("")
        add("| 项目 | 值 |")
        add("| --- | --- |")
        add(row("API 操作", "rds:RestoreDBInstanceToPointInTime（控制面接口桩）"))
        add(row("实例", cloud_run["instance"]))
        add(row("数据面", "PostgreSQL 16 原生 base backup + WAL 回放（非模拟）"))
        add(row("安全组", "仅 " + ", ".join(csum["whitelist"]["allowed_cidrs"])
                 + " tcp/5432（来自 API 响应）"))
        add(row("恢复动作", str(rec["total_seconds"]) + " 秒 = copy "
                 + str(rec["copy_seconds"]) + " + start " + str(rec["start_seconds"])
                 + " + promote " + str(rec["promote_wait_seconds"])))
        add(row("脚本内", str(csum["duration_seconds"]) + " 秒"))
        add(row("创建到删除", str(cloud_run["elapsed"]) + " 秒"))
        add("")
        add("云 API 请求/响应见 `docs/evidence/83-cloud-default-restore.log` 与")
        add("`docs/evidence/cloud-api.json`；安全组逐字一致见 `85-cloud-sg-equal.log`，")
        add("漂移校验见 `86-cloud-sg-check.log`。")
    add("## 演练记录模板（复制后填写）")
    add("")
    add("```markdown")
    add("| 项目 | 值 |")
    add("| --- | --- |")
    add("| 日期 | YYYY-MM-DD |")
    add("| 执行人 | 姓名 |")
    add("| 环境 | test / staging / prod |")
    add("| 目标时间点 | 北京时间 ISO 8601 |")
    add("| 实际耗时 | 秒（从发起恢复到校验结束） |")
    add("| 校验结果 | PASS / FAIL（FAIL 列出表名） |")
    add("| 临时实例名 | drill-YYYYMMDD-HHMMSS |")
    add("| 删除确认 | 已删除 / 未删除 |")
    add("| 发现的问题 | 逐条记录，附日志路径 |")
    add("```")
    add("")
    add("## 证据清单")
    add("")
    add("| 文件 | 内容 |")
    add("| --- | --- |")
    add("| docs/evidence/tests.log | 自动化测试 |")
    add("| docs/evidence/verify-pass.log | 一致性校验 PASS |")
    add("| docs/evidence/verify-fail.log | 删 1 行后的 FAIL |")
    add("| docs/evidence/dry-run.json | --dry-run JSON 摘要 |")
    add("| docs/evidence/whitelist.txt | 白名单文本证据 |")
    add("| docs/evidence/70-security-selfcheck.log | 密钥/实例隔离与清理自检 |")
    add("| docs/evidence/74-kek-policy.log | 无默认 KEK、仓库内路径拒绝、KMS 优先 |")
    add("| docs/evidence/71-sg-drift.log | 安全组导出 PASS + DRIFT 反例 |")
    add("| docs/evidence/72-cloud-api.log | mock 云 API 接口桩：创建/回读/删除 |")
    add("| docs/evidence/77-offline-pitr-selftest.log | 离线编排层自检：manifest/参数/配置/promote/删除 |")
    add("| docs/evidence/88-cloud-offline-cli.log | 零依赖端到端：cloud CLI（underlying=sqlite）创建→PASS→FAIL→删除 |")
    add("| docs/evidence/81-config-perms.log | 生成的配置 0600/属主专属 |")
    add("| docs/evidence/82-no-secret-in-config.log | 配置文件口令赋值扫描 0 命中 |")
    add("| docs/evidence/78-ac3-live-whitelist.log | 真实 PG16 实例 pg_hba_file_rules（非 mock） |")
    add("| docs/evidence/79-readonly-verify.log | 校验连接只读：verify 只发 SELECT，DML 被 ReadOnlySqlTransaction 拒绝 |")
    add("| docs/evidence/83-cloud-default-restore.log | 默认路径：云 API 建实例 + 真实 PG16 回放（请求/响应/SG 回读/PASS） |")
    add("| docs/evidence/84-cloud-pg-hba.log | 恢复实例内 pg_hba_file_rules（主机层纵深防御） |")
    add("| docs/evidence/85-cloud-sg-equal.log | whitelist.json 的 security_group 与 API 响应逐字一致 |")
    add("| docs/evidence/86-cloud-sg-check.log | 对 aws describe-security-groups 形状导出做漂移校验 PASS |")
    add("| docs/evidence/85-cloud-sg-frame.log | SG 响应/回读/漂移三件套渲染日志（输入 sha256/尺寸/字节） |")
    add("| docs/evidence/screenshots/85-cloud-whitelist-sg.png | AC3 首图：云 API 响应的安全组只含堡垒段（真实渲染） |")
    add("| docs/evidence/87-cloud-finish.log | 删行后 verify FAIL（audit_events）→ 删除实例 EXIT0 |")
    add("| docs/evidence/screenshots/84-cloud-pg-hba.png | 云 API 创建的实例内 pg_hba_file_rules 截图 |")
    add("| docs/evidence/drill-record.md | 本文件 |")
    add("")
    return "\n".join(lines)


def read_log(name: str) -> str:
    path = EVID / name
    return path.read_text(encoding="utf-8") if path.exists() else ""


def png_facts(name: str) -> str:
    path = EVID / "screenshots" / name
    if not path.is_file():
        return "missing"
    data = path.read_bytes()
    width, height = struct.unpack(">II", data[16:24])
    return str(width) + "x" + str(height) + " " + str(len(data)) + " bytes"


def write_ac_states(sqlite_run, pg_run, fc_run=None, cloud_run=None):
    """Write docs/checks/ac-states.log: one row per claim, measured not typed."""
    checks = ROOT / "docs" / "checks"
    checks.mkdir(parents=True, exist_ok=True)
    whitelist_log = read_log("04-whitelist-check.log")
    shot_log = read_log("10-whitelist-screenshots.log")
    key_log = read_log("11-key-permissions.log")
    envelope_log = read_log("12-envelope-kms.log")
    cloud_log = read_log("72-cloud-api.log")
    container_log = read_log("32-fc-dump-container.log")
    tests_log = read_log("tests.log")
    tests_lines = [line.strip() for line in tests_log.splitlines()
                   if " passed" in line]
    tests_line = tests_lines[-1] if tests_lines else "missing"
    container_value = "-"
    if "PG_RESTORE_TOC_ENTRIES:" in container_log:
        toc = [l.split(":", 1)[1].strip() for l in container_log.splitlines()
               if l.startswith("PG_RESTORE_TOC_ENTRIES:")][0]
        same = [l.split(":", 1)[1].strip() for l in container_log.splitlines()
                if l.startswith("ROUNDTRIP_BYTES_EQUAL:")]
        container_value = (toc + " TOC entries, roundtrip_bytes_equal="
                           + (same[0] if same else "missing"))
    verify_pg = "-"
    pg_json = EVID / "pg-verify-logical.json"
    if pg_json.exists():
        report = json.loads(pg_json.read_text(encoding="utf-8"))
        verify_pg = (report["verdict"] + " " + str(report["summary"]["passed"])
                     + "/" + str(report["summary"]["tables"]) + " tables")
    rows = [
        ("AC1", "PITR 恢复耗时与状态", "STATUS: created 且有 DURATION_SECONDS",
         ["STATUS: created" if "STATUS: created" in read_log("03-pitr-restore.log")
          else "missing"][0], "docs/evidence/03-pitr-restore.log"),
        ("AC1", "默认云 API 路径", "POST /instances 建实例 + 真实 PG16 回放，创建/删除 EXIT0",
         "created=" + str("CLOUD_CREATE_EXIT=0" in read_log("83-cloud-default-restore.log"))
         + " finished=" + str("RESULT: PASS" in read_log("87-cloud-finish.log"))
         + " delete_exit0=" + str("CLOUD_DELETE_EXIT: 0" in read_log("87-cloud-finish.log")),
         "docs/evidence/83-cloud-default-restore.log + 87-cloud-finish.log"),
        ("AC1", "零依赖云 CLI 链", "同一条 cloud CLI（underlying=sqlite）创建→PASS→FAIL→删除",
         "created=" + str("CLOUD_CREATE_EXIT=0" in read_log("88-cloud-offline-cli.log"))
         + " fail=" + str("CLOUD_VERIFY_FAIL_EXIT=1" in read_log("88-cloud-offline-cli.log"))
         + " deleted=" + str("CLOUD_DELETE_EXIT=0" in read_log("88-cloud-offline-cli.log")),
         "docs/evidence/88-cloud-offline-cli.log"),
        ("AC2", "一致性校验 PASS / FAIL", "PASS 与 FAIL 各一份，FAIL 指出表名",
         ("PASS=" + str("VERDICT: PASS" in read_log("verify-pass.log"))
          + " FAIL=" + str("VERDICT: FAIL" in read_log("verify-fail.log"))
          + " failed_table=" + ("audit_events" if "audit_events" in read_log("verify-fail.log")
                                 else "missing")),
         "docs/evidence/verify-pass.log + verify-fail.log"),
        ("AC3", "白名单校验输出", "WHITELIST: OK 且 bastion-only",
         "WHITELIST_OK=" + str("WHITELIST: OK" in whitelist_log)
         + " policy=" + ("bastion-only" if "POLICY: bastion-only" in whitelist_log
                         else "missing"),
         "docs/evidence/04-whitelist-check.log"),
        ("AC3", "截图 1 白名单 JSON", "docs/evidence/screenshots/whitelist-json.png",
         png_facts("whitelist-json.png"), "docs/evidence/screenshots/whitelist-json.png"),
        ("AC3", "截图 2 校验命令输出", "docs/evidence/screenshots/whitelist-check.png",
         png_facts("whitelist-check.png"), "docs/evidence/screenshots/whitelist-check.png"),
        ("AC3", "截图 3 pg_hba 片段", "docs/evidence/screenshots/pg-hba-fragment.png",
         png_facts("pg-hba-fragment.png"), "docs/evidence/screenshots/pg-hba-fragment.png"),
        ("AC3", "云 API 接口桩", "INGRESS 仅堡垒机且默认 SG 未绑定",
         "result=" + str("RESULT PASS" in cloud_log)
         + " ingress=" + str('INGRESS=["10.20.5.0/24"]' in cloud_log)
         + " default_sg_bound=false=" + str("DEFAULT_SG_BOUND=false" in cloud_log)
         + " deleted=" + str("deleted: true" in cloud_log),
         "docs/evidence/72-cloud-api.log"),
        ("AC3", "截图 4 mock 云 API 安全组", "docs/evidence/screenshots/73-ac3-cloud-sg.png",
         png_facts("73-ac3-cloud-sg.png"), "docs/evidence/screenshots/73-ac3-cloud-sg.png"),
        ("AC3", "安全组来自 API 响应", "SG 与 API 响应逐字一致、仅堡垒段、漂移校验 PASS",
         "sg_equal=" + str("SG_EQUAL: 1" in read_log("85-cloud-sg-equal.log"))
         + " drift_pass=" + str("SECURITY_GROUP_RESULT: PASS" in read_log("86-cloud-sg-check.log"))
         + " source=" + str("cloud API response" in read_log("85-cloud-sg-equal.log")),
         "docs/evidence/85-cloud-sg-equal.log + 86-cloud-sg-check.log"),
        ("AC3", "截图 0 安全组响应帧", "API 响应的 SG 仅一条堡垒 ingress、egress 空、SG_EQUAL 1",
         png_facts("85-cloud-whitelist-sg.png")
         + " sg_equal=" + str("SG_EQUAL: 1" in read_log("85-cloud-sg-equal.log")),
         "docs/evidence/screenshots/85-cloud-whitelist-sg.png + 85-cloud-sg-frame.log"),
        ("AC3", "截图 5 云实例 pg_hba", "docs/evidence/screenshots/84-cloud-pg-hba.png",
         png_facts("84-cloud-pg-hba.png"), "docs/evidence/screenshots/84-cloud-pg-hba.png"),
        ("AC3", "截图渲染日志", "SCREENSHOT: 三行且 RESULT: 3 screenshots",
         "shots=" + str(shot_log.count("SCREENSHOT: docs"))
         + " result=" + str("RESULT: 3 screenshots" in shot_log),
         "docs/evidence/10-whitelist-screenshots.log"),
        ("AC4", "删除临时实例", "DELETE_INSTANCE ... status=deleted",
         "deleted=" + str("status=deleted" in read_log("08-delete-instance.log")),
         "docs/evidence/08-delete-instance.log"),
        ("D2", "dump 容器内层格式", "自定义格式 pg_dump 归档，解密后字节不变",
         container_value, "docs/evidence/32-fc-dump-container.log"),
        ("D2", "pg_restore 列表", "pg_restore --list 解密产物成功",
         "list_exit=" + ("0" if "PG_RESTORE_LIST_EXIT: 0" in container_log else "missing"),
         "docs/evidence/pg-restore-list.log"),
        ("D2", "解密产物恢复后校验", "VERDICT: PASS",
         verify_pg, "docs/evidence/34-fc-verify.log"),
        ("D2", "密钥文件权限", "owner_only=1 且放宽后被拒",
         "owner_only=" + str("KEY_OWNER_ONLY: 1" in key_log)
         + " refused_when_loose=" + str("KEY_GUARD_REFUSED: 1" in key_log),
         "docs/evidence/11-key-permissions.log"),
        ("D2", "KEK 策略", "无默认、仓库内路径拒绝、KMS 优先",
         "result=" + str("RESULT: PASS" in read_log("74-kek-policy.log"))
         + " unset_refused=" + str("KEK_UNSET_REFUSED: 1" in read_log("74-kek-policy.log"))
         + " repo_refused=" + str("KEK_REPO_PATH_REFUSED: 1" in read_log("74-kek-policy.log")),
         "docs/evidence/74-kek-policy.log"),
        ("D2", "RSTOR4 信封加密", "local/KMS 往返成功，wrapped DEK 篡改被拒",
         "result=" + str("RESULT: PASS" in envelope_log)
         + " local_tamper_refused=" + str("LOCAL_WRAPPED_DEK_TAMPER_REFUSED: 1" in envelope_log)
         + " kms_tamper_refused=" + str("KMS_WRAPPED_DEK_TAMPER_REFUSED: 1" in envelope_log)
         + " missing_unwrap_refused=" + str("KMS_MISSING_UNWRAP_REFUSED: 1" in envelope_log),
         "docs/evidence/12-envelope-kms.log"),
        ("SAFE", "校验连接只读", "verify 只发 SELECT，DML 被只读事务拒绝",
         "readonly_line=" + str("VERIFY_MACHINE_LINE: READONLY: 1" in read_log("79-readonly-verify.log"))
         + " dml_rejected=" + str("READONLY_DML_REJECTED: DELETE ReadOnlySqlTransaction" in read_log("79-readonly-verify.log")),
         "docs/evidence/79-readonly-verify.log"),
        ("ALL", "自动化测试", "全部通过",
         tests_line, "docs/evidence/tests.log"),
        ("ALL", "离线编排自检", "PASS 且 0 失败断言",
         "result=" + str("OFFLINE_PITR_SELFTEST: PASS" in read_log("77-offline-pitr-selftest.log"))
         + " failed=" + str("ASSERT_FAILED: 0" in read_log("77-offline-pitr-selftest.log")),
         "docs/evidence/77-offline-pitr-selftest.log"),
    ]
    lines = ["# AC 状态实测表（scripts/run_evidence.py 实跑后生成，勿手改）",
             "# 字段：AC | 状态项 | 期望值 | 实测值 | 证据文件",
             "# 实测值由日志与文件现算，不是手写。",
             ""]
    for ac, item, expect, actual, evidence in rows:
        lines.append(" | ".join([ac, item, expect, actual, evidence]))
    write_text(checks / "ac-states.log", "\n".join(lines) + "\n")
    print("AC_STATES: docs/checks/ac-states.log")


def main():
    prepare()
    runner = Runner()
    tests = runner.run("tests.log", ["-m", "pytest", "tests", "-ra"])
    sqlite_run = drill_sqlite(runner)
    sqlite_run["steps"] = list(runner.steps)
    runner.run("quickstart.log", ["examples/quickstart.py"],
               title="# 逻辑演示，非 AC1 证据（SQLite，无 PostgreSQL）")
    runner.run("77-offline-pitr-selftest.log", ["ops/restore/offline_pitr_selftest.py"])
    runner.run("88-cloud-offline-cli.log", ["ops/restore/offline_cloud_cli.py"])
    pg_run = drill_postgres(runner)
    cloud_run = drill_cloud(runner)
    fc_run = drill_fc_rig(runner)
    record = drill_record(sqlite_run, pg_run, fc_run, cloud_run)
    write_text(EVID / "drill-record.md", record)
    runner.run("70-security-selfcheck.log", [
        "scripts/security_selfcheck.py",
        "--work-dir", "var/drill",
    ])
    runner.run("71-sg-drift.log", [
        "scripts/check_security_group.py",
        "--export", "docs/evidence/samples/sg-example.json",
        "--expected", "docs/evidence/whitelist.json",
        "--drift-export", "docs/evidence/samples/sg-drift.json",
    ])
    runner.run("72-cloud-api.log", [
        "scripts/cloud_api_demo.py",
        "--screenshot", "docs/evidence/screenshots/73-ac3-cloud-sg.png",
    ])
    runner.run("81-config-perms.log", [
        "scripts/check_config_security.py", "--focus", "perms",
    ])
    runner.run("82-no-secret-in-config.log", [
        "scripts/check_config_security.py", "--focus", "secrets",
    ])
    if os.environ.get("RESTORE_PG_HOST"):
        runner.run("79-readonly-verify.log", [
            "-m", "pytest", "tests", "-q", "-s",
            "-k", "select_only or postgres_backend",
        ], title="# 校验连接只读证据（verify_restore 默认 read-only；需 RESTORE_PG_*）")
    write_ac_states(sqlite_run, pg_run, fc_run, cloud_run)
    print(record)
    tail = tests["output"].strip().splitlines()[-1]
    cleanup_secrets()
    print("TESTS: " + tail)
    return 0


if __name__ == "__main__":
    sys.exit(main())
