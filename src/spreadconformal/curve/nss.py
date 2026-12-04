"""Nelson-Siegel-Svensson (NSS) parametric yield curve evaluation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import overload

import numpy as np
from numpy.typing import NDArray

from spreadconformal.errors import CurveError


@dataclass(frozen=True)
class NSSParams:
    """Validated Nelson-Siegel-Svensson curve parameters (yields in % p.a., tenors in years)."""

    beta0: float
    beta1: float
    beta2: float
    beta3: float
    tau1: float
    tau2: float

    def __post_init__(self) -> None:
        values = (self.beta0, self.beta1, self.beta2, self.beta3, self.tau1, self.tau2)
        if not all(math.isfinite(v) for v in values):
            raise CurveError("All NSS parameters must be finite.")
        if self.tau1 <= 0.0 or self.tau2 <= 0.0:
            raise CurveError(
                f"Decay parameters must be > 0; got tau1={self.tau1}, tau2={self.tau2}."
            )
        if not (-10.0 <= self.beta0 <= 50.0):
            raise CurveError(f"beta0={self.beta0} outside plausible bounds [-10, 50].")
        if not (-50.0 <= self.beta1 <= 50.0):
            raise CurveError(f"beta1={self.beta1} outside plausible bounds [-50, 50].")
        if not (-60.0 <= self.beta2 <= 60.0) or not (-60.0 <= self.beta3 <= 60.0):
            raise CurveError("Curvature parameters beta2/beta3 outside [-60, 60].")


def _validate_tenors(t: float | NDArray[np.float64]) -> tuple[NDArray[np.float64], bool]:
    is_scalar = np.ndim(t) == 0
    arr = np.asarray(t, dtype=np.float64)
    if np.any(~np.isfinite(arr)):
        raise CurveError("Tenor values must be finite.")
    if np.any(arr < 0.0):
        raise CurveError("Tenor values must be >= 0.")
    return np.atleast_1d(arr), is_scalar


def _loadings(x: NDArray[np.float64]) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Compute NSS slope (1 - e^-x)/x and curvature (1 - e^-x)/x - e^-x with Taylor near 0."""
    small = x < 1e-6
    safe_x = np.where(small, 1.0, x)
    exp_neg = np.exp(-safe_x)
    slope = np.where(small, 1.0 - 0.5 * x + (x * x) / 6.0, -np.expm1(-safe_x) / safe_x)
    curvature = np.where(small, 0.5 * x - (x * x) / 3.0, slope - exp_neg)
    return slope, curvature


def eval_nss_raw(
    tenors: NDArray[np.float64],
    beta0: float,
    beta1: float,
    beta2: float,
    beta3: float,
    tau1: float,
    tau2: float,
) -> NDArray[np.float64]:
    """Fast vector NSS evaluation for already-validated arrays and parameters."""
    slope1, curv1 = _loadings(tenors / tau1)
    _, curv2 = _loadings(tenors / tau2)
    return (beta0 + beta1 * slope1 + beta2 * curv1 + beta3 * curv2).astype(np.float64)


@overload
def nss_yield(t: float, params: NSSParams) -> float: ...


@overload
def nss_yield(t: NDArray[np.float64], params: NSSParams) -> NDArray[np.float64]: ...


def nss_yield(t: float | NDArray[np.float64], params: NSSParams) -> float | NDArray[np.float64]:
    """Evaluate NSS spot yield (% p.a.) at tenor `t` (years).

    Formula:
        y(t) = b0 + b1*(1-e^-x1)/x1 + b2*((1-e^-x1)/x1 - e^-x1) + b3*((1-e^-x2)/x2 - e^-x2)
    where x1 = t / tau1, x2 = t / tau2.
    """
    arr, is_scalar = _validate_tenors(t)
    y = eval_nss_raw(
        arr,
        params.beta0,
        params.beta1,
        params.beta2,
        params.beta3,
        params.tau1,
        params.tau2,
    )
    if is_scalar:
        return float(y[0])
    return y


@overload
def nss_df(t: float, params: NSSParams) -> float: ...


@overload
def nss_df(t: NDArray[np.float64], params: NSSParams) -> NDArray[np.float64]: ...


def nss_df(t: float | NDArray[np.float64], params: NSSParams) -> float | NDArray[np.float64]:
    """Compute continuously compounded discount factor `exp(-(y(t)/100) * t)`."""
    arr, is_scalar = _validate_tenors(t)
    y_pct = nss_yield(arr, params)
    df = np.exp(-(y_pct / 100.0) * arr)
    if is_scalar:
        return float(df[0])
    return df.astype(np.float64)
