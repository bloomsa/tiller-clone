-- Tiller-clone schema. Applied by app/migrations.py and versioned via
-- PRAGMA user_version. This file represents schema version 1 (the full v1 schema).

CREATE TABLE IF NOT EXISTS account (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE,
    type        TEXT NOT NULL DEFAULT 'checking',  -- checking | credit | savings
    institution TEXT
);

CREATE TABLE IF NOT EXISTS category (
    id        INTEGER PRIMARY KEY,
    name      TEXT NOT NULL UNIQUE,
    grp       TEXT,                       -- group, e.g. "Food", "Housing"
    is_income INTEGER NOT NULL DEFAULT 0  -- bool
);

CREATE TABLE IF NOT EXISTS import_batch (
    id            INTEGER PRIMARY KEY,
    bank_key      TEXT NOT NULL,
    filename      TEXT NOT NULL,
    row_count     INTEGER NOT NULL DEFAULT 0,
    inserted_count INTEGER NOT NULL DEFAULT 0,
    skipped_dupes INTEGER NOT NULL DEFAULT 0,
    flagged_count INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS txn (
    id                   INTEGER PRIMARY KEY,
    account_id           INTEGER NOT NULL REFERENCES account(id),
    date                 TEXT NOT NULL,            -- ISO YYYY-MM-DD
    amount               INTEGER NOT NULL,          -- signed cents; negative = outflow
    description          TEXT NOT NULL,             -- raw
    description_norm     TEXT NOT NULL,             -- normalized for fingerprint/matching
    merchant             TEXT,
    category_id          INTEGER REFERENCES category(id),
    manually_categorized INTEGER NOT NULL DEFAULT 0,-- bool: sticky against rule re-runs
    fingerprint          TEXT NOT NULL,
    import_batch_id      INTEGER REFERENCES import_batch(id),
    notes                TEXT,
    is_duplicate_flag    INTEGER NOT NULL DEFAULT 0,-- bool: near-dup needing review
    created_at           TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Exact re-import dedup: a given fingerprint exists at most once.
CREATE UNIQUE INDEX IF NOT EXISTS idx_txn_fingerprint ON txn(fingerprint);
-- Near-duplicate detection: same account/date/amount, different description.
CREATE INDEX IF NOT EXISTS idx_txn_near ON txn(account_id, date, amount);
CREATE INDEX IF NOT EXISTS idx_txn_date ON txn(date);
CREATE INDEX IF NOT EXISTS idx_txn_category ON txn(category_id);

CREATE TABLE IF NOT EXISTS category_rule (
    id                 INTEGER PRIMARY KEY,
    match_type         TEXT NOT NULL DEFAULT 'keyword', -- keyword | regex
    pattern            TEXT NOT NULL,
    target_category_id INTEGER NOT NULL REFERENCES category(id),
    priority           INTEGER NOT NULL DEFAULT 100,    -- lower = evaluated first
    active             INTEGER NOT NULL DEFAULT 1
);
