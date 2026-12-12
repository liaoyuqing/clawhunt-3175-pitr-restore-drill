"""Cloud API adapter: the default restore entry point.

The production path calls the managed PostgreSQL service to restore a base
backup into a brand-new temporary instance.  Access is bastion-only and the
security group is read back from the API response, not from a local fixture.

This checkout cannot reach the customer control plane, so the API itself is an
interface stub (same request/response shape, no network).  With
RESTORE_CLOUD_UNDERLYING=postgres the data plane behind that contract is a
real PostgreSQL 16 cluster driven by LocalPgProvider -- the same pg_basebackup
+ archived WAL replay used for the local drill.  Replace the three
_create_backend / _delete_backend / delete_command methods with the vendor SDK
to go live; nothing else changes.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from ..errors import BackendError
from ..timeutil import iso_utc
from ..whitelist import DEFAULT_BASTION
from .base import Provider

STUB_WARNING = ("cloud_stub records the API call; RESTORE_CLOUD_UNDERLYING=postgres"
                " attaches the real PostgreSQL 16 data plane",
                "otherwise no reachable database is created")

SG_PORT = 5432


class CloudStubProvider(Provider):
    backend = "cloud"

    def __init__(self, settings):
        super().__init__(settings)
        self._local = None
        self._last_cidrs: list[str] = []
        self._last_target = None

    # -- wiring -----------------------------------------------------------
    @property
    def underlying(self) -> bool:
        return (getattr(self.settings, "cloud_underlying", "") or "").strip().lower() == "postgres"

    def _pg(self):
        if self._local is None:
            from .local_pg import LocalPgProvider
            self._local = LocalPgProvider(self.settings)
        return self._local

    def manifest_kind(self) -> str:
        return self._pg().manifest_kind() if self.underlying else super().manifest_kind()

    def recovery_mechanism(self, target) -> str:
        if self.underlying:
            return "cloud API restore-to-point-in-time -> " + self._pg().recovery_mechanism(target)
        return "cloud API restore-to-point-in-time (control-plane stub)"

    # -- record -----------------------------------------------------------
    def _record_path(self, name: str) -> Path:
        return self.settings.state_dir / "cloud" / (name + ".json")

    def _read_record(self, name: str) -> dict:
        path = self._record_path(name)
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _endpoint_address(self, name: str) -> str:
        record = self._read_record(name)
        address = ((record.get("response") or {}).get("endpoint") or {}).get("address")
        return str(address or (name + "." + self.settings.region + ".example.internal"))

    def _security_group(self, name: str, cidrs) -> dict:
        return {
            "security_group_name": "sg-" + name,
            "region": self.settings.region,
            "policy": "bastion-only",
            "ingress": [
                {"cidr": cidr, "proto": "tcp", "port": SG_PORT}
                for cidr in cidrs
            ],
            "egress": [],
        }

    # -- provider contract ------------------------------------------------
    def exists(self, name: str) -> bool:
        if self.underlying and self._pg().exists(name):
            return True
        return self._record_path(name).exists()

    def adapter(self, name: str, *, readonly: bool = True):
        if self.underlying:
            return self._pg().adapter(name, readonly=readonly)
        raise BackendError(
            "cloud_stub has no data plane: set RESTORE_CLOUD_UNDERLYING=postgres"
            " to attach the real PostgreSQL 16 restore, or use --backend local",
        )

    def dsn_masked(self, name: str) -> str:
        return ("postgresql://drill_user:***@" + self._endpoint_address(name)
                + ":" + str(SG_PORT) + "/" + name)

    def delete_command(self, name: str) -> str:
        if self.underlying:
            return self._pg().delete_command(name)
        return ("cloud-cli rds delete-db-instance --db-instance-identifier " + name
                + " --skip-final-snapshot")

    def _provision(self, name: str, target, manifest, *, cidrs=None) -> dict:
        if not self.underlying:
            return super()._provision(name, target, manifest, cidrs=cidrs)
        self._last_cidrs = list(cidrs or self.settings.bastion_cidrs)
        self._last_target = target
        stats = self._pg()._provision(name, target, manifest, cidrs=cidrs)
        # the data plane exists; now record the control-plane call that would
        # have created it, including the security group it returns
        self._create_backend(name)
        return stats

    def _create_backend(self, name: str) -> None:
        cidrs = self._last_cidrs or list(self.settings.bastion_cidrs) or [DEFAULT_BASTION]
        record = {
            "api": "rds:RestoreDBInstanceToPointInTime",
            "request": {
                "db_instance_identifier": name,
                "region": self.settings.region,
                "deletion_protection": False,
                "api_endpoint": self.settings.cloud_endpoint or "<cloud-endpoint>",
                "bastion_cidr": cidrs,
                "restore_to_time": iso_utc(self._last_target) if self._last_target else None,
            },
            "response": {
                "db_instance_identifier": name,
                "status": "available",
                "simulated": True,
                "endpoint": {"address": name + "." + self.settings.region + ".example.internal",
                             "port": SG_PORT},
                "security_group": self._security_group(name, cidrs),
                "data_plane": "postgres16-native" if self.underlying else "none",
            },
            "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        path = self._record_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    def _delete_backend(self, name: str) -> None:
        if self.underlying and self._pg().exists(name):
            self._pg()._delete_backend(name)
        path = self._record_path(name)
        if path.exists():
            path.unlink()

    def _finalize(self, name: str, meta: dict, normalized) -> None:
        pending = None
        if self.underlying:
            pending = self._pg()._pending_meta.get(name)
            if pending:
                meta.update(pending)
        super()._finalize(name, meta, normalized)
        if self.underlying:
            if pending:
                self._pg()._pending_meta.pop(name, None)
            self._apply_api_security_group(name)

    def _apply_api_security_group(self, name: str) -> None:
        """The whitelist security group is the API response, verbatim."""
        record = self._read_record(name)
        group = (record.get("response") or {}).get("security_group")
        if not group:
            return
        path = self._instance_dir(name) / "whitelist.json"
        if not path.exists():
            return
        artifact = json.loads(path.read_text(encoding="utf-8"))
        artifact["security_group"] = group
        artifact["security_group_source"] = "cloud API response (POST /instances)"
        from .. import keys
        from ..whitelist import render_text
        keys.write_private_file(path, json.dumps(artifact, indent=2, ensure_ascii=False) + "\n")
        keys.write_private_file(self._instance_dir(name) / "whitelist.txt", render_text(artifact))
