"""Automated checks for the point-in-time restore drill kit.

Run with:  python -m pytest tests -q
The suite builds its own fictional dataset, so it needs no network, no cloud
account and no pre-existing database.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESTORE = ROOT / "ops" / "restore"
sys.path.insert(0, str(RESTORE))
sys.path.insert(0, str(ROOT / "scripts"))

import delete_instance  # noqa: E402
import logical_restore  # noqa: E402
import make_demo_data  # noqa: E402
import pitr_restore  # noqa: E402
import snapshot_source  # noqa: E402
import verify_restore  # noqa: E402
from rlib import cli, configsec, crypto, dumpfmt, hba, keys  # noqa: E402
from rlib.config import load_settings  # noqa: E402
from rlib.crypto import decrypt_bytes, encrypt_bytes  # noqa: E402
from rlib.errors import (BackendError, InstanceConflict, RestoreError,  # noqa: E402
                         UsageError, WhitelistError, WhitelistGateError)
from rlib.providers import get_provider  # noqa: E402
from rlib.timeutil import TimeParseError, iso_utc, parse_target_time, utc_now  # noqa: E402
from rlib.whitelist import assert_bastion_only  # noqa: E402

DUMP_PASS = "unit-test-passphrase"
BASTION = "10.20.5.0/24"


@pytest.fixture(autouse=True)
def _default_bastion_cidr(monkeypatch):
    """pitr_restore requires --bastion-cidr (or RESTORE_BASTION_CIDR)."""
    monkeypatch.setenv("RESTORE_BASTION_CIDR", BASTION)
    # the product default is the cloud API; the unit suite exercises the
    # offline sqlite provider unless a test asks for another backend explicitly
    monkeypatch.setenv("RESTORE_BACKEND", "sqlite")
    monkeypatch.delenv("RESTORE_CLOUD_UNDERLYING", raising=False)


@pytest.fixture(scope="session", autouse=True)
def _isolated_local_kek(tmp_path_factory):
    """Keep the RSTOR4 local KEK out of the repository's var/ directory."""
    old = os.environ.get("RESTORE_KEK_FILE")
    old_wrap = os.environ.get("RESTORE_KMS_WRAP_CMD")
    old_unwrap = os.environ.get("RESTORE_KMS_UNWRAP_CMD")
    os.environ["RESTORE_KEK_FILE"] = str(tmp_path_factory.mktemp("kek") / "kek.key")
    os.environ.pop("RESTORE_KMS_WRAP_CMD", None)
    os.environ.pop("RESTORE_KMS_UNWRAP_CMD", None)
    yield
    for name, value in (("RESTORE_KEK_FILE", old),
                        ("RESTORE_KMS_WRAP_CMD", old_wrap),
                        ("RESTORE_KMS_UNWRAP_CMD", old_unwrap)):
        if value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = value


