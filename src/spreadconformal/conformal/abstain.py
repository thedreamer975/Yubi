"""Evidence sufficiency checks, out-of-support detection, and confidence tiering."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from spreadconformal.config import Settings
from spreadconformal.errors import DataValidationError

ConfidenceTier = Literal["HIGH", "MEDIUM", "LOW", "ABSTAIN"]


@dataclass(frozen=True)
class SupportBounds:
    """Training-set marginal bounds and regularized Mahalanobis ellipsoid."""

    feature_names: tuple[str, ...]
    low_bounds: NDArray[np.float64]
    high_bounds: NDArray[np.float64]
    mean: NDArray[np.float64]
    inv_cov: NDArray[np.float64]
    mahal_threshold: float


@dataclass(frozen=True)
class SupportStatus:
    """Out-of-support diagnostic for a single feature vector."""

    in_support: bool
    out_of_support_features: tuple[str, ...]
    mahalanobis_dist: float


@dataclass(frozen=True)
class AbstainDecision:
    """Abstention outcome, reason code, triggered rules, and confidence tier."""

    abstain: bool
    confidence_tier: ConfidenceTier
    reason: str | None
    triggered_rules: tuple[str, ...]


def fit_support(
    X_train: pd.DataFrame | NDArray[np.float64],  # noqa: N803
    *,
    feature_names: tuple[str, ...] | None = None,
    margin_frac: float = 0.35,
) -> SupportBounds:
    """Fit marginal feature support bounds and regularized Mahalanobis threshold on `X_train`."""
    if isinstance(X_train, pd.DataFrame):
        arr = np.asarray(X_train.to_numpy(dtype=np.float64), dtype=np.float64)
        names = tuple(str(c) for c in X_train.columns)
    else:
        arr = np.asarray(X_train, dtype=np.float64)
        names = feature_names or tuple(f"f_{i}" for i in range(arr.shape[1]))

    if arr.ndim != 2 or arr.shape[0] < 2 or arr.shape[1] == 0:
        raise DataValidationError("fit_support requires a 2D array with >= 2 rows.")
    if not np.all(np.isfinite(arr)):
        raise DataValidationError("fit_support input contains NaN or infinite values.")

    mean = np.mean(arr, axis=0)
    mins = np.min(arr, axis=0)
    maxs = np.max(arr, axis=0)
    # Enforce a scale floor relative to |mean| so narrow-range macro features allow normal drift.
    spans = np.maximum(maxs - mins, 0.25 * np.maximum(np.abs(mean), 1.0))
    margins = margin_frac * spans
    low_bounds = mins - margins
    high_bounds = maxs + margins
    cov = np.cov(arr, rowvar=False)
    if cov.ndim == 0:
        cov = np.array([[float(cov)]], dtype=np.float64)
    reg_cov = cov + 1e-3 * np.eye(arr.shape[1], dtype=np.float64)
    inv_cov = np.linalg.inv(reg_cov)

    centered = arr - mean
    dists = np.sqrt(np.maximum(np.sum((centered @ inv_cov) * centered, axis=1), 0.0))
    mahal_threshold = max(
        float(np.quantile(dists, 0.999)) * 1.5,
        4.0 * math.sqrt(float(arr.shape[1])),
    )
    return SupportBounds(
        feature_names=names,
        low_bounds=low_bounds.astype(np.float64),
        high_bounds=high_bounds.astype(np.float64),
        mean=mean.astype(np.float64),
        inv_cov=inv_cov.astype(np.float64),
        mahal_threshold=mahal_threshold,
    )


def check_support(
    x_row: Mapping[str, float] | NDArray[np.float64],
    support: SupportBounds,
) -> SupportStatus:
    """Check whether `x_row` lies within training marginal bounds and Mahalanobis ellipsoid."""
    if isinstance(x_row, Mapping):
        vals: list[float] = []
        missing: list[str] = []
        for name in support.feature_names:
            if name not in x_row:
                missing.append(name)
            else:
                vals.append(float(x_row[name]))
        if missing:
            return SupportStatus(
                in_support=False,
                out_of_support_features=tuple(missing),
                mahalanobis_dist=math.inf,
            )
        vec = np.asarray(vals, dtype=np.float64)
    else:
        vec = np.asarray(x_row, dtype=np.float64).reshape(-1)
        if vec.shape[0] != len(support.feature_names):
            return SupportStatus(
                in_support=False,
                out_of_support_features=support.feature_names,
                mahalanobis_dist=math.inf,
            )

    if not np.all(np.isfinite(vec)):
        bad = tuple(
            name
            for name, v in zip(support.feature_names, vec, strict=True)
            if not math.isfinite(float(v))
        )
        return SupportStatus(
            in_support=False,
            out_of_support_features=bad,
            mahalanobis_dist=math.inf,
        )

    out_feats = tuple(
        name
        for idx, name in enumerate(support.feature_names)
        if vec[idx] < support.low_bounds[idx] or vec[idx] > support.high_bounds[idx]
    )
    diff = vec - support.mean
    mahal = float(math.sqrt(max(float(diff @ support.inv_cov @ diff), 0.0)))
    in_sup = (len(out_feats) == 0) and (mahal <= support.mahal_threshold)
    if not in_sup and not out_feats:
        out_feats = ("MAHALANOBIS_DISTANCE",)
    return SupportStatus(
        in_support=in_sup, out_of_support_features=out_feats, mahalanobis_dist=mahal
    )


def _extract_feature_map(features: Mapping[str, float] | NDArray[np.float64]) -> dict[str, float]:
    if isinstance(features, Mapping):
        return {str(k): float(v) for k, v in features.items()}
    arr = np.asarray(features, dtype=np.float64).reshape(-1)
    return {f"f_{i}": float(v) for i, v in enumerate(arr)}


def decide_abstain(
    features: Mapping[str, float] | NDArray[np.float64],
    ess: float,
    staleness: float,
    support: SupportStatus | bool,
    width: float,
    segment_n: int,
    cfg: Settings,
    *,
    segment_median_width: float | None = None,
    liquidity_tier: str = "LIQ_MED",
    max_width_bps: float = 500.0,
) -> AbstainDecision:
    """Evaluate abstention rules and assign confidence tier (`HIGH`/`MEDIUM`/`LOW`/`ABSTAIN`)."""
    feat_map = _extract_feature_map(features)
    triggered: list[str] = []

    inputs_valid = (
        math.isfinite(ess)
        and ess >= 0.0
        and math.isfinite(staleness)
        and staleness >= 0.0
        and (math.isfinite(width) or math.isinf(width))
        and width >= 0.0
        and segment_n >= 0
        and all(math.isfinite(v) for v in feat_map.values())
    )
    if not inputs_valid or (math.isinf(width) and width < 0.0):
        return AbstainDecision(
            abstain=True,
            confidence_tier="ABSTAIN",
            reason="INVALID_INPUT",
            triggered_rules=("INVALID_INPUT",),
        )

    if math.isinf(width) or segment_n == 0:
        triggered.append("CALIB_SEGMENT_TOO_SMALL")

    has_prior_trade = feat_map.get("has_prior_trade", 1.0) > 0.5
    comp_count = feat_map.get("comp_count", 1.0 if ess > 0.0 else 0.0)
    if not has_prior_trade and (comp_count <= 0.0 or ess <= 0.0):
        triggered.append("NO_COMPARABLES")

    if staleness > float(cfg.stale_days) and (
        ess < cfg.ess_min or staleness > 2.0 * float(cfg.stale_days)
    ):
        triggered.append("STALE_DATA")

    support_ok = support.in_support if isinstance(support, SupportStatus) else bool(support)
    if not support_ok:
        triggered.append("OUT_OF_SUPPORT")

    if ess < cfg.ess_min and (not has_prior_trade or staleness > 30.0):
        triggered.append("LOW_ESS")

    if math.isfinite(width) and width > max_width_bps:
        triggered.append("INTERVAL_TOO_WIDE")

    if triggered:
        return AbstainDecision(
            abstain=True,
            confidence_tier="ABSTAIN",
            reason=triggered[0],
            triggered_rules=tuple(triggered),
        )

    ref_width = (
        segment_median_width
        if segment_median_width is not None and math.isfinite(segment_median_width)
        else max(width, 1.0)
    )
    ratio = width / max(ref_width, 1e-6)
    if liquidity_tier == "LIQ_HIGH" and ratio <= 1.25 and ess >= cfg.ess_min:
        tier: ConfidenceTier = "HIGH"
    elif liquidity_tier in {"LIQ_HIGH", "LIQ_MED"} and ratio <= 1.75:
        tier = "MEDIUM"
    else:
        tier = "LOW"

    return AbstainDecision(
        abstain=False,
        confidence_tier=tier,
        reason=None,
        triggered_rules=(),
    )
