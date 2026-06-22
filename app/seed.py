"""Seed default categories and example AutoCat rules on first run.

Idempotent: only inserts when the tables are empty, so user edits are never clobbered.
"""
from __future__ import annotations

import sqlite3

# (name, group, is_income)
DEFAULT_CATEGORIES = [
    ("Income", "Income", 1),
    ("Transfer", "Transfer", 0),
    ("Groceries", "Food", 0),
    ("Restaurants", "Food", 0),
    ("Rent/Mortgage", "Housing", 0),
    ("Utilities", "Housing", 0),
    ("Transportation", "Transport", 0),
    ("Shopping", "Discretionary", 0),
    ("Entertainment", "Discretionary", 0),
    ("Health", "Health", 0),
    ("Uncategorized", "Other", 0),
]

# (match_type, pattern, category_name, priority)
DEFAULT_RULES = [
    ("keyword", "payroll", "Income", 10),
    ("keyword", "direct dep", "Income", 10),
    ("keyword", "transfer", "Transfer", 20),
    ("keyword", "whole foods", "Groceries", 30),
    ("keyword", "trader joe", "Groceries", 30),
    ("keyword", "safeway", "Groceries", 30),
    ("keyword", "starbucks", "Restaurants", 40),
    ("keyword", "uber eats", "Restaurants", 40),
    ("keyword", "uber", "Transportation", 50),
    ("keyword", "lyft", "Transportation", 50),
    ("keyword", "shell", "Transportation", 50),
    ("keyword", "amazon", "Shopping", 60),
    ("keyword", "netflix", "Entertainment", 70),
    ("keyword", "spotify", "Entertainment", 70),
    # Patterns match the *normalized* description, which strips punctuation
    # (so "PG&E" becomes "pg e"). Keep seed patterns in normalized form.
    ("keyword", "pg e", "Utilities", 80),
    ("keyword", "comcast", "Utilities", 80),
]


def seed_defaults(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT COUNT(*) AS n FROM category").fetchone()["n"] == 0:
        conn.executemany(
            "INSERT INTO category (name, grp, is_income) VALUES (?, ?, ?)",
            DEFAULT_CATEGORIES,
        )

    if conn.execute("SELECT COUNT(*) AS n FROM category_rule").fetchone()["n"] == 0:
        cat_ids = {
            r["name"]: r["id"]
            for r in conn.execute("SELECT id, name FROM category").fetchall()
        }
        rows = [
            (mt, pat, cat_ids[cat], prio)
            for (mt, pat, cat, prio) in DEFAULT_RULES
            if cat in cat_ids
        ]
        conn.executemany(
            "INSERT INTO category_rule (match_type, pattern, target_category_id, priority) "
            "VALUES (?, ?, ?, ?)",
            rows,
        )
    conn.commit()
