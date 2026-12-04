"""Invariant test for quantile ordering after monotone rearrangement (B-1)."""

from __future__ import annotations

import numpy as np

from spreadconformal.models.quantile_gbm import SpreadQuantileModel


def test_quantile_predictions_strictly_ordered() -> None:
    """After rearrangement, q_lo <= q_med <= q_hi holds for every row."""
    rng = np.random.default_rng(123)
    x_train = rng.normal(size=(200, 6))
    y_train = (
        80.0 + 15.0 * x_train[:, 0] + (1.0 + np.abs(x_train[:, 1])) * rng.standard_t(df=4, size=200)
    )
    x_test = rng.normal(size=(120, 6))

    model = SpreadQuantileModel().fit(x_train, y_train, alphas=(0.05, 0.5, 0.95), seed=42)
    preds = model.predict(x_test)

    assert preds.q_lo.shape == (120,)
    assert np.all(np.isfinite(preds.q_lo))
    assert np.all(np.isfinite(preds.q_med))
    assert np.all(np.isfinite(preds.q_hi))
    assert np.all(preds.q_lo <= preds.q_med)
    assert np.all(preds.q_med <= preds.q_hi)
