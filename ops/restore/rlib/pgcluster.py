"""Local PostgreSQL cluster lifecycle for native WAL point-in-time recovery.

The drill needs a real PostgreSQL server it fully controls: it archives WAL from
a source cluster, takes a base backup, then starts a second cluster that replays
the archived WAL to a recovery target. This module owns everything that is not
SQL: initdb, start/stop, readiness, promotion, free port selection and the WAL
archive command. Nothing here writes to the source cluster; a base backup only
reads it.
"""

from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
import time
from pathlib import Path

from .errors import BackendError, UsageError

EXE = ".exe" if os.name == "nt" else ""


def exe(name: str) -> str:
    return name + EXE


def locate_bin_dir(environ=None):
    """Return the directory holding pg_ctl/postgres, or None.

    Lookup order: RESTORE_PG_BIN_DIR, RESTORE_PG_BIN (both are directories),
    the well known installer locations, then PATH. The explicit overrides keep
    a host with several PostgreSQL versions from picking the wrong server.
    """
    env = environ if environ is not None else os.environ
    candidates = [env.get("RESTORE_PG_BIN_DIR"), env.get("RESTORE_PG_BIN")]
    if os.name == "nt":
        candidates.append(r"C:\pgsql16\bin")
    else:
        candidates.append("/usr/lib/postgresql/16/bin")
    for value in candidates:
        text = (value or "").strip()
        if not text:
            continue
        path = Path(text)
        if (path / exe("pg_ctl")).is_file():
            return path
    found = shutil.which("pg_ctl")
    if found:
        return Path(found).parent
    return None


def require_bin_dir(environ=None):
    path = locate_bin_dir(environ)
    if path is None:
        raise UsageError(
            "PostgreSQL server binaries not found; set RESTORE_PG_BIN_DIR to the "
            "directory that holds pg_ctl, initdb, pg_basebackup and postgres",
        )
    return path


def free_port(candidates=None, *, host: str = "127.0.0.1") -> int:
    """Bind a port and release it; the caller starts the server right after.

    Windows can reserve whole TCP ranges, so a port that looks unused may
    still refuse to bind (permission denied). Only a successful bind counts.
    """
    pool = candidates if candidates is not None else range(5433, 5460)
    for port in pool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind((host, int(port)))
                return int(port)
            except OSError:
                continue
    raise BackendError("no free TCP port between 5433 and 5459 for the drill cluster")


def _copy(src: str, dst: str) -> str:
    """A copy command both cmd.exe and a POSIX shell understand.

    On Windows the copy is forced (/Y): an interactive overwrite prompt would
    hang the archiver, and a missing source file simply exits non-zero, which
    the server reads as "not archived yet" and retries.
    """
    if os.name == "nt":
        return 'copy /Y "' + src + '" "' + dst + '"'
    return 'cp "' + src + '" "' + dst + '"'


def _abs(path) -> str:
    text = os.path.abspath(str(path))
    return text.replace("/", "\\") if os.name == "nt" else text


def _sep() -> str:
    return "\\" if os.name == "nt" else "/"


def _relative(from_dir, to_path) -> str:
    return os.path.relpath(str(to_path), str(from_dir)).replace("/", _sep())


def archive_command(archive_dir, data_dir=None) -> str:
    """Return the command that copies one WAL file from pg_wal to the archive.

    PostgreSQL runs archive_command with the data directory as its working
    directory, so when data_dir is known both sides are relative. Relative
    paths are pure ASCII even under a CJK checkout path, which matters because
    cmd.exe transcodes the command line through the ANSI code page.
    """
    sep = _sep()
    if data_dir is None:
        source = "%p" if os.name == "nt" else _abs("%p")
        dest = _abs(archive_dir) + sep + "%f"
    else:
        source = "pg_wal" + sep + "%f"
        dest = _relative(data_dir, archive_dir) + sep + "%f"
    return _copy(source, dest)


def restore_command(archive_dir, data_dir=None) -> str:
    """Return the command that copies one archived WAL file into pg_wal."""
    sep = _sep()
    if data_dir is None:
        source = _abs(archive_dir) + sep + "%f"
        dest = "%p" if os.name == "nt" else _abs("%p")
    else:
        source = _relative(data_dir, archive_dir) + sep + "%f"
        dest = "pg_wal" + sep + "%f"
    return _copy(source, dest)