def quiet(fn, *args, **kwargs):
    """Call a CLI entry point without letting its report pollute pytest."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        code = fn(*args, **kwargs)
    return code, buffer.getvalue()


@pytest.fixture(scope="session")
def drill(tmp_path_factory):
    """One shared fictional environment: base backup, change log, source."""
    root = tmp_path_factory.mktemp("drill")
    state = root / "state"
    backups = root / "backups"
    now = utc_now().replace(microsecond=0)
    now_text = iso_utc(now)
    quiet(make_demo_data.main, [
        "--env", "test", "--backend", "sqlite", "--now", now_text,
        "--state-dir", str(state), "--backup-dir", str(backups),
        "--emit-dump", "--dump-key", DUMP_PASS,
    ])
    snapshot = root / "snapshot.json"
    quiet(snapshot_source.main, [
        "--instance", "source", "--backend", "sqlite", "--out", str(snapshot),
        "--state-dir", str(state), "--backup-dir", str(backups),
    ])
    return {"root": root, "state": state, "backups": backups,
            "snapshot": snapshot, "now": now_text}


def settings_for(drill, backend="sqlite"):
    return load_settings(backend=backend, env="test",
                         state_dir=drill["state"], backup_dir=drill["backups"])


def provider_for(drill):
    return get_provider(settings_for(drill), "sqlite")


def create_instance(drill, name, *extra):
    out = drill["root"] / ("summary-" + name + ".json")
    code, text = quiet(pitr_restore.main, [
        "--env", "test", "--target-time", drill["now"],
        "--new-instance-name", name,
        "--state-dir", str(drill["state"]),
        "--backup-dir", str(drill["backups"]),
        "--json", str(out),
    ] + list(extra))
    assert code == 0, text
    return json.loads(out.read_text(encoding="utf-8"))


def verify(drill, name, *extra):
    out = drill["root"] / ("report-" + name + ".json")
    md = drill["root"] / ("report-" + name + ".md")
    code, text = quiet(verify_restore.main, [
        "--snapshot", str(drill["snapshot"]), "--instance", name,
        "--state-dir", str(drill["state"]),
        "--backup-dir", str(drill["backups"]),
        "--out-json", str(out), "--out-md", str(md),
    ] + list(extra))
    report = json.loads(out.read_text(encoding="utf-8"))
    return code, report, text


def execute(drill, name, sql):
    provider = provider_for(drill)
    adapter = provider.adapter(name, readonly=False)
    try:
        adapter.exec_script(sql)
    finally:
        adapter.close()


def rows(drill, name, sql):
    provider = provider_for(drill)
    adapter = provider.adapter(name, readonly=True)
    try:
        return adapter.query(sql)
    finally:
        adapter.close()


# -- 1. target time parsing ----------------------------------------------
def test_beijing_target_time_is_converted_to_utc():
    reference = parse_target_time("2026-12-12T04:00:00Z")
    naive = parse_target_time("2026-12-11T20:30:00", now=reference)
    assert iso_utc(naive) == "2026-12-11T12:30:00Z"
    explicit = parse_target_time("2026-12-11T20:30:00+08:00", now=reference)
    assert iso_utc(explicit) == "2026-12-11T12:30:00Z"
    utc_form = parse_target_time("2026-12-11T12:30:00Z", now=reference)
    assert iso_utc(utc_form) == "2026-12-11T12:30:00Z"


def test_target_time_rejects_future_and_expired_points():
    reference = parse_target_time("2026-12-12T04:00:00Z")
    with pytest.raises(TimeParseError):
        parse_target_time("2026-12-13T00:00:00", now=reference)
    with pytest.raises(TimeParseError):
        parse_target_time("2026-11-01T00:00:00", now=reference, retention_days=7)
    with pytest.raises(TimeParseError):
        parse_target_time("yesterday at noon", now=reference)


def test_instance_name_validation():
    assert cli.validate_instance_name("drill-2026-12-11") == "drill-2026-12-11"
    for bad in ("Drill", "-drill", "drill_x", "a", ""):
        with pytest.raises(Exception):
            cli.validate_instance_name(bad)


# -- 2. CLI contract ------------------------------------------------------
def test_pitr_cli_rejects_missing_arguments():
    proc = subprocess.run(
        [sys.executable, str(RESTORE / "pitr_restore.py")],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert proc.returncode == 2
    assert "--env" in proc.stderr and "--target-time" in proc.stderr


def test_pitr_cli_rejects_unknown_env(drill):
    proc = subprocess.run(
        [sys.executable, str(RESTORE / "pitr_restore.py"),
         "--env", "dev", "--target-time", drill["now"],
         "--new-instance-name", "drill-env-bad"],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert proc.returncode == 2


# -- 3. point-in-time create ---------------------------------------------
def test_pitr_creates_new_instance_with_summary(drill):
    summary = create_instance(drill, "drill-created")
    assert summary["status"] == "created"
    assert summary["instance"] == "drill-created"
    assert summary["target_time"]["utc"] == drill["now"]
    assert summary["backend"] == "sqlite"
    assert summary["replay"]["total"] > 40
    assert summary["duration_seconds"] >= 0
    assert "source" not in summary["dsn_masked"]
    assert summary["dsn_masked"].startswith("sqlite:///")
    assert isinstance(summary["whitelist"]["allowed_cidrs"], list)
    instance = drill["state"] / "instances" / "drill-created" / "instance.db"
    assert instance.exists()
    assert (drill["state"] / "instances" / "source" / "instance.db").exists()


def test_pitr_dry_run_creates_nothing(drill):
    out = drill["root"] / "dry.json"
    code, text = quiet(pitr_restore.main, [
        "--env", "test", "--target-time", drill["now"],
        "--new-instance-name", "drill-planned", "--dry-run",
        "--state-dir", str(drill["state"]),
        "--backup-dir", str(drill["backups"]), "--json", str(out),
    ])
    assert code == 0
    summary = json.loads(out.read_text(encoding="utf-8"))
    assert summary["status"] == "planned"
    assert summary["dry_run"] is True
    assert len(summary["planned_steps"]) == 4
    assert not (drill["state"] / "instances" / "drill-planned").exists()


def test_pitr_is_idempotent_and_refuses_reuse(drill):
    create_instance(drill, "drill-once")
    out = drill["root"] / "conflict.json"
    with pytest.raises(InstanceConflict) as caught:
        pitr_restore.main([
            "--env", "test", "--target-time", drill["now"],
            "--new-instance-name", "drill-once",
            "--state-dir", str(drill["state"]),
            "--backup-dir", str(drill["backups"]), "--json", str(out),
        ])
    assert caught.value.exit_code == 3
    proc = subprocess.run(
        [sys.executable, str(RESTORE / "pitr_restore.py"),
         "--env", "test", "--target-time", drill["now"],
         "--new-instance-name", "drill-once",
         "--state-dir", str(drill["state"]),
         "--backup-dir", str(drill["backups"])],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert proc.returncode == 3
    assert "already exists" in proc.stderr


# -- 4. whitelist ---------------------------------------------------------
def test_whitelist_contains_only_the_bastion_subnet(drill):
    summary = create_instance(drill, "drill-net")
    folder = drill["state"] / "instances" / "drill-net"
    artifact = json.loads((folder / "whitelist.json").read_text(encoding="utf-8"))
    assert artifact["allowed_cidrs"] == [BASTION]
    assert artifact["policy"] == "bastion-only"
    text = (folder / "whitelist.txt").read_text(encoding="utf-8")
    assert "allowed_cidrs: " + BASTION in text
    assert "host " in text and BASTION in text
    ingress = artifact["security_group"]["ingress"]
    assert [rule["source"] for rule in ingress] == [BASTION]
    assert summary["whitelist"]["allowed_cidrs"] == [BASTION]
    with pytest.raises(WhitelistError):
        assert_bastion_only(["10.20.5.0/24", "0.0.0.0/0"], [BASTION])
    with pytest.raises(WhitelistError):
        assert_bastion_only([], [BASTION])
    assert assert_bastion_only(["10.20.5.7/32"], [BASTION]) == ["10.20.5.7/32"]


def test_pitr_rejects_a_world_open_bastion_cidr(drill):
    """--bastion-cidr 0.0.0.0/0 is the pre-start gate: exit 3 and nothing created."""
    with pytest.raises(WhitelistGateError) as caught:
        pitr_restore.main([
            "--env", "test", "--target-time", drill["now"],
            "--new-instance-name", "drill-open",
            "--bastion-cidr", "0.0.0.0/0",
            "--state-dir", str(drill["state"]),
            "--backup-dir", str(drill["backups"]),
        ])
    assert caught.value.exit_code == 3
    assert "world route" in caught.value.message
    assert not (drill["state"] / "instances" / "drill-open").exists()
    proc = subprocess.run(
        [sys.executable, str(RESTORE / "pitr_restore.py"),
         "--env", "test", "--target-time", drill["now"],
         "--new-instance-name", "drill-open",
         "--bastion-cidr", "0.0.0.0/0",
         "--state-dir", str(drill["state"]),
         "--backup-dir", str(drill["backups"])],
        capture_output=True, text=True, cwd=str(ROOT),
    )
    assert proc.returncode == 3
    assert "whitelist_gate_refused" in proc.stderr
    assert not (drill["state"] / "instances" / "drill-open").exists()


def test_pitr_requires_a_bastion_cidr(drill, monkeypatch):
    monkeypatch.delenv("RESTORE_BASTION_CIDR", raising=False)
    with pytest.raises(UsageError) as caught:
        pitr_restore.main([
            "--env", "test", "--target-time", drill["now"],
            "--new-instance-name", "drill-nobastion",
            "--state-dir", str(drill["state"]),
            "--backup-dir", str(drill["backups"]),
        ])
    assert caught.value.exit_code == 2
    assert "--bastion-cidr is required" in caught.value.message
    assert not (drill["state"] / "instances" / "drill-nobastion").exists()


def test_generated_pg_hba_has_loopback_and_exactly_one_bastion_host_rule():
    text = hba.render([BASTION])
    host_lines = [line for line in text.splitlines()
                  if line.split() and line.split()[0] == "host"]
    non_loopback = [line for line in host_lines
                    if "127.0.0.1/32" not in line and "::1/128" not in line]
    assert len(host_lines) == 3
    assert len(non_loopback) == 1
    assert BASTION in non_loopback[0]
    assert all("scram-sha-256" in line for line in host_lines)
    assert "hostnossl" not in text and " trust" not in text
    facts = hba.verify_text(text, [BASTION])
    assert facts["host_rules"] == 3
    assert facts["bastion_host_rules"] == 1
    assert facts["loopback_host_rules"] == 2
    assert facts["bastion"] == BASTION
    assert facts["local_rules"] >= 1
    assert facts["world_open"] == 0
    with pytest.raises(WhitelistGateError):
        hba.verify_text("host all all 0.0.0.0/0 scram-sha-256\n", [BASTION])
    with pytest.raises(WhitelistGateError):
        hba.verify_text(text.replace(BASTION, "10.20.6.0/24"), [BASTION])
    with pytest.raises(WhitelistGateError):
        hba.verify_text(text + "host all all 127.0.0.1/32 trust\n", [BASTION])
    with pytest.raises(WhitelistGateError):
        hba.verify_text(text + "hostnossl all all 127.0.0.1/32 scram-sha-256\n", [BASTION])


def test_configsec_refuses_secret_assignments_and_enforces_owner_only(tmp_path):
    path = tmp_path / "postgresql.auto.conf"
    path.write_text("port = 5434\n", encoding="utf-8")
    configsec.enforce(path)
    configsec.assert_owner_only(path)
    assert configsec.scan_secrets(path.read_text(encoding="utf-8")) == []
    path.write_text("port = 5434\npassword = hunter2\n", encoding="utf-8")
    hits = configsec.scan_secrets(path.read_text(encoding="utf-8"))
    assert len(hits) == 1
    with pytest.raises(RestoreError):
        configsec.assert_no_secrets(path)


# -- 5. verification: PASS and each failure class -------------------------
def test_verify_passes_on_an_identical_restore(drill):
    create_instance(drill, "drill-pass")
    code, report, text = verify(drill, "drill-pass")
    assert code == 0
    assert report["verdict"] == "PASS"
    assert report["failed_tables"] == []
    assert report["summary"]["failed"] == 0
    assert report["summary"]["tables"] == 8
    for table in report["tables"]:
        assert set(table["checks"]) == {"row_count", "max_updated_at", "head_hash"}
        assert all(c["status"] == "PASS" for c in table["checks"].values())
    assert "VERDICT: PASS" in text
    assert "FAILED_TABLES: -" in text


def test_verify_fails_and_names_the_table_when_a_row_is_deleted(drill):
    create_instance(drill, "drill-rowcount")
    victim = rows(drill, "drill-rowcount",
                  "SELECT id FROM audit_events WHERE updated_at < (SELECT MAX(updated_at)"
                  " FROM audit_events) ORDER BY id DESC LIMIT 5")[-1][0]
    execute(drill, "drill-rowcount",
            "DELETE FROM audit_events WHERE id = '" + victim + "'")
    code, report, text = verify(drill, "drill-rowcount")
    assert code == 1
    assert report["verdict"] == "FAIL"
    assert report["failed_tables"] == ["audit_events"]
    checks = report["tables"][6]["checks"]
    assert checks["row_count"]["status"] == "FAIL"
    assert checks["max_updated_at"]["status"] == "PASS"
    assert checks["head_hash"]["status"] == "PASS"
    assert "FAILED_TABLES: audit_events" in text
    assert "TABLE audit_events row_count" in text


def test_verify_fails_on_max_updated_at_only(drill):
    create_instance(drill, "drill-timestamp")
    victim = rows(drill, "drill-timestamp",
                  "SELECT id FROM audit_events ORDER BY id")[-2][0]
    execute(drill, "drill-timestamp",
            "UPDATE audit_events SET updated_at = '2027-01-01T00:00:00Z'"
            " WHERE id = '" + victim + "'")
    code, report, text = verify(drill, "drill-timestamp")
    assert code == 1
    assert report["failed_tables"] == ["audit_events"]
    checks = report["tables"][6]["checks"]
    assert checks["row_count"]["status"] == "PASS"
    assert checks["max_updated_at"]["status"] == "FAIL"
    assert checks["head_hash"]["status"] == "PASS"
    assert checks["max_updated_at"]["actual"] == "2027-01-01T00:00:00Z"


def test_verify_fails_on_head_hash_only(drill):
    create_instance(drill, "drill-hash")
    victim = rows(drill, "drill-hash",
                  "SELECT id FROM audit_events ORDER BY id")[0][0]
    execute(drill, "drill-hash",
            "UPDATE audit_events SET actor = 'tampered' WHERE id = '"
            + victim + "'")
    code, report, text = verify(drill, "drill-hash")
    assert code == 1
    assert report["failed_tables"] == ["audit_events"]
    checks = report["tables"][6]["checks"]
    assert checks["row_count"]["status"] == "PASS"
    assert checks["max_updated_at"]["status"] == "PASS"
    assert checks["head_hash"]["status"] == "FAIL"
    assert "head_hash" in text


def test_verify_reports_a_missing_instance_as_backend_error(drill):
    out = drill["root"] / "missing.json"
    with pytest.raises(Exception) as caught:
        quiet(verify_restore.main, [
            "--snapshot", str(drill["snapshot"]), "--instance", "drill-absent",
            "--state-dir", str(drill["state"]),
            "--backup-dir", str(drill["backups"]), "--out-json", str(out),
        ])
    assert getattr(caught.value, "exit_code", None) == 4


# -- 6. deletion ----------------------------------------------------------
def test_delete_command_and_dry_run(drill):
    create_instance(drill, "drill-drop")
    provider = provider_for(drill)
    command = provider.delete_command("drill-drop")
    assert "rm -rf" in command
    assert "instances/drill-drop" in command
    code, text = quiet(delete_instance.main, [
        "--instance", "drill-drop", "--dry-run",
        "--state-dir", str(drill["state"]),
        "--backup-dir", str(drill["backups"]),
    ])
    assert code == 0
    assert "status=planned" in text
    assert "COMMAND: rm -rf" in text
    assert (drill["state"] / "instances" / "drill-drop" / "instance.db").exists()
    code, text = quiet(delete_instance.main, [
        "--instance", "drill-drop",
        "--state-dir", str(drill["state"]),
        "--backup-dir", str(drill["backups"]),
    ])
    assert code == 0
    assert "status=deleted" in text
    assert not (drill["state"] / "instances" / "drill-drop").exists()
    assert provider.delete_command("x") != ""


def test_postgres_delete_command_is_a_drop_database(drill):
    settings = settings_for(drill, "postgres")
    settings.pg["db_prefix"] = "restore_drill_"
    pg = get_provider(settings, "postgres")
    command = pg.delete_command("drill-pg")
    assert "DROP DATABASE IF EXISTS" in command
    assert "WITH (FORCE)" in command
    assert "restore_drill_test_drill_pg" in command


# -- 7. logical restore and encryption ------------------------------------
def test_logical_restore_round_trip(drill):
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key_file = drill["root"] / "dump.key"
    keys.write_key_file(key_file, DUMP_PASS)
    code, text = quiet(logical_restore.main, [
        "--env", "test", "--date", day,
        "--new-instance-name", "drill-logical",
        "--key-file", str(key_file),
        "--state-dir", str(drill["state"]),
        "--backup-dir", str(drill["backups"]),
    ])
    assert code == 0, text
    assert "DUMP_FORMAT: sqlite" in text
    assert "PLAINTEXT_BYTES:" in text
    code, report, _ = verify(drill, "drill-logical")
    assert code == 0
    assert report["verdict"] == "PASS"


class _PlaintextProvider:
    def db_name(self, name):
        return "restore_drill_" + name

    def conn_kwargs(self, dbname):
        return {"host": "127.0.0.1", "port": 5432, "user": "u",
                "password": "p", "dbname": dbname}


def test_logical_restore_streams_to_pg_restore_without_plaintext_file(
        monkeypatch, capsys):
    """No decrypted .dump may ever exist on disk, on success or failure."""
    import types
    repo = Path(__file__).resolve().parents[1]
    tmpdir = repo / "var" / "drill" / "tmp"
    seen = {}

    def fake_run(cmd, **kwargs):
        assert "input" in kwargs, "pg_restore must read the archive from stdin"
        assert not any(str(part).endswith(".dump") for part in cmd)
        assert kwargs["input"] == custom_archive()
        if tmpdir.exists():
            assert not list(tmpdir.rglob("*.dump"))
        seen["input"] = kwargs["input"]
        return types.SimpleNamespace(returncode=0, stderr=b"")

    monkeypatch.setattr(logical_restore.pgbin, "find_tool",
                        lambda name: "pg_restore")
    monkeypatch.setattr(logical_restore.subprocess, "run", fake_run)
    logical_restore.import_custom(_PlaintextProvider(), "drill-plain",
                                  custom_archive())
    out = capsys.readouterr().out
    assert "TEMP_PLAINTEXT_ON_DISK 0" in out
    assert "RESTORE_INPUT: stream(pg_restore stdin)" in out
    assert "TEMP_PLAINTEXT_PATH" not in out
    assert seen["input"] == custom_archive()
    assert not tmpdir.exists() or not any(tmpdir.iterdir())

    def failing_run(cmd, **kwargs):
        assert "input" in kwargs
        return types.SimpleNamespace(returncode=1, stderr=b"boom")

    monkeypatch.setattr(logical_restore.subprocess, "run", failing_run)
    with pytest.raises(BackendError):
        logical_restore.import_custom(_PlaintextProvider(), "drill-plain",
                                      custom_archive())
    assert not tmpdir.exists() or not any(tmpdir.iterdir())


# -- 8. dump container and passphrase handling ---------------------------
def custom_archive(payload: bytes = b"row-bytes" * 8) -> bytes:
    """A minimal byte-exact pg_dump -Fc header, as pg_dump writes it."""
    header = b"PGDMP" + bytes([1, 13, 0, 4, 8, 1, 1, 1, 0, 0, 0])
    return header + payload


def test_custom_archive_header_is_read_without_pg_restore():
    archive = custom_archive()
    assert dumpfmt.detect_format(archive) == "custom"
    info = dumpfmt.describe_custom(archive)
    assert info["format"] == "CUSTOM"
    assert info["archive_version"] == "1.13-0"
    assert info["int_size"] == 4 and info["off_size"] == 8
    assert "pg_dump archive v1.13-0 CUSTOM" in dumpfmt.summary_line(archive)
    assert dumpfmt.detect_format(b"SQLite format 3\x00rest") == "sqlite"
    assert dumpfmt.detect_format(b"INSERT INTO t VALUES (1);") == "sql"
    with pytest.raises(BackendError):
        dumpfmt.describe_custom(b"not-an-archive")


def test_sealed_object_is_recognised_and_round_trips_byte_for_byte():
    archive = custom_archive()
    sealed = encrypt_bytes(archive, DUMP_PASS)
    assert crypto.is_sealed(sealed)
    assert not crypto.is_sealed(archive)
    assert sealed.startswith(b"RSTOR4\n")
    info = crypto.describe_envelope(sealed)
    assert info["key_id"].startswith("local:")
    assert info["wrapped_dek_bytes"] >= 62
    assert info["ciphertext_bytes"] == len(archive) + 16
    assert decrypt_bytes(sealed, DUMP_PASS) == archive


def test_restor3_aes_gcm_known_vector_and_nonce_tag_tamper():
    """RSTOR3 is AES-256-GCM; NIST vector + nonce/tag tamper must fail."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    key = bytes(32)
    nonce = bytes(12)
    plain = bytes(16)
    out = AESGCM(key).encrypt(nonce, plain, None)
    assert out.hex() == ("cea7403d4d606b6e074ec5d3baf39d18"
                         "d0d1c8a799996bf0265b98b5d48ab919")
    blob = encrypt_bytes(b"drill payload", "correct-horse", envelope="RSTOR3")
    assert blob.startswith(b"RSTOR3\n")
    assert decrypt_bytes(blob, "correct-horse") == b"drill payload"
    for offset in (8 + 16, -1):
        tampered = bytearray(blob)
        tampered[offset] ^= 0x01
        with pytest.raises(Exception):
            decrypt_bytes(bytes(tampered), "correct-horse")


