"""Unit tests for CQR edge cases, small-n infinite correction, and validation."""

from __future__ import annotations

import math

import numpy as np
import pytest

from spreadconformal.conformal.cqr import apply_cqr, cqr_correction
from spreadconformal.errors import DataValidationError


def test_small_calibration_set_returns_infinite_correction() -> None:
    """When (n + 1)(1 - alpha) > n (e.g. n < 9 for alpha=0.10), cqr_correction returns +inf."""
    q_lo = np.zeros(8, dtype=np.float64)
    q_hi = np.ones(8, dtype=np.float64)
    y = np.full(8, 0.5, dtype=np.float64)
    assert math.isinf(cqr_correction(q_lo, q_hi, y, alpha=0.10))
    assert math.isinf(cqr_correction(np.empty(0), np.empty(0), np.empty(0), alpha=0.10))

    # At n=9, alpha=0.10: ceil(10 * 0.9) = 9 <= 9 => finite maximum score!
    q9 = cqr_correction(np.zeros(9), np.ones(9), np.linspace(0.0, 2.0, 9), alpha=0.10)
    assert math.isfinite(q9)
    assert q9 == pytest.approx(1.0, abs=1e-12)


def test_cqr_exact_decimal_level_and_validation_errors() -> None:
    """Exact Decimal quantile level avoids float64 1-0.7 rounding bugs; bad inputs raise."""
    # n=9, alpha=0.7 => 1 - alpha = 0.3 => ceil(10 * 0.3) = 3 (not 4 from float32/64 drift)
    scores_y = np.arange(1, 10, dtype=np.float64)  # E_i = y_i - 0 = 1..9
    q_val = cqr_correction(np.zeros(9), np.zeros(9), scores_y, alpha=0.70)
    assert q_val == pytest.approx(3.0, abs=1e-12)

    with pytest.raises(DataValidationError):
        cqr_correction(np.zeros(10), np.zeros(9), np.zeros(10), alpha=0.10)
    with pytest.raises(DataValidationError):
        cqr_correction(np.zeros(10), np.zeros(10), np.zeros(10), alpha=0.0)
    with pytest.raises(DataValidationError):
        cqr_correction(np.zeros(10), np.zeros(10), np.array([np.nan] * 10), alpha=0.10)
    with pytest.raises(DataValidationError):
        apply_cqr(np.zeros(5), np.zeros(4), 1.0)
    with pytest.raises(DataValidationError):
        apply_cqr(np.zeros(5), np.zeros(5), float("nan"))
