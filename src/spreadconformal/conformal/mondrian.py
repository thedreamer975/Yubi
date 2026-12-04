"""Mondrian (per-segment) CQR calibration with pooled fallback below `n_min`."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from spreadconformal.conformal.cqr import apply_cqr, cqr_correction
from spreadconformal.errors import DataValidationError


def make_segment_key(rating_bucket: str, liquidity_tier: str) -> str:
    """Build canonical Mondrian segment key `<rating_bucket>|<liquidity_tier>`."""
    return f"{rating_bucket}|{liquidity_tier}"


@dataclass(frozen=True)
class MondrianInterval:
    """Single-item Mondrian calibrated spread interval with provenance."""

    lo: float
    hi: float
    q_used: float
    calibration_segment: str
    segment_n: int
    used_pooled_fallback: bool


class MondrianCQR:
    """Segment-conditional Conformalized Quantile Regression with pooled fallback."""

    def __init__(self) -> None:
        self._fitted: bool = False
        self._alpha: float = 0.10
        self._n_min: int = 30
        self._pooled_q: float = math.inf
        self._pooled_n: int = 0
        self._pooled_median_width: float = math.inf
        self._segment_q: dict[str, float] = {}
        self._segment_counts: dict[str, int] = {}
        self._segment_median_widths: dict[str, float] = {}

    @property
    def pooled_q(self) -> float:
        """Return the pooled conformal correction `Q` across all calibration rows."""
        return self._pooled_q

    @property
    def segment_counts(self) -> dict[str, int]:
        """Return calibration row counts per observed segment."""
        return dict(self._segment_counts)

    def median_width_for_segment(self, segment: str) -> float:
        """Return calibrated median interval width for `segment` (or pooled fallback)."""
        if not self._fitted:
            raise DataValidationError("MondrianCQR must be fit before querying segment widths.")
        return self._segment_median_widths.get(segment, self._pooled_median_width)

    def fit(
        self,
        segments: Sequence[str],
        q_lo: NDArray[np.float64],
        q_hi: NDArray[np.float64],
        y: NDArray[np.float64],
        alpha: float = 0.10,
        n_min: int = 30,
    ) -> MondrianCQR:
        """Fit per-segment corrections `Q_k`, falling back to pooled `Q` when `n < n_min`."""
        if n_min < 1:
            raise DataValidationError(f"n_min must be >= 1; got {n_min}.")

        lo_arr = np.asarray(q_lo, dtype=np.float64)
        hi_arr = np.asarray(q_hi, dtype=np.float64)
        y_arr = np.asarray(y, dtype=np.float64)
        n = len(segments)
        if lo_arr.shape != (n,) or hi_arr.shape != (n,) or y_arr.shape != (n,):
            raise DataValidationError("segments, q_lo, q_hi, and y must have identical 1D length.")

        pooled_q = cqr_correction(lo_arr, hi_arr, y_arr, alpha)
        self._alpha = float(alpha)
        self._n_min = int(n_min)
        self._pooled_q = pooled_q
        self._pooled_n = n

        if math.isfinite(pooled_q) and n > 0:
            p_lo, p_hi = apply_cqr(lo_arr, hi_arr, pooled_q)
            self._pooled_median_width = float(np.median(p_hi - p_lo))
        else:
            self._pooled_median_width = math.inf

        grouped_indices: dict[str, list[int]] = defaultdict(list)
        for idx, seg in enumerate(segments):
            grouped_indices[seg].append(idx)

        seg_q: dict[str, float] = {}
        seg_counts: dict[str, int] = {}
        seg_widths: dict[str, float] = {}

        for seg in sorted(grouped_indices):
            idxs = grouped_indices[seg]
            seg_n = len(idxs)
            seg_counts[seg] = seg_n
            if seg_n >= n_min:
                q_k = cqr_correction(lo_arr[idxs], hi_arr[idxs], y_arr[idxs], alpha)
                if math.isfinite(q_k):
                    seg_q[seg] = q_k
                    s_lo, s_hi = apply_cqr(lo_arr[idxs], hi_arr[idxs], q_k)
                    seg_widths[seg] = float(np.median(s_hi - s_lo))

        self._segment_q = seg_q
        self._segment_counts = seg_counts
        self._segment_median_widths = seg_widths
        self._fitted = True
        return self

    def _resolve_segment(self, segment: str) -> tuple[float, str, int, bool]:
        if not self._fitted:
            raise DataValidationError("MondrianCQR must be fit before calling interval.")
        seg_n = self._segment_counts.get(segment, 0)
        if segment in self._segment_q:
            return self._segment_q[segment], segment, seg_n, False
        return self._pooled_q, "POOLED", seg_n, True

    def interval(
        self,
        segment: str,
        q_lo: float,
        q_hi: float,
        *,
        q_med: float | None = None,
    ) -> MondrianInterval:
        """Compute conformal interval for a single prediction in `segment`."""
        q_used, used_seg, seg_n, used_pooled = self._resolve_segment(segment)
        lo_arr = np.array([q_lo], dtype=np.float64)
        hi_arr = np.array([q_hi], dtype=np.float64)
        med_arr = np.array([q_med], dtype=np.float64) if q_med is not None else None
        lo, hi = apply_cqr(lo_arr, hi_arr, q_used, q_med=med_arr)
        return MondrianInterval(
            lo=float(lo[0]),
            hi=float(hi[0]),
            q_used=q_used,
            calibration_segment=used_seg,
            segment_n=seg_n,
            used_pooled_fallback=used_pooled,
        )

    def interval_batch(
        self,
        segments: Sequence[str],
        q_lo: NDArray[np.float64],
        q_hi: NDArray[np.float64],
        *,
        q_med: NDArray[np.float64] | None = None,
    ) -> tuple[NDArray[np.float64], NDArray[np.float64], list[str], list[int]]:
        """Compute vectorized Mondrian intervals and provenance metadata for a batch."""
        if not self._fitted:
            raise DataValidationError("MondrianCQR must be fit before calling interval_batch.")
        n = len(segments)
        lo_in = np.asarray(q_lo, dtype=np.float64)
        hi_in = np.asarray(q_hi, dtype=np.float64)
        if lo_in.shape != (n,) or hi_in.shape != (n,):
            raise DataValidationError("segments, q_lo, and q_hi must have identical lengths.")
        med_in = np.asarray(q_med, dtype=np.float64) if q_med is not None else None
        if med_in is not None and med_in.shape != (n,):
            raise DataValidationError("q_med must have identical length to q_lo and q_hi.")

        lo_out = np.empty(n, dtype=np.float64)
        hi_out = np.empty(n, dtype=np.float64)
        used_segs: list[str] = [""] * n
        seg_ns: list[int] = [0] * n

        by_seg: dict[str, list[int]] = defaultdict(list)
        for idx, seg in enumerate(segments):
            by_seg[seg].append(idx)

        for seg, idxs in by_seg.items():
            q_used, used_seg, seg_n, _ = self._resolve_segment(seg)
            med_slice = med_in[idxs] if med_in is not None else None
            b_lo, b_hi = apply_cqr(lo_in[idxs], hi_in[idxs], q_used, q_med=med_slice)
            lo_out[idxs] = b_lo
            hi_out[idxs] = b_hi
            for i in idxs:
                used_segs[i] = used_seg
                seg_ns[i] = seg_n

        return lo_out, hi_out, used_segs, seg_ns