def loosen(path) -> None:
    """Grant a second principal read access, the way a careless copy would."""
    if os.name == "nt":
        subprocess.run(["icacls", str(path), "/grant", "*S-1-1-0:R"],
                       capture_output=True, check=False)
    else:
        os.chmod(path, 0o644)


def test_key_file_is_owner_only_and_the_guard_refuses_loose_permissions(tmp_path):
    """0600/single-ACE on create, and read_key_file fails closed when loose."""
    path = tmp_path / "dump.key"
    keys.write_key_file(path, DUMP_PASS)
    report = keys.permissions(path)
    assert report["owner_only"] is True
    assert report.get("owner_sid")
    assert report.get("aces")
    owner_sid = report["owner_sid"]
    assert all(not a["allow"] or a["sid"] == owner_sid for a in report["aces"])
    assert keys.read_key_file(path) == DUMP_PASS
    assert keys.fingerprint(DUMP_PASS).startswith("sha256:")
    assert DUMP_PASS not in report["detail"]
    loosen(path)
    loose = keys.permissions(path)
    assert loose["owner_only"] is False
    assert loose["unexpected"]
    assert any(a["allow"] and a["sid"] != loose["owner_sid"] for a in loose["aces"])
    with pytest.raises(UsageError):
        keys.read_key_file(path)
    keys.discard(path)
    assert not path.exists()


