"""Environment driven settings.

Nothing secret is ever read from a file inside the repository: the PostgreSQL
password and every endpoint come from environment variables so that the drill
kit can be checked out on a shared host without leaking credentials.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from .whitelist import DEFAULT_BASTION

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_STATE_DIR = REPO_ROOT / "var" / "restore"
DEFAULT_BACKUP_DIR = REPO_ROOT / "backups"

BACKENDS = ("sqlite", "postgres", "local", "cloud")
ENVS = ("test", "staging", "prod")


@dataclass
class Settings:
    backend: str = "cloud"
    env: str = "test"
    state_dir: Path = DEFAULT_STATE_DIR
    backup_dir: Path = DEFAULT_BACKUP_DIR
    bastion_cidrs: list[str] = field(default_factory=lambda: [DEFAULT_BASTION])
    retention_days: int = 7
    head_rows: int = 1000
    region: str = "cn-north-test-1"
    cloud_endpoint: str = ""
    cloud_underlying: str = ""
    pg: dict = field(default_factory=dict)

    def instance_dir(self, name: str) -> Path:
        return self.state_dir / "instances" / name


def _int(value: str | None, default: int) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


def _cidrs(value: str | None, default: list[str]) -> list[str]:
    if not value:
        return list(default)
    parts = [p.strip() for p in value.replace(";", ",").split(",") if p.strip()]
    return parts or list(default)


def load_settings(*, backend: str | None = None, env: str | None = None,
                  state_dir: str | Path | None = None,
                  backup_dir: str | Path | None = None,
                  cloud_endpoint: str | None = None,
                  environ: dict | None = None) -> Settings:
    """Build settings from the process environment plus explicit overrides."""
    env_vars = environ if environ is not None else os.environ
    settings = Settings(
        backend=(backend or env_vars.get("RESTORE_BACKEND") or "cloud").strip().lower(),
        env=(env or "test").strip().lower(),
        state_dir=Path(state_dir or env_vars.get("RESTORE_STATE_DIR") or DEFAULT_STATE_DIR),
        backup_dir=Path(backup_dir or env_vars.get("RESTORE_BACKUP_DIR") or DEFAULT_BACKUP_DIR),
        bastion_cidrs=_cidrs(env_vars.get("RESTORE_BASTION_CIDRS"), [DEFAULT_BASTION]),
        retention_days=_int(env_vars.get("RESTORE_RETENTION_DAYS"), 7),
        head_rows=_int(env_vars.get("RESTORE_HEAD_ROWS"), 1000),
        region=env_vars.get("RESTORE_REGION") or "cn-north-test-1",
        cloud_endpoint=(cloud_endpoint
                        if cloud_endpoint is not None
                        else env_vars.get("RESTORE_CLOUD_ENDPOINT") or ""),
        cloud_underlying=(env_vars.get("RESTORE_CLOUD_UNDERLYING") or "").strip().lower(),
        pg={
            "host": env_vars.get("RESTORE_PG_HOST", ""),
            "port": _int(env_vars.get("RESTORE_PG_PORT"), 5432),
            "user": env_vars.get("RESTORE_PG_USER", "postgres"),
            "password": env_vars.get("RESTORE_PG_PASSWORD", ""),
            "admin_db": env_vars.get("RESTORE_PG_ADMIN_DB", "postgres"),
            "db_prefix": env_vars.get("RESTORE_PG_DB_PREFIX", "restore_drill_"),
            "archive_dir": env_vars.get("RESTORE_PG_ARCHIVE_DIR", ""),
            "source_db": env_vars.get("RESTORE_PG_SOURCE_DB", ""),
            "bin_dir": env_vars.get("RESTORE_PG_BIN_DIR", ""),
        },
    )
    return settings


def backend_choices() -> str:
    return "|".join(BACKENDS)
