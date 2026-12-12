"""PostgreSQL provider: physical PITR for drill targets, database mode elsewhere.

The point-in-time path is a real PostgreSQL recovery, not a replay:

  * ``pg_basebackup -X stream`` takes a physical base copy of the source
    cluster (the source is only read, never written);
  * the target instance is that copy in a new data directory, started on a new
    port with ``restore_command`` pointing at the WAL archive,
    ``recovery_target_time`` set to the requested instant and
    ``recovery_target_action = promote``;
  * the server replays archived WAL until the target, promotes, and accepts
    read-only verification.

The ``database`` mode (``CREATE DATABASE`` on the source server) remains for
logical restores of a sql/pg_dump object: that path restores a dump, so it does
not pretend to be WAL recovery.
"""

from __future__ import annotations

import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from ..adapters import PgAdapter, quote_ident
from ..config import Settings
from ..errors import BackendError, UsageError
from .. import configsec, hba, keys
from ..fsutil import remove_tree
from ..pgcluster import PgCluster, free_port, restore_command
from ..timeutil import iso_utc
from .base import Provider

PG_HOST_LOCAL = "127.0.0.1"
HBA_COLUMNS = ("rule_number", "type", "database", "user_name", "address",
               "netmask", "auth_method")


def query_hba_rules(conn_kwargs) -> list[dict]:
    """Read pg_hba_file_rules from the freshly started drill cluster.

    Only the running server knows what it really loaded, which is why the
    static gate on the generated file is confirmed here as well.
    """
    try:
        import psycopg
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise BackendError("psycopg 3 is required for the postgres backend") from exc
    try:
        with psycopg.connect(**conn_kwargs) as conn:
            with conn.cursor() as cur:
                cur.execute(hba.rules_query())
                return [dict(zip(HBA_COLUMNS, row)) for row in cur.fetchall()]
    except psycopg.Error as exc:
        raise BackendError("could not read pg_hba_file_rules from the restored"
                           " instance: " + str(exc)) from exc