def test_logical_restore_refuses_a_mislabelled_custom_object(drill):
    """A .dump.enc that holds SQLite bytes must not reach pg_restore."""
    # Use a synthetic date: test ordering must not replace the real daily object
    # that test_logical_restore_round_trip restores.
    day = "1999-01-01"
    bucket = drill["backups"] / "bucket" / "test"
    bucket.mkdir(parents=True, exist_ok=True)
    object_path = bucket / ("pg-dump-" + day + ".dump.enc")
    object_path.write_bytes(
        encrypt_bytes(b"SQLite format 3\x00" + b"x" * 32, DUMP_PASS))
    key_file = drill["root"] / "dump.key"
    keys.write_key_file(key_file, DUMP_PASS)
    try:
        with pytest.raises(BackendError):
            quiet(logical_restore.main, [
                "--env", "test", "--date", day,
                "--new-instance-name", "drill-mislabelled",
                "--key-file", str(key_file),
                "--state-dir", str(drill["state"]),
                "--backup-dir", str(drill["backups"]),
            ])
    finally:
        object_path.unlink(missing_ok=True)


def test_wrong_passphrase_cannot_decrypt():
    """A wrong passphrase and a tampered byte must both be refused."""
    blob = encrypt_bytes(b"drill payload", "correct-horse", envelope="RSTOR3")
    assert decrypt_bytes(blob, "correct-horse") == b"drill payload"
    with pytest.raises(Exception):
        decrypt_bytes(blob, "wrong-horse")
    tampered = bytearray(blob)
    tampered[-1] ^= 0xF0
    with pytest.raises(Exception):
        decrypt_bytes(bytes(tampered), "correct-horse")


def test_tampered_dump_is_always_rejected():
    """Tampering must be detected every time, not only when padding breaks.

    Without an authentication tag a flipped ciphertext byte survives the
    padding check roughly one time in 256, so the old assertion was flaky.
    """
    blob = encrypt_bytes(b"drill payload")
    rejected = 0
    for index in range(64):
        tampered = bytearray(blob)
        tampered[-1] ^= (index + 1) & 0xFF
        try:
            decrypt_bytes(bytes(tampered))
        except Exception:
            rejected += 1
    assert rejected == 64


def test_rstor4_header_round_trips_and_wrapped_dek_tamper_fails(tmp_path, monkeypatch):
    """RSTOR4 binds the header as AAD; a flipped wrapped-DEK byte must fail."""
    monkeypatch.setenv("RESTORE_KEK_FILE", str(tmp_path / "kek.key"))
    monkeypatch.delenv("RESTORE_KMS_WRAP_CMD", raising=False)
    monkeypatch.delenv("RESTORE_KMS_UNWRAP_CMD", raising=False)
    blob = encrypt_bytes(b"RSTOR4 payload")
    info = crypto.describe_envelope(blob)
    assert info["magic"] == "RSTOR4"
    assert info["key_id"].startswith("local:")
    assert info["wrapped_dek_bytes"] == 2 + 12 + 32 + 16
    assert decrypt_bytes(blob) == b"RSTOR4 payload"
    offset = len(blob) - info["ciphertext_bytes"] - 12 - info["wrapped_dek_bytes"]
    tampered = bytearray(blob)
    tampered[offset] ^= 0x01
    with pytest.raises(crypto.DecryptError):
        decrypt_bytes(bytes(tampered))


