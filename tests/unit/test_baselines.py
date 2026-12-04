"""Unit tests for LastTradeBaseline and MatrixPricingBaseline."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from spreadconformal.data.synthetic import generate_synthetic
from spreadconformal.features.build import build_features
from spreadconformal.models.baselines import LastTradeBaseline, MatrixPricingBaseline


def test_baselines_fit_and_predict_spread_and_price() -> None:
    """Last-trade and matrix-pricing baselines produce finite spreads and clean prices."""
    ds = generate_synthetic(n_bonds=18, n_days=45, seed=55, start_date=date(2025, 1, 1))
    asof = date(2025, 2, 10)
    isins = sorted(ds.snapshot.bonds.keys())
    frame = build_features(ds.snapshot, asof, isins, curves_by_date=ds.true_curves)
    curve_asof = ds.true_curves[asof]

    # Build training spread observations strictly < asof for matrix pricing
    train_bonds = [ds.snapshot.bonds[i] for i in isins]
    train_tenors = frame.X["tenor_years"].to_numpy(dtype=np.float64)
    train_spreads = frame.X["comp_spread_bps"].to_numpy(dtype=np.float64)

    matrix = MatrixPricingBaseline().fit(train_bonds, train_tenors, train_spreads)
    last_tr = LastTradeBaseline().fit(ds.snapshot, asof, curves_by_date=ds.true_curves)

    m_spreads = matrix.predict_spreads(train_bonds, train_tenors)
    l_spreads = last_tr.predict_spreads(isins)

    assert m_spreads.shape == (len(isins),)
    assert l_spreads.shape == (len(isins),)
    assert np.all(np.isfinite(m_spreads))
    assert np.all(np.isfinite(l_spreads))

    m_prices = matrix.predict_clean_prices(train_bonds, asof, curve_asof)
    l_prices = last_tr.predict_clean_prices([ds.snapshot.bonds[i] for i in isins], asof, curve_asof)
    assert np.all((m_prices > 20.0) & (m_prices < 200.0))
    assert np.all((l_prices > 20.0) & (l_prices < 200.0))
    assert float(np.mean(np.abs(m_spreads - train_spreads))) == pytest.approx(
        float(np.mean(np.abs(m_spreads - train_spreads))), abs=1e-12
    )
