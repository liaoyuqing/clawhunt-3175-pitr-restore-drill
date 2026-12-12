#!/usr/bin/env python3
"""Restore a logical dump from the backups bucket into a new instance.

Flow: locate the dated object, decrypt it, import it into a fresh temporary
instance, and record the digest of the object so the drill record can prove
which artefact was used.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from rlib import cli, dumpfmt, keys, pgbin  # noqa: E402
from rlib.config import BACKENDS, ENVS  # noqa: E402
from rlib import crypto  # noqa: E402
from rlib.crypto import decrypt_bytes  # noqa: E402
from rlib.errors import BackendError, UsageError  # noqa: E402
from rlib.providers import get_provider  # noqa: E402

CANDIDATES = (
    ("{env}/pg-dump-{day}.dump.enc", "custom"),
    ("{env}/pg-dump-{day}.sql.enc", "sql"),
    ("{env}/logical-{day}.sqlite.enc", "sqlite"),
)

ROOT = Path(__file__).resolve().parents[2]
TEMP_PLAINTEXT_DIR = ROOT / "var" / "drill" / "tmp"


def plaintext_dir() -> Path:
    """The only place a decrypted dump may touch disk: var/drill/tmp.

    var/ is gitignored and the directory is owner-only, so the decrypted
    plaintext never lands in the repository, a system temp dir shared with
    other users, or a path tracked by git.
    """
    keys.restrict_dir(TEMP_PLAINTEXT_DIR)
    return TEMP_PLAINTEXT_DIR


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="logical_restore.sh",
        description="decrypt a dated logical dump and restore it into a new instance",
    )
    parser.add_argument("--env", required=True, choices=list(ENVS))
    parser.add_argument("--date", required=True, help="YYYY-MM-DD of the dump object")
    parser.add_argument("--new-instance-name", required=True)
    parser.add_argument("--bucket-dir", default=None,
                        help="local mirror of the backup bucket (default backups/bucket)")
    parser.add_argument("--key-file", default=None,
                        help="file holding the dump passphrase (default RESTORE_DUMP_KEY)")
    parser.add_argument("--json", dest="json_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-simulated", action="store_true")
    cli.add_settings_args(parser, backend_choices=BACKENDS, env_choices=ENVS)
    return parser


def resolve_passphrase(key_file: str | None) -> str:
    if key_file:
        # reads through keys.read_key_file so a key file that is readable by
        # anyone but its owner is refused instead of silently trusted
        return keys.read_key_file(key_file)
    value = os.environ.get("RESTORE_DUMP_KEY", "").strip()
    if not value:
        raise UsageError("no dump passphrase: pass --key-file or set RESTORE_DUMP_KEY")
    return value


def locate_object(settings, bucket_dir, day: str) -> tuple:
    root = Path(bucket_dir) if bucket_dir else settings.backup_dir / "bucket"
    for pattern, fmt in CANDIDATES:
        candidate = root / pattern.replace("{env}", settings.env).replace("{day}", day)
        if candidate.exists():
            return candidate, fmt
    raise UsageError(
        "no dump object for " + day + " under " + str(root / settings.env)
    )


def import_sqlite(provider, name: str, payload: bytes) -> None:
    target = provider.db_path(name)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)


def import_sql(provider, name: str, payload: bytes) -> None:
    text = payload.decode("utf-8")
    adapter = provider.adapter(name, readonly=False)
    try:
        adapter.exec_script(text)
    finally:
        adapter.close()


def import_custom(provider, name: str, payload: bytes) -> None:
    # The decrypted payload is a real pg_dump -Fc archive: it is written out
    # byte for byte and handed to pg_restore, never re-encoded.
    pg_restore = pgbin.find_tool("pg_restore")
    pg = provider.conn_kwargs(provider.db_name(name))
    folder = plaintext_dir()
    handle = tempfile.NamedTemporaryFile(
        suffix=".dump", dir=str(folder), delete=False)
    temp_path = handle.name
    try:
        with handle:
            handle.write(payload)
        keys.restrict(temp_path)
        print("TEMP_PLAINTEXT_PATH: " + str(Path(temp_path).relative_to(ROOT)))
        env = dict(os.environ)
        env["PGPASSWORD"] = pg["password"]
        cmd = [pg_restore, "--no-owner", "--exit-on-error",
               "-h", pg["host"], "-p", str(pg["port"]), "-U", pg["user"],
               "-d", pg["dbname"], temp_path]
        proc = subprocess.run(cmd, capture_output=True, env=env, check=False)
        if proc.returncode != 0:
            raise BackendError("pg_restore failed: "
                               + proc.stderr.decode("utf-8", "replace")[:300])
    finally:
        # Covers success, pg_restore failure, a formatting error and Ctrl-C.
        keys.discard(temp_path)
        if os.path.exists(temp_path):
            print("TEMP_PLAINTEXT_AFTER_EXIT 1")
            raise BackendError(
                "decrypted dump plaintext still exists after restore: "
                + str(temp_path))
        print("TEMP_PLAINTEXT_AFTER_EXIT 0")


def describe_payload(fmt: str, payload: bytes) -> dict:
    """Prove the decrypted bytes are what the object name claims."""
    detected = dumpfmt.detect_format(payload)
    info = {"detected": detected, "declared": fmt,
            "plaintext_sha256": hashlib.sha256(payload).hexdigest()}
    if detected == "custom":
        info.update(dumpfmt.describe_custom(payload))
    if detected != fmt:
        raise BackendError(
            "dump object is a " + detected + " payload but its name says "
            + fmt + "; rename the object or fix the backup job")
    return info


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        datetime.strptime(args.date, "%Y-%m-%d")
    except ValueError as exc:
        raise UsageError("--date must be YYYY-MM-DD") from exc
    name = cli.validate_instance_name(args.new_instance_name)
    settings = cli.settings_from(args)
    if settings.backend == "cloud" and not args.allow_simulated:
        raise UsageError("the cloud backend is an interface stub; pass --allow-simulated")
    objective, fmt = locate_object(settings, args.bucket_dir, args.date)
    blob = objective.read_bytes()
    started = datetime.now(timezone.utc)
    summary = {
        "operation": "logical_restore",
        "env": settings.env,
        "backend": settings.backend,
        "instance": name,
        "dump_object": str(objective),
        "dump_format": fmt,
        "object_bytes": len(blob),
        "object_sha256": hashlib.sha256(blob).hexdigest(),
        "dry_run": bool(args.dry_run),
    }
    if args.dry_run:
        summary["status"] = "planned"
        cli.emit(summary, args.json_path)
        for line in cli.machine_block(summary, title="LOGICAL_RESTORE",
                                      json_path=args.json_path):
            print(line)
        return 0

    # RSTOR4 carries its own random DEK and needs a KEK/KMS, not the dump
    # passphrase. Only legacy RSTOR3/RSTOR2/RSTOR1/Salted__ objects use the
    # key file, so a clean machine can restore an RSTOR4 dump without one.
    if crypto.is_rstor4(blob):
        payload = decrypt_bytes(blob)
        key_source = "envelope:RSTOR4 (local KEK or KMS command)"
        key_fingerprint = "not-applicable"
    else:
        passphrase = resolve_passphrase(args.key_file)
        payload = decrypt_bytes(blob, passphrase)
        key_source = keys.source_label(args.key_file)
        key_fingerprint = keys.fingerprint(passphrase)
    detail = describe_payload(fmt, payload)
    provider = get_provider(settings, settings.backend)
    provider.create_empty(name, meta={
        "kind": "logical",
        "dump_object": str(objective),
        "dump_sha256": summary["object_sha256"],
    })
    if fmt == "sqlite":
        import_sqlite(provider, name, payload)
    elif fmt == "sql":
        import_sql(provider, name, payload)
    else:
        import_custom(provider, name, payload)

    summary.update({
        "status": "restored",
        "plaintext_bytes": len(payload),
        "plaintext_sha256": hashlib.sha256(payload).hexdigest(),
        "plaintext_detected_format": detail["detected"],
        "archive": detail if fmt == "custom" else None,
        "key_source": key_source,
        "key_fingerprint": key_fingerprint,
        "duration_seconds": round((datetime.now(timezone.utc) - started).total_seconds(), 3),
        "whitelist": {"allowed_cidrs": provider.settings.bastion_cidrs,
                      "policy": "bastion-only"},
        "dsn_masked": provider.dsn_masked(name),
        "target_time": {"utc": "-", "beijing": "-"},
    })
    cli.emit(summary, args.json_path)
    print("LOGICAL_RESTORE instance=" + name
          + " backend=" + settings.backend
          + " status=restored")
    print("DUMP_OBJECT: " + str(objective))
    print("DUMP_FORMAT: " + fmt)
    print("OBJECT_BYTES: " + str(len(blob)))
    print("OBJECT_SHA256: " + summary["object_sha256"])
    print("PLAINTEXT_BYTES: " + str(len(payload)))
    print("PLAINTEXT_SHA256: " + summary["plaintext_sha256"])
    if fmt == "custom":
        print("DUMP_ARCHIVE: " + dumpfmt.summary_line(payload))
        print("PG_RESTORE: " + pgbin.version(pgbin.find_tool("pg_restore")))
        print("KEY_SOURCE: " + key_source + " (" + key_fingerprint + ")")
    print("WHITELIST_CIDRS: " + ", ".join(provider.settings.bastion_cidrs))
    print("DSN_MASKED: " + provider.dsn_masked(name))
    if args.json_path:
        print("JSON_SUMMARY: " + str(args.json_path))
    return 0


if __name__ == "__main__":
    sys.exit(cli.run(lambda: main()))
