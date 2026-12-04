"""Leak-free bond liquidity metrics and tier classification."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal

from spreadconformal.data.schema import Trade

LiquidityTier = Literal["LIQ_LOW", "LIQ_MED", "LIQ_HIGH"]


@dataclass(frozen=True)
class LiquidityFeatures:
    """Strictly historical liquidity summary for one bond as of `asof`."""

    days_since_last_trade: float
    trade_count_30d: int
    trade_count_90d: int
    volume_30d: float
    volume_90d: float
    liquidity_score: float
    liquidity_tier: LiquidityTier


def classify_liquidity_tier(score: float) -> LiquidityTier:
    """Map liquidity score in [0, 1] to discrete Mondrian liquidity tier."""
    if score < 0.35:
        return "LIQ_LOW"
    if score < 0.65:
        return "LIQ_MED"
    return "LIQ_HIGH"


def compute_liquidity_features(
    isin: str,
    trades: Sequence[Trade],
    asof: date,
    *,
    stale_days: int = 180,
) -> LiquidityFeatures:
    """Compute liquidity features for `isin` using only trades with `trade_date < asof`."""
    prior = [t for t in trades if t.isin == isin and t.trade_date < asof]
    if not prior:
        return LiquidityFeatures(
            days_since_last_trade=float(stale_days * 2),
            trade_count_30d=0,
            trade_count_90d=0,
            volume_30d=0.0,
            volume_90d=0.0,
            liquidity_score=0.0,
            liquidity_tier="LIQ_LOW",
        )

    last_date = max(t.trade_date for t in prior)
    days_since = float((asof - last_date).days)

    count_30 = 0
    count_90 = 0
    vol_30 = 0.0
    vol_90 = 0.0
    for tr in prior:
        age = (asof - tr.trade_date).days
        if age <= 90:
            count_90 += 1
            vol_90 += float(tr.volume)
            if age <= 30:
                count_30 += 1
                vol_30 += float(tr.volume)

    recency = math.exp(-days_since / 15.0)
    freq_score = min(1.0, float(count_90) / 60.0)
    vol_score = min(1.0, math.log1p(vol_90 / 1e5) / math.log1p(500.0))
    score = min(1.0, max(0.0, 0.35 * recency + 0.45 * freq_score + 0.20 * vol_score))

    return LiquidityFeatures(
        days_since_last_trade=days_since,
        trade_count_30d=count_30,
        trade_count_90d=count_90,
        volume_30d=vol_30,
        volume_90d=vol_90,
        liquidity_score=float(score),
        liquidity_tier=classify_liquidity_tier(score),
    )
