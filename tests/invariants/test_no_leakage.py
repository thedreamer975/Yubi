"""Invariant test proving zero future leakage in feature construction (F-1)."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from spreadconformal.data.schema import CurvePoint, MarketSnapshot, Trade
from spreadconformal.data.synthetic import generate_synthetic
from spreadconformal.features.build import build_features


def test_features_do_not_leak_at_or_after_asof() -> None:
    """Perturbing trades or curves with timestamp >= asof leaves features identical."""
    ds = generate_synthetic(n_bonds=15, n_days=60, seed=101, start_date=date(2025, 1, 1))
    asof = date(2025, 2, 15)
    isins = sorted(ds.snapshot.bonds.keys())

    base_frame = build_features(ds.snapshot, asof, isins)

    # Corrupt EVERY trade and curve point with timestamp >= asof, plus inject a same-day own trade
    perturbed_trades: list[Trade] = []
    for tr in ds.snapshot.trades:
        if tr.trade_date >= asof:
            perturbed_trades.append(
                Trade(
                    isin=tr.isin,
                    trade_date=tr.trade_date,
                    price=55.0,
                    ytm=28.0,
                    volume=999_999_999.0,
                )
            )
        else:
            perturbed_trades.append(tr)
    # Inject own-trade on asof itself (must be ignored since own-day trade is the label).
    perturbed_trades.append(Trade(isin=isins[0], trade_date=asof, price=42.0, ytm=35.0, volume=5e8))

    perturbed_curves: dict[date, tuple[CurvePoint, ...]] = {}
    for dt, pts in ds.snapshot.curves.items():
        if dt >= asof:
            perturbed_curves[dt] = tuple(
                CurvePoint(curve_date=dt, tenor_years=p.tenor_years, yield_pct=p.yield_pct + 15.0)
                for p in pts
            )
        else:
            perturbed_curves[dt] = pts

    perturbed_snap = MarketSnapshot(
        bonds=ds.snapshot.bonds,
        trades=tuple(perturbed_trades),
        curves=perturbed_curves,
    )
    perturbed_frame = build_features(perturbed_snap, asof, isins)

    pd.testing.assert_frame_equal(base_frame.X, perturbed_frame.X)
    assert base_frame.comparables == perturbed_frame.comparables
    assert base_frame.ess == perturbed_frame.ess
    assert base_frame.days_since_last_trade == perturbed_frame.days_since_last_trade
    assert np.all(np.isfinite(base_frame.X.to_numpy(dtype=np.float64)))
