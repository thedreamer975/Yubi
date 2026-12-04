"""Invariant test for bitwise determinism of LightGBM quantile predictions (B-2)."""

from __future__ import annotations

import numpy as np

from spreadconformal.models.quantile_gbm import SpreadQuantileModel


def test_quantile_model_is_bitwise_deterministic() -> None:
    """Same seed and data yield bitwise identical quantile predictions and drivers."""
    rng = np.random.default_rng(99)
    x_mat = rng.normal(size=(180, 5))
    y = 60.0 + 12.0 * x_mat[:, 0] - 8.0 * x_mat[:, 2] + rng.normal(scale=10.0, size=180)
    x_eval = rng.normal(size=(40, 5))

    m1 = SpreadQuantileModel().fit(x_mat, y, seed=1337)
    m2 = SpreadQuantileModel().fit(x_mat, y, seed=1337)
    p1 = m1.predict(x_eval)
    p2 = m2.predict(x_eval)

    assert np.array_equal(p1.q_lo, p2.q_lo)
    assert np.array_equal(p1.q_med, p2.q_med)
    assert np.array_equal(p1.q_hi, p2.q_hi)
    assert m1.top_drivers(x_eval[0], top_n=3) == m2.top_drivers(x_eval[0], top_n=3)
