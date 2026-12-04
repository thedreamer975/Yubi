"""Unit tests for Mondrian pooled fallback, segment accounting, and error handling."""

from __future__ import annotations

import math

import numpy as np
import pytest

from spreadconformal.conformal.mondrian import MondrianCQR, make_segment_key
from spreadconformal.errors import DataValidationError


def test_mondrian_falls_back_to_pooled_below_n_min_and_for_unseen_segments() -> None:
    """Segments with n < n_min and unseen segments fall back to POOLED correction."""
    assert make_segment_key("AA", "LIQ_LOW") == "AA|LIQ_LOW"

    segs = ["AAA_AA|LIQ_HIGH"] * 40 + ["BBB_HY|LIQ_LOW"] * 12
    q_lo = np.zeros(52, dtype=np.float64)
    q_hi = np.full(52, 10.0, dtype=np.float64)
    y = np.concatenate([np.full(40, 5.0), np.full(12, 30.0)])

    cal = MondrianCQR().fit(segs, q_lo, q_hi, y, alpha=0.10, n_min=30)
    assert cal.segment_counts == {"AAA_AA|LIQ_HIGH": 40, "BBB_HY|LIQ_LOW": 12}
    assert math.isfinite(cal.median_width_for_segment("AAA_AA|LIQ_HIGH"))
    assert math.isfinite(cal.median_width_for_segment("UNSEEN"))

    large_iv = cal.interval("AAA_AA|LIQ_HIGH", 0.0, 10.0, q_med=5.0)
    assert large_iv.calibration_segment == "AAA_AA|LIQ_HIGH"
    assert large_iv.used_pooled_fallback is False
    assert large_iv.segment_n == 40
    assert large_iv.q_used == pytest.approx(-5.0, abs=1e-12)
    assert large_iv.lo <= 5.0 <= large_iv.hi

    small_iv = cal.interval("BBB_HY|LIQ_LOW", 0.0, 10.0, q_med=5.0)
    assert small_iv.calibration_segment == "POOLED"
    assert small_iv.used_pooled_fallback is True
    assert small_iv.segment_n == 12
    assert small_iv.q_used == pytest.approx(cal.pooled_q, abs=1e-12)

    unseen_iv = cal.interval("A|LIQ_HIGH", 0.0, 10.0, q_med=5.0)
    assert unseen_iv.calibration_segment == "POOLED"
    assert unseen_iv.used_pooled_fallback is True
    assert unseen_iv.segment_n == 0


def test_mondrian_validation_and_tiny_pooled_inf() -> None:
    """Invalid inputs raise DataValidationError; tiny pooled n yields +inf correction."""
    cal_tiny = MondrianCQR().fit(
        ["A|LIQ_LOW"] * 5,
        np.zeros(5),
        np.ones(5),
        np.zeros(5),
        alpha=0.10,
        n_min=30,
    )
    assert math.isinf(cal_tiny.pooled_q)
    iv = cal_tiny.interval("A|LIQ_LOW", 0.0, 1.0)
    assert math.isinf(iv.q_used)
    assert np.isneginf(iv.lo) and np.isposinf(iv.hi)

    with pytest.raises(DataValidationError):
        MondrianCQR().interval("A|LIQ_LOW", 0.0, 1.0)
    with pytest.raises(DataValidationError):
        MondrianCQR().fit(["A"], np.zeros(2), np.ones(2), np.zeros(2))
    with pytest.raises(DataValidationError):
        MondrianCQR().fit(["A"] * 5, np.zeros(5), np.ones(5), np.zeros(5), n_min=0)
