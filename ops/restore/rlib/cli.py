"""Argument plumbing, JSON output and error-to-exit-code mapping."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from .config import Settings, load_settings
from .errors import RestoreError, UsageError
from .timeutil import TimeParseError, iso_beijing, iso_utc

INSTANCE_RE = re.compile(r"^[a-z][a-z0-9][a-z0-9-]{1,38}$")


def validate_instance_name(name: str) -> str:
    text = (name or "").strip()
    if not INSTANCE_RE.match(text):
        raise UsageError(
            "invalid instance name " + repr(name)
            + ": use 3-40 lowercase letters, digits or dashes, starting with a letter",
        )
    return text


def add_settings_args(parser, *, backend_choices, env_choices) -> None:
    parser.add_argument("--backend", choices=list(backend_choices), default=None,
                        help="--backend cloud (default): call the managed-service restore"
                             " API; this checkout ships a control-plane stub with a real"
                             " PG16 data plane when RESTORE_CLOUD_UNDERLYING=postgres."
                             " --backend local: restore directly on this host (postgres"
                             " is an alias of local). sqlite: offline demo, no PostgreSQL.")
    parser.add_argument("--state-dir", default=None,
                        help="where temporary instances live (default var/restore)")
    parser.add_argument("--backup-dir", default=None,
                        help="base backup root (default backups)")
    parser.add_argument("--cloud-endpoint", default=None, metavar="URL",
                        help="cloud control-plane base URL for the cloud backend"
                             " (default RESTORE_CLOUD_ENDPOINT; unused by sqlite/postgres)")


def settings_from(args) -> Settings:
    return load_settings(
        backend=getattr(args, "backend", None),
        env=getattr(args, "env", None),
        state_dir=getattr(args, "state_dir", None),
        backup_dir=getattr(args, "backup_dir", None),
        cloud_endpoint=getattr(args, "cloud_endpoint", None),
    )


def emit(payload: dict, path=None) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=False)
    if path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
    return None


def machine_block(payload: dict, *, title: str, json_path=None) -> list:
    """Human readable lines; every value is also in the JSON document."""
    lines = [title]
    target = payload.get("target_time") or {}
    if target:
        lines.append("TARGET_TIME_UTC: " + str(target.get("utc")))
        lines.append("TARGET_TIME_BEIJING: " + str(target.get("beijing")))
    whitelist = payload.get("whitelist") or {}
    cidrs = whitelist.get("allowed_cidrs") or []
    lines.append("WHITELIST_CIDRS: " + (", ".join(cidrs) if cidrs else "-"))
    if payload.get("dsn_masked"):
        lines.append("DSN_MASKED: " + str(payload["dsn_masked"]))
    if payload.get("duration_seconds") is not None:
        lines.append("DURATION_SECONDS: " + str(payload["duration_seconds"]))
    if payload.get("instance"):
        lines.append("INSTANCE: " + str(payload["instance"]))
    lines.append("STATUS: " + str(payload.get("status", "-")))
    if json_path:
        lines.append("JSON_SUMMARY: " + str(json_path))
    return lines


def run(main_fn) -> int:
    """Execute a CLI body and translate typed errors into exit codes."""
    try:
        return int(main_fn() or 0)
    except TimeParseError as exc:
        payload = {"error": "invalid_target_time", "message": str(exc)}
        sys.stderr.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return 2
    except RestoreError as exc:
        sys.stderr.write(json.dumps(exc.as_dict(), ensure_ascii=False) + "\n")
        sys.stderr.write("ERROR: " + exc.code + ": " + exc.message + "\n")
        return exc.exit_code
