import pytest

from app.importer.fingerprint import compute_fingerprint, normalize_description
from app.importer.mappings import BankMapping
from app.importer.parser import ParseError, parse_csv


def _signed_mapping():
    return BankMapping(
        key="t", label="t", date_column="Date", date_formats=["%m/%d/%Y", "%Y-%m-%d"],
        description_columns=["Description"], amount_mode="signed", amount_column="Amount",
    )


def _debit_credit_mapping():
    return BankMapping(
        key="t", label="t", date_column="Date", date_formats=["%Y-%m-%d"],
        description_columns=["Description"], amount_mode="debit_credit",
        debit_column="Debit", credit_column="Credit",
    )


def test_parse_signed_amounts_and_dates():
    csv = "Date,Description,Amount\n01/15/2026,Whole Foods,-52.30\n01/16/2026,Payroll,2000.00\n"
    rows = parse_csv(csv, _signed_mapping())
    assert len(rows) == 2
    assert rows[0].date == "2026-01-15"
    assert rows[0].amount_cents == -5230
    assert rows[1].amount_cents == 200000


def test_parse_debit_credit_columns():
    csv = "Date,Description,Debit,Credit\n2026-01-15,Coffee,4.50,\n2026-01-16,Refund,,10.00\n"
    rows = parse_csv(csv, _debit_credit_mapping())
    assert rows[0].amount_cents == -450   # debit -> outflow
    assert rows[1].amount_cents == 1000   # credit -> inflow


def test_parse_handles_currency_formatting():
    csv = 'Date,Description,Amount\n2026-01-15,Rent,"($1,200.00)"\n'
    m = _signed_mapping()
    rows = parse_csv(csv, m)
    assert rows[0].amount_cents == -120000


def _inverted_mapping():
    return BankMapping(
        key="t", label="Discover-like", date_column="Trans. Date",
        date_formats=["%m/%d/%Y"], description_columns=["Description"],
        amount_mode="signed_inverted", amount_column="Amount",
    )


def test_signed_inverted_flips_signs():
    # Credit-card export: purchases positive, payments negative.
    csv = "Trans. Date,Description,Amount\n01/01/2026,Coffee,3.00\n01/05/2026,Payment,-27.97\n"
    rows = parse_csv(csv, _inverted_mapping())
    assert rows[0].amount_cents == -300    # purchase -> outflow
    assert rows[1].amount_cents == 2797    # payment -> inflow


def test_wrong_format_raises_clear_error_not_keyerror():
    # generic_signed expects "Date"/"Amount"; this file has neither.
    csv = "Trans. Date,Post Date,Description,Amount,Category\n01/01/2026,01/01/2026,X,1.00,Y\n"
    with pytest.raises(ParseError) as exc:
        parse_csv(csv, _signed_mapping())
    msg = str(exc.value)
    assert "Date" in msg and "Trans. Date" in msg  # names the missing + actual columns


def test_normalize_strips_noise_tokens():
    a = normalize_description("AMAZON.COM*REF#12345 Seattle WA")
    b = normalize_description("AMAZON.COM*REF#99999 Seattle WA")
    assert a == b  # differing ref numbers normalize identically
    assert "amazon" in a


def test_fingerprint_stable_and_distinct():
    fp1 = compute_fingerprint(1, "2026-01-15", -5230, "whole foods")
    fp2 = compute_fingerprint(1, "2026-01-15", -5230, "whole foods")
    fp3 = compute_fingerprint(1, "2026-01-15", -5231, "whole foods")
    assert fp1 == fp2
    assert fp1 != fp3