def _sanitize(text: str) -> str:
    """Keep local endpoints out of evidence text; only paths and status stay."""
    return re.sub(r"(?:127\.0\.0\.1|localhost)", "<local>", text or "")


class PgCluster:
    """One PostgreSQL data directory and its server process."""

    def __init__(self, data_dir, *, port: int, bin_dir=None,
                 log_path=None, user: str = "postgres", password: str = ""):
        self.data_dir = Path(data_dir)
        self.port = int(port)
        self.bin_dir = Path(bin_dir) if bin_dir else require_bin_dir()
        self.log_path = Path(log_path) if log_path else self.data_dir / "server.log"
        self.user = user
        self.password = password

    # -- paths -----------------------------------------------------------
    def tool(self, name: str) -> str:
        return str(self.bin_dir / exe(name))

    @property
    def version(self) -> str:
        proc = self._run([self.tool("pg_ctl"), "--version"])
        return (proc.stdout or proc.stderr or "").strip().splitlines()[0]

    # -- process helpers -------------------------------------------------
    def _run(self, args, timeout: int = 300, env=None):
        return subprocess.run(args, capture_output=True, text=True,
                              encoding="utf-8", errors="replace",
                              timeout=timeout, env=env)

    def _env(self):
        env = dict(os.environ)
        if self.password:
            env["PGPASSWORD"] = self.password
        return env

    def _fail(self, what: str, proc) -> None:
        tail = _sanitize(((proc.stdout or "") + (proc.stderr or "")).strip()[-400:])
        raise BackendError(what + " failed: " + tail)

    # -- lifecycle -------------------------------------------------------
    def initdb(self, *, encoding: str = "UTF8", auth: str = "trust",
               pwfile=None) -> None:
        self.data_dir.parent.mkdir(parents=True, exist_ok=True)
        if (self.data_dir / "PG_VERSION").exists():
            return
        args = [self.tool("initdb"), "-D", str(self.data_dir),
                "-U", self.user, "-A", auth, "-E", encoding, "--no-locale"]
        if pwfile is not None:
            args += ["--pwfile", str(pwfile)]
        proc = self._run(args, timeout=300)
        if proc.returncode != 0:
            self._fail("initdb", proc)

    def append_config(self, lines, *, auto: bool = False) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        name = "postgresql.auto.conf" if auto else "postgresql.conf"
        target = self.data_dir / name
        with target.open("a", encoding="utf-8") as handle:
            handle.write("\n# drill cluster configuration (written by the drill kit)\n")
            for line in lines:
                handle.write(str(line) + "\n")

    def start(self, *, timeout: int = 300) -> float:
        """Start the server and return the seconds until it accepted connections."""
        if self.is_running():
            raise BackendError("drill cluster is already running on port " + str(self.port))
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        args = [self.tool("pg_ctl"), "-D", str(self.data_dir),
                "-l", str(self.log_path), "-w", "-t", str(timeout),
                "-o", "-p " + str(self.port), "start"]
        started = time.monotonic()
        # pg_ctl launches the server as a child that inherits stdout/stderr.
        # A caller holding those pipes (CI harness, evidence runner) would wait
        # for the server to exit, so the start call writes to a plain file
        # instead of pipes.
        startup = self.data_dir / "startup.out"
        with startup.open("w", encoding="utf-8") as sink:
            proc = subprocess.run(args, stdout=sink, stderr=sink, text=True,
                                  timeout=timeout + 30)
        if proc.returncode != 0:
            self._fail("pg_ctl start", proc)
        return round(time.monotonic() - started, 3)

    def stop(self, *, mode: str = "fast") -> None:
        if not (self.data_dir / "postmaster.pid").exists():
            return
        proc = self._run([self.tool("pg_ctl"), "-D", str(self.data_dir),
                          "-m", mode, "-w", "-t", "120", "stop"], timeout=180)
        if proc.returncode != 0:
            # a cluster that crashed or was killed leaves a stale pid file; do
            # not fail the cleanup for it
            pid = self.data_dir / "postmaster.pid"
            if pid.exists():
                pid.unlink(missing_ok=True)

    def is_running(self) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(1)
            try:
                sock.connect(("127.0.0.1", self.port))
                return True
            except OSError:
                return False

    # -- queries ---------------------------------------------------------
    def query(self, sql: str, *, dbname: str = "postgres", timeout: int = 60):
        """Run one fixed SQL statement through psql and return its rows.

        Only fixed statements and validated identifiers are passed here; every
        value that comes from data travels through psycopg placeholders in the
        adapter, never through this method.
        """
        args = [self.tool("psql"), "-X", "-q", "-A", "-t",
                "-v", "ON_ERROR_STOP=1",
                "-h", "127.0.0.1", "-p", str(self.port),
                "-U", self.user, "-d", dbname, "-c", sql]
        proc = self._run(args, timeout=timeout, env=self._env())
        if proc.returncode != 0:
            self._fail("psql query", proc)
        rows = []
        for line in (proc.stdout or "").splitlines():
            if line.strip():
                rows.append(tuple(line.split("|")))
        return rows

    def scalar(self, sql: str, *, dbname: str = "postgres") -> str:
        rows = self.query(sql, dbname=dbname)
        return rows[0][0] if rows else ""

    def wait_promoted(self, *, timeout: int = 300) -> float:
        """Wait until pg_is_in_recovery() is false; return seconds waited."""
        started = time.monotonic()
        deadline = started + timeout
        last = "?"
        while time.monotonic() < deadline:
            try:
                last = self.scalar("SELECT pg_is_in_recovery()")
            except BackendError:
                last = "?"
                if not self.is_running():
                    tail = _sanitize(self.log_path.read_text(encoding="utf-8", errors="replace")[-400:]) if self.log_path.exists() else ""
                    raise BackendError("cluster on port " + str(self.port)
                                       + " stopped during recovery: " + tail)
            if last in ("f", "false"):
                return round(time.monotonic() - started, 3)
            time.sleep(0.5)
        raise BackendError("cluster on port " + str(self.port)
                           + " did not finish recovery within " + str(timeout) + "s")

    def wait_paused(self, *, timeout: int = 300) -> float:
        """Wait until WAL replay is paused at the recovery target.

        The native drill deliberately uses recovery_target_action=pause
        instead of promoting. That leaves the restored cluster in archive
        recovery, where PostgreSQL itself rejects writes (not merely a
        session GUC). The server accepts read-only SQL while paused, so the
        evidence can query pg_is_in_recovery() and attempt a write.
        """
        started = time.monotonic()
        deadline = started + timeout
        last = "?"
        while time.monotonic() < deadline:
            try:
                last = self.scalar(
                    "SELECT pg_is_in_recovery() AND pg_is_wal_replay_paused()")
            except BackendError:
                last = "?"
                if not self.is_running():
                    tail = _sanitize(self.log_path.read_text(
                        encoding="utf-8", errors="replace")[-400:]) if self.log_path.exists() else ""
                    raise BackendError("cluster on port " + str(self.port)
                                       + " stopped during recovery: " + tail)
            if last in ("t", "true"):
                return round(time.monotonic() - started, 3)
            time.sleep(0.5)
        raise BackendError("cluster on port " + str(self.port)
                           + " did not pause at the recovery target within "
                           + str(timeout) + "s (last=" + str(last) + ")")

    def switch_wal(self, *, dbname: str = "postgres") -> str:
        return self.scalar("SELECT pg_switch_wal()", dbname=dbname)

    def current_wal_file(self, *, dbname: str = "postgres") -> str:
        return self.scalar("SELECT pg_walfile_name(pg_current_wal_lsn())", dbname=dbname)

    # -- recovery evidence -----------------------------------------------
    def recovery_lines(self) -> list:
        """Return the recovery-relevant lines of the server log, no endpoints."""
        if not self.log_path.exists():
            return []
        wanted = ("redo starts at", "redo done", "consistent recovery state",
                  "recovery stopping", "recovery target", "selected new timeline",
                  "database system is ready", "starting PostgreSQL",
                  "restored log file", "recovery ended", "promoted")
        out = []
        for line in self.log_path.read_text(encoding="utf-8", errors="replace").splitlines():
            if any(token in line for token in wanted):
                out.append(_sanitize(line.strip()))
        return out
