"""PostgreSQL provider: a temporary instance is one dedicated database.

A managed service hands you a new instance; locally the closest equivalent is
``CREATE DATABASE ... TEMPLATE template0`` on the same server, which gives an
isolated, empty database that the replay engine fills. The source database is
never written to.
"""

from __future__ import annotations

from ..adapters import PgAdapter
from ..errors import BackendError
from .base import Provider


class LocalPgProvider(Provider):
    backend = "postgres"

    # -- connection helpers ----------------------------------------------
    def conn_kwargs(self, dbname: str | None = None) -> dict:
        pg = self.settings.pg
        if not pg.get("host"):
            raise BackendError("RESTORE_PG_HOST is not set; the postgres backend reads its endpoint from the environment")
        if not pg.get("password"):
            raise BackendError("RESTORE_PG_PASSWORD is not set; credentials are environment-only")
        return {
            "host": pg["host"],
            "port": int(pg.get("port") or 5432),
            "user": pg.get("user") or "postgres",
            "password": pg["password"],
            "dbname": dbname or pg.get("admin_db") or "postgres",
            "connect_timeout": 10,
        }

    def db_name(self, name: str) -> str:
        prefix = self.settings.pg.get("db_prefix") or "restore_drill_"
        raw = prefix + self.settings.env + "_" + name.replace("-", "_")
        return raw[:63]

    def _connect(self, dbname: str | None = None):
        try:
            import psycopg
        except ImportError as exc:  # pragma: no cover - dependency guard
            raise BackendError("psycopg 3 is required for the postgres backend") from exc
        return psycopg.connect(**self.conn_kwargs(dbname))

    # -- provider contract ------------------------------------------------
    def exists(self, name: str) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM pg_database WHERE datname = %s",
                            (self.db_name(name),))
                return cur.fetchone() is not None

    def adapter(self, name: str, *, readonly: bool = True):
        return PgAdapter(self.conn_kwargs(self.db_name(name)), readonly=readonly)

    def dsn_masked(self, name: str) -> str:
        pg = self.settings.pg
        return ("postgresql://" + str(pg.get("user") or "postgres") + ":***@<pg-host>:"
                + str(pg.get("port") or 5432) + "/" + self.db_name(name))

    def delete_command(self, name: str) -> str:
        return ("bash ops/restore/delete_instance.sh --backend postgres --env " + self.settings.env
                + " --instance " + name
                + "    # DROP DATABASE IF EXISTS \"" + self.db_name(name) + "\" WITH (FORCE)")

    def _create_backend(self, name: str) -> None:
        target = self.db_name(name)
        with self._connect() as conn:
            conn.autocommit = True
            with conn.cursor() as cur:
                cur.execute('CREATE DATABASE "' + target + '" TEMPLATE template0')

    def _server_version(self, cur) -> int:
        cur.execute("SHOW server_version_num")
        return int(cur.fetchone()[0])

    def _delete_backend(self, name: str) -> None:
        target = self.db_name(name)
        # DROP DATABASE ... WITH (FORCE) only exists from PostgreSQL 13 on;
        # older servers need the connections closed first, then a plain DROP.
        with self._connect() as conn:
            conn.autocommit = True
            with conn.cursor() as cur:
                version = self._server_version(cur)
                if version >= 130000:
                    cur.execute('DROP DATABASE IF EXISTS "' + target + '" WITH (FORCE)')
                    return
                cur.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity"
                            " WHERE datname = %s AND pid <> pg_backend_pid()", (target,))
                cur.execute('DROP DATABASE IF EXISTS "' + target + '"')
