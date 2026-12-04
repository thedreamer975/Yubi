"""Unit tests for quantitative evaluation metrics."""

from __future__ import annotations

import numpy as np
import pytest

from spreadconformal.errors import DataValidationError
from spreadconformal.eval.metrics import (
    coverage_rate,
    latency_percentiles,
    mae,
    mean_width,
    pinball_loss,
    rmse,
    segment_metrics,
    winkler_score,
)


def test_metrics_exact_formulas() -> None:
    """Pinball loss, Winkler score, MAE, RMSE, coverage, and latency match closed forms."""
    y = np.array([100.0, 120.0, 80.0], dtype=np.float64)
    lo = np.array([95.0, 100.0, 85.0], dtype=np.float64)
    hi = np.array([110.0, 115.0, 95.0], dtype=np.float64)

    # Row 0 covered (w=15); row 1 above hi by 5 (115); row 2 below lo by 5 (110).
    expected_winkler = (15.0 + 115.0 + 110.0) / 3.0
    assert winkler_score(y, lo, hi, alpha=0.10) == pytest.approx(expected_winkler, abs=1e-10)
    assert coverage_rate(y, lo, hi) == pytest.approx(1.0 / 3.0, abs=1e-12)
    assert mean_width(lo, hi) == pytest.approx((15.0 + 15.0 + 10.0) / 3.0, abs=1e-12)

    pred = np.array([102.0, 116.0, 84.0], dtype=np.float64)
    assert mae(y, pred) == pytest.approx((2.0 + 4.0 + 4.0) / 3.0, abs=1e-12)
    assert rmse(y, pred) == pytest.approx(np.sqrt((4.0 + 16.0 + 16.0) / 3.0), abs=1e-12)
    assert pinball_loss(np.array([10.0]), np.array([6.0]), tau=0.9) == pytest.approx(3.6, abs=1e-12)
    assert pinball_loss(np.array([6.0]), np.array([10.0]), tau=0.9) == pytest.approx(0.4, abs=1e-12)

    segs = segment_metrics(y, lo, hi, ["S1", "S1", "S2"], alpha=0.10)
    assert [s.segment for s in segs] == ["S1", "S2"]
    assert segs[0].n == 2 and segs[0].coverage == pytest.approx(0.5)

    p50, p95, p99, tput = latency_percentiles([0.010, 0.020, 0.030, 0.040])
    assert 20.0 <= p50 <= 30.0
    assert p99 >= p95 >= p50 > 0.0
    assert tput == pytest.approx(40.0, abs=1e-6)


def test_metrics_validation_guards() -> None:
    """Empty or mismatched inputs raise DataValidationError cleanly."""
    with pytest.raises(DataValidationError):
        mae(np.empty(0), np.empty(0))
    with pytest.raises(DataValidationError):
        winkler_score(np.array([1.0]), np.array([1.0]), np.array([2.0]), alpha=0.0)
    with pytest.raises(DataValidationError):
        pinball_loss(np.array([1.0]), np.array([1.0]), tau=1.5)
