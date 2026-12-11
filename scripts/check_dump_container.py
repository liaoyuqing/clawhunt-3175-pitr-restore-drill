#!/usr/bin/env python3
"""Prove that the RSTOR4/RSTOR3 envelope leaves a pg_dump archive untouched.

The safety question this script answers is a narrow one: when a logical dump
is stored as a pg_dump custom-format archive (-Fc), does the drill restore
that archive, or does it restore something the drill invented?

The answer is checked, not asserted. The script seals a real archive with the
drill passphrase, opens it again, and compares the bytes. It then hands the
decrypted bytes to pg_restore --list exactly as ops/restore/logical_restore.py
does, so the evidence log shows both halves of the claim:

    the ciphertext is produced and consumed by this repository, and the
    plaintext inside it is a genuine pg_dump archive that PostgreSQL accepts.

Nothing re-encodes the payload: encrypt_bytes wraps the archive byte for byte,
decrypt_bytes returns it byte for byte, and pg_restore reads the result.

Usage:
    python scripts/check_dump_container.py \
        --dump docs/evidence/pg-dump-fc.dump --key-file "$USERPROFILE/drill-secrets/dump.key"
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ops" / "restore"))

from rlib import crypto, dumpfmt, keys, pgbin  # noqa: E402
from rlib.errors import BackendError  # noqa: E402


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_dump_container.py",
        description="verify that the RSTOR3 envelope round-trips a pg_dump -Fc archive",
    )
    parser.add_argument("--dump", required=True,
                        help="bucket object (RSTOR3 envelope) or a plaintext pg_dump -Fc archive")
    parser.add_argument("--list-log", default=None,
                        help="write the raw pg_restore --list output to this path")
    parser.add_argument("--key-file", default=None,
        help="passphrase file for legacy RSTOR3 (default RESTORE_DUMP_KEY)")
    parser.add_argument("--envelope", default="RSTOR4", choices=["RSTOR4", "RSTOR3"],
                        help="envelope to seal the verification copy with")
    parser.add_argument("--work-dir", default="var/drill",
                        help="scratch directory for the sealed copy")
    parser.add_argument("--pg-bin", default=None,
                        help="directory holding pg_restore (default RESTORE_PG_BIN or PATH)")
    return parser


def load_passphrase(key_file):
    if key_file:
        return keys.read_key_file(key_file)
    value = os.environ.get("RESTORE_DUMP_KEY", "").strip()
    if not value:
        # RSTOR4 does not use the dump passphrase; only a legacy object does.
        return ""
    return value


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.pg_bin:
        os.environ["RESTORE_PG_BIN"] = args.pg_bin
    dump_path = Path(args.dump)
    if not dump_path.is_file():
        raise BackendError("dump file not found: " + str(dump_path))
    stored = dump_path.read_bytes()
    passphrase = load_passphrase(args.key_file)
    if crypto.is_sealed(stored):
        inner = crypto.decrypt_bytes(stored, passphrase)
        print("OBJECT_FILE: " + args.dump)
        print("OBJECT_BYTES: " + str(len(stored)))
        print("OBJECT_SHA256: " + sha256(stored))
        print("OBJECT_MAGIC: " + stored[:7].decode("ascii").strip())
        if crypto.is_rstor4(stored):
            env_info = crypto.describe_envelope(stored)
            print("OBJECT_KEY_ID: " + env_info["key_id"])
            print("OBJECT_WRAPPED_DEK_BYTES: " + str(env_info["wrapped_dek_bytes"]))
            print("OBJECT_HEADER_BYTES: " + str(env_info["header_bytes"]))
        plaintext = inner
    else:
        plaintext = stored
    if dumpfmt.detect_format(plaintext) != "custom":
        raise BackendError("not a custom-format archive: " + str(dump_path))

    print("DUMP_FILE: " + args.dump)
    print("DUMP_BYTES: " + str(len(plaintext)))
    print("DUMP_SHA256: " + sha256(plaintext))
    print("DUMP_MAGIC: " + plaintext[:5].decode("ascii"))
    print("DUMP_HEADER_HEX: " + " ".join("%02X" % byte for byte in plaintext[:11]))
    info = dumpfmt.describe_custom(plaintext)
    print("DUMP_ARCHIVE: " + dumpfmt.summary_line(plaintext))

    print("KEY_SOURCE: " + keys.source_label(args.key_file)
          + " (" + keys.fingerprint(passphrase) + ")")

    sealed = crypto.encrypt_bytes(plaintext, passphrase, envelope=args.envelope)
    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    sealed_path = work / "dump-container.check.enc"
    # a sealed copy from an earlier run is owner-read-only by design
    keys.discard(sealed_path)
    sealed_path.write_bytes(sealed)
    keys.restrict(sealed_path)
    print("SEALED_FILE: " + str(sealed_path))
    print("SEALED_MAGIC: " + sealed[:7].decode("ascii").strip())
    print("SEALED_BYTES: " + str(len(sealed)))
    print("SEALED_SHA256: " + sha256(sealed))
    if crypto.is_rstor4(sealed):
        env_info = crypto.describe_envelope(sealed)
        print("SEALED_KEY_ID: " + env_info["key_id"])
        print("SEALED_WRAPPED_DEK_BYTES: " + str(env_info["wrapped_dek_bytes"]))
        print("SEALED_HEADER_BYTES: " + str(env_info["header_bytes"]))

    opened = crypto.decrypt_bytes(sealed, passphrase)
    print("DECRYPTED_BYTES: " + str(len(opened)))
    print("DECRYPTED_SHA256: " + sha256(opened))
    same = opened == plaintext
    print("ROUNDTRIP_BYTES_EQUAL: " + ("1" if same else "0"))
    if not same:
        print("RESULT: FAIL the decrypted payload differs from the archive")
        return 1

    try:
        tool = pgbin.find_tool("pg_restore")
    except BackendError as exc:
        print("PG_RESTORE: unavailable -- " + str(exc))
        print("RESULT: container round trip OK; pg_restore not installed here")
        return 0
    print("PG_RESTORE: " + pgbin.version(tool))

    handle = tempfile.NamedTemporaryFile(suffix=".dump", delete=False)
    try:
        handle.write(opened)
        handle.close()
        keys.restrict(handle.name)
        proc = subprocess.run([tool, "--list", handle.name], capture_output=True,
                              text=True, encoding="utf-8", errors="replace",
                              check=False)
        print("PG_RESTORE_LIST_EXIT: " + str(proc.returncode))
        lines = (proc.stdout or "").splitlines()
        if args.list_log:
            log_path = Path(args.list_log)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            log_path.write_text("\n".join([
                "$ pg_restore --list <decrypted payload of " + args.dump + ">",
                "; pg_restore " + pgbin.version(tool),
                "; decrypted sha256 " + sha256(opened),
                "",
                (proc.stdout or "").rstrip("\n"),
                "",
                "EXIT=" + str(proc.returncode),
                ""]), encoding="utf-8")
            print("PG_RESTORE_LIST_LOG: " + str(log_path))
        header = [line for line in lines if line.startswith(";")]
        entries = [line for line in lines if line.strip() and not line.startswith(";")]
        print("PG_RESTORE_TOC_ENTRIES: " + str(len(entries)))
        for line in header[1:]:
            text = line.lstrip("; ").rstrip()
            if text:
                print("PG_RESTORE_HEADER: " + text)
        if proc.returncode != 0:
            print("RESULT: FAIL pg_restore refused the decrypted payload")
            return 1
        print("RESULT: decrypted payload lists " + str(len(entries))
              + " TOC entries as a pg_dump v" + info["archive_version"] + " archive")
        return 0
    finally:
        keys.discard(handle.name)


if __name__ == "__main__":
    sys.exit(main())
