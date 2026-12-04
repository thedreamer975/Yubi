"""Row-level CSV validation collecting all errors with 1-based row numbers."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import date
from typing import TypeVar

from pydantic import ValidationError

from spreadconformal.data.schema import (
    BondStatic,
    CurvePoint,
    RowError,
    Trade,
    ValidationReport,
    sanitize_text_cell,
)
from spreadconformal.errors import DataValidationError

T = TypeVar("T")


def _parse_optional_float(raw: str) -> float | None:
    stripped = raw.strip()
    if stripped == "":
        return None
    return float(stripped)


def _parse_date(raw: str) -> date:
    return date.fromisoformat(sanitize_text_cell(raw, "date", max_len=32))


def _validate_rows(
    rows: Iterable[tuple[int, dict[str, str]]],
    parser: Callable[[dict[str, str]], T],
    *,
    strict: bool = False,
) -> tuple[list[T], ValidationReport]:
    records: list[T] = []
    errors: list[RowError] = []

    for row_number, raw_row in rows:
        try:
            records.append(parser(raw_row))
        except ValidationError as exc:
            for err in exc.errors():
                loc = ".".join(str(part) for part in err.get("loc", ())) or "row"
                errors.append(
                    RowError(row_number=row_number, field=loc, message=str(err.get("msg", "")))
                )
        except ValueError as exc:
            errors.append(RowError(row_number=row_number, field="row", message=str(exc)))

    report = ValidationReport(valid_count=len(records), errors=tuple(errors))
    if strict and errors:
        preview = "; ".join(f"row {e.row_number} ({e.field}): {e.message}" for e in errors[:5])
        raise DataValidationError(f"Validation failed with {len(errors)} error(s): {preview}")
    return records, report


def validate_bond_rows(
    rows: Iterable[tuple[int, dict[str, str]]],
    *,
    strict: bool = False,
) -> tuple[list[BondStatic], ValidationReport]:
    """Validate bond static CSV rows, flagging duplicate ISINs deterministically."""
    seen_isins: set[str] = set()

    def parse_bond(raw: dict[str, str]) -> BondStatic:
        bond = BondStatic(
            isin=raw["isin"],
            issuer=raw["issuer"],
            rating=raw["rating"],
            sector=raw["sector"],
            coupon=float(raw["coupon"].strip()),
            frequency=int(raw["frequency"].strip()),
            daycount=raw["daycount"],
            issue_date=_parse_date(raw["issue_date"]),
            maturity_date=_parse_date(raw["maturity_date"]),
            face=float(raw["face"].strip()) if raw.get("face", "").strip() else 100.0,
        )
        if bond.isin in seen_isins:
            raise ValueError(f"Duplicate ISIN '{bond.isin}'.")
        seen_isins.add(bond.isin)
        return bond

    return _validate_rows(rows, parse_bond, strict=strict)


def validate_trade_rows(
    rows: Iterable[tuple[int, dict[str, str]]],
    *,
    strict: bool = False,
) -> tuple[list[Trade], ValidationReport]:
    """Validate trade CSV rows."""

    def parse_trade(raw: dict[str, str]) -> Trade:
        return Trade(
            isin=raw["isin"],
            trade_date=_parse_date(raw["trade_date"]),
            price=_parse_optional_float(raw.get("price", "")),
            ytm=_parse_optional_float(raw.get("ytm", "")),
            volume=float(raw["volume"].strip()),
        )

    return _validate_rows(rows, parse_trade, strict=strict)


def validate_curve_rows(
    rows: Iterable[tuple[int, dict[str, str]]],
    *,
    strict: bool = False,
) -> tuple[list[CurvePoint], ValidationReport]:
    """Validate G-sec yield curve CSV rows."""

    def parse_curve_point(raw: dict[str, str]) -> CurvePoint:
        return CurvePoint(
            curve_date=_parse_date(raw["date"]),
            tenor_years=float(raw["tenor_years"].strip()),
            yield_pct=float(raw["yield_pct"].strip()),
        )

    return _validate_rows(rows, parse_curve_point, strict=strict)
