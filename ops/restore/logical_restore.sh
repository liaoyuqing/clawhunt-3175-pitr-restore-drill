#!/usr/bin/env bash
# Restore a dated logical dump from the backups bucket into a new instance.
#
#   bash ops/restore/logical_restore.sh \
#        --env test --date 2026-12-11 \
#        --new-instance-name drill-logical --key-file /run/secrets/dump.key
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

exec "${py}" "${here}/logical_restore.py" "$@"
