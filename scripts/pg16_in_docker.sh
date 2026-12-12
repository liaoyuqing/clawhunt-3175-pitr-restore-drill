#!/usr/bin/env sh
# Run the real PostgreSQL 16 native PITR drill inside the pinned container image.
#
# The image supplies PG16 (initdb, pg_ctl, pg_basebackup, psql) and python3.
# The repository is bind-mounted at /work, so the drill runs the checked-out
# sources and writes var/drill/docker-native on the host. No host PostgreSQL,
# no host Python packages, no SQLite fallback: this is the AC1 physical path.
#
# Usage: sh scripts/pg16_in_docker.sh
# One-time prerequisites: Docker Engine/Desktop and network access to pull the
# pinned postgres:16.4-bookworm image (the digest is fixed in the Dockerfile).

set -eu

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
IMAGE="${PG16_DOCKER_IMAGE:-clawhunt-3175-pg16:16.4}"
NAME="clawhunt-3175-pg16-$$"

if ! command -v docker >/dev/null 2>&1; then
    echo "DOCKER_MISSING: install Docker Engine/Desktop, then rerun" >&2
    exit 2
fi

# Git Bash/MSYS rewrites Unix-looking arguments; disable that for -v paths.
if command -v cygpath >/dev/null 2>&1; then
    HOST_ROOT="$(cygpath -w "$ROOT")"
else
    HOST_ROOT="$ROOT"
fi
export MSYS_NO_PATHCONV=1

cleanup() {
    docker rm -f "$NAME" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

echo "DOCKERFILE: docs/docker/pg16-drill/Dockerfile"
echo "DOCKER_IMAGE: $IMAGE"
if ! docker build -t "$IMAGE" -f "$ROOT/docs/docker/pg16-drill/Dockerfile" \
        "$ROOT/docs/docker/pg16-drill"; then
    echo "DOCKER_BUILD_FAILED: check Docker and registry access; the image digest is pinned" >&2
    exit 3
fi
echo "DOCKER_BUILD_EXIT=0"

# Pass the caller uid/gid on POSIX so the bind mount stays writable; Windows
# Docker Desktop handles the mount permissions itself. The postgres server
# must not run as root, so root is never used.
USER_ARGS=""
if [ "$(uname -s)" = "Linux" ]; then
    USER_ARGS="--user $(id -u):$(id -g)"
fi

LOG="$(mktemp)"
set +e
docker run --rm --name "$NAME" $USER_ARGS \
    -e HOME=/tmp \
    -e RESTORE_PG_BIN_DIR=/usr/lib/postgresql/16/bin \
    -e RESTORE_PG_DRILL_WORK=/work/var/drill/docker-native \
    -v "$HOST_ROOT:/work" -w /work \
    "$IMAGE" python3 ops/restore/pg_native_drill.py --work var/drill/docker-native \
    >"$LOG" 2>&1
RC=$?
set -e
cat "$LOG"
if [ "$RC" -eq 0 ] && ! grep -q "NATIVE_DRILL: PASS" "$LOG"; then
    echo "DOCKER_DRILL_MARKER_MISSING: NATIVE_DRILL: PASS not found" >&2
    RC=4
fi
rm -f "$LOG"

echo "DOCKER_DRILL_EXIT=$RC"
if [ "$RC" -ne 0 ]; then
    exit "$RC"
fi
echo "EXPECTED: NATIVE_DRILL: PASS and a total=... line above"