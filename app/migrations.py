"""Tiny migration runner keyed on SQLite's PRAGMA user_version.

Version 0 -> 1 applies schema.sql (the full v1 schema). Future schema changes add
new numbered steps to MIGRATIONS without an external migration framework.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def _apply_v1(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_PATH.read_text())


# Ordered list; index+1 is the version each step brings the DB up to.
MIGRATIONS = [_apply_v1]


def migrate(conn: sqlite3.Connection) -> int:
    """Apply any pending migrations. Returns the resulting schema version."""
    current = conn.execute("PRAGMA user_version").fetchone()
    # user_version reads back as a 1-key dict via our row factory; handle both.
    current = list(current.values())[0] if isinstance(current, dict) else current[0]

    target = len(MIGRATIONS)
    for version in range(current, target):
        MIGRATIONS[version](conn)
        conn.execute(f"PRAGMA user_version = {version + 1}")
    conn.commit()
    return target
