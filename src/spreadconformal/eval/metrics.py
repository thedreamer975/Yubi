"""Quantitative evaluation metrics for point accuracy, uncertainty calibration, and latency."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from spreadconformal.errors import DataValidationError


@dataclass(frozen=True)
class SegmentEval:
    """Coverage, sharpness, and Winkler score for one Mondrian segment."""

    segment: str
    n: int
    coverage: float
    mean_width: float
    winkler: float


@dataclass(frozen=True)
class LiquidityWidthRow:
    """Average interval width and coverage grouped by liquidity tier."""

    liquidity_tier: str
    n: int
    coverage: float
    mean_width: float


@dataclass(frozen=True)
class EvalSummary:
    """Headline evaluation metrics across walk-forward out-of-sample folds."""

    nominal_coverage: float
    marginal_coverage: float
    coverage_on_answered: float
    abstention_rate: float
    worst_segment_coverage: float | None
    avg_width_bps: float
    winkler_score: float
    pinball_lo: float
    pinball_hi: float
    mae_spread_bps: float
    rmse_spread_bps: float
    mae_price: float
    last_trade_mae_spread_bps: float
    last_trade_mae_price: float
    matrix_mae_spread_bps: float
    matrix_mae_price: float
    latency_p50_ms: float
    latency_p95_ms: float
    latency_p99_ms: float
    throughput_bonds_per_sec: float
    n_test_total: int
    n_test_answered: int
    segment_rows: tuple[SegmentEval, ...]
    liquidity_width_rows: tuple[LiquidityWidthRow, ...]


def _check_aligned_1d(arr: NDArray[np.float64], name: str) -> NDArray[np.float64]:
    out = np.asarray(arr, dtype=np.float64)
    if out.ndim != 1 or out.shape[0] == 0:
        raise DataValidationError(f"{name} must be a non-empty 1D array.")
    if not np.all(np.isfinite(out)):
        raise DataValidationError(f"{name} contains NaN or infinite values.")
    return out


def pinball_loss(y_true: NDArray[np.float64], y_pred: NDArray[np.float64], tau: float) -> float:
    """Compute mean quantile pinball loss `rho_tau(y - y_hat)`."""
    if not math.isfinite(tau) or not (0.0 < tau < 1.0):
        raise DataValidationError(f"tau must lie in (0, 1); got {tau}.")
    y_t = _check_aligned_1d(y_true, "y_true")
    y_p = _check_aligned_1d(y_pred, "y_pred")
    if y_t.shape[0] != y_p.shape[0]:
        raise DataValidationError("y_true and y_pred lengths must match.")
    err = y_t - y_p
    loss = np.where(err >= 0.0, tau * err, (tau - 1.0) * err)
    return float(np.mean(loss))


def winkler_score(
    y_true: NDArray[np.float64],
    lo: NDArray[np.float64],
    hi: NDArray[np.float64],
    alpha: float,
) -> float:
    """Compute mean Winkler interval score combining width and miscoverage penalty."""
    if not math.isfinite(alpha) or not (0.0 < alpha < 1.0):
        raise DataValidationError(f"alpha must lie in (0, 1); got {alpha}.")
    y_t = _check_aligned_1d(y_true, "y_true")
    lo_a = _check_aligned_1d(lo, "lo")
    hi_a = _check_aligned_1d(hi, "hi")
    if not (y_t.shape[0] == lo_a.shape[0] == hi_a.shape[0]):
        raise DataValidationError("y_true, lo, and hi lengths must match.")
    width = hi_a - lo_a
    under = np.where(y_t < lo_a, (2.0 / alpha) * (lo_a - y_t), 0.0)
    over = np.where(y_t > hi_a, (2.0 / alpha) * (y_t - hi_a), 0.0)
    return float(np.mean(width + under + over))


def mae(y_true: NDArray[np.float64], y_pred: NDArray[np.float64]) -> float:
    """Compute Mean Absolute Error."""
    y_t = _check_aligned_1d(y_true, "y_true")
    y_p = _check_aligned_1d(y_pred, "y_pred")
    if y_t.shape[0] != y_p.shape[0]:
        raise DataValidationError("y_true and y_pred lengths must match.")
    return float(np.mean(np.abs(y_t - y_p)))


def rmse(y_true: NDArray[np.float64], y_pred: NDArray[np.float64]) -> float:
    """Compute Root Mean Squared Error."""
    y_t = _check_aligned_1d(y_true, "y_true")
    y_p = _check_aligned_1d(y_pred, "y_pred")
    if y_t.shape[0] != y_p.shape[0]:
        raise DataValidationError("y_true and y_pred lengths must match.")
    return float(np.sqrt(np.mean(np.square(y_t - y_p))))


def coverage_rate(
    y_true: NDArray[np.float64],
    lo: NDArray[np.float64],
    hi: NDArray[np.float64],
) -> float:
    """Compute empirical fraction of targets falling inside `[lo, hi]`."""
    y_t = _check_aligned_1d(y_true, "y_true")
    lo_a = _check_aligned_1d(lo, "lo")
    hi_a = _check_aligned_1d(hi, "hi")
    if not (y_t.shape[0] == lo_a.shape[0] == hi_a.shape[0]):
        raise DataValidationError("y_true, lo, and hi lengths must match.")
    return float(np.mean((y_t >= lo_a) & (y_t <= hi_a)))


def mean_width(lo: NDArray[np.float64], hi: NDArray[np.float64]) -> float:
    """Compute average interval width `mean(hi - lo)`."""
    lo_a = _check_aligned_1d(lo, "lo")
    hi_a = _check_aligned_1d(hi, "hi")
    if lo_a.shape[0] != hi_a.shape[0]:
        raise DataValidationError("lo and hi lengths must match.")
    return float(np.mean(hi_a - lo_a))


def segment_metrics(
    y_true: NDArray[np.float64],
    lo: NDArray[np.float64],
    hi: NDArray[np.float64],
    segments: Sequence[str],
    *,
    alpha: float = 0.10,
) -> list[SegmentEval]:
    """Compute coverage, mean width, and Winkler score grouped by segment."""
    y_t = _check_aligned_1d(y_true, "y_true")
    lo_a = _check_aligned_1d(lo, "lo")
    hi_a = _check_aligned_1d(hi, "hi")
    if not (y_t.shape[0] == lo_a.shape[0] == hi_a.shape[0] == len(segments)):
        raise DataValidationError("All inputs to segment_metrics must have identical length.")

    by_seg: dict[str, list[int]] = defaultdict(list)
    for idx, seg in enumerate(segments):
        by_seg[seg].append(idx)

    rows: list[SegmentEval] = []
    for seg in sorted(by_seg):
        idxs = by_seg[seg]
        rows.append(
            SegmentEval(
                segment=seg,
                n=len(idxs),
                coverage=coverage_rate(y_t[idxs], lo_a[idxs], hi_a[idxs]),
                mean_width=mean_width(lo_a[idxs], hi_a[idxs]),
                winkler=winkler_score(y_t[idxs], lo_a[idxs], hi_a[idxs], alpha),
            )
        )
    return rows


def latency_percentiles(durations_sec: Sequence[float]) -> tuple[float, float, float, float]:
    """Return `(p50_ms, p95_ms, p99_ms, throughput_bonds_per_sec)` from timings."""
    if not durations_sec:
        raise DataValidationError("durations_sec must be non-empty.")
    arr_ms = np.asarray(durations_sec, dtype=np.float64) * 1000.0
    total_sec = float(np.sum(durations_sec))
    p50 = float(np.percentile(arr_ms, 50))
    p95 = float(np.percentile(arr_ms, 95))
    p99 = float(np.percentile(arr_ms, 99))
    tput = float(len(durations_sec) / max(total_sec, 1e-9))
    return p50, p95, p99, tput
