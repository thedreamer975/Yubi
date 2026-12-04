"""Security tests for CSV formula injection rejection in text fields (D-2)."""

from __future__ import annotations

from pathlib import Path

import pytest

from spreadconformal.data.loader import load_bonds, load_trades
from spreadconformal.errors import DataValidationError


@pytest.mark.parametrize(
    "payload",
    [
        "=cmd|'/C calc'!A0",
        "+SUM(1+1)",
        "-1+1",
        "@SUM(A1:A2)",
        "\t=1+1",
        "\r=cmd",
    ],
)
def test_csv_formula_injection_rejected_in_text_fields(tmp_path: Path, payload: str) -> None:
    """Leading formula characters in text cells are flagged and rejected."""
    bonds_csv = tmp_path / "inj_bonds.csv"
    bonds_csv.write_text(
        "\n".join(
            [
                "isin,issuer,rating,sector,coupon,frequency,daycount,issue_date,maturity_date,face",
                f'INE001,"{payload}",AA,NBFC,8.5,2,ACT/365F,2023-01-15,2028-01-15,100.0',
            ]
        ),
        encoding="utf-8",
    )
    res = load_bonds(bonds_csv, base_dir=tmp_path, strict=False)
    assert len(res.records) == 0
    assert len(res.report.errors) == 1
    assert "injection" in res.report.errors[0].message.lower()

    trades_csv = tmp_path / "inj_trades.csv"
    trades_csv.write_text(
        "\n".join(
            [
                "isin,trade_date,price,ytm,volume",
                f'"{payload}",2025-02-01,99.5,8.2,100000',
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(DataValidationError):
        load_trades(trades_csv, base_dir=tmp_path, strict=True)
