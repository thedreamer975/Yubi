"""Safe column-mapping CSV loaders with size/row caps and path confinement."""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from spreadconformal.config import resolve_confined_path
from spreadconformal.data.schema import (
    BondStatic,
    CurvePoint,
    LoadResult,
    MarketSnapshot,
    Trade,
)
from spreadconformal.data.validation import (
    validate_bond_rows,
    validate_curve_rows,
    validate_trade_rows,
)
from spreadconformal.errors import DataValidationError

DEFAULT_BONDS_MAP: dict[str, str] = {
    "isin": "isin",
    "issuer": "issuer",
    "rating": "rating",
    "sector": "sector",
    "coupon": "coupon",
    "frequency": "frequency",
    "daycount": "daycount",
    "issue_date": "issue_date",
    "maturity_date": "maturity_date",
    "face": "face",
}

DEFAULT_TRADES_MAP: dict[str, str] = {
    "isin": "isin",
    "trade_date": "trade_date",
    "price": "price",
    "ytm": "ytm",
    "volume": "volume",
}

DEFAULT_CURVE_MAP: dict[str, str] = {
    "date": "date",
    "tenor_years": "tenor_years",
    "yield_pct": "yield_pct",
}


class ColumnMapping(BaseModel):
    """Maps canonical field names to CSV column headers in external evaluation files."""

    model_config = ConfigDict(frozen=True)

    bonds: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_BONDS_MAP))
    trades: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_TRADES_MAP))
    curve: dict[str, str] = Field(default_factory=lambda: dict(DEFAULT_CURVE_MAP))


def _read_mapped_csv_rows(
    path: Path,
    col_map: dict[str, str],
    *,
    optional_fields: frozenset[str] = frozenset(),
    base_dir: Path | None = None,
    max_file_mb: int = 50,
    max_rows: int = 500_000,
) -> list[tuple[int, dict[str, str]]]:
    target = resolve_confined_path(path, base_dir) if base_dir is not None else path.resolve()
    if not target.is_file():
        raise DataValidationError(f"CSV file not found: '{target.name}'.")

    max_bytes = max_file_mb * 1024 * 1024
    if target.stat().st_size > max_bytes:
        raise DataValidationError(f"File '{target.name}' exceeds size limit ({max_file_mb} MB).")

    rows: list[tuple[int, dict[str, str]]] = []
    with target.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise DataValidationError(f"CSV file '{target.name}' is missing a header row.")

        available = set(reader.fieldnames)
        missing = [
            src_col
            for canonical, src_col in col_map.items()
            if canonical not in optional_fields and src_col not in available
        ]
        if missing:
            raise DataValidationError(
                f"CSV file '{target.name}' missing required columns: {missing}."
            )

        for idx, raw in enumerate(reader, start=2):
            if len(rows) >= max_rows:
                raise DataValidationError(
                    f"File '{target.name}' exceeds maximum row limit ({max_rows})."
                )
            mapped: dict[str, str] = {}
            for canonical, src_col in col_map.items():
                val = raw.get(src_col)
                mapped[canonical] = "" if val is None else str(val)
            rows.append((idx, mapped))

    return rows


def load_bonds(
    path: Path,
    mapping: ColumnMapping | None = None,
    *,
    base_dir: Path | None = None,
    max_file_mb: int = 50,
    max_rows: int = 500_000,
    strict: bool = False,
) -> LoadResult[BondStatic]:
    """Load and validate bond static rows from CSV."""
    col_map = (mapping or ColumnMapping()).bonds
    rows = _read_mapped_csv_rows(
        path,
        col_map,
        optional_fields=frozenset({"face"}),
        base_dir=base_dir,
        max_file_mb=max_file_mb,
        max_rows=max_rows,
    )
    records, report = validate_bond_rows(rows, strict=strict)
    return LoadResult(records=tuple(records), report=report)


def load_trades(
    path: Path,
    mapping: ColumnMapping | None = None,
    *,
    base_dir: Path | None = None,
    max_file_mb: int = 50,
    max_rows: int = 500_000,
    strict: bool = False,
) -> LoadResult[Trade]:
    """Load and validate trade rows from CSV."""
    col_map = (mapping or ColumnMapping()).trades
    rows = _read_mapped_csv_rows(
        path,
        col_map,
        optional_fields=frozenset({"price", "ytm"}),
        base_dir=base_dir,
        max_file_mb=max_file_mb,
        max_rows=max_rows,
    )
    records, report = validate_trade_rows(rows, strict=strict)
    return LoadResult(records=tuple(records), report=report)


def load_curve(
    path: Path,
    mapping: ColumnMapping | None = None,
    *,
    base_dir: Path | None = None,
    max_file_mb: int = 50,
    max_rows: int = 500_000,
    strict: bool = False,
) -> LoadResult[CurvePoint]:
    """Load and validate benchmark yield curve points from CSV."""
    col_map = (mapping or ColumnMapping()).curve
    rows = _read_mapped_csv_rows(
        path,
        col_map,
        base_dir=base_dir,
        max_file_mb=max_file_mb,
        max_rows=max_rows,
    )
    records, report = validate_curve_rows(rows, strict=strict)
    return LoadResult(records=tuple(records), report=report)


def build_snapshot(
    bonds_res: LoadResult[BondStatic],
    trades_res: LoadResult[Trade],
    curve_res: LoadResult[CurvePoint],
) -> MarketSnapshot:
    """Assemble deterministically sorted `MarketSnapshot` from validated load results."""
    bonds = {b.isin: b for b in sorted(bonds_res.records, key=lambda x: x.isin)}
    trades = tuple(sorted(trades_res.records, key=lambda t: (t.trade_date, t.isin, t.volume)))
    grouped: dict[date, list[CurvePoint]] = defaultdict(list)
    for pt in curve_res.records:
        grouped[pt.curve_date].append(pt)
    curves = {
        dt: tuple(sorted(pts, key=lambda p: p.tenor_years)) for dt, pts in sorted(grouped.items())
    }
    return MarketSnapshot(bonds=bonds, trades=trades, curves=curves)