def test_rstor4_kms_envelope_roundtrip_and_tamper(tmp_path, monkeypatch):
    """The operator's KMS command contract: base64 in, base64 out."""
    kms_key = tmp_path / "kms.key"
    script = ROOT / "scripts" / "mock_kms.py"
    wrap = subprocess.list2cmdline([sys.executable, str(script), "wrap",
                                    "--key-file", str(kms_key)])
    unwrap = subprocess.list2cmdline([sys.executable, str(script), "unwrap",
                                      "--key-file", str(kms_key)])
    monkeypatch.setenv("RESTORE_KMS_KEY_ID", "mock-kms")
    monkeypatch.setenv("RESTORE_KMS_WRAP_CMD", wrap)
    monkeypatch.setenv("RESTORE_KMS_UNWRAP_CMD", unwrap)
    blob = encrypt_bytes(b"KMS payload")
    info = crypto.describe_envelope(blob)
    assert info["key_id"] == "mock-kms"
    assert decrypt_bytes(blob) == b"KMS payload"
    offset = len(blob) - info["ciphertext_bytes"] - 12 - info["wrapped_dek_bytes"]
    tampered = bytearray(blob)
    tampered[offset] ^= 0x01
    with pytest.raises(BackendError):
        decrypt_bytes(bytes(tampered))


def test_rstor4_requires_an_explicit_external_kek(tmp_path, monkeypatch):
    """There is no default KEK path: absence must fail before creating a key."""
    monkeypatch.delenv("RESTORE_KEK_FILE", raising=False)
    monkeypatch.delenv("RESTORE_KMS_WRAP_CMD", raising=False)
    monkeypatch.delenv("RESTORE_KMS_UNWRAP_CMD", raising=False)
    with pytest.raises(BackendError, match="no KEK configured"):
        encrypt_bytes(b"payload")
    assert not (Path(ROOT) / "var" / "drill" / "kek.key").exists()


def test_rstor4_rejects_a_kek_inside_the_repository(tmp_path, monkeypatch):
    """RESTORE_KEK_FILE inside the repo is refused even under var/."""
    inside = Path(ROOT) / "var" / "drill" / "must-not-exist.key"
    monkeypatch.setenv("RESTORE_KEK_FILE", str(inside))
    monkeypatch.delenv("RESTORE_KMS_WRAP_CMD", raising=False)
    monkeypatch.delenv("RESTORE_KMS_UNWRAP_CMD", raising=False)
    with pytest.raises(BackendError, match="outside the repository"):
        encrypt_bytes(b"payload")
    assert not inside.exists()


def test_rstor4_external_kek_is_created_owner_only(tmp_path, monkeypatch):
    """An explicit external path is accepted and the key is 0600/owner-only."""
    kek = tmp_path / "kek.key"
    monkeypatch.setenv("RESTORE_KEK_FILE", str(kek))
    monkeypatch.delenv("RESTORE_KMS_WRAP_CMD", raising=False)
    monkeypatch.delenv("RESTORE_KMS_UNWRAP_CMD", raising=False)
    blob = encrypt_bytes(b"payload")
    assert crypto.describe_envelope(blob)["key_id"].startswith("local:")
    assert kek.exists()
    assert keys.permissions(kek)["owner_only"] is True
    if os.name != "nt":
        assert stat.S_IMODE(kek.stat().st_mode) & 0o077 == 0


def test_recovery_config_is_owner_only_and_has_no_credentials(tmp_path):
    """postgresql.auto.conf/recovery.signal are owner-only and contain no DSN."""
    from rlib.providers.local_pg import LocalPgProvider
    settings = load_settings(env="test", backend="postgres")
    provider = LocalPgProvider(settings)
    data = tmp_path / "data"
    data.mkdir()
    archive = tmp_path / "wal archive"
    archive.mkdir()
    provider._write_recovery_config(data, 5544, utc_now(), str(archive))
    auto = data / "postgresql.auto.conf"
    signal = data / "recovery.signal"
    assert keys.permissions(auto)["owner_only"] is True
    assert keys.permissions(signal)["owner_only"] is True
    text = auto.read_text(encoding="utf-8").lower()
    for forbidden in ("password", "pgpassword", "postgresql://", "postgres://"):
        assert forbidden not in text
    if os.name != "nt":
        assert stat.S_IMODE(auto.stat().st_mode) & 0o077 == 0


def test_rstor4_requires_the_kms_unwrap_command(tmp_path, monkeypatch):
    """A KMS-wrapped container must not silently fall back to a local KEK."""
    kms_key = tmp_path / "kms.key"
    script = ROOT / "scripts" / "mock_kms.py"
    wrap = subprocess.list2cmdline([sys.executable, str(script), "wrap",
                                    "--key-file", str(kms_key)])
    monkeypatch.setenv("RESTORE_KMS_KEY_ID", "mock-kms")
    monkeypatch.setenv("RESTORE_KMS_WRAP_CMD", wrap)
    unwrap = subprocess.list2cmdline([sys.executable, str(script), "unwrap",
                                      "--key-file", str(kms_key)])
    monkeypatch.setenv("RESTORE_KMS_UNWRAP_CMD", unwrap)
    blob = encrypt_bytes(b"KMS payload")
    monkeypatch.delenv("RESTORE_KMS_UNWRAP_CMD", raising=False)
    with pytest.raises(BackendError, match="RESTORE_KMS_UNWRAP_CMD"):
        decrypt_bytes(blob)


def test_rstor4_requires_a_complete_kms_command_pair(tmp_path, monkeypatch):
    """Half-configured KMS must fail before writing an unreadable container."""
    kms_key = tmp_path / "kms.key"
    script = ROOT / "scripts" / "mock_kms.py"
    wrap = subprocess.list2cmdline([sys.executable, str(script), "wrap",
                                    "--key-file", str(kms_key)])
    monkeypatch.setenv("RESTORE_KMS_WRAP_CMD", wrap)
    monkeypatch.delenv("RESTORE_KMS_UNWRAP_CMD", raising=False)
    monkeypatch.delenv("RESTORE_KEK_FILE", raising=False)
    with pytest.raises(BackendError, match="only one is set"):
        encrypt_bytes(b"payload")


def test_legacy_dump_container_is_still_readable():
    """Version 1 containers (no tag) must stay decryptable."""
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    salt = b"s" * 16
    iv = b"i" * 16
    key = rlib_crypto_derive("correct-horse", salt)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(b"drill payload") + padder.finalize()
    encryptor = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    body = encryptor.update(padded) + encryptor.finalize()
    legacy = b"RSTOR1\n" + salt + iv + body
    assert decrypt_bytes(legacy, "correct-horse") == b"drill payload"


def test_restor2_container_is_still_readable():
    """Version 2 (CBC + HMAC-SHA256) stays readable after the RSTOR3 switch."""
    from cryptography.hazmat.primitives import padding
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    import hmac as _hmac
    salt = b"s" * 16
    iv = b"i" * 16
    enc_key, mac_key = crypto._split_keys("correct-horse", salt)
    padder = padding.PKCS7(128).padder()
    padded = padder.update(b"drill payload") + padder.finalize()
    encryptor = Cipher(algorithms.AES(enc_key), modes.CBC(iv)).encryptor()
    body = encryptor.update(padded) + encryptor.finalize()
    tag = _hmac.new(mac_key, salt + iv + body, "sha256").digest()
    legacy = b"RSTOR2\n" + salt + iv + body + tag
    assert decrypt_bytes(legacy, "correct-horse") == b"drill payload"


