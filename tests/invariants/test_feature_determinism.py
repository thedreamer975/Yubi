"""Invariant test for feature determinism and input row-order independence (F-2)."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from spreadconformal.data.schema import MarketSnapshot
from spreadconformal.data.synthetic import generate_synthetic
from spreadconformal.features.build import build_features


def test_feature_build_is_deterministic_and_order_independent() -> None:
    """Permuting input bonds, trades, and curve rows yields identical features."""
    ds = generate_synthetic(n_bonds=14, n_days=50, seed=202, start_date=date(2025, 1, 1))
    asof = date(2025, 2, 10)
    isins = sorted(ds.snapshot.bonds.keys())

    f1 = build_features(ds.snapshot, asof, isins)
    f2 = build_features(ds.snapshot, asof, isins)
    pd.testing.assert_frame_equal(f1.X, f2.X)

    rng = np.random.default_rng(77)
    shuffled_bonds = {k: ds.snapshot.bonds[k] for k in reversed(list(ds.snapshot.bonds.keys()))}
    trade_indices = rng.permutation(len(ds.snapshot.trades))
    shuffled_trades = tuple(ds.snapshot.trades[int(i)] for i in trade_indices)
    shuffled_curves = {
        dt: tuple(reversed(pts)) for dt, pts in reversed(list(ds.snapshot.curves.items()))
    }

    shuffled_snap = MarketSnapshot(
        bonds=shuffled_bonds,
        trades=shuffled_trades,
        curves=shuffled_curves,
    )
    f_shuffled = build_features(shuffled_snap, asof, isins)
    pd.testing.assert_frame_equal(f1.X, f_shuffled.X)
    assert f1.ess == f_shuffled.ess
    assert f1.comparables == f_shuffled.comparables
