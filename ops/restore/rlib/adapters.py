"""Engine neutral SQL adapters.

One adapter interface, two engines. Timestamps are stored as ISO-8601 text so
that ``MAX(updated_at)`` is chronological on both engines and the exact same
snapshot code produces identical hashes on SQLite and PostgreSQL.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

from .errors import BackendError

_SPLIT_RE = re.compile(r";\s*(?:\n|$)")


def quote_ident(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def split_statements(sql: str) -> list:
    parts = [p.strip() for p in _SPLIT_RE.split(sql)]
    return [p for p in parts if p]


class SqlAdapter:
    """Minimal surface used by replay and snapshot code."""

    name = "base"
    param = "?"

    def exec_script(self, sql: str) -> None:
        raise NotImplementedError

    def execute(self, sql: str, params=()) -> None:
        raise NotImplementedError

    def executemany(self, sql: str, rows) -> None:
        raise NotImplementedError

    def query(self, sql: str, params=()) -> list:
        raise NotImplementedError

    def close(self) -> None:
        raise NotImplementedError

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()
        return False

    # -- generic helpers -------------------------------------------------
    def row_count(self, table: str) -> int:
        rows = self.query(f"SELECT COUNT(*) FROM {quote_ident(table)}")
        return int(rows[0][0]) if rows else 0

    def max_value(self, table: str, column: str):
        rows = self.query(
            f"SELECT MAX({quote_ident(column)}) FROM {quote_ident(table)}")
        return rows[0][0] if rows else None

    def head_rows(self, table: str, columns, pk: str, limit: int) -> list:
        cols = ", ".join(quote_ident(c) for c in columns)
        sql = (f"SELECT {cols} FROM {quote_ident(table)} "
               f"ORDER BY {quote_ident(pk)} ASC LIMIT {int(limit)}")
        return self.query(sql)


class SqliteAdapter(SqlAdapter):
    name = "sqlite"
    param = "?"

    def __init__(self, path, *, readonly: bool = False):
        self.path = Path(path)
        self.readonly = readonly
        self._conn = None

    def _connect(self):
        if self._conn is None:
            target = str(self.path)
            if self.readonly:
                if not self.path.exists():
                    raise BackendError(f"sqlite instance file not found: {self.path}")
                self._conn = sqlite3.connect(f"file:{target}?mode=ro", uri=True)
            else:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self._conn = sqlite3.connect(target)
        return self._conn

    def exec_script(self, sql: str) -> None:
        conn = self._connect()
        for statement in split_statements(sql):
            conn.execute(statement)
        conn.commit()

    def execute(self, sql: str, params=()) -> None:
        conn = self._connect()
        conn.execute(sql, params)
        conn.commit()

    def executemany(self, sql: str, rows) -> None:
        conn = self._connect()
        conn.executemany(sql, rows)
        conn.commit()

    def query(self, sql: str, params=()) -> list:
        conn = self._connect()
        cur = conn.execute(sql, params)
        return [tuple(row) for row in cur.fetchall()]

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None


class PgAdapter(SqlAdapter):
    name = "postgres"
    param = "%s"

    def __init__(self, conn_kwargs: dict, *, readonly: bool = False):
        self.conn_kwargs = dict(conn_kwargs)
        self.readonly = readonly
        self._conn = None

    def _connect(self):
        if self._conn is None:
            try:
                import psycopg
            except ImportError as exc:  # pragma: no cover - dependency guard
                raise BackendError("psycopg 3 is required for the postgres backend") from exc
            try:
                kwargs = dict(self.conn_kwargs)
                kwargs.setdefault("connect_timeout", 10)
                if self.readonly:
                    kwargs["options"] = "-c default_transaction_read_only=on"
                self._conn = psycopg.connect(**kwargs)
            except Exception as exc:
                raise BackendError(f"cannot connect to postgres: {exc}") from exc
            self._conn.autocommit = True
        return self._conn

    def exec_script(self, sql: str) -> None:
        conn = self._connect()
        with conn.cursor() as cur:
            for statement in split_statements(sql):
                cur.execute(statement)

    def execute(self, sql: str, params=()) -> None:
        conn = self._connect()
        with conn.cursor() as cur:
            cur.execute(sql, params)

    def executemany(self, sql: str, rows) -> None:
        conn = self._connect()
        with conn.cursor() as cur:
            cur.executemany(sql, list(rows))

    def query(self, sql: str, params=()) -> list:
        conn = self._connect()
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return [tuple(row) for row in cur.fetchall()]

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None
