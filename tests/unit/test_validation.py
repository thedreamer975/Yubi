"""Unit tests for multi-error data validation and malformed row handling (D-1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from spreadconformal.data.loader import load_bonds, load_curve, load_trades
from spreadconformal.errors import DataValidationError


def test_loader_collects_all_errors_with_row_numbers(tmp_path: Path) -> None:
    """Non-strict loader collects every row error with 1-based CSV row numbers."""
    bonds_csv = tmp_path / "bonds.csv"
    bonds_csv.write_text(
        "\n".join(
            [
                "isin,issuer,rating,sector,coupon,frequency,daycount,issue_date,maturity_date,face",
                "INE001,GOODCORP,AA,NBFC,8.5,2,ACT/365F,2023-01-15,2028-01-15,100.0",
                "INE002,BADCOUPON,AA,NBFC,99.0,2,ACT/365F,2023-01-15,2028-01-15,100.0",
                "INE001,DUPISIN,AAA,PSU,7.5,2,ACT/365F,2023-01-15,2028-01-15,100.0",
                "INE004,BADDATES,A,Infra,9.0,2,ACT/365F,2028-01-15,2023-01-15,100.0",
                "INE005,BADNAN,BBB,Power,nan,2,ACT/365F,2023-01-15,2028-01-15,100.0",
                "INE006,BADRATING,ZZZ,Power,8.0,2,ACT/365F,2023-01-15,2028-01-15,100.0",
            ]
        ),
        encoding="utf-8",
    )

    res = load_bonds(bonds_csv, base_dir=tmp_path, strict=False)
    assert len(res.records) == 1
    assert res.records[0].isin == "INE001"
    assert res.report.valid_count == 1
    assert res.report.is_valid is False
    error_rows = {err.row_number for err in res.report.errors}
    # Rows 3, 4, 5, 6, 7 in 1-based CSV line numbering
    assert error_rows == {3, 4, 5, 6, 7}

    with pytest.raises(DataValidationError):
        load_bonds(bonds_csv, base_dir=tmp_path, strict=True)


def test_trades_and_curve_validation_collects_bad_rows(tmp_path: Path) -> None:
    """Trades and curve loaders reject negative prices, NaN, missing price/ytm, and bad tenors."""
    trades_csv = tmp_path / "trades.csv"
    trades_csv.write_text(
        "\n".join(
            [
                "isin,trade_date,price,ytm,volume",
                "INE001,2025-02-01,99.5,,1000000",
                "INE001,2025-02-02,-10.0,,1000000",
                "INE001,2025-02-03,,,500000",
                "INE001,2025-02-04,,inf,500000",
                "INE001,2025-02-05,101.2,7.5,-200",
            ]
        ),
        encoding="utf-8",
    )
    t_res = load_trades(trades_csv, base_dir=tmp_path, strict=False)
    assert len(t_res.records) == 1
    assert {e.row_number for e in t_res.report.errors} == {3, 4, 5, 6}

    curve_csv = tmp_path / "curve.csv"
    curve_csv.write_text(
        "\n".join(
            [
                "date,tenor_years,yield_pct",
                "2025-02-01,5.0,7.1",
                "2025-02-01,-1.0,7.1",
                "0001-01-01,2.0,6.5",
            ]
        ),
        encoding="utf-8",
    )
    c_res = load_curve(curve_csv, base_dir=tmp_path, strict=False)
    assert len(c_res.records) == 1
    assert {e.row_number for e in c_res.report.errors} == {3, 4}
