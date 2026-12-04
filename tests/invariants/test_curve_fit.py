"""Invariant tests for NSS yield curve fitting and discount factors (C-1)."""

from __future__ import annotations

import numpy as np
import pytest

from spreadconformal.curve.fit import fit_nss
from spreadconformal.curve.nss import NSSParams, nss_yield


@pytest.mark.parametrize(
    "true_params",
    [
        # Normal upward-sloping Indian G-sec style curve
        NSSParams(beta0=7.2, beta1=-1.1, beta2=0.8, beta3=-0.4, tau1=1.5, tau2=6.0),
        # Inverted curve
        NSSParams(beta0=5.8, beta1=2.1, beta2=-1.2, beta3=0.6, tau1=1.2, tau2=5.0),
        # Humped curve
        NSSParams(beta0=6.5, beta1=-0.8, beta2=2.5, beta3=-1.5, tau1=1.0, tau2=4.5),
    ],
)
def test_nss_fit_recovers_synthetic_curve_within_one_bp(true_params: NSSParams) -> None:
    """Constrained multi-start NSS fit recovers synthetic curves within 1 bp (0.01% yield)."""
    tenors = np.array([0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 15.0, 20.0, 30.0])
    observed = nss_yield(tenors, true_params)

    curve = fit_nss(tenors, observed, seed=42)
    eval_grid = np.linspace(0.25, 30.0, 60)
    true_vals = nss_yield(eval_grid, true_params)
    fitted_vals = curve.yield_at(eval_grid)

    max_err_pct = float(np.max(np.abs(fitted_vals - true_vals)))
    assert max_err_pct < 0.01  # < 1 bp

    dfs = curve.df(eval_grid)
    assert np.all(dfs > 0.0)
    assert np.all(dfs <= 1.0)
    assert float(curve.df(0.0)) == pytest.approx(1.0, abs=1e-12)