class LocalPgProvider(Provider):
    backend = "postgres"

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self._ports = {}
        self._pending_meta = {}

    # -- environment driven connection details ----------------------------
    def conn_kwargs(self, dbname: str | None = None, *, port=None, host=None) -> dict:
        pg = self.settings.pg
        if not pg.get("host"):
            raise BackendError(
                "RESTORE_PG_HOST is not set; the postgres backend reads its "
                "endpoint from the environment",
            )
        if not pg.get("password"):
            raise BackendError("RESTORE_PG_PASSWORD is not set; credentials are environment-only")
        return {
            "host": host or pg["host"],
            "port": int(port or pg.get("port") or 5432),
            "user": pg.get("user") or "postgres",
            "password": pg["password"],
            "dbname": dbname or pg.get("admin_db") or "postgres",
            "connect_timeout": 10,
        }

    def db_name(self, name: str) -> str:
        prefix = self.settings.pg.get("db_prefix") or "restore_drill_"
        raw = prefix + self.settings.env + "_" + name.replace("-", "_")
        return raw[:63]

    def source_db_name(self, instance: str = "source") -> str:
        override = (self.settings.pg.get("source_db") or "").strip()
        if override and instance == "source":
            return override
        return self.db_name(instance)

    def _connect(self, dbname: str | None = None):
        try:
            import psycopg
        except ImportError as exc:  # pragma: no cover - dependency guard
            raise BackendError("psycopg 3 is required for the postgres backend") from exc
        return psycopg.connect(**self.conn_kwargs(dbname))

    def _archive_dir(self) -> str:
        value = (self.settings.pg.get("archive_dir") or "").strip()
        if not value:
            raise UsageError(
                "native PITR needs RESTORE_PG_ARCHIVE_DIR: the WAL archive the "
                "restore_command reads. Point it at the directory the source "
                "cluster archives WAL into.",
            )
        if not Path(value).is_dir():
            raise BackendError("WAL archive directory not found: " + value)
        return value

    # -- instance registry ------------------------------------------------
    def _meta_path(self, name: str) -> Path:
        return self._instance_dir(name) / "meta.json"

    def _read_meta(self, name: str) -> dict:
        import json
        path = self._meta_path(name)
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _mode(self, name: str) -> str:
        return str(self._read_meta(name).get("mode") or "database")

    # -- provider contract ------------------------------------------------
    def _native_mode(self) -> bool:
        """Native WAL replay is on only when an archive directory is configured."""
        return bool((self.settings.pg.get("archive_dir") or "").strip())

    def manifest_kind(self) -> str:
        return "pg_basebackup" if self._native_mode() else "logical"

    def supports_wal_recovery(self) -> bool:
        return self._native_mode()

    def exists(self, name: str) -> bool:
        """True when the instance owns a registry entry (no server round trip)."""
        meta = self._read_meta(name)
        if meta:
            mode = str(meta.get("mode") or "database")
            if mode == "physical":
                return (self._instance_dir(name) / "data").exists()
            return True
        # native drill targets are data directories; a missing registry means
        # absent, and probing the source server here would only add latency
        if self._native_mode():
            return False
        # a database created without a registry file still counts as present
        # when the server answers
        try:
            with self._connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s",
                                (self.db_name(name),))
                    return cur.fetchone() is not None
        except Exception:
            return False

    def adapter(self, name: str, *, readonly: bool = True):
        meta = self._read_meta(name)
        if str(meta.get("mode") or "") == "physical":
            port = meta.get("port")
            if not port:
                raise BackendError("physical instance has no recorded port: " + name)
            dbname = meta.get("dbname") or self.source_db_name("source")
            return PgAdapter(self.conn_kwargs(dbname, port=port, host=PG_HOST_LOCAL),
                             readonly=readonly)
        return PgAdapter(self.conn_kwargs(self.db_name(name)), readonly=readonly)

    def dsn_masked(self, name: str) -> str:
        pg = self.settings.pg
        meta = self._read_meta(name)
        user = str(pg.get("user") or "postgres")
        if str(meta.get("mode") or "") == "physical":
            port = meta.get("port") or self._ports.get(name) or 0
            dbname = meta.get("dbname") or self.source_db_name("source")
            return ("postgresql://" + user + ":***@<drill-host>:" + str(port)
                    + "/" + dbname)
        return ("postgresql://" + user + ":***@<pg-host>:"
                + str(pg.get("port") or 5432) + "/" + self.db_name(name))

    def delete_command(self, name: str) -> str:
        meta = self._read_meta(name)
        pending = self._pending_meta.get(name)
        if pending:
            # during create the registry file is written after the command is
            # recorded; use the in-memory physical metadata until it lands
            meta = {**meta, **pending}
        if str(meta.get("mode") or "") == "physical":
            data = self._instance_dir(name) / "data"
            return ("pg_ctl -D " + str(data) + " -m fast stop; rm -rf "
                    + str(self._instance_dir(name)))
        return ("bash ops/restore/delete_instance.sh --backend postgres --env "
                + self.settings.env + " --instance " + name
                + "    # DROP DATABASE IF EXISTS \"" + self.db_name(name)
                + "\" WITH (FORCE)")

    def _create_backend(self, name: str) -> None:
        target = self.db_name(name)
        with self._connect() as conn:
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute("CREATE DATABASE " + quote_ident(target) + " TEMPLATE template0")

    def _server_version(self, cur) -> int:
        cur.execute("SHOW server_version_num")
        return int(cur.fetchone()[0])

    def _delete_backend(self, name: str) -> None:
        mode = self._mode(name)
        if mode == "physical":
            meta = self._read_meta(name)
            data = self._instance_dir(name) / "data"
            if data.exists() and meta.get("port"):
                cluster = PgCluster(data, port=int(meta["port"]))
                cluster.stop()
            remove_tree(self._instance_dir(name))
            return
        target = self.db_name(name)
        # DROP DATABASE ... WITH (FORCE) only exists from PostgreSQL 13 on;
        # older servers need the connections closed first, then a plain DROP.
        with self._connect() as conn:
            conn.autocommit = True
            with conn.cursor() as cur:
                version = self._server_version(cur)
                safe = quote_ident(target)
                if version >= 130000:
                    cur.execute("DROP DATABASE IF EXISTS " + safe + " WITH (FORCE)")
                    remove_tree(self._instance_dir(name))
                    return
                cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
                            " WHERE datname = %s AND pid <> pg_backend_pid()", (target,))
                cur.execute("DROP DATABASE IF EXISTS " + safe)
        remove_tree(self._instance_dir(name))

    # -- native physical PITR --------------------------------------------
    def _provision(self, name: str, target, manifest, *, cidrs=None) -> dict:
        """Copy the base backup and replay archived WAL to ``target``.

        ``base.Provider.create`` calls this instead of the generic replay, so
        the drill target is a real second PostgreSQL cluster: new data
        directory, new port, recovery_target_time, and archive-recovery pause.

        The bastion-only pg_hba.conf is written **before the server starts**
        and the generated text is gated first; after startup the running server
        is asked for pg_hba_file_rules and gated again. A refusal leaves no
        instance behind (exit 3).
        """
        if manifest.kind != "pg_basebackup":
            # No archive configured: this is the logical postgres backend, not
            # a WAL recovery. The shared replay path rebuilds the instance.
            return super()._provision(name, target, manifest, cidrs=cidrs)
        if not manifest.data_dir:
            raise BackendError("base backup manifest has no data_dir")
        archive = self._archive_dir()
        folder = self._instance_dir(name)
        data = folder / "data"
        if data.exists():
            raise BackendError("target data directory already exists: " + str(data))
        folder.mkdir(parents=True, exist_ok=True)
        source_data = Path(manifest.root) / manifest.data_dir
        if not source_data.exists():
            raise BackendError("base backup data directory not found: " + str(source_data))

        port = self._next_port()
        started = time.monotonic()
        shutil.copytree(str(source_data), str(data))
        copy_seconds = round(time.monotonic() - started, 3)
        if (data / "standby.signal").exists():
            (data / "standby.signal").unlink()
        # bastion-only whitelist, generated and gated before the server starts
        bastion = hba.assert_bastion_gate(cidrs or self.settings.bastion_cidrs)
        hba_text = hba.render(bastion)
        before_start = hba.verify_text(hba_text, bastion)
        hba_path = data / "pg_hba.conf"
        keys.write_private_file(hba_path, hba_text, owner_write=True)
        configsec.enforce(hba_path)
        self._write_recovery_config(data, port, target, archive)
        log = folder / "recovery.log"
        cluster = PgCluster(data, port=port, log_path=log,
                            password=self.settings.pg.get("password", ""))
        start_seconds = cluster.start(timeout=300)
        # pg_ctl -w returns as soon as hot_standby accepts connections, which
        # can be before WAL replay reaches the target; wait for the configured
        # recovery_target_action=pause so the reported replay time covers the
        # whole recovery. A paused archive-recovery cluster is physically
        # read-only: writes are rejected by PostgreSQL, not by a session GUC.
        pause_seconds = cluster.wait_paused(timeout=300)
        replay_seconds = round(start_seconds + pause_seconds, 3)
        in_recovery = cluster.scalar("SELECT pg_is_in_recovery()")
        if in_recovery not in ("t", "true"):
            raise BackendError("recovery is not paused in archive recovery (pg_is_in_recovery="
                               + str(in_recovery) + "); see recovery.log")
        dbname = manifest.source_db or self.source_db_name("source")
        try:
            server_rows = query_hba_rules(
                self.conn_kwargs(dbname, port=port, host=PG_HOST_LOCAL))
            after_start = hba.verify_server_rules(server_rows, bastion)
        except Exception:
            # the whitelist gate is a precondition for handing the instance
            # out: nothing stays running, nothing stays on disk
            cluster.stop()
            remove_tree(folder)
            raise
        timings = {
            "mode": "native_wal",
            "mechanism": "base backup + archived WAL replay to recovery_target_time",
            "base_id": manifest.base_id,
            "target_time": iso_utc(target),
            "copy_seconds": copy_seconds,
            "start_seconds": start_seconds,
            "promote_wait_seconds": 0.0,
            "pause_seconds": pause_seconds,
            "replay_seconds": replay_seconds,
            "total_seconds": round(copy_seconds + replay_seconds, 3),
            "readonly_mode": "archive recovery pause",
            "in_recovery_after_start": True,
            "recovered_at": iso_utc(datetime.now(timezone.utc)),
            "server_version": cluster.version,
            "recovery_log": "recovery.log",
            "recovery_lines": len(cluster.recovery_lines()),
            "whitelist_gate": {"before_start": before_start, "after_start": after_start},
        }
        self._ports[name] = port
        self._pending_meta[name] = {"mode": "physical", "port": port,
                                    "dbname": dbname,
                                    "data_dir": "data",
                                    "pg_hba": {
                                        "path": "data/pg_hba.conf",
                                        "bastion_cidrs": bastion,
                                        "text": hba_text,
                                        "server_rules": server_rows,
                                        "before_start": before_start,
                                        "after_start": after_start,
                                    }}
        return {"recovery": timings}

    def _next_port(self) -> int:
        used = list(self._ports.values())
        return free_port([p for p in range(5433, 5460) if p not in used])

    def _write_recovery_config(self, data: Path, port: int, target, archive: str) -> None:
        # postgresql.conf treats backslashes as escapes, so Windows paths in
        # restore_command are doubled here and come back as one separator.
        command = restore_command(archive, data).replace("\\", "\\\\")
        stamp = target.strftime("%Y-%m-%d %H:%M:%S.%f+00")
        lines = [
            "listen_addresses = '" + PG_HOST_LOCAL + "'",
            "port = " + str(port),
            "archive_mode = off",
            "restore_command = '" + command + "'",
            "recovery_target_time = '" + stamp + "'",
            "recovery_target_action = 'pause'",
            "recovery_target_timeline = 'latest'",
            "hot_standby = 'on'",
        ]
        auto_conf = data / "postgresql.auto.conf"
        existing = auto_conf.read_text(encoding="utf-8") if auto_conf.exists() else ""
        if existing and not existing.endswith("\n"):
            existing += "\n"
        payload = existing + "\n# drill native point-in-time recovery\n" + "".join(
            line + "\n" for line in lines)
        # owner-only from creation: the recovery config can reveal the archive
        # path and target timestamp even though it carries no password/DSN.
        keys.write_private_file(auto_conf, payload, owner_write=True)
        configsec.enforce(auto_conf)
        signal = keys.write_private_file(data / "recovery.signal", "", owner_write=True)
        configsec.enforce(signal)

    def _finalize(self, name: str, meta: dict, normalized) -> None:
        pending = self._pending_meta.get(name)
        if pending:
            meta.update(pending)
        super()._finalize(name, meta, normalized)
        if pending:
            self._pending_meta.pop(name, None)
