"""Data schemas, validation, CSV loading, and synthetic market generation."""

from __future__ import annotations

from spreadconformal.data.loader import (
    ColumnMapping,
    build_snapshot,
    load_bonds,
    load_curve,
    load_trades,
)
from spreadconformal.data.schema import (
    BondStatic,
    CurvePoint,
    LoadResult,
    MarketSnapshot,
    RowError,
    Trade,
    ValidationReport,
)
from spreadconformal.data.synthetic import (
    ShockSpec,
    SyntheticDataset,
    generate_synthetic,
    write_sample_csvs,
)
from spreadconformal.data.validation import (
    validate_bond_rows,
    validate_curve_rows,
    validate_trade_rows,
)

__all__ = [
    "BondStatic",
    "ColumnMapping",
    "CurvePoint",
    "LoadResult",
    "MarketSnapshot",
    "RowError",
    "ShockSpec",
    "SyntheticDataset",
    "Trade",
    "ValidationReport",
    "build_snapshot",
    "generate_synthetic",
    "load_bonds",
    "load_curve",
    "load_trades",
    "validate_bond_rows",
    "validate_curve_rows",
    "validate_trade_rows",
    "write_sample_csvs",
]
