"""Load and represent per-bank CSV column mappings from config/banks.yaml."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "banks.yaml"


@dataclass(frozen=True)
class BankMapping:
    key: str
    label: str
    date_column: str
    date_formats: list[str]
    description_columns: list[str]
    amount_mode: str  # signed | signed_inverted | debit_credit
    amount_column: str | None = None
    debit_column: str | None = None
    credit_column: str | None = None

    @classmethod
    def from_dict(cls, key: str, d: dict) -> "BankMapping":
        return cls(
            key=key,
            label=d.get("label", key),
            date_column=d["date_column"],
            date_formats=list(d.get("date_formats", ["%Y-%m-%d"])),
            description_columns=list(d["description_columns"]),
            amount_mode=d["amount_mode"],
            amount_column=d.get("amount_column"),
            debit_column=d.get("debit_column"),
            credit_column=d.get("credit_column"),
        )


def load_mappings(path: Path | str | None = None) -> dict[str, BankMapping]:
    p = Path(path) if path is not None else CONFIG_PATH
    data = yaml.safe_load(p.read_text()) or {}
    return {key: BankMapping.from_dict(key, val) for key, val in data.items()}


def get_mapping(key: str, path: Path | str | None = None) -> BankMapping:
    mappings = load_mappings(path)
    if key not in mappings:
        raise KeyError(f"Unknown bank mapping: {key!r}")
    return mappings[key]
