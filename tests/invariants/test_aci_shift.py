"""Invariant tests for Adaptive Conformal Inference under distribution shift (M-9)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from spreadconformal.conformal.aci import ACI
from spreadconformal.conformal.cqr import apply_cqr, cqr_correction
from spreadconformal.errors import DataValidationError


def test_aci_controls_long_run_miscoverage_under_injected_shift() -> None:
    """Under a sudden regime shift, ACI achieves |mean(err) - alpha| <= O(1/(gamma*T))."""
    rng = np.random.default_rng(42)
    alpha = 0.10
    gamma = 0.02
    n_cal = 250
    t_total = 800
    shift_at = 200

    # Calibration residuals from pre-shift regime
    cal_q_lo = np.full(n_cal, -10.0, dtype=np.float64)
    cal_q_hi = np.full(n_cal, 10.0, dtype=np.float64)
    cal_y = rng.normal(loc=0.0, scale=8.0, size=n_cal)
    static_q = cqr_correction(cal_q_lo, cal_q_hi, cal_y, alpha)

    aci = ACI(alpha=alpha, gamma=gamma)
    aci_errs: list[float] = []
    static_errs: list[float] = []

    # Sliding calibration window of recent scores (size n_cal)
    recent_q_lo = list(cal_q_lo)
    recent_q_hi = list(cal_q_hi)
    recent_y = list(cal_y)

    for step in range(t_total):
        # Sudden regime shift at t=200: 3x volatility + 25 bps mean jump
        if step < shift_at:
            y_t = float(rng.normal(loc=0.0, scale=8.0))
        else:
            y_t = float(rng.normal(loc=25.0, scale=24.0))

        # Static CQR uses fixed pre-shift Q
        s_lo, s_hi = apply_cqr(np.array([-10.0]), np.array([10.0]), static_q)
        static_errs.append(0.0 if (s_lo[0] <= y_t <= s_hi[0]) else 1.0)

        # ACI uses current adaptive alpha_t on recent calibration window
        if aci.alpha_t <= 0.0:
            covered = True
        else:
            q_t = cqr_correction(
                np.asarray(recent_q_lo[-n_cal:], dtype=np.float64),
                np.asarray(recent_q_hi[-n_cal:], dtype=np.float64),
                np.asarray(recent_y[-n_cal:], dtype=np.float64),
                min(aci.alpha_t, 0.999),
            )
            if math.isinf(q_t):
                covered = True
            else:
                a_lo, a_hi = apply_cqr(np.array([-10.0]), np.array([10.0]), q_t)
                covered = bool(a_lo[0] <= y_t <= a_hi[0])

        aci_errs.append(0.0 if covered else 1.0)
        aci.update(covered)
        recent_q_lo.append(-10.0)
        recent_q_hi.append(10.0)
        recent_y.append(y_t)

    static_post_cov = 1.0 - float(np.mean(static_errs[shift_at:]))
    aci_post_cov = 1.0 - float(np.mean(aci_errs[shift_at:]))
    aci_mean_err = float(np.mean(aci_errs))
    theoretical_bound = (1.0 + gamma) / (gamma * t_total)

    assert abs(aci_mean_err - alpha) <= theoretical_bound
    assert static_post_cov < 0.70  # static CQR visibly degrades under shift
    assert aci_post_cov >= 0.85  # ACI recovers coverage


def test_aci_validation_clipping_and_reset() -> None:
    """ACI validates hyperparameters, clips alpha_t cleanly, and supports reset()."""
    aci = ACI(alpha=0.10, gamma=0.05, alpha_min=0.0, alpha_max=0.95)
    assert aci.alpha_t == pytest.approx(0.10)

    # Repeated miscoverage drives alpha_t down and clips at alpha_min=0.0
    for _ in range(10):
        aci.update(False)
    assert aci.alpha_t == pytest.approx(0.0)

    # Repeated coverage drives alpha_t back up
    nxt = aci.update(True)
    assert nxt == pytest.approx(0.05 * 0.10)

    aci.reset()
    assert aci.alpha_t == pytest.approx(0.10)

    with pytest.raises(DataValidationError):
        ACI(alpha=0.0, gamma=0.01)
    with pytest.raises(DataValidationError):
        ACI(alpha=0.10, gamma=0.0)
    with pytest.raises(DataValidationError):
        ACI(alpha=0.10, gamma=0.01, alpha_min=0.5, alpha_max=0.2)