def rlib_crypto_derive(passphrase: str, salt: bytes) -> bytes:
    """PBKDF2 key of a version 1 container (32 bytes, 200000 iterations)."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                     iterations=200000)
    return kdf.derive(passphrase.encode("utf-8"))



# -- 8. optional real PostgreSQL backend ---------------------------------
@pytest.mark.skipif(not os.environ.get("RESTORE_PG_HOST"),
                    reason="RESTORE_PG_HOST is not set")
def test_postgres_backend_end_to_end(tmp_path):
    state = tmp_path / "state"
    backups = tmp_path / "backups"
    now = utc_now().replace(microsecond=0)
    now_text = iso_utc(now)
    name = "pg-drill-" + now.strftime("%H%M%S")
    quiet(make_demo_data.main, [
        "--env", "test", "--now", now_text, "--backend", "postgres", "--reset",
        "--state-dir", str(state), "--backup-dir", str(backups),
    ])
    snapshot = tmp_path / "snapshot.json"
    quiet(snapshot_source.main, [
        "--instance", "source", "--out", str(snapshot),
        "--backend", "postgres",
        "--state-dir", str(state), "--backup-dir", str(backups),
    ])
    summary_path = tmp_path / "summary.json"
    code, text = quiet(pitr_restore.main, [
        "--env", "test", "--target-time", now_text,
        "--new-instance-name", name, "--backend", "postgres",
        "--state-dir", str(state), "--backup-dir", str(backups),
        "--json", str(summary_path),
    ])
    assert code == 0, text
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["backend"] == "postgres"
    assert "***" in summary["dsn_masked"]
    code, text = quiet(verify_restore.main, [
        "--snapshot", str(snapshot), "--instance", name,
        "--backend", "postgres",
        "--state-dir", str(state), "--backup-dir", str(backups),
        "--out-json", str(tmp_path / "report.json"),
    ])
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert report["readonly"] is True
    import psycopg
    settings = load_settings(backend="postgres", env="test",
                             state_dir=state, backup_dir=backups)
    ro_provider = get_provider(settings, "postgres")
    ro_adapter = ro_provider.adapter(name, readonly=True)
    try:
        for sql in (
            "INSERT INTO orgs SELECT * FROM orgs LIMIT 0",
            "UPDATE orgs SET id = id WHERE false",
            "DELETE FROM orgs WHERE false",
        ):
            with pytest.raises(psycopg.errors.ReadOnlySqlTransaction) as caught:
                ro_adapter.execute(sql)
            print("READONLY_DML_REJECTED: " + sql.split()[0]
                  + " " + type(caught.value).__name__)
    finally:
        ro_adapter.close()
    quiet(delete_instance.main, [
        "--instance", name, "--backend", "postgres",
        "--state-dir", str(state), "--backup-dir", str(backups),
    ])
    quiet(delete_instance.main, [
        "--instance", "source", "--backend", "postgres",
        "--state-dir", str(state), "--backup-dir", str(backups),
    ])
    assert code == 0
    assert report["verdict"] == "PASS"

def test_verify_restore_uses_select_only(drill, monkeypatch):
    """verify_restore never issues DML; queries are SELECT/read-only PRAGMA."""
    inner = provider_for(drill)
    executed = []
    real_query = inner.adapter("source", readonly=True).query

    def checked(sql, params=()):
        head = sql.lstrip().split()[0].upper()
        assert head in ("SELECT", "PRAGMA"), sql
        if not str(sql).upper().startswith("PRAGMA"):
            assert " FOR UPDATE" not in str(sql).upper(), sql
        executed.append(sql)
        return real_query(sql, params)

    class SpyAdapter:
        def __init__(self, real):
            self.real = real
            self.name = real.name
            self.param = real.param
            real.query = checked  # every query, including row_count/head_rows

        def query(self, sql, params=()):
            return self.real.query(sql, params)

        def row_count(self, table):
            return self.real.row_count(table)

        def max_value(self, table, column):
            return self.real.max_value(table, column)

        def head_rows(self, table, columns, pk, limit):
            return self.real.head_rows(table, columns, pk, limit)

        def execute(self, *args, **kwargs):
            raise AssertionError("verify_restore issued a write: " + str(args))

        def executemany(self, *args, **kwargs):
            raise AssertionError("verify_restore issued a write")

        def exec_script(self, *args, **kwargs):
            raise AssertionError("verify_restore issued a write")

        def close(self):
            self.real.close()

    class SpyProvider:
        backend = "sqlite"

        def adapter(self, name, *, readonly=True):
            return SpyAdapter(inner.adapter(name, readonly=readonly))

    monkeypatch.setattr(verify_restore, "get_provider",
                        lambda settings, backend: SpyProvider())
    create_instance(drill, "drill-select")
    code, report, _text = verify(drill, "drill-select")
    assert code == 0
    assert report["verdict"] == "PASS"
    assert report["readonly"] is True
    assert "READONLY: 1" in _text
    print("VERIFY_MACHINE_LINE: READONLY: 1")
    print("VERIFY_QUERIES_ALL_SELECT_OR_PRAGMA: " + str(len(executed)))
    assert executed


def test_quickstart_self_contained_sample():
    """examples/quickstart.py runs in a temp dir and prints the fixed contract."""
    script = Path(__file__).resolve().parents[1] / "examples" / "quickstart.py"
    proc = subprocess.run([sys.executable, str(script)], capture_output=True,
                          text=True, encoding="utf-8", timeout=120)
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert lines[0] == (
        "QUICKSTART source_rows=8 snapshot_ok=1 verdict_pass=PASS"
        " verdict_fail=FAIL failed_table=audit_events cleanup=1")


# -- 9. native WAL PITR building blocks ----------------------------------
def test_native_manifest_selects_only_physical_backups(tmp_path):
    """load_manifest(kind='pg_basebackup') ignores logical backups and reports mismatches."""
    from rlib.backup import load_manifest, manifest_kind
    logical = tmp_path / "base-00000000000000Z"
    logical.mkdir()
    (logical / "manifest.json").write_text(json.dumps({
        "base_id": logical.name, "base_time": iso_utc(utc_now()),
        "tables": {}, "kind": "logical",
    }), encoding="utf-8")
    physical = tmp_path / "base-00000000000001Z"
    (physical / "data").mkdir(parents=True)
    (physical / "manifest.json").write_text(json.dumps({
        "base_id": physical.name, "base_time": iso_utc(utc_now()),
        "tables": {}, "kind": "pg_basebackup", "data_dir": "data",
        "source_db": "restore_drill_test_source",
    }), encoding="utf-8")
    manifest = load_manifest(tmp_path, kind="pg_basebackup")
    assert manifest.base_id == physical.name
    assert manifest.kind == "pg_basebackup"
    assert manifest.data_dir == "data"
    assert manifest.source_db == "restore_drill_test_source"
    assert manifest_kind(logical) == "logical"
    with pytest.raises(BackendError):
        load_manifest(tmp_path, base_id=logical.name, kind="pg_basebackup")


def test_offline_pitr_selftest_exercises_the_real_orchestration(tmp_path):
    """The stdlib-only self-test must pass without PostgreSQL or Docker."""
    script = ROOT / "ops" / "restore" / "offline_pitr_selftest.py"
    proc = subprocess.run([sys.executable, str(script)], cwd=str(ROOT),
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=120)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "OFFLINE_PITR_SELFTEST: PASS" in proc.stdout
    assert "ASSERT_FAILED: 0" in proc.stdout
    assert "ASSERT DELETE_COMMAND_PG_CTL: 1" in proc.stdout
    assert "ASSERT RECOVERY_TARGET_TIME_UTC: 1" in proc.stdout


def test_offline_cloud_cli_runs_the_whole_restore_chain(tmp_path):
    """The default cloud CLI path must work with RESTORE_CLOUD_UNDERLYING=sqlite."""
    script = ROOT / "ops" / "restore" / "offline_cloud_cli.py"
    proc = subprocess.run([sys.executable, str(script), "--work", str(tmp_path / "offline")],
                          cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=180)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "CLOUD_UNDERLYING: sqlite-offline" in proc.stdout
    assert "CLOUD_CREATE_EXIT=0" in proc.stdout
    assert "CLOUD_VERIFY_FAIL_EXIT=1" in proc.stdout
    assert "CLOUD_DELETE_EXIT=0" in proc.stdout
    assert "VERDICT: PASS" in proc.stdout
    assert "FAILED_TABLES: audit_events" in proc.stdout
    assert proc.stdout.rstrip().endswith("EXIT=0")


def test_native_recovery_config_is_relative_and_pauses(tmp_path):
    """restore_command is relative to the data dir (ASCII) and pauses."""
    from rlib.providers.local_pg import LocalPgProvider
    settings = load_settings(env="test", backend="postgres")
    provider = LocalPgProvider(settings)
    data = tmp_path / "data"
    data.mkdir()
    archive = tmp_path / "wal archive"
    archive.mkdir()
    target = utc_now()
    provider._write_recovery_config(data, 5544, target, str(archive))
    text = (data / "postgresql.auto.conf").read_text(encoding="utf-8")
    assert "port = 5544" in text
    assert "restore_command = '" in text
    assert "\\\\" in text  # doubled separators survive the config parser
    assert "%f" in text
    assert "recovery_target_time = '" in text
    assert "recovery_target_action = 'pause'" in text
    assert (data / "recovery.signal").exists()
    from rlib.pgcluster import restore_command
    command = restore_command(str(archive), data)
    assert ".." in command
    assert str(archive.resolve()) not in command
    assert command.index("%f") < command.index("pg_wal")


@pytest.mark.skipif(not (os.environ.get("RESTORE_PG_ARCHIVE_DIR")
                        and os.environ.get("RESTORE_PG_BIN_DIR")),
                    reason="native WAL PITR needs a PostgreSQL 16 source: set "
                           "RESTORE_PG_ARCHIVE_DIR and RESTORE_PG_BIN_DIR, then run "
                           "ops/restore/pg_native_drill.py")
def test_native_wal_pitr_drill(tmp_path):
    """Full physical PITR when a live PG16 source and WAL archive are provided."""
    script = ROOT / "ops" / "restore" / "pg_native_drill.py"
    env = dict(os.environ)
    env.setdefault("RESTORE_PG_WORK", str(tmp_path / "native"))
    proc = subprocess.run([sys.executable, str(script)], cwd=str(ROOT), env=env,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=900)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "NATIVE_DRILL: PASS" in proc.stdout
    assert "total=" in proc.stdout

    assert lines[1] == "QUICKSTART_EXIT=0"


def test_quickstart_without_tables_yml_uses_builtin(monkeypatch, tmp_path):
    """The sample must not fail when tables.yml is absent.

    It should use rlib.tables.builtin_tables (the same 8 tables) and require
    only the Python standard library; no PyYAML and no repository config file.
    """
    module = _load_quickstart_module()
    missing = tmp_path / "missing-tables.yml"
    monkeypatch.setattr(module, "DEFAULT_TABLES_FILE", missing)
    # verify_restore imports the same constant; point it at the missing path too.
    monkeypatch.setattr(module.verify_restore, "DEFAULT_TABLES_FILE", missing)
    assert not missing.exists()
    assert module.main() == 0


def _load_quickstart_module():
    """Import examples/quickstart.py as a module so its helpers can be tested."""
    import importlib.util
    path = ROOT / "examples" / "quickstart.py"
    spec = importlib.util.spec_from_file_location("drill_quickstart", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_quickstart_copy_releases_the_file_lock(tmp_path):
    """copy_instance must close its handles.

    sqlite3.connect() used as a context manager only ends the transaction; the
    handle stays open, so on Windows instance.db stays locked and the cleanup
    of the temporary directory fails with PermissionError [WinError 32].
    """
    module = _load_quickstart_module()
    src_db = tmp_path / "source.db"
    dst_db = tmp_path / "restored.db"
    conn = sqlite3.connect(str(src_db))
    conn.execute("CREATE TABLE t(a)")
    conn.commit()
    conn.close()

    module.copy_instance(src_db, dst_db)

    assert dst_db.exists()
    src_db.unlink()  # PermissionError while a handle is still open
    dst_db.unlink()


def test_quickstart_is_repeatable_and_leaves_no_temp_state():
    """Ten consecutive runs must all succeed and clean up after themselves.

    The first version of the sample was flaky: a still open SQLite handle
    kept instance.db locked on Windows, so the cleanup raised PermissionError
    [WinError 32] and the process exited 1 without printing the contract.
    """
    script = Path(__file__).resolve().parents[1] / "examples" / "quickstart.py"
    before = set(Path(tempfile.gettempdir()).glob("quickstart-*"))
    for index in range(10):
        proc = subprocess.run([sys.executable, str(script)], capture_output=True,
                              text=True, encoding="utf-8", timeout=300)
        assert proc.returncode == 0, (index, proc.stdout, proc.stderr)
        assert "QUICKSTART_EXIT=0" in proc.stdout
    after = set(Path(tempfile.gettempdir()).glob("quickstart-*"))
    assert after <= before, "quickstart left temporary directories behind"


def test_sqlite_delete_retries_while_a_handle_is_released(tmp_path):
    """Deleting an instance must survive a handle that closes a moment later."""
    settings = load_settings(backend="sqlite", env="test",
                             state_dir=tmp_path / "state", environ={})
    provider = get_provider(settings, "sqlite")
    provider.create_empty("locked", meta={"kind": "test"})
    db = provider.db_path("locked")
    conn = sqlite3.connect(str(db), check_same_thread=False)
    conn.execute("CREATE TABLE t(a)")
    conn.commit()

    def release():
        time.sleep(0.2)
        conn.close()

    worker = threading.Thread(target=release)
    worker.start()
    provider.delete("locked")
    worker.join()
    assert not provider.exists("locked")

def test_cloud_stub_needs_the_simulated_flag(tmp_path):
    """Without --allow-simulated the stub refuses with BackendError (exit 4)."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        try:
            pitr_restore.main([
                "--env", "test", "--backend", "cloud",
                "--target-time", "2026-12-01T00:00:00+08:00",
                "--new-instance-name", "stub-1",
                "--state-dir", str(tmp_path / "state"),
                "--backup-dir", str(tmp_path / "backups"),
                "--allow-future",
            ])
        except BackendError as exc:
            code = exc.exit_code
        else:
            raise AssertionError("the cloud stub must refuse without --allow-simulated")
    assert code == 4
    assert "STUB_GUARD require_allow_simulated=1 without_flag_exit=4" in buffer.getvalue()


