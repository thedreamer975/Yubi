"""Invariant test for finite-sample CQR coverage over 1000 exchangeable repeats (M-8)."""

from __future__ import annotations

import numpy as np

from spreadconformal.conformal.cqr import apply_cqr, cqr_correction


def test_cqr_finite_sample_guarantee_1000_repeats() -> None:
    """Mean empirical coverage across 1000 exchangeable splits is >= 1 - alpha and tight."""
    rng = np.random.default_rng(2026)
    alpha = 0.10
    n_calib = 100
    n_test = 50
    n_repeats = 1000

    coverages = np.empty(n_repeats, dtype=np.float64)
    for rep in range(n_repeats):
        # Exchangeable heteroscedastic Student-t data with intentionally imperfect quantile guesses
        x_all = rng.uniform(0.0, 1.0, size=n_calib + n_test)
        noise = (5.0 + 15.0 * x_all) * rng.standard_t(df=4, size=n_calib + n_test)
        y_all = 100.0 + 40.0 * x_all + noise
        q_lo_all = 95.0 + 38.0 * x_all
        q_hi_all = 108.0 + 42.0 * x_all

        q_corr = cqr_correction(q_lo_all[:n_calib], q_hi_all[:n_calib], y_all[:n_calib], alpha)
        lo, hi = apply_cqr(q_lo_all[n_calib:], q_hi_all[n_calib:], q_corr)
        y_test = y_all[n_calib:]
        coverages[rep] = float(np.mean((y_test >= lo) & (y_test <= hi)))

    mean_cov = float(np.mean(coverages))
    assert mean_cov >= 1.0 - alpha - 0.002
    assert mean_cov <= 1.0 - alpha + 1.0 / (n_calib + 1) + 0.008
