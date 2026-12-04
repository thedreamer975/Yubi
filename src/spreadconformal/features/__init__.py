"""Leak-free liquidity, comparables, and feature matrix construction."""

from __future__ import annotations

from spreadconformal.features.build import (
    FEATURE_COLUMNS,
    FeatureFrame,
    build_features,
    rating_bucket,
)
from spreadconformal.features.comparables import (
    Comparable,
    find_comparables,
    fit_historical_curves,
    resolve_curve_on_or_before,
    summarize_comparables,
    trade_spread_bps,
)
from spreadconformal.features.liquidity import (
    LiquidityFeatures,
    LiquidityTier,
    classify_liquidity_tier,
    compute_liquidity_features,
)

__all__ = [
    "FEATURE_COLUMNS",
    "Comparable",
    "FeatureFrame",
    "LiquidityFeatures",
    "LiquidityTier",
    "build_features",
    "classify_liquidity_tier",
    "compute_liquidity_features",
    "find_comparables",
    "fit_historical_curves",
    "rating_bucket",
    "resolve_curve_on_or_before",
    "summarize_comparables",
    "trade_spread_bps",
]
