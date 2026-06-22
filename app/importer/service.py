"""Import orchestration: parse a CSV, dedup, auto-categorize, persist a batch.

Two phases so the UI can preview before committing:
  - prepare(): parse + classify each row as new / exact-dupe / near-dupe (no writes)
  - commit():  persist the prepared rows as an ImportBatch
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from app import categorize
from app.importer.fingerprint import compute_fingerprint
from app.importer.mappings import get_mapping
from app.importer.parser import parse_csv


@dataclass
class PreparedRow:
    date: str
    amount_cents: int
    description: str
    description_norm: str
    fingerprint: str
    status: str            # "new" | "exact_dupe" | "near_dupe"
    category_id: int | None


@dataclass
class ImportPreview:
    account_id: int
    bank_key: str
    filename: str
    rows: list[PreparedRow] = field(default_factory=list)

    @property
    def new_count(self) -> int:
        return sum(1 for r in self.rows if r.status == "new")

    @property
    def dupe_count(self) -> int:
        return sum(1 for r in self.rows if r.status == "exact_dupe")

    @property
    def near_dupe_count(self) -> int:
        return sum(1 for r in self.rows if r.status == "near_dupe")


def prepare(
    conn: sqlite3.Connection,
    content: str | bytes,
    bank_key: str,
    account_id: int,
    filename: str,
) -> ImportPreview:
    mapping = get_mapping(bank_key)
    parsed = parse_csv(content, mapping)
    rules = categorize.load_rules(conn)

    preview = ImportPreview(account_id=account_id, bank_key=bank_key, filename=filename)
    # Track fingerprints seen within this same file so intra-file repeats are dupes too.
    seen_in_file: set[str] = set()

    for row in parsed:
        fp = compute_fingerprint(account_id, row.date, row.amount_cents, row.description_norm)

        if fp in seen_in_file or _fingerprint_exists(conn, fp):
            status = "exact_dupe"
        elif _near_dupe_exists(conn, account_id, row.date, row.amount_cents):
            status = "near_dupe"
        else:
            status = "new"
        seen_in_file.add(fp)

        cat = categorize.categorize(row.description_norm, rules)
        preview.rows.append(
            PreparedRow(
                date=row.date,
                amount_cents=row.amount_cents,
                description=row.description,
                description_norm=row.description_norm,
                fingerprint=fp,
                status=status,
                category_id=cat,
            )
        )
    return preview


def commit(conn: sqlite3.Connection, preview: ImportPreview) -> int:
    """Persist non-exact-dupe rows as a new ImportBatch. Returns batch id."""
    to_insert = [r for r in preview.rows if r.status != "exact_dupe"]
    flagged = sum(1 for r in to_insert if r.status == "near_dupe")

    batch_id = conn.execute(
        "INSERT INTO import_batch (bank_key, filename, row_count, inserted_count, "
        "skipped_dupes, flagged_count) VALUES (?, ?, ?, ?, ?, ?)",
        (
            preview.bank_key,
            preview.filename,
            len(preview.rows),
            len(to_insert),
            preview.dupe_count,
            flagged,
        ),
    ).lastrowid

    conn.executemany(
        "INSERT INTO txn (account_id, date, amount, description, description_norm, "
        "category_id, fingerprint, import_batch_id, is_duplicate_flag) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                preview.account_id,
                r.date,
                r.amount_cents,
                r.description,
                r.description_norm,
                r.category_id,
                r.fingerprint,
                batch_id,
                1 if r.status == "near_dupe" else 0,
            )
            for r in to_insert
        ],
    )
    conn.commit()
    return batch_id


def undo_batch(conn: sqlite3.Connection, batch_id: int) -> None:
    conn.execute("DELETE FROM txn WHERE import_batch_id = ?", (batch_id,))
    conn.execute("DELETE FROM import_batch WHERE id = ?", (batch_id,))
    conn.commit()


def _fingerprint_exists(conn: sqlite3.Connection, fp: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM txn WHERE fingerprint = ? LIMIT 1", (fp,)
    ).fetchone() is not None


def _near_dupe_exists(conn: sqlite3.Connection, account_id: int, date: str, amount: int) -> bool:
    return conn.execute(
        "SELECT 1 FROM txn WHERE account_id = ? AND date = ? AND amount = ? LIMIT 1",
        (account_id, date, amount),
    ).fetchone() is not None
