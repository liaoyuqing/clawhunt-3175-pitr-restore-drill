"""SQLite provider: a temporary instance is one database file.

This backend needs nothing but the Python standard library, which is why the
committed drill evidence and the test suite use it. The SQLite file is created
by the very same replay engine the PostgreSQL provider calls.
"""

from __future__ import annotations

from pathlib import Path

from ..adapters import SqliteAdapter
from ..errors import BackendError
from ..fsutil import remove_tree
from .base import Provider


class SqliteProvider(Provider):
    backend = "sqlite"

    def _root(self) -> Path:
        return self.settings.state_dir / "instances"

    def db_path(self, name: str) -> Path:
        return self._root() / name / "instance.db"

    def exists(self, name: str) -> bool:
        return (self._root() / name).exists()

    def adapter(self, name: str, *, readonly: bool = True):
        return SqliteAdapter(self.db_path(name), readonly=readonly)

    def dsn_masked(self, name: str) -> str:
        return "sqlite:///instances/" + name + "/instance.db"

    def delete_command(self, name: str) -> str:
        return "rm -rf \"$RESTORE_STATE_DIR/instances/" + name + "\""

    def _create_backend(self, name: str) -> None:
        folder = self._root() / name
        folder.mkdir(parents=True, exist_ok=True)

    def _delete_backend(self, name: str) -> None:
        """Remove the instance directory.

        rlib.fsutil.remove_tree retries while Windows still holds instance.db
        open (PermissionError [WinError 32]); the drill must not fail on a
        handle that is about to be released.
        """
        folder = self._root() / name
        if not folder.exists():
            raise BackendError("sqlite instance directory not found: " + str(folder))
        try:
            remove_tree(folder)
        except OSError as exc:
            raise BackendError("cannot delete sqlite instance directory: " + str(folder),
                               details={"instance": name, "reason": str(exc)}) from exc
