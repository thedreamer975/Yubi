"""Conformalized Quantile Regression (Romano, Patterson and Candes, 2019)."""

from __future__ import annotations

import math
from decimal import Decimal

import numpy as np
from numpy.typing import NDArray

from spreadconformal.errors import DataValidationError


def _as_1d_finite(arr: NDArray[np.float64], name: str) -> NDArray[np.float64]:
    out = np.asarray(arr, dtype=np.float64)
    if out.ndim != 1:
        raise DataValidationError(f"{name} must be a 1D array; got shape {out.shape}.")
    if out.shape[0] > 0 and not np.all(np.isfinite(out)):
        raise DataValidationError(f"{name} contains NaN or infinite values.")
    return out


def cqr_correction(
    q_lo: NDArray[np.float64],
    q_hi: NDArray[np.float64],
    y: NDArray[np.float64],
    alpha: float,
) -> float:
    """Compute finite-sample CQR conformal adjustment `Q` for miscoverage rate `alpha`.

    Calibration scores:
        E_i = max(q_lo(x_i) - y_i, y_i - q_hi(x_i))
    Quantile index:
        k = ceil((n + 1) * (1 - alpha))
    Returns `+inf` when `n == 0` or `k > n` (calibration set too small for `alpha`).
    """
    if not math.isfinite(alpha) or not (0.0 < alpha < 1.0):
        raise DataValidationError(f"alpha must lie in (0, 1); got {alpha}.")

    lo_arr = _as_1d_finite(q_lo, "q_lo")
    hi_arr = _as_1d_finite(q_hi, "q_hi")
    y_arr = _as_1d_finite(y, "y")
    n = y_arr.shape[0]
    if lo_arr.shape[0] != n or hi_arr.shape[0] != n:
        raise DataValidationError("q_lo, q_hi, and y must have identical lengths.")
    if n == 0:
        return math.inf

    # Exact rational arithmetic avoids IEEE-754 drift (e.g. 1 - 0.7 = 0.30000000000000004).
    level = Decimal("1") - Decimal(str(alpha))
    k = math.ceil(Decimal(n + 1) * level)
    if k > n:
        return math.inf
    k_idx = max(0, k - 1)

    scores = np.maximum(lo_arr - y_arr, y_arr - hi_arr)
    sorted_scores = np.sort(scores)
    return float(sorted_scores[k_idx])


def apply_cqr(
    q_lo: NDArray[np.float64],
    q_hi: NDArray[np.float64],
    q: float,
    *,
    q_med: NDArray[np.float64] | None = None,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Form conformal intervals `[q_lo - Q, q_hi + Q]`, preserving interval ordering.

    When `q_med` is supplied, bounds are widened only if necessary to guarantee
    `lo <= q_med <= hi` (M-1) without shrinking coverage.
    """
    if math.isnan(q) or (math.isinf(q) and q < 0.0):
        raise DataValidationError(f"Conformal correction Q must not be NaN or -inf; got {q}.")

    lo_arr = _as_1d_finite(q_lo, "q_lo")
    hi_arr = _as_1d_finite(q_hi, "q_hi")
    n = lo_arr.shape[0]
    if hi_arr.shape[0] != n:
        raise DataValidationError("q_lo and q_hi must have identical lengths.")

    if math.isinf(q):
        return (
            np.full(n, -math.inf, dtype=np.float64),
            np.full(n, math.inf, dtype=np.float64),
        )

    lo = lo_arr - float(q)
    hi = hi_arr + float(q)

    if q_med is not None:
        med_arr = _as_1d_finite(q_med, "q_med")
        if med_arr.shape[0] != n:
            raise DataValidationError("q_med must have identical length to q_lo and q_hi.")
        lo = np.minimum(lo, med_arr)
        hi = np.maximum(hi, med_arr)
    else:
        crossed = lo > hi
        if np.any(crossed):
            mid = 0.5 * (lo + hi)
            lo = np.where(crossed, mid, lo)
            hi = np.where(crossed, mid, hi)

    return np.ascontiguousarray(lo, dtype=np.float64), np.ascontiguousarray(hi, dtype=np.float64)
