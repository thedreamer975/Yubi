"""Edge-case and validation tests for NSS curve fitting and evaluation."""

from __future__ import annotations

import numpy as np
import pytest

from spreadconformal.curve.fit import fit_nss, to_spread_bps, ytm_from_spread
from spreadconformal.curve.nss import NSSParams, nss_df, nss_yield
from spreadconformal.errors import CurveError


def test_small_t_limit_is_smooth_and_exact() -> None:
    """As t -> 0+, nss_yield approaches beta0 + beta1 smoothly without 0/0 cancellation."""
    params = NSSParams(beta0=7.0, beta1=-1.5, beta2=0.9, beta3=-0.4, tau1=1.5, tau2=5.0)
    expected_zero = params.beta0 + params.beta1
    assert nss_yield(0.0, params) == pytest.approx(expected_zero, abs=1e-12)
    assert nss_yield(1e-10, params) == pytest.approx(expected_zero, abs=1e-8)
    assert nss_df(0.0, params) == pytest.approx(1.0, abs=1e-12)


def test_few_points_fallback_to_nelson_siegel() -> None:
    """Fewer than 6 points fall back cleanly to 4-parameter Nelson-Siegel (beta3=0)."""
    tenors = np.array([1.0, 3.0, 5.0, 10.0])
    yields = np.array([6.5, 6.8, 7.0, 7.2])
    curve = fit_nss(tenors, yields, seed=7)
    assert curve.is_nelson_siegel is True
    assert curve.params.beta3 == 0.0
    assert float(np.max(np.abs(curve.yield_at(tenors) - yields))) < 0.01


def test_two_points_and_flat_curve() -> None:
    """Minimum 2 points and perfectly flat curves fit cleanly without singular errors."""
    flat_t = np.array([1.0, 2.0, 5.0, 10.0, 15.0, 20.0])
    flat_y = np.full_like(flat_t, 6.75)
    flat_curve = fit_nss(flat_t, flat_y, seed=0)
    assert float(np.max(np.abs(flat_curve.yield_at(flat_t) - 6.75))) < 1e-4

    two_curve = fit_nss(np.array([1.0, 10.0]), np.array([6.2, 7.1]), seed=0)
    assert two_curve.is_nelson_siegel is True
    assert float(two_curve.yield_at(1.0)) == pytest.approx(6.2, abs=0.05)
    assert float(two_curve.yield_at(10.0)) == pytest.approx(7.1, abs=0.05)


def test_fit_is_deterministic_for_fixed_seed() -> None:
    """Identical inputs and seed produce bitwise identical curve parameters."""
    tenors = np.array([0.5, 1.0, 2.0, 5.0, 10.0, 20.0])
    yields = np.array([6.0, 6.3, 6.7, 7.1, 7.3, 7.4])
    c1 = fit_nss(tenors, yields, seed=99)
    c2 = fit_nss(tenors, yields, seed=99)
    assert c1.params == c2.params


def test_invalid_curve_inputs_raise_curve_error() -> None:
    """Invalid parameters, negative tenors, NaNs, or < 2 points raise CurveError."""
    with pytest.raises(CurveError):
        NSSParams(beta0=float("nan"), beta1=0.0, beta2=0.0, beta3=0.0, tau1=1.0, tau2=1.0)
    with pytest.raises(CurveError):
        NSSParams(beta0=60.0, beta1=0.0, beta2=0.0, beta3=0.0, tau1=1.0, tau2=1.0)
    with pytest.raises(CurveError):
        NSSParams(beta0=7.0, beta1=80.0, beta2=0.0, beta3=0.0, tau1=1.0, tau2=1.0)
    with pytest.raises(CurveError):
        NSSParams(beta0=7.0, beta1=0.0, beta2=80.0, beta3=0.0, tau1=1.0, tau2=1.0)
    with pytest.raises(CurveError):
        NSSParams(beta0=7.0, beta1=0.0, beta2=0.0, beta3=0.0, tau1=0.0, tau2=1.0)
    with pytest.raises(CurveError):
        NSSParams(beta0=7.0, beta1=0.0, beta2=0.0, beta3=0.0, tau1=1.0, tau2=-2.0)

    params = NSSParams(beta0=7.0, beta1=-1.0, beta2=0.5, beta3=0.0, tau1=1.5, tau2=5.0)
    with pytest.raises(CurveError):
        nss_yield(-0.5, params)
    with pytest.raises(CurveError):
        nss_yield(np.array([1.0, float("nan")]), params)

    with pytest.raises(CurveError):
        fit_nss(np.array([1.0]), np.array([7.0]), seed=0)
    with pytest.raises(CurveError):
        fit_nss(np.array([1.0, 2.0]), np.array([7.0]), seed=0)
    with pytest.raises(CurveError):
        fit_nss(np.array([1.0, float("nan")]), np.array([7.0, 7.2]), seed=0)
    with pytest.raises(CurveError):
        fit_nss(np.array([1.0, 200.0]), np.array([7.0, 7.2]), seed=0)
    with pytest.raises(CurveError):
        fit_nss(np.array([1.0, 5.0]), np.array([7.0, 60.0]), seed=0)
    with pytest.raises(CurveError):
        fit_nss(np.array([2.0, 2.0]), np.array([7.0, 7.1]), seed=0)

    curve = fit_nss(np.array([1.0, 5.0, 10.0]), np.array([6.5, 7.0, 7.2]), seed=0)
    with pytest.raises(CurveError):
        to_spread_bps(float("nan"), 2.0, curve)
    with pytest.raises(CurveError):
        ytm_from_spread(float("inf"), 2.0, curve)
