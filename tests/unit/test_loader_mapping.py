"""Unit tests for custom CSV column-mapping adapter and snapshot construction."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from spreadconformal.data.loader import (
    ColumnMapping,
    build_snapshot,
    load_bonds,
    load_curve,
    load_trades,
)


def test_column_mapping_adapter_and_snapshot(tmp_path: Path) -> None:
    """Adapter maps arbitrary evaluation CSV column names into canonical MarketSnapshot."""
    bonds_csv = tmp_path / "custom_bonds.csv"
    bonds_csv.write_text(
        "\n".join(
            [
                "sec_id,company,cred_grade,industry,cpn,freq,dc,start_dt,end_dt,par",
                "INE100,ALPHA FIN,AA+,NBFC,8.75,2,ACT/365F,2023-02-01,2028-02-01,100",
            ]
        ),
        encoding="utf-8",
    )
    trades_csv = tmp_path / "custom_trades.csv"
    trades_csv.write_text(
        "\n".join(
            [
                "sec_id,dt,clean_px,yield_pct,qty",
                "INE100,2025-03-01,101.25,,2500000",
            ]
        ),
        encoding="utf-8",
    )
    curve_csv = tmp_path / "custom_curve.csv"
    curve_csv.write_text(
        "\n".join(
            [
                "asof,mat_yrs,gsec_yld",
                "2025-03-01,1.0,6.50",
                "2025-03-01,5.0,7.05",
            ]
        ),
        encoding="utf-8",
    )

    mapping = ColumnMapping(
        bonds={
            "isin": "sec_id",
            "issuer": "company",
            "rating": "cred_grade",
            "sector": "industry",
            "coupon": "cpn",
            "frequency": "freq",
            "daycount": "dc",
            "issue_date": "start_dt",
            "maturity_date": "end_dt",
            "face": "par",
        },
        trades={
            "isin": "sec_id",
            "trade_date": "dt",
            "price": "clean_px",
            "ytm": "yield_pct",
            "volume": "qty",
        },
        curve={
            "date": "asof",
            "tenor_years": "mat_yrs",
            "yield_pct": "gsec_yld",
        },
    )

    b_res = load_bonds(bonds_csv, mapping=mapping, base_dir=tmp_path, strict=True)
    t_res = load_trades(trades_csv, mapping=mapping, base_dir=tmp_path, strict=True)
    c_res = load_curve(curve_csv, mapping=mapping, base_dir=tmp_path, strict=True)
    snap = build_snapshot(b_res, t_res, c_res)

    assert "INE100" in snap.bonds
    assert snap.bonds["INE100"].rating == "AA+"
    assert len(snap.trades) == 1
    assert date(2025, 3, 1) in snap.curves
    assert len(snap.curves[date(2025, 3, 1)]) == 2
