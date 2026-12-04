"""Constrained multi-start NSS curve fitting and spread arithmetic."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import overload

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import least_squares  # type: ignore[import-untyped]

from spreadconformal.curve.nss import NSSParams, eval_nss_raw, nss_df, nss_yield
from spreadconformal.errors import CurveError

_N_RESTARTS = 4
_NS_THRESHOLD = 6


@dataclass(frozen=True)
class Curve:
    """Fitted government benchmark yield curve."""

    params: NSSParams
    is_nelson_siegel: bool = False

    @overload
    def yield_at(self, t: float) -> float: ...

    @overload
    def yield_at(self, t: NDArray[np.float64]) -> NDArray[np.float64]: ...

    def yield_at(self, t: float | NDArray[np.float64]) -> float | NDArray[np.float64]:
        """Evaluate zero/benchmark yield (% p.a.) at tenor `t` (years)."""
        if isinstance(t, np.ndarray):
            return nss_yield(t, self.params)
        return nss_yield(float(t), self.params)

    @overload
    def df(self, t: float) -> float: ...

    @overload
    def df(self, t: NDArray[np.float64]) -> NDArray[np.float64]: ...

    def df(self, t: float | NDArray[np.float64]) -> float | NDArray[np.float64]:
        """Evaluate continuously compounded discount factor at tenor `t` (years)."""
        if isinstance(t, np.ndarray):
            return nss_df(t, self.params)
        return nss_df(float(t), self.params)


def _validate_fit_inputs(
    tenors: NDArray[np.float64], yields: NDArray[np.float64]
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    t_arr = np.asarray(tenors, dtype=np.float64)
    y_arr = np.asarray(yields, dtype=np.float64)
    if t_arr.ndim != 1 or y_arr.ndim != 1 or t_arr.shape[0] != y_arr.shape[0]:
        raise CurveError("tenors and yields must be 1D arrays of equal length.")
    if t_arr.shape[0] < 2:
        raise CurveError("Need at least 2 tenor points to fit a yield curve.")
    if np.any(~np.isfinite(t_arr)) or np.any(~np.isfinite(y_arr)):
        raise CurveError("tenors and yields must contain only finite values.")
    if np.any(t_arr < 0.0) or np.any(t_arr > 100.0):
        raise CurveError("tenors must lie within [0, 100] years.")
    if np.any(y_arr < -10.0) or np.any(y_arr > 50.0):
        raise CurveError("yields must lie within [-10, 50] % p.a.")
    if np.unique(t_arr).shape[0] < 2:
        raise CurveError("Need at least 2 distinct tenor points to fit a yield curve.")
    order = np.argsort(t_arr)
    return t_arr[order], y_arr[order]


def _run_multistart(
    residual: Callable[[NDArray[np.float64]], NDArray[np.float64]],
    starts: list[NDArray[np.float64]],
    lb: NDArray[np.float64],
    ub: NDArray[np.float64],
    max_nfev: int,
) -> NDArray[np.float64]:
    """Run constrained least-squares from multiple starts and return lowest-cost parameters."""
    best_cost = math.inf
    best_x = starts[0]
    for x0 in starts:
        res = least_squares(
            residual, x0, bounds=(lb, ub), ftol=1e-10, xtol=1e-10, gtol=1e-10, max_nfev=max_nfev
        )
        if float(res.cost) < best_cost:
            best_cost = float(res.cost)
            best_x = np.asarray(res.x, dtype=np.float64)
            if best_cost < 1e-12:
                break
    return best_x


def _fit_ns(
    tenors: NDArray[np.float64],
    yields: NDArray[np.float64],
    rng: np.random.Generator,
) -> NSSParams:
    """Fit 4-parameter Nelson-Siegel fallback when fewer than 6 points are given."""
    lb = np.array([-5.0, -30.0, -40.0, 0.05], dtype=np.float64)
    ub = np.array([40.0, 30.0, 40.0, 15.0], dtype=np.float64)
    reg_weight = 1e-4 if tenors.shape[0] <= 3 else 0.0

    def residual(theta: NDArray[np.float64]) -> NDArray[np.float64]:
        err = (
            eval_nss_raw(
                tenors,
                float(theta[0]),
                float(theta[1]),
                float(theta[2]),
                0.0,
                float(theta[3]),
                5.0,
            )
            - yields
        )
        if reg_weight > 0.0:
            return np.concatenate([err, np.array([reg_weight * theta[2]])])
        return err

    starts: list[NDArray[np.float64]] = [
        np.clip(
            np.array([yields[-1], yields[0] - yields[-1], 0.0, 1.5], dtype=np.float64),
            lb + 1e-6,
            ub - 1e-6,
        )
    ]
    for _ in range(_N_RESTARTS - 1):
        starts.append(
            np.clip(
                np.array(
                    [
                        yields[-1] + rng.normal(0.0, 0.5),
                        (yields[0] - yields[-1]) + rng.normal(0.0, 0.5),
                        rng.uniform(-3.0, 3.0),
                        rng.uniform(0.3, 6.0),
                    ],
                    dtype=np.float64,
                ),
                lb + 1e-6,
                ub - 1e-6,
            )
        )

    best_x = _run_multistart(residual, starts, lb, ub, max_nfev=600)
    return NSSParams(
        beta0=float(best_x[0]),
        beta1=float(best_x[1]),
        beta2=float(best_x[2]),
        beta3=0.0,
        tau1=float(best_x[3]),
        tau2=5.0,
    )


def _fit_full_nss(
    tenors: NDArray[np.float64],
    yields: NDArray[np.float64],
    rng: np.random.Generator,
) -> NSSParams:
    """Fit full 6-parameter Nelson-Siegel-Svensson via multi-start least squares."""
    lb = np.array([-5.0, -30.0, -40.0, -40.0, 0.05, 0.1], dtype=np.float64)
    ub = np.array([40.0, 30.0, 40.0, 40.0, 15.0, 30.0], dtype=np.float64)

    def residual(theta: NDArray[np.float64]) -> NDArray[np.float64]:
        return (
            eval_nss_raw(
                tenors,
                float(theta[0]),
                float(theta[1]),
                float(theta[2]),
                float(theta[3]),
                float(theta[4]),
                float(theta[5]),
            )
            - yields
        )

    starts: list[NDArray[np.float64]] = [
        np.clip(
            np.array([yields[-1], yields[0] - yields[-1], 0.0, 0.0, 1.5, 5.0], dtype=np.float64),
            lb + 1e-6,
            ub - 1e-6,
        )
    ]
    for _ in range(_N_RESTARTS - 1):
        starts.append(
            np.clip(
                np.array(
                    [
                        yields[-1] + rng.normal(0.0, 0.5),
                        (yields[0] - yields[-1]) + rng.normal(0.0, 0.5),
                        rng.uniform(-3.0, 3.0),
                        rng.uniform(-3.0, 3.0),
                        rng.uniform(0.3, 4.0),
                        rng.uniform(2.0, 12.0),
                    ],
                    dtype=np.float64,
                ),
                lb + 1e-6,
                ub - 1e-6,
            )
        )

    best_x = _run_multistart(residual, starts, lb, ub, max_nfev=800)
    return NSSParams(
        beta0=float(best_x[0]),
        beta1=float(best_x[1]),
        beta2=float(best_x[2]),
        beta3=float(best_x[3]),
        tau1=float(best_x[4]),
        tau2=float(best_x[5]),
    )


def fit_nss(
    tenors: NDArray[np.float64],
    yields: NDArray[np.float64],
    *,
    seed: int = 0,
) -> Curve:
    """Fit an NSS (or NS fallback when `< 6` points) curve to G-sec yields."""
    t_arr, y_arr = _validate_fit_inputs(tenors, yields)
    rng = np.random.default_rng(seed)
    if t_arr.shape[0] < _NS_THRESHOLD:
        return Curve(params=_fit_ns(t_arr, y_arr, rng), is_nelson_siegel=True)
    return Curve(params=_fit_full_nss(t_arr, y_arr, rng), is_nelson_siegel=False)


def to_spread_bps(ytm: float, tenor: float, curve: Curve) -> float:
    """Convert yield-to-maturity (% p.a.) to credit spread in basis points over `curve`."""
    if not math.isfinite(ytm):
        raise CurveError(f"ytm must be finite; got {ytm}.")
    bench = curve.yield_at(float(tenor))
    return float((float(ytm) - bench) * 100.0)


def ytm_from_spread(spread_bps: float, tenor: float, curve: Curve) -> float:
    """Convert credit spread in basis points over `curve` back to yield (% p.a.)."""
    if not math.isfinite(spread_bps):
        raise CurveError(f"spread_bps must be finite; got {spread_bps}.")
    bench = curve.yield_at(float(tenor))
    return float(bench + float(spread_bps) / 100.0)
