"""SQLite access layer (stdlib sqlite3, no ORM).

Connections use a Row factory so rows behave like dicts. Foreign keys are enabled
per-connection. Query helpers keep raw SQL out of the route handlers.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tiller.db"


def _dict_factory(cursor: sqlite3.Cursor, row: tuple) -> dict[str, Any]:
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}


def connect(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open a connection with sane defaults (dict rows, FKs on, WAL)."""
    path = Path(db_path) if db_path is not None else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False: Starlette may run a sync request handler and its
    # dependency teardown on different threadpool threads. Each request still gets
    # its own connection (see deps.get_db), so there is no cross-request sharing.
    conn = sqlite3.connect(
        path, detect_types=sqlite3.PARSE_DECLTYPES, check_same_thread=False
    )
    conn.row_factory = _dict_factory
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextmanager
def get_conn(db_path: Path | str | None = None) -> Iterator[sqlite3.Connection]:
    """Connection context manager that commits on success, rolls back on error."""
    conn = connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# --- thin query helpers -------------------------------------------------------

def query_all(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict]:
    return conn.execute(sql, params).fetchall()


def query_one(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> dict | None:
    return conn.execute(sql, params).fetchone()


def execute(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> int:
    """Run a write statement, returning lastrowid."""
    return conn.execute(sql, params).lastrowid
