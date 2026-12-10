"""SQLite connection factory and unit-of-work. All SQL in the project lives in this package."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from veribot.errors import IntegrityRejected, PersistenceFailure, RepositoryBusy

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 1


def _translate(exc: sqlite3.Error) -> Exception:
    text = str(exc).lower()
    if isinstance(exc, sqlite3.OperationalError) and ("locked" in text or "busy" in text):
        return RepositoryBusy("The database is busy with another writer. Please retry.")
    if isinstance(exc, sqlite3.IntegrityError):
        if "foreign key" in text:
            return IntegrityRejected("A referenced record does not exist or belongs to a different project.")
        if "unique" in text:
            return IntegrityRejected("That record already exists (duplicate key or link).")
        if "check constraint" in text:
            return IntegrityRejected("A value is outside the allowed set.")
        return IntegrityRejected("The database rejected the change.")
    if "append-only" in text or "immutable" in text or "cannot be made valid" in text:
        return IntegrityRejected("History is append-only: that record cannot be altered or deleted.")
    return PersistenceFailure("The database operation failed; no change was saved.")


class Database:
    """Owns the file path and hands out connections / units of work."""

    def __init__(self, path: str | Path, busy_timeout_s: float = 5.0):
        self.path = str(path)
        self.busy_timeout_s = busy_timeout_s

    def connect(self) -> sqlite3.Connection:
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path, timeout=self.busy_timeout_s, isolation_level=None,
                               check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")          # every connection (D2 data model)
        if self.path != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def initialise(self) -> None:
        conn = self.connect()
        try:
            conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        finally:
            conn.close()

    @contextmanager
    def unit_of_work(self, write: bool = True) -> Iterator["UnitOfWork"]:
        """BEGIN IMMEDIATE for writes (reserves the writer); plain BEGIN for reads.

        Commit on clean exit, rollback on any exception. Failures are translated to typed errors.
        """
        conn = self.connect()
        uow = UnitOfWork(conn)
        try:
            try:
                conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            except sqlite3.Error as exc:
                raise _translate(exc) from exc
            try:
                yield uow
                conn.execute("COMMIT")
            except sqlite3.Error as exc:
                _rollback(conn)
                raise _translate(exc) from exc
            except BaseException:
                _rollback(conn)
                raise
        finally:
            conn.close()

    def read(self):
        return self.unit_of_work(write=False)

    @contextmanager
    def scope(self, uow: "UnitOfWork | None" = None):
        """Join an existing unit of work (caller commits) or open a new write transaction."""
        if uow is not None:
            yield uow
        else:
            with self.unit_of_work() as fresh:
                yield fresh


def _rollback(conn: sqlite3.Connection) -> None:
    try:
        conn.execute("ROLLBACK")
    except sqlite3.Error:
        pass


class UnitOfWork:
    """Bundle of repositories sharing one connection and one transaction."""

    def __init__(self, conn: sqlite3.Connection):
        from veribot.repositories import sqlite_repos as r
        self.conn = conn
        self.projects = r.ProjectRepo(conn)
        self.revisions = r.RevisionRepo(conn)
        self.requirements = r.RequirementRepo(conn)
        self.tests = r.TestCaseRepo(conn)
        self.links = r.LinkRepo(conn)
        self.runs = r.RunRepo(conn)
        self.defects = r.DefectRepo(conn)
        self.events = r.EventRepo(conn)
        self.exec_log = r.ExecLogRepo(conn)
        self.search = r.SearchRepo(conn)
