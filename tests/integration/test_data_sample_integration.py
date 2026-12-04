"""Integration tests connecting M3 data loaders/synthetic generator with M1 pricing & M2 curve."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from spreadconformal.curve import fit_nss, to_spread_bps
from spreadconformal.data import (
    build_snapshot,
    load_bonds,
    load_curve,
    load_trades,
    write_sample_csvs,
)
from spreadconformal.pricing import clean_price, year_fraction, yield_from_price


def test_committed_sample_csvs_load_and_price_cleanly(repo_root: Path) -> None:
    """Committed data/sample CSVs are < 1 MB and integrate end-to-end with M1/M2."""
    sample_dir = repo_root / "data" / "sample"
    total_bytes = sum(
        (sample_dir / f).stat().st_size for f in ("bonds.csv", "trades.csv", "curve.csv")
    )
    assert 0 < total_bytes < 1_000_000

    b_res = load_bonds(Path("bonds.csv"), base_dir=sample_dir, strict=True)
    t_res = load_trades(Path("trades.csv"), base_dir=sample_dir, strict=True)
    c_res = load_curve(Path("curve.csv"), base_dir=sample_dir, strict=True)
    snap = build_snapshot(b_res, t_res, c_res)

    assert len(snap.bonds) >= 20
    assert len(snap.trades) > 0
    assert len(snap.curves) >= 30

    sample_trade = snap.trades[0]
    bond = snap.bonds[sample_trade.isin].to_bond()
    pts = snap.curves[sample_trade.trade_date]
    curve = fit_nss(
        np.array([p.tenor_years for p in pts], dtype=np.float64),
        np.array([p.yield_pct for p in pts], dtype=np.float64),
        seed=1337,
    )
    assert sample_trade.price is not None and sample_trade.ytm is not None
    assert clean_price(bond, sample_trade.trade_date, sample_trade.ytm) == pytest.approx(
        sample_trade.price, abs=1e-3
    )
    recovered_ytm = yield_from_price(bond, sample_trade.trade_date, sample_trade.price)
    tenor = year_fraction(sample_trade.trade_date, bond.maturity_date, "ACT/365F")
    spread_bps = to_spread_bps(recovered_ytm, tenor, curve)
    assert np.isfinite(spread_bps)


def test_write_sample_csvs_roundtrip(tmp_path: Path) -> None:
    """write_sample_csvs generates valid CSVs that reload cleanly with zero errors."""
    ds = write_sample_csvs(tmp_path, n_bonds=10, n_days=20, seed=7)
    b_res = load_bonds(Path("bonds.csv"), base_dir=tmp_path, strict=True)
    t_res = load_trades(Path("trades.csv"), base_dir=tmp_path, strict=True)
    c_res = load_curve(Path("curve.csv"), base_dir=tmp_path, strict=True)
    reloaded = build_snapshot(b_res, t_res, c_res)
    assert reloaded == ds.snapshot
