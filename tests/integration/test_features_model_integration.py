"""Integration test connecting M3 synthetic data, M4 features, and M5 quantile model."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from spreadconformal.data import generate_synthetic
from spreadconformal.features import build_features
from spreadconformal.models import SpreadQuantileModel


def test_features_to_quantile_model_end_to_end(tmp_path: Path) -> None:
    """Train SpreadQuantileModel on time-ordered features and verify predictions & reload."""
    ds = generate_synthetic(n_bonds=20, n_days=45, seed=314, start_date=date(2025, 1, 1))
    isins = sorted(ds.snapshot.bonds.keys())

    # Assemble time-ordered training samples from days 15..34, test on day 40
    x_frames: list[pd.DataFrame] = []
    y_vals: list[float] = []
    for offset in range(15, 35, 3):
        asof = date(2025, 1, 1) + timedelta(days=offset)
        frame = build_features(ds.snapshot, asof, isins, curves_by_date=ds.true_curves)
        x_frames.append(frame.X)
        y_vals.extend(ds.true_spreads[(isin, asof)] for isin in isins)

    x_train = pd.concat(x_frames, ignore_index=True)
    y_train = np.array(y_vals, dtype=np.float64)

    test_date = date(2025, 1, 1) + timedelta(days=40)
    test_frame = build_features(ds.snapshot, test_date, isins, curves_by_date=ds.true_curves)

    model = SpreadQuantileModel(n_estimators=80).fit(x_train, y_train, seed=1337)
    preds = model.predict(test_frame.X)
    assert np.all(preds.q_lo <= preds.q_med)
    assert np.all(preds.q_med <= preds.q_hi)

    drivers = model.top_drivers(test_frame.X.iloc[[0]], top_n=4)
    assert len(drivers) == 4
    assert all(name in x_train.columns for name, _ in drivers)

    save_dir = tmp_path / "lgb_text"
    model.save(save_dir)
    reloaded = SpreadQuantileModel.load(save_dir)
    re_preds = reloaded.predict(test_frame.X)
    assert np.allclose(preds.q_med, re_preds.q_med, atol=1e-12)
