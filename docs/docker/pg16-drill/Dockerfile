# PostgreSQL 16 drill runtime, pinned by digest so the image cannot drift.
# Digest is the Docker Hub amd64 image manifest for tag 16.4-bookworm;
# verify with: docker manifest inspect postgres:16.4-bookworm
FROM postgres:16.4-bookworm@sha256:347c8d6b81ddd07710425cd50774b8b68827492253007932959ff573cc33bec4

USER root
# python3 is only the orchestration runtime; PostgreSQL itself comes from the
# pinned base image (initdb/pg_ctl/pg_basebackup/psql are already present).
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*

ENV RESTORE_PG_BIN_DIR=/usr/lib/postgresql/16/bin
ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /work

# The repository is bind-mounted at /work by scripts/pg16_in_docker.sh; it is
# not copied into the image, so the drill always runs the checked-out sources.
CMD ["python3", "--version"]