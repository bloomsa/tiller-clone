"""Description normalization and dedup fingerprinting.

Exact dedup uses a sha1 fingerprint of (account, date, amount, normalized description).
Near-duplicate detection (same account/date/amount, different description) is handled
by the import service against the DB; this module supplies the normalization + hash.
"""
from __future__ import annotations

import hashlib
import re

# Tokens that banks append/vary between exports and that shouldn't affect identity.
_NOISE_PATTERNS = [
    re.compile(r"\b(ref|reference|auth|authorization|conf|confirmation|trace|seq)#?\s*[:#]?\s*\w+", re.I),
    re.compile(r"\b\d{6,}\b"),          # long digit runs (ref/card/trace numbers)
    re.compile(r"\b\d{1,2}/\d{1,2}(/\d{2,4})?\b"),  # embedded dates
    re.compile(r"#\s*\d+"),             # "#1234"
    re.compile(r"\bx{2,}\d+\b", re.I),  # masked card "xxxx1234"
]
_PUNCT = re.compile(r"[^\w\s]")
_WS = re.compile(r"\s+")


def normalize_description(raw: str) -> str:
    """Lowercase, strip noise tokens/punctuation, collapse whitespace."""
    s = (raw or "").lower()
    for pat in _NOISE_PATTERNS:
        s = pat.sub(" ", s)
    s = _PUNCT.sub(" ", s)
    s = _WS.sub(" ", s).strip()
    return s


def compute_fingerprint(account_id: int, iso_date: str, amount_cents: int, description_norm: str) -> str:
    raw = f"{account_id}|{iso_date}|{amount_cents}|{description_norm}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()
