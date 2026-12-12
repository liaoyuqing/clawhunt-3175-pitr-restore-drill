"""Provider contract shared by the sqlite, postgres and cloud backends.

Every provider answers the same questions so the shell entry points do not
care which backend is in use:

  * does an instance with this name already exist?
  * create it at a point in time with a bastion-only whitelist
  * hand back an adapter that can be verified
  * delete it, and print the operator command that does the same thing
  * describe it with a masked connection string

Recovery mechanism (stated plainly): the sqlite provider, and the postgres
provider when asked for a logical object, rebuild the instance from the base
backup plus the change log -- a logical replay up to the target instant. A
provider that owns a real recovery path overrides manifest_kind(),
supports_wal_recovery() and _provision(); the postgres provider does that with
pg_basebackup plus WAL replay through recovery_target_time, and the drill
record states the mechanism the provider actually ran.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .. import configsec, keys
from ..backup import load_manifest, require_tables_known
from ..config import Settings
from ..errors import InstanceConflict
from ..replay import materialize
from ..timeutil import iso_beijing, iso_utc
from ..whitelist import assert_bastion_only, build_artifact, render_text


@dataclass
class InstanceRef:
    name: str
    backend: str
    dsn_masked: str
    state_path: str
    created_at: str
    metadata: dict = field(default_factory=dict)


class Provider:
    backend = "base"

    def __init__(self, settings: Settings):
        self.settings = settings

    # -- contract --------------------------------------------------------
    def exists(self, name: str) -> bool:
        raise NotImplementedError

    def adapter(self, name: str, *, readonly: bool = True):
        raise NotImplementedError

    def delete_command(self, name: str) -> str:
        raise NotImplementedError

    def dsn_masked(self, name: str) -> str:
        raise NotImplementedError

    def _create_backend(self, name: str) -> None:
        raise NotImplementedError

    def _delete_backend(self, name: str) -> None:
        raise NotImplementedError

    def supports_wal_recovery(self) -> bool:
        """True only for a provider that replays WAL up to recovery_target_time.

        The bundled providers answer False: they rebuild the instance from the
        base backup plus the change log (a logical replay). A subclass that
        runs pg_basebackup and starts the server with recovery_target_time
        overrides this to True, and the drill record then reports WAL-level
        recovery instead of replay.
        """
        return False

    def manifest_kind(self) -> str:
        """Kind of base backup this provider consumes from the backup dir."""
        return "logical"

    def recovery_mechanism(self, target: datetime) -> str:
        """One line describing how the instance reaches the target instant."""
        return "replay change log up to " + iso_utc(target)

    def _provision(self, name: str, target: datetime, manifest, *, cidrs=None) -> dict:
        """Build the drill instance; returns provider specific stats.

        The default path is the logical replay shared by the bundled providers.
        A provider with a real recovery path overrides this and returns
        {"recovery": {...}} timings instead of {"replay": {...}}.
        """
        self._create_backend(name)
        adapter = self.adapter(name, readonly=False)
        try:
            stats = materialize(adapter, manifest, target)
        finally:
            adapter.close()
        return {"replay": stats}

    # -- point-in-time create --------------------------------------------
    def create(self, name: str, target: datetime, whitelist_cidrs=None,
               *, dry_run: bool = False, tables_cfg=None,
               base_id: str | None = None) -> dict:
        """Provision a point-in-time instance; the source is never touched."""
        started = time.time()
        cidrs = whitelist_cidrs or self.settings.bastion_cidrs
        normalized = assert_bastion_only(cidrs, self.settings.bastion_cidrs)
        manifest = load_manifest(self.settings.backup_dir, base_id,
                                   kind=self.manifest_kind())
        if tables_cfg is not None:
            require_tables_known(manifest, tables_cfg.names())
        self._require_absent(name)

        summary = {
            "operation": "pitr_restore",
            "env": self.settings.env,
            "backend": self.backend,
            "instance": name,
            "target_time": {
                "requested": iso_utc(target),
                "utc": iso_utc(target),
                "beijing": iso_beijing(target),
            },
            "base_backup": manifest.base_id,
            "base_time": manifest.base_time,
            "dry_run": bool(dry_run),
            "dsn_masked": self.dsn_masked(name),
            "whitelist": {"allowed_cidrs": normalized, "policy": "bastion-only",
                          "security_group": "sg-" + name},
        }
        if dry_run:
            summary["status"] = "planned"
            summary["planned_steps"] = [
                "create " + self.backend + " instance " + name,
                "apply base backup " + manifest.base_id,
                self.recovery_mechanism(target),
                "write bastion-only whitelist " + ", ".join(normalized),
            ]
            summary["duration_seconds"] = round(time.time() - started, 3)
            return summary

        stats = self._provision(name, target, manifest, cidrs=normalized)

        meta = {
            "kind": "pitr",
            "env": self.settings.env,
            "backend": self.backend,
            "created_at": iso_utc(datetime.now(timezone.utc)),
            "target_time": iso_utc(target),
            "target_time_beijing": iso_beijing(target),
            "base_backup": manifest.base_id,
            "base_time": manifest.base_time,
            "recovery_mechanism": self.recovery_mechanism(target),
        }
        meta.update(stats)
        self._finalize(name, meta, normalized)
        summary.update({"status": "created",
                        "whitelist_file": str(self._instance_dir(name) / "whitelist.json"),
                        "duration_seconds": round(time.time() - started, 3)})
        summary.update(stats)
        return summary

    # -- empty container (used by the logical restore entry point) --------
    def create_empty(self, name: str, *, meta: dict, whitelist_cidrs=None) -> dict:
        cidrs = whitelist_cidrs or self.settings.bastion_cidrs
        normalized = assert_bastion_only(cidrs, self.settings.bastion_cidrs)
        self._require_absent(name)
        self._create_backend(name)
        payload = dict(meta)
        payload.setdefault("backend", self.backend)
        payload.setdefault("env", self.settings.env)
        payload.setdefault("created_at", iso_utc(datetime.now(timezone.utc)))
        self._finalize(name, payload, normalized)
        return {"instance": name, "backend": self.backend,
                "dsn_masked": self.dsn_masked(name),
                "whitelist": normalized}

    # -- deletion ---------------------------------------------------------
    def delete(self, name: str, *, dry_run: bool = False) -> dict:
        command = self.delete_command(name)
        existed = self.exists(name)
        if dry_run:
            return {"operation": "delete_instance", "instance": name,
                    "backend": self.backend, "existed": existed,
                    "command": command, "dry_run": True, "status": "planned"}
        if existed:
            self._delete_backend(name)
        return {"operation": "delete_instance", "instance": name,
                "backend": self.backend, "existed": existed,
                "command": command, "dry_run": False,
                "status": "deleted" if existed else "absent"}

    def describe(self, name: str) -> dict:
        meta_path = self._instance_dir(name) / "meta.json"
        meta = {}
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        return {"instance": name, "backend": self.backend,
                "exists": self.exists(name), "dsn_masked": self.dsn_masked(name),
                "metadata": meta}

    # -- helpers ---------------------------------------------------------
    def _require_absent(self, name: str) -> None:
        if self.exists(name):
            raise InstanceConflict(
                "temporary instance " + repr(name) + " already exists;"
                " refusing to reuse a drill target",
                details={"instance": name, "backend": self.backend},
            )

    def _instance_dir(self, name: str) -> Path:
        return self.settings.instance_dir(name)

    def _finalize(self, name: str, meta: dict, normalized) -> None:
        artifact = build_artifact(name, normalized, backend=self.backend,
                                  region=self.settings.region)
        applied = meta.get("pg_hba")
        if applied:
            # the file that was actually written before start, plus the rows the
            # running server reported from pg_hba_file_rules
            artifact["pg_hba"] = applied
        folder = self._instance_dir(name)
        folder.mkdir(parents=True, exist_ok=True)
        configsec.enforce(keys.write_private_file(
            folder / "whitelist.json",
            json.dumps(artifact, indent=2, ensure_ascii=False) + "\n"))
        configsec.enforce(keys.write_private_file(
            folder / "whitelist.txt", render_text(artifact)))
        meta = dict(meta)
        meta["instance"] = name
        meta["dsn_masked"] = self.dsn_masked(name)
        meta["delete_command"] = self.delete_command(name)
        meta["whitelist"] = {"allowed_cidrs": artifact["allowed_cidrs"],
                             "policy": artifact["policy"]}
        (folder / "meta.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
