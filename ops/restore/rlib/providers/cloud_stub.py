"""Cloud API stub: identical shape, no data plane.

The customer environment is a managed PostgreSQL service whose point-in-time
restore API is not reachable from this workstation. This adapter keeps the exact
call shape of that API so the day the endpoint and credentials are available
only this file has to be replaced. It is honest about being a stub: it creates
a control-plane record only, and verification against it fails on purpose.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from ..errors import BackendError
from .base import Provider

STUB_WARNING = ("cloud_stub is a control-plane stub: it records the API call but",
                "creates no reachable database")


class CloudStubProvider(Provider):
    backend = "cloud"

    def _record_path(self, name: str) -> Path:
        return self.settings.state_dir / "cloud" / (name + ".json")

    def exists(self, name: str) -> bool:
        return self._record_path(name).exists()

    def adapter(self, name: str, *, readonly: bool = True):
        raise BackendError(
            "cloud_stub has no data plane: point RESTORE_BACKEND at sqlite or postgres",
            " to verify a restored instance",
        )

    def dsn_masked(self, name: str) -> str:
        return ("postgresql://drill_user:***@" + name + "." + self.settings.region
                + ".example.internal:5432/" + name)

    def delete_command(self, name: str) -> str:
        return ("cloud-cli rds delete-db-instance --db-instance-identifier " + name
                + " --skip-final-snapshot")

    def _create_backend(self, name: str) -> None:
        record = {
            "api": "rds:RestoreDBInstanceToPointInTime",
            "request": {
                "db_instance_identifier": name,
                "region": self.settings.region,
                "deletion_protection": False,
                "api_endpoint": self.settings.cloud_endpoint or "<cloud-endpoint>",
            },
            "response": {
                "db_instance_identifier": name,
                "status": "available",
                "simulated": True,
                "endpoint": {"address": name + "." + self.settings.region + ".example.internal",
                             "port": 5432},
            },
            "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        path = self._record_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")

    def _delete_backend(self, name: str) -> None:
        path = self._record_path(name)
        if path.exists():
            path.unlink()
