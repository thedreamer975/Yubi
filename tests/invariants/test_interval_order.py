"""Invariant test for conformal interval ordering (M-1)."""

from __future__ import annotations

import math

import numpy as np

from spreadconformal.conformal.cqr import apply_cqr


def test_cqr_interval_always_preserves_order() -> None:
    """apply_cqr guarantees lo <= point <= hi for positive, negative, and infinite Q."""
    q_lo = np.array([90.0, 120.0, 45.0], dtype=np.float64)
    q_med = np.array([100.0, 125.0, 50.0], dtype=np.float64)
    q_hi = np.array([115.0, 140.0, 60.0], dtype=np.float64)

    for q_val in (-15.0, -3.0, 0.0, 8.5):
        lo, hi = apply_cqr(q_lo, q_hi, q_val, q_med=q_med)
        assert np.all(lo <= q_med)
        assert np.all(q_med <= hi)
        assert np.all(lo <= hi)

    lo_no_med, hi_no_med = apply_cqr(q_lo, q_hi, -30.0)
    assert np.all(lo_no_med <= hi_no_med)

    lo_inf, hi_inf = apply_cqr(q_lo, q_hi, math.inf, q_med=q_med)
    assert np.all(np.isneginf(lo_inf))
    assert np.all(np.isposinf(hi_inf))
