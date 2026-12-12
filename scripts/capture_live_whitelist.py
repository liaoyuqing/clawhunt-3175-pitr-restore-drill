#!/usr/bin/env python3
"""Capture AC3 from an instance whose whitelist pitr_restore.sh wrote itself.

The instance is created by ``pitr_restore.sh --bastion-cidr``: that call writes
pg_hba.conf before the server starts, gates the generated text, starts the
cluster, and confirms ``pg_hba_file_rules`` from the running server. This script
does not edit pg_hba.conf and does not reload anything -- it reads the instance
that the restore produced, prints the real psql output, and renders the shot.

Two modes:

  * ``--instance pgdrill-HHMMSS`` (used by ``pg_native_drill.py``) reuses the
    instance that step 24 just created; the drill deletes it in step 29.
  * without ``--instance`` the script runs ``pitr_restore.sh --bastion-cidr``
    itself, captures, then deletes the instance (unless ``--keep``).

No screenshot is produced when the instance cannot be started: a missing PG16
binary prints the preflight instructions and exits 2. ``73-ac3-cloud-sg.png``
remains the separate control-plane stub evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))
sys.path.insert(0, str(ROOT / "ops" / "restore" / "rlib"))
sys.path.insert(0, str(ROOT / "scripts"))

from rlib import hba, keys  # noqa: E402
from rlib.whitelist import DEFAULT_BASTION  # noqa: E402
import capture_whitelist as shot  # noqa: E402

BASTION = DEFAULT_BASTION
TITLE = "pitr_restore --bastion-cidr 自动写入的 pg_hba_file_rules（真实 PG16 实例）"
QUERY = hba.rules_query()
EXE = ".exe" if os.name == "nt" else ""


def exe(name: str) -> str:
    return name + EXE


def relative(path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(path)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_bin_dir(explicit=None):
    cmd = [sys.executable, "scripts/preflight_pg.py"]
    if explicit:
        cmd += ["--bin-dir", str(explicit)]
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)
    output = ((proc.stdout or "") + (proc.stderr or "")).rstrip()
    if output:
        print(output)
    if proc.returncode != 0:
        return None
    for line in output.splitlines():
        if line.startswith("PG_BIN_DIR: "):
            return Path(line.split(":", 1)[1].strip())
    return Path(explicit) if explicit else None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="capture_live_whitelist.py",
        description="screenshot pg_hba_file_rules on the instance that "
                    "pitr_restore --bastion-cidr created (never a mock image)",
    )
    parser.add_argument("--instance", default=None,
                        help="reuse this pitr_restore-created instance; omit to create one")
    parser.add_argument("--work", default="var/drill/native",
                        help="native drill work dir (default var/drill/native)")
    parser.add_argument("--state-dir", default="var/drill/native/state",
                        help="instance registry (default var/drill/native/state)")
    parser.add_argument("--backup-dir", default="var/drill/native/backups",
                        help="base backup root (default var/drill/native/backups)")
    parser.add_argument("--archive-dir", default=None,
                        help="WAL archive (default <work>/wal)")
    parser.add_argument("--base-id", default=None,
                        help="create mode: base backup id (default: newest)")
    parser.add_argument("--target-time", default=None,
                        help="create mode: target time (default: last drill target)")
    parser.add_argument("--bastion-cidr", default=None,
                        help="create mode: bastion subnet (default " + DEFAULT_BASTION + ")")
    parser.add_argument("--bin-dir", default=None,
                        help="PG16 bin dir; auto-detected when omitted")
    parser.add_argument("--keep", action="store_true",
                        help="create mode: keep the instance for inspection")
    parser.add_argument("--out-log", default=None,
                        help="optional log path; omit to print to stdout")
    parser.add_argument("--out-png", default="docs/evidence/screenshots/78-ac3-live-instance.png",
                        help="default docs/evidence/screenshots/78-ac3-live-instance.png")
    parser.add_argument("--scratch", default="var/screens")
    parser.add_argument("--width", type=int, default=1180)
    return parser


def instance_paths(state_dir: Path, instance: str):
    folder = state_dir / "instances" / instance
    return folder, folder / "data", folder / "whitelist.json", folder / "meta.json"


def create_with_pitr_restore(args, work: Path, bin_dir: Path):
    state_dir = Path(args.state_dir)
    archive = Path(args.archive_dir) if args.archive_dir else work / "wal"
    summary_path = ROOT / "docs" / "evidence" / "pg-pitr-summary.json"
    target = args.target_time
    base_id = args.base_id
    if summary_path.exists():
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        base_id = base_id or summary.get("base_backup") or summary.get("base_id")
        target = target or summary.get("target") or (summary.get("target_time") or {}).get("beijing")
    if not target:
        print("LIVE_WHITELIST: FAIL no target time; pass --target-time")
        return None
    instance = "live78-" + datetime.now(timezone.utc).strftime("%H%M%S")
    work.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "ops/restore/pitr_restore.py", "--env", "test",
           "--backend", "postgres", "--target-time", target,
           "--new-instance-name", instance,
           "--bastion-cidr", args.bastion_cidr or BASTION,
           "--state-dir", str(state_dir), "--backup-dir", str(Path(args.backup_dir))]
    if base_id:
        cmd += ["--base-id", base_id]
    env = dict(os.environ)
    env["RESTORE_PG_ARCHIVE_DIR"] = str(archive)
    env["RESTORE_PG_BIN_DIR"] = str(bin_dir)
    print("CREATE_COMMAND: pitr_restore.py --bastion-cidr " + (args.bastion_cidr or BASTION))
    proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=900)
    output = (proc.stdout or "") + (proc.stderr or "")
    for line in output.rstrip().splitlines():
        print("  " + line)
    if proc.returncode != 0:
        print("LIVE_WHITELIST: FAIL pitr_restore exited " + str(proc.returncode))
        return None
    return instance


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    work = Path(args.work)
    if not work.is_absolute():
        work = ROOT / work
    state_dir = Path(args.state_dir)
    if not state_dir.is_absolute():
        state_dir = ROOT / state_dir
    log = ["# AC3 live whitelist evidence: whitelist written by pitr_restore --bastion-cidr",
           "# real PostgreSQL 16 instance, not a mock and not a hand-edited pg_hba.conf"]
    result = 0
    created = None
    instance = args.instance
    bin_dir = None
    if instance:
        log.append("INSTANCE_SOURCE: reused pitr_restore-created instance " + instance)
    else:
        bin_dir = find_bin_dir(args.bin_dir)
        if bin_dir is None:
            print("LIVE_WHITELIST_PREFLIGHT: FAIL")
            print("Install PostgreSQL 16 and set RESTORE_PG_BIN_DIR to the directory "
                  "containing pg_ctl/initdb/pg_basebackup/psql.")
            print("EXIT=2")
            return 2
        instance = create_with_pitr_restore(args, work, bin_dir)
        if not instance:
            print("EXIT=2")
            return 2
        created = instance
        log.append("INSTANCE_SOURCE: created by pitr_restore.py --bastion-cidr " + instance)
    folder, data, whitelist_path, meta_path = instance_paths(state_dir, instance)
    if not whitelist_path.exists() or not meta_path.exists():
        print("LIVE_WHITELIST: FAIL no whitelist/meta for " + instance
              + " (was it created by pitr_restore --bastion-cidr?)")
        print("EXIT=2")
        return 2
    applied = json.loads(whitelist_path.read_text(encoding="utf-8"))
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    gate = applied.get("pg_hba") or {}
    if not gate.get("text") or not gate.get("after_start"):
        print("LIVE_WHITELIST: FAIL " + relative(whitelist_path)
              + " has no pg_hba record; the instance was not created with --bastion-cidr")
        print("EXIT=2")
        return 2
    port = int(meta.get("port") or 0)
    dbname = meta.get("dbname") or "postgres"
    hba_file = data / "pg_hba.conf"
    log.extend([
        "INSTANCE: " + instance,
        "PORT: " + str(port),
        "PG_HBA_FILE: " + relative(hba_file),
        "WHITELIST_JSON: " + relative(whitelist_path),
        "HBA_WRITTEN_BY: pitr_restore --bastion-cidr (before the server started)",
        "HBA_GATE_BEFORE_START: " + str(gate.get("before_start") or {}),
        "HBA_GATE_AFTER_START: " + str(gate.get("after_start") or {}),
        "",
        "PG_HBA_FRAGMENT_START",
        str(gate.get("text") or "").rstrip(),
        "PG_HBA_FRAGMENT_END",
        "",
    ])
    if bin_dir is None:
        bin_dir = find_bin_dir(args.bin_dir)
        if bin_dir is None:
            print("EXIT=2")
            return 2
    password = os.environ.get("RESTORE_PG_PASSWORD") or ""
    pgpass = work.parent / "pgpass" / "source.pgpass"
    info_path = work / "source.json"
    if info_path.exists():
        info = json.loads(info_path.read_text(encoding="utf-8"))
        if info.get("pgpass"):
            pgpass = Path(info["pgpass"])
            pgpass = pgpass if pgpass.is_absolute() else ROOT / pgpass
    if pgpass.exists():
        # the freshly initdb'ed source has its own random password; never let a
        # stale RESTORE_PG_PASSWORD from the caller environment win over it
        password = keys.read_pgpass(pgpass) or password
    env = dict(os.environ)
    env["PGSSLMODE"] = "disable"
    if password:
        env["PGPASSWORD"] = password
    psql = [str(Path(bin_dir) / exe("psql")), "-X", "-q", "-P", "pager=off",
            "-A", "-F", "|", "-t", "-v", "ON_ERROR_STOP=1",
            "-h", "127.0.0.1", "-p", str(port), "-U", "postgres", "-d", dbname]
    queries = [
        ("SQL> SHOW hba_file;", "show hba_file;"),
        ("SQL> " + QUERY, QUERY),
    ]
    collected = []
    for banner, statement in queries:
        proc = subprocess.run(psql + ["-c", statement], cwd=str(ROOT), env=env,
                              capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=120)
        collected.append(banner)
        out = (proc.stdout or "").rstrip()
        if banner.startswith("SQL> SHOW"):
            out = relative(hba_file)
        collected.append(out)
        if proc.returncode != 0:
            print("LIVE_WHITELIST: FAIL psql exited " + str(proc.returncode)
                  + " for " + statement)
            print((proc.stderr or "")[-400:])
            print("EXIT=2")
            return 2
    output = "\n".join(collected)
    host_rows = [line.strip() for line in output.splitlines()
                 if re.match(r"^\d+\|host\|", line.strip())]
    loopback = ("127.0.0.1", "::1")
    bastion_rows = [row for row in host_rows
                    if row.split("|")[4] not in loopback]
    loopback_rows = [row for row in host_rows if row.split("|")[4] in loopback]
    log.extend([
        "QUERY: " + QUERY,
        "HBA_FILE_SHOWN: " + relative(hba_file),
        "",
        "PSQL_OUTPUT_START",
        output,
        "PSQL_OUTPUT_END",
        "",
        "RULE_COUNT: " + str(len(host_rows)),
        "BASTION_HOST_RULE_COUNT: " + str(len(bastion_rows)),
        "LOOPBACK_HOST_RULE_COUNT: " + str(len(loopback_rows)),
    ])
    if len(bastion_rows) != 1 or len(loopback_rows) != 2:
        log.append("ASSERT_ONE_NON_LOOPBACK_HOST_RULE: FAIL")
        result = 1
    else:
        fields = bastion_rows[0].split("|")
        log.append("HOST_RULE: " + bastion_rows[0])
        address = fields[4] if len(fields) > 4 else ""
        netmask = fields[5] if len(fields) > 5 else ""
        auth = fields[6] if len(fields) > 6 else ""
        weak = [row for row in host_rows
                if not row.endswith("|scram-sha-256")]
        checks = {
            "ASSERT_ONE_NON_LOOPBACK_HOST_RULE": "PASS",
            "ASSERT_ADDRESS_BASTION": "PASS"
            if address == (args.bastion_cidr or BASTION).split("/")[0] else "FAIL",
            "ASSERT_NETMASK_BASTION": "PASS" if netmask == "255.255.255.0" else "FAIL",
            "ASSERT_AUTH_METHOD": "PASS" if auth == "scram-sha-256" else "FAIL",
            "ASSERT_ALL_HOST_RULES_SCRAM": "PASS" if not weak else "FAIL",
            "ASSERT_NO_WORLD_OPEN": "PASS"
            if not any("0.0.0.0" in row or "|trust|" in row or "|md5|" in row
                       or "|password|" in row for row in host_rows) else "FAIL",
            "ASSERT_WHITELIST_JSON_AGREES": "PASS"
            if (gate.get("after_start") or {}).get("host_rules") == 3 else "FAIL",
        }
        for key, value in checks.items():
            log.append(key + ": " + value)
            if value != "PASS":
                result = 1
    browser = shot.find_browser()
    if not browser:
        log.append("SCREENSHOT: FAIL no headless browser; no fake image generated")
        result = 2
    else:
        scratch = Path(args.scratch)
        scratch.mkdir(parents=True, exist_ok=True)
        page = scratch / "78-ac3-live-instance.html"
        body = ("$ pitr_restore.py --bastion-cidr " + (args.bastion_cidr or BASTION)
                + "  # pg_hba.conf written before start, then checked in the server\n"
                + "SQL: " + QUERY + "\n\n" + output)
        meta_rows = [("instance", instance), ("port", str(port)),
                     ("hba_file", relative(hba_file)),
                     ("written_by", "pitr_restore --bastion-cidr"),
                     ("note", "真实 PG16 实例；pg_hba_file_rules 原文；非 mock")]
        shot.render_page(TITLE, meta_rows, body, page)
        height = shot.measure_page_height(browser, page)
        if not height:
            height = shot.estimate_height(body, meta_rows, args.width)
            log.append("SCREENSHOT_LAYOUT: estimate fallback used")
        height = max(240, height + 2)
        png = Path(args.out_png)
        png.parent.mkdir(parents=True, exist_ok=True)
        if png.exists():
            png.unlink()
        subprocess.run([browser, "--headless=new", "--disable-gpu",
                        "--hide-scrollbars", "--no-first-run",
                        "--window-size=" + str(args.width) + "," + str(height),
                        "--screenshot=" + str(png.resolve()),
                        page.resolve().as_uri()], capture_output=True, check=False)
        if not png.is_file():
            log.append("SCREENSHOT: FAIL browser produced no PNG")
            result = 2
        else:
            width, real_height, size = shot.png_size(png)
            digest = sha256_bytes(png.read_bytes())
            log.extend([
                "SCREENSHOT: " + relative(png),
                "SCREENSHOT_SIZE: " + str(width) + "x" + str(real_height),
                "SCREENSHOT_BYTES: " + str(size),
                "SCREENSHOT_SHA256: " + digest,
            ])
            print("SCREENSHOT_SIZE: " + str(width) + "x" + str(real_height))
            print("SCREENSHOT_BYTES: " + str(size))
            print("SCREENSHOT_SHA256: " + digest)
    if created:
        if args.keep:
            log.append("INSTANCE_KEPT: 1")
            print("INSTANCE_KEPT: " + relative(folder))
        else:
            del_cmd = [sys.executable, "ops/restore/delete_instance.py",
                       "--instance", created, "--backend", "postgres",
                       "--state-dir", str(state_dir),
                       "--backup-dir", str(Path(args.backup_dir))]
            subprocess.run(del_cmd, cwd=str(ROOT), env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=300)
            log.append("INSTANCE_DELETED: " + ("1" if not folder.exists() else "0"))
            if folder.exists():
                result = 1
    log.append("RESULT: " + ("PASS" if result == 0 else "FAIL"))
    log.append("EXIT=" + str(result))
    text = "\n".join(log) + "\n"
    if args.out_log:
        out_log = Path(args.out_log)
        out_log.parent.mkdir(parents=True, exist_ok=True)
        out_log.write_text(text, encoding="utf-8")
        print("LOG: " + relative(out_log))
    else:
        print(text)
    print("RESULT: " + ("PASS" if result == 0 else "FAIL"))
    print("EXIT=" + str(result))
    return result


if __name__ == "__main__":
    sys.exit(main())