def test_cloud_endpoint_is_accepted_and_recorded(tmp_path):
    """--cloud-endpoint (or RESTORE_CLOUD_ENDPOINT) reaches the stub's API record."""
    settings = load_settings(
        backend="cloud",
        state_dir=tmp_path / "state",
        backup_dir=tmp_path / "backups",
        environ={"RESTORE_CLOUD_ENDPOINT": "https://api.example.invalid"},
    )
    assert settings.cloud_endpoint == "https://api.example.invalid"
    provider = get_provider(settings, "cloud")
    provider._create_backend("stub-2")
    record = json.loads((tmp_path / "state" / "cloud" / "stub-2.json").read_text("utf-8"))
    assert record["request"]["api_endpoint"] == "https://api.example.invalid"
    assert provider.delete_command("stub-2") == (
        "cloud-cli rds delete-db-instance --db-instance-identifier stub-2"
        " --skip-final-snapshot")



def test_default_backend_is_the_cloud_api():
    """The documented default entry point is the managed-service restore API."""
    settings = load_settings(environ={})
    assert settings.backend == "cloud"
    provider = get_provider(settings)
    assert provider.backend == "cloud"
    proc = subprocess.run([sys.executable, "ops/restore/pitr_restore.py", "--help"],
                          cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "cloud (default" in proc.stdout
    assert "--backend local" in proc.stdout
    assert "RESTORE_CLOUD_UNDERLYING=postgres" in proc.stdout


def test_local_backend_is_an_alias_for_the_host_postgres_provider():
    settings = load_settings(backend="local", state_dir="var/restore",
                             backup_dir="backups", environ={})
    provider = get_provider(settings, "local")
    assert provider.backend == "postgres"


def test_cloud_underlying_selects_the_real_postgres_data_plane():
    settings = load_settings(
        backend="cloud", state_dir="var/restore", backup_dir="backups",
        environ={"RESTORE_CLOUD_UNDERLYING": "postgres",
                 "RESTORE_PG_ARCHIVE_DIR": "var/drill/wal"})
    provider = get_provider(settings, "cloud")
    assert provider.underlying is True
    assert provider.manifest_kind() == "pg_basebackup"
    stub = get_provider(load_settings(backend="cloud", environ={}), "cloud")
    assert stub.underlying is False
    assert stub.manifest_kind() == "logical"


def test_cloud_stub_returns_a_bastion_only_security_group(tmp_path):
    settings = load_settings(backend="cloud", env="test",
                             state_dir=tmp_path / "state",
                             backup_dir=tmp_path / "backups", environ={})
    provider = get_provider(settings, "cloud")
    provider._last_cidrs = [BASTION]
    provider._create_backend("stub-sg")
    record = json.loads((tmp_path / "state" / "cloud" / "stub-sg.json").read_text("utf-8"))
    group = record["response"]["security_group"]
    assert group["policy"] == "bastion-only"
    assert group["ingress"] == [{"cidr": BASTION, "proto": "tcp", "port": 5432}]
    assert record["request"]["bastion_cidr"] == [BASTION]
    assert record["response"]["data_plane"] == "none"


def test_cloud_sg_check_requires_the_exact_api_response(tmp_path):
    import cloud_sg_check
    group = {"security_group_name": "sg-cloud-1", "region": "cn-north-test-1",
             "policy": "bastion-only",
             "ingress": [{"cidr": BASTION, "proto": "tcp", "port": 5432}], "egress": []}
    api = tmp_path / "api.json"
    api.write_text(json.dumps({"api": "rds:RestoreDBInstanceToPointInTime",
                               "response": {"security_group": group}}), "utf-8")
    whitelist = tmp_path / "whitelist.json"
    whitelist.write_text(json.dumps({"allowed_cidrs": [BASTION],
                                     "security_group": group,
                                     "security_group_source": "cloud API response (POST /instances)"}),
                         "utf-8")
    export = tmp_path / "sg-export.json"
    code = cloud_sg_check.main(["--api", str(api), "--whitelist", str(whitelist),
                                "--export", str(export)])
    assert code == 0, "the API response and whitelist must agree"
    data = json.loads(export.read_text("utf-8"))
    permission = data["SecurityGroups"][0]["IpPermissions"][0]
    assert permission["FromPort"] == 5432 and permission["ToPort"] == 5432
    assert permission["IpRanges"][0]["CidrIp"] == BASTION
    tampered = json.loads(whitelist.read_text("utf-8"))
    tampered["security_group"]["ingress"][0]["cidr"] = "0.0.0.0/0"
    whitelist.write_text(json.dumps(tampered), "utf-8")
    assert cloud_sg_check.main(["--api", str(api), "--whitelist", str(whitelist),
                                "--export", str(export)]) == 1

def test_native_drill_help_documents_default_dirs_and_fallbacks():
    """--help must expose the work/archive defaults and the explicit logical flag."""
    proc = subprocess.run([sys.executable, "ops/restore/pg_native_drill.py", "--help"],
                          cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "var/drill/native" in proc.stdout
    assert "RESTORE_PG_ARCHIVE_DIR" in proc.stdout
    assert "--allow-logical" in proc.stdout
    assert "{sqlite,postgres,cloud}" in proc.stdout
    assert "--reuse-source" in proc.stdout
    assert "not 5433" in proc.stdout
    assert "auto-whitelist" in proc.stdout


def test_native_source_help_documents_fresh_initdb_and_auto_port():
    """The source bootstrap must advertise initdb + an auto-selected port."""
    proc = subprocess.run([sys.executable, "scripts/pg_native_source.py", "--help"],
                          cwd=str(ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "auto-select" in proc.stdout
    assert "5434" in proc.stdout
    assert "never the common 5433" in proc.stdout


def test_capture_live_whitelist_help_documents_real_pg16_and_outputs():
    """The AC3 live capture must advertise the real instance path and no mock fallback."""
    proc = subprocess.run(
        [sys.executable, "scripts/capture_live_whitelist.py", "--help"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    help_text = " ".join(proc.stdout.split()).replace("- ", "-")
    assert "never a mock image" in help_text
    assert "78-ac3-live-instance.png" in help_text
    assert "--instance" in help_text
    assert "--bastion-cidr" in help_text
    assert "--keep" in help_text


def test_native_drill_refuses_missing_pg_without_silent_fallback(tmp_path):
    """An explicit bad bin dir must exit non-zero, not replay a dump."""
    work = tmp_path / "native"
    proc = subprocess.run(
        [sys.executable, "ops/restore/pg_native_drill.py", "--work", str(work),
         "--bin-dir", str(tmp_path / "no-pg16")],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=60)
    assert proc.returncode == 2, proc.stdout + proc.stderr
    assert "NATIVE_PG_PREFLIGHT: FAIL" in proc.stdout
    assert "QUICKSTART" not in proc.stdout
    assert (work / "wal").is_dir()


def test_drill_break_snapshot_only_changes_expected_not_instance(tmp_path):
    """The negative path edits the expected snapshot because the instance is paused."""
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps({
        "snapshot_version": 1,
        "snapshot_id": "readonly-break",
        "tables": {"audit_events": {"row_count": 1200, "head_hash": "sha256:0"}},
    }), encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "ops/restore/drill_break.py", "--snapshot", str(snapshot),
         "--snapshot-only", "--table", "audit_events", "--mode", "delete-row"],
        cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "SNAPSHOT_MUTATED: 1" in proc.stdout
    assert "ROWS_BEFORE: 1200" in proc.stdout
    assert "ROWS_AFTER: 1199" in proc.stdout
    data = json.loads(snapshot.read_text(encoding="utf-8"))
    assert data["tables"]["audit_events"]["row_count"] == 1199
