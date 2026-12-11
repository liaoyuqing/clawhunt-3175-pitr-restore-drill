#!/usr/bin/env bash
# Delete the temporary instance a drill created.
#
#   bash ops/restore/delete_instance.sh --env test --instance drill-2026-12-11
#
# Run this at the end of every drill: a leftover instance keeps costing money
# and keeps a database copy of production data alive.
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

exec "${py}" "${here}/delete_instance.py" "$@"
