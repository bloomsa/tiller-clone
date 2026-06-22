"""Parse a bank CSV into normalized transaction rows using a BankMapping."""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation

from app.importer.fingerprint import normalize_description
from app.importer.mappings import BankMapping


@dataclass
class ParsedRow:
    date: str            # ISO YYYY-MM-DD
    amount_cents: int    # signed; negative = outflow
    description: str     # raw (joined description columns)
    description_norm: str


class ParseError(ValueError):
    pass


def _check_columns(fieldnames: list[str], m: BankMapping) -> None:
    """Verify the mapping's expected columns exist in the CSV header.

    Catches the common "wrong bank format selected" case with a clear message
    instead of failing deep in parsing with an empty value.
    """
    expected = [m.date_column, *m.description_columns]
    if m.amount_mode in ("signed", "signed_inverted"):
        expected.append(m.amount_column)
    elif m.amount_mode == "debit_credit":
        expected += [m.debit_column, m.credit_column]

    present = set(fieldnames)
    missing = [c for c in expected if c and c not in present]
    if missing:
        raise ParseError(
            f"This file does not match the '{m.label}' format. "
            f"Missing expected column(s): {', '.join(missing)}. "
            f"The file's columns are: {', '.join(fieldnames)}. "
            f"Pick a different bank format or add a mapping in config/banks.yaml."
        )


def _parse_date(value: str, formats: list[str]) -> str:
    value = (value or "").strip()
    for fmt in formats:
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    raise ParseError(f"Could not parse date {value!r} with formats {formats}")


def _to_cents(value: str) -> int:
    """Parse a money string like '$1,234.56' or '(12.30)' into cents."""
    s = (value or "").strip()
    if not s:
        return 0
    negative = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace("$", "").replace(",", "").strip()
    if not s:
        return 0
    try:
        cents = int((Decimal(s) * 100).quantize(Decimal("1")))
    except (InvalidOperation, ValueError) as e:
        raise ParseError(f"Could not parse amount {value!r}") from e
    return -cents if negative else cents


def _amount_for_row(row: dict, m: BankMapping) -> int:
    if m.amount_mode == "signed":
        return _to_cents(row.get(m.amount_column, ""))
    if m.amount_mode == "signed_inverted":
        return -_to_cents(row.get(m.amount_column, ""))
    if m.amount_mode == "debit_credit":
        debit = _to_cents(row.get(m.debit_column, ""))   # outflow, stored as magnitude
        credit = _to_cents(row.get(m.credit_column, ""))  # inflow
        # Debit columns are usually positive magnitudes; outflow is negative.
        return credit - abs(debit)
    raise ParseError(f"Unknown amount_mode {m.amount_mode!r}")


def parse_csv(content: str | bytes, mapping: BankMapping) -> list[ParsedRow]:
    if isinstance(content, bytes):
        content = content.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))
    if reader.fieldnames is None:
        raise ParseError("CSV has no header row")

    _check_columns(reader.fieldnames, mapping)

    rows: list[ParsedRow] = []
    for raw in reader:
        # Skip fully blank lines.
        if not any((v or "").strip() for v in raw.values()):
            continue
        date = _parse_date(raw.get(mapping.date_column, ""), mapping.date_formats)
        amount = _amount_for_row(raw, mapping)
        desc = " ".join(
            (raw.get(col, "") or "").strip() for col in mapping.description_columns
        ).strip()
        rows.append(
            ParsedRow(
                date=date,
                amount_cents=amount,
                description=desc,
                description_norm=normalize_description(desc),
            )
        )
    return rows
