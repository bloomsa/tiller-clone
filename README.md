# Tiller Clone

A personal, local budgeting app in the spirit of [Tiller](https://www.tillerhq.com/) —
but CSV-import based instead of automatic bank syncing. Import your bank/credit-card CSV
exports, de-duplicate overlapping date ranges automatically, auto-categorize with rules,
and explore spending and cash-flow charts. Single user, runs entirely on your machine.

## Stack

- **FastAPI** + **uvicorn**, server-rendered **Jinja** templates, **Chart.js** (vendored).
- **SQLite** via the stdlib `sqlite3` module — no ORM. Schema in `app/schema.sql`,
  versioned by a tiny `PRAGMA user_version` runner (`app/migrations.py`).
- Managed with **uv**.

## Setup & run

```bash
uv sync                                  # install deps into .venv
uv run uvicorn app.main:app --reload     # http://127.0.0.1:8000
```

On first launch the DB is created at `data/tiller.db`, migrations run, and a set of
default categories + example AutoCat rules are seeded. The `data/` directory (DB +
uploaded CSV archive) is gitignored.

## Using it

1. **Add an account** and **import a CSV** on the *Import* page. Pick the matching bank
   format, upload, review the preview (new / duplicates / flagged counts), then confirm.
2. Re-import freely — overlapping date ranges are handled (see Dedup below).
3. **Transactions**: filter by date/account/category or "flagged only"; recategorize any
   row inline.
4. **Rules**: add keyword/regex AutoCat rules and re-run them over existing transactions.
5. **Dashboard**: spending-by-category (click a slice to drill into its transactions) and
   monthly income/expense + net cash-flow charts, with shared date/account filters.

## Dedup behaviour

Each transaction gets a fingerprint of `account + date + amount + normalized description`
(the normalizer lowercases and strips punctuation and noise tokens like ref/auth/trace
numbers). On import:

- **Exact duplicate** (fingerprint already present) → skipped. Re-importing the same file
  inserts 0 rows, so you never need a perfectly unique date range.
- **Near-duplicate** (same account+date+amount, but a different description that doesn't
  normalize to a match) → inserted but **flagged for review** rather than silently
  dropped. Find these via the "flagged only" filter on the Transactions page.

## Bank CSV formats

Column mappings live in `config/banks.yaml`. Add a block per bank specifying the date
column + formats, description column(s), and amount handling (single signed column or
separate debit/credit columns). No code changes needed for a new bank.

## Categorization

Keyword/regex rules (evaluated by ascending priority, first match wins) run on import and
on demand. Patterns match the **normalized** description (lowercased, punctuation
stripped). Manually recategorizing a transaction makes it **sticky** — rule re-runs never
override a manual assignment.

## Tests

```bash
uv run pytest
```

Covers CSV parsing (signed vs. debit/credit, currency formatting, date formats),
fingerprint normalization, dedup idempotency, near-duplicate flagging, undo, rule
priority + manual stickiness, analytics aggregations, and a full HTTP flow via
`TestClient`. Sample fixtures (two overlapping bank exports) are in `tests/fixtures/`.

## Not included (yet)

Budget-vs-actual tracking, net-worth/balance tracking, transaction splits, and automatic
bank sync. The schema leaves room (category groups, account types) to add these later.
```
