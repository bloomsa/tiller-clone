"""AutoCat rule engine: map a transaction description to a category id.

Rules are evaluated in ascending priority order (lower priority number first);
the first match wins. Matching is done against the normalized description.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass


@dataclass
class Rule:
    id: int
    match_type: str   # keyword | regex
    pattern: str
    target_category_id: int
    priority: int

    def matches(self, description_norm: str) -> bool:
        if self.match_type == "regex":
            try:
                return re.search(self.pattern, description_norm, re.I) is not None
            except re.error:
                return False
        # keyword: substring match against the (already lowercased) normalized desc
        return self.pattern.strip().lower() in description_norm


def load_rules(conn: sqlite3.Connection) -> list[Rule]:
    rows = conn.execute(
        "SELECT id, match_type, pattern, target_category_id, priority "
        "FROM category_rule WHERE active = 1 ORDER BY priority ASC, id ASC"
    ).fetchall()
    return [Rule(**r) for r in rows]


def categorize(description_norm: str, rules: list[Rule]) -> int | None:
    """Return the category id of the first matching rule, or None."""
    for rule in rules:
        if rule.matches(description_norm):
            return rule.target_category_id
    return None


def rerun_rules(conn: sqlite3.Connection, only_uncategorized: bool = True) -> int:
    """Re-apply rules to existing transactions. Never overrides manual assignments.

    Returns the number of transactions updated.
    """
    rules = load_rules(conn)
    if not rules:
        return 0

    where = "WHERE manually_categorized = 0"
    if only_uncategorized:
        where += " AND category_id IS NULL"
    txns = conn.execute(
        f"SELECT id, description_norm, category_id FROM txn {where}"
    ).fetchall()

    updated = 0
    for t in txns:
        new_cat = categorize(t["description_norm"], rules)
        if new_cat is not None and new_cat != t["category_id"]:
            conn.execute(
                "UPDATE txn SET category_id = ? WHERE id = ?", (new_cat, t["id"])
            )
            updated += 1
    conn.commit()
    return updated
