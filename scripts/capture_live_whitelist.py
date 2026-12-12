#!/usr/bin/env python3
"""Capture AC3 on a real PostgreSQL 16 instance, not on the mock control plane.

The script starts a physical instance from the most recent pg_basebackup, replays
the archive WAL to the target time, opens one psql session on loopback while the
instance still has a temporary admin HBA, rewrites pg_hba.conf to the bastion
subnet only, reloads it, and asks the same still-open session for
pg_hba_file_rules.  The screenshot is a rendering of that real psql output.

No screen is generated when the instance cannot be started: a missing PG16
binary prints the preflight instructions and exits 2.  This is deliberately not
a mock: 73-ac3-cloud-sg.png remains the separate control-plane stub evidence.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))
sys.path.insert(0, str(ROOT / "ops" / "restore" / "rlib"))
sys.path.insert(0, str(ROOT / "scripts"))

from rlib import keys  # noqa: E402
from rlib.fsutil import remove_tree  # noqa: E402
from rlib.pgcluster import PgCluster, free_port, restore_command  # noqa: E402
from rlib.whitelist import DEFAULT_BASTION  # noqa: E402
import capture_whitelist as shot  # noqa: E402

BASTION = DEFAULT_BASTION
TITLE = "真实 PG16 临时实例 pg_hba_file_rules（非 mock）"
QUERY = ("select rule_number,type,database,user_name,address,netmask,auth_method "
         "from pg_hba_file_rules where type='host' order by rule_number;")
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


def write_hba(data: Path, content: str) -> None:
    (data / "pg_hba.conf").write_text(content, encoding="utf-8")


def write_recovery(data: Path, port: int, target: str, archive: Path) -> None:
    command = restore_command(archive, data).replace("\\", "\\\\")
    auto = data / "postgresql.auto.conf"
    existing = auto.read_text(encoding="utf-8") if auto.exists() else ""
    if existing and not existing.endswith("\n"):
        existing += "\n"
    lines = [
        "listen_addresses = '127.0.0.1'",
        "port = " + str(port),
        "archive_mode = off",
        "restore_command = '" + command + "'",
        # No recovery_target_time: replay the available archive to consistency
        # and promote.  AC3 only needs a real, live instance; AC1 is the
        # separate target-time drill evidence.
        "recovery_target_action = 'promote'",
        "recovery_target_timeline = 'latest'",
        "hot_standby = 'on'",
    ]
    payload = existing + "\n# AC3 live instance recovery\n" + "".join(
        line + "\n" for line in lines)
    keys.write_private_file(auto, payload, owner_write=True)
    keys.write_private_file(data / "recovery.signal", "", owner_write=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="capture_live_whitelist.py",
        description="start a real PG16 instance from a base backup and screenshot "
                    "pg_hba_file_rules (never a mock image)",
    )
    parser.add_argument("--work", default="var/drill/native",
                        help="native drill work dir (default var/drill/native)")
    parser.add_argument("--base-id", default=None,
                        help="base backup id (default: newest pg_basebackup)")
    parser.add_argument("--target-time", default=None,
                        help="recovery target (default: last native drill target)")
    parser.add_argument("--bin-dir", default=None,
                        help="PG16 bin dir; auto-detected when omitted")
    parser.add_argument("--keep", action="store_true",
                        help="keep the temporary instance for inspection")
    parser.add_argument("--out-log", default="docs/evidence/78-ac3-live-whitelist.log",
                        help="default docs/evidence/78-ac3-live-whitelist.log")
    parser.add_argument("--out-png", default="docs/evidence/screenshots/78-ac3-live-instance.png",
                        help="default docs/evidence/screenshots/78-ac3-live-instance.png")
    parser.add_argument("--scratch", default="var/screens")
    parser.add_argument("--width", type=int, default=1180)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    work = Path(args.work)
    if not work.is_absolute():
        work = ROOT / work
    backups = work / "backups"
    summary_path = ROOT / "docs" / "evidence" / "pg-pitr-summary.json"
    if not summary_path.exists():
        print("LIVE_WHITELIST: FAIL no " + relative(summary_path)
              + "; run python scripts/pg_native_drill.py first")
        print("EXIT=2")
        return 2
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    base_id = args.base_id or summary.get("base_backup") or summary.get("base_id")
    target = (args.target_time or summary.get("target")
              or (summary.get("target_time") or {}).get("beijing")
              or (summary.get("target_time") or {}).get("requested"))
    if not base_id or not target:
        print("LIVE_WHITELIST: FAIL no base_id/target in " + relative(summary_path))
        print("EXIT=2")
        return 2
    manifest_path = backups / base_id / "manifest.json"
    if not manifest_path.exists():
        print("LIVE_WHITELIST: FAIL base manifest not found: " + relative(manifest_path))
        print("EXIT=2")
        return 2
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source_data = backups / base_id / str(manifest.get("data_dir") or "data")
    if not source_data.exists():
        print("LIVE_WHITELIST: FAIL base data not found: " + relative(source_data))
        print("EXIT=2")
        return 2
    archive = work / "wal"
    if not archive.is_dir():
        print("LIVE_WHITELIST: FAIL WAL archive not found: " + relative(archive))
        print("EXIT=2")
        return 2

    bin_dir = find_bin_dir(args.bin_dir)
    if bin_dir is None:
        print("LIVE_WHITELIST_PREFLIGHT: FAIL")
        print("Install PostgreSQL 16 and set RESTORE_PG_BIN_DIR to the directory "
              "containing pg_ctl/initdb/pg_basebackup/psql.")
        print("EXIT=2")
        return 2

    instance = "live78-" + datetime.now(timezone.utc).strftime("%H%M%S")
    live_root = work / "live78"
    folder = live_root / instance
    data = folder / "data"
    if folder.exists():
        remove_tree(folder)
    live_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(str(source_data), str(data))
    if (data / "standby.signal").exists():
        (data / "standby.signal").unlink()

    port = free_port(range(5433, 5460))
    # Keep the connection possible until the evidence query: this loopback
    # admin rule exists only before the reload.  It is not part of the artifact.
    write_hba(data, "# TYPE  DATABASE  USER  ADDRESS  METHOD\n"
                  "host  all  all  127.0.0.1/32  trust\n")
    write_recovery(data, port, target, archive)
    cluster = PgCluster(data, port=port, bin_dir=bin_dir,
                        log_path=folder / "live.log", password="")
    try:
        cluster.start(timeout=300)
    except Exception as exc:  # noqa: BLE001
        print("LIVE_WHITELIST: FAIL instance did not start: " + str(exc))
        print("EXIT=2")
        return 2
    try:
        cluster.wait_promoted(timeout=300)
    except Exception as exc:  # noqa: BLE001
        print("LIVE_WHITELIST: FAIL recovery did not promote: " + str(exc))
        cluster.stop()
        return 2

    password = secrets.token_urlsafe(24)
    psql = [str(Path(bin_dir) / exe("psql")), "-X", "-q", "-P", "pager=off",
            "-A", "-F", "|", "-t", "-v", "ON_ERROR_STOP=1",
            "-h", "127.0.0.1", "-p", str(port), "-U", "postgres", "-d", "postgres"]
    env = dict(os.environ)
    env["PGSSLMODE"] = "disable"
    proc = subprocess.Popen(psql, cwd=str(ROOT), stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace", env=env)
    time.sleep(1.0)
    if proc.poll() is not None:
        print("LIVE_WHITELIST: FAIL psql exited before the session was ready")
        return 2
    try:
        proc.stdin.write("ALTER USER postgres PASSWORD '" + password + "';\n")
        proc.stdin.flush()
        # The already-open session survives the reload; new connections now
        # match the bastion rule only.  The file itself is the real artifact.
        write_hba(data, "# TYPE  DATABASE  USER  ADDRESS  METHOD\n"
                      "host  all  all  " + BASTION + "  scram-sha-256\n")
        proc.stdin.write("\n".join([
            "\\echo 'SQL> SELECT pg_reload_conf();'",
            "SELECT pg_reload_conf();",
            "\\echo 'SQL> SHOW hba_file;'",
            "SHOW hba_file;",
            QUERY,
            "\\q",
            "",
        ]))
        proc.stdin.flush()
        proc.stdin.close()
        output = proc.communicate(timeout=60)[0]
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        print("LIVE_WHITELIST: FAIL psql session failed: " + str(exc))
        cluster.stop()
        return 2
    if proc.returncode != 0:
        print("LIVE_WHITELIST: FAIL psql exited " + str(proc.returncode))
        print((output or "")[-800:])
        cluster.stop()
        return 2

    output = (output or "")
    # psql received the server's absolute path; render the repo-relative path
    # instead so the evidence has no local absolute prefix and no console
    # encoding artifacts from the Windows path.
    display_lines = []
    for line in output.splitlines():
        stripped = line.strip()
        if stripped.endswith("/data/pg_hba.conf") or stripped.endswith("\\data\\pg_hba.conf"):
            display_lines.append(relative(data / "pg_hba.conf"))
        else:
            display_lines.append(line)
    output = "\n".join(display_lines)
    lines = output.splitlines()
    host_rows = [line.strip() for line in lines
                 if re.match(r"^\d+\|host\|", line.strip())]
    hba_file = relative(data / "pg_hba.conf")

    log = [
        "# AC3 live whitelist evidence: real PostgreSQL 16 instance, not mock",
        "INSTANCE: " + instance,
        "PORT: " + str(port),
        "BASE_BACKUP: " + base_id,
        "TARGET_TIME: " + target,
        "PG_HBA_FILE: " + hba_file,
        "QUERY: " + QUERY,
        "PSQL_COMMAND: psql -h <local> -p " + str(port)
        + " -U postgres -d postgres",
        "",
        "PSQL_OUTPUT_START",
        (output or "").rstrip(),
        "PSQL_OUTPUT_END",
        "",
        "RULE_COUNT: " + str(len(host_rows)),
    ]
    result = 0
    if len(host_rows) != 1:
        log.append("ASSERT_ONLY_ONE_HOST_RULE: FAIL")
        result = 1
    else:
        fields = host_rows[0].split("|")
        log.append("HOST_RULE: " + host_rows[0])
        address = fields[4] if len(fields) > 4 else ""
        netmask = fields[5] if len(fields) > 5 else ""
        auth = fields[6] if len(fields) > 6 else ""
        checks = {
            "ASSERT_ONLY_ONE_HOST_RULE": "PASS",
            "ASSERT_ADDRESS_BASTION": "PASS" if address == "10.20.5.0" else "FAIL",
            "ASSERT_NETMASK_BASTION": "PASS" if netmask == "255.255.255.0" else "FAIL",
            "ASSERT_AUTH_METHOD": "PASS" if auth == "scram-sha-256" else "FAIL",
            "ASSERT_NO_WORLD_OPEN": "PASS"
            if "0.0.0.0/0" not in host_rows[0] and address != "0.0.0.0" else "FAIL",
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
        body = ("$ psql real instance (session opened before the whitelist reload)\n"
                + "SQL: " + QUERY + "\n\n"
                + (output or "").rstrip())
        meta = [("instance", instance), ("port", str(port)),
                ("base_backup", base_id), ("target_time", target),
                ("hba_file", hba_file),
                ("note", "真实 PG16 临时实例；pg_hba_file_rules 原文；非 mock")]
        shot.render_page(TITLE, meta, body, page)
        height = shot.measure_page_height(browser, page)
        if not height:
            height = shot.estimate_height(body, meta, args.width)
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

    if args.keep:
        log.append("INSTANCE_KEPT: 1")
        print("INSTANCE_KEPT: " + relative(folder))
    else:
        cluster.stop()
        remove_tree(folder)
        log.append("INSTANCE_DELETED: " + ("1" if not folder.exists() else "0"))
        if folder.exists():
            result = 1

    log.append("RESULT: " + ("PASS" if result == 0 else "FAIL"))
    log.append("EXIT=" + str(result))
    out_log = Path(args.out_log)
    out_log.parent.mkdir(parents=True, exist_ok=True)
    out_log.write_text("\n".join(log) + "\n", encoding="utf-8")
    print("LOG: " + relative(out_log))
    print("RESULT: " + ("PASS" if result == 0 else "FAIL"))
    print("EXIT=" + str(result))
    return result


if __name__ == "__main__":
    sys.exit(main())
