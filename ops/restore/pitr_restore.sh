#!/usr/bin/env bash
# Point-in-time restore into a brand-new temporary instance.
#
# Default path: call the managed-service restore API.
#
#   bash ops/restore/pitr_restore.sh --help
#
# usage: pitr_restore.sh --env {test,staging,prod} --target-time <ISO8601 +08:00>
#        --new-instance-name <name> --bastion-cidr <cidr>
#        [--backend cloud|local] [--whitelist-out FILE] [--cloud-endpoint URL]
#        [--allow-simulated] [--dry-run] [--json FILE]
#
# --backend cloud is the default (test/prod): the control plane creates a new
# temporary instance; pass --backend local to restore directly on this host.
# A real PG16 data plane behind the stub needs RESTORE_CLOUD_UNDERLYING=postgres.
#
#   export RESTORE_CLOUD_ENDPOINT=https://...   # vendor endpoint
#   export RESTORE_CLOUD_UNDERLYING=postgres   # real PG16 data plane behind the API
#   bash ops/restore/pitr_restore.sh \
#        --env test --backend cloud --allow-simulated \
#        --target-time 2026-12-11T20:00:00+08:00 \
#        --new-instance-name drill-2026-12-11 \
#        --bastion-cidr 10.20.5.0/24 \
#        --json docs/evidence/dry-run.json --dry-run
#
# The shell layer only locates a Python interpreter; every argument is
# validated inside pitr_restore.py so the tests and the operator share one
# implementation.
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -n "${PYTHON_BIN:-}" ]]; then
  py="${PYTHON_BIN}"
elif command -v python3 >/dev/null 2>&1; then
  py="python3"
elif command -v python >/dev/null 2>&1; then
  py="python"
else
  echo "ERROR: no python3 on PATH; set PYTHON_BIN" >&2
  exit 2
fi

exec "${py}" "${here}/pitr_restore.py" "$@"
