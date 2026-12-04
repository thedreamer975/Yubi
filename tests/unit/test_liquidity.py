"""Unit tests for bond liquidity metrics and tiers."""

from __future__ import annotations

from datetime import date, timedelta

from spreadconformal.data.schema import Trade
from spreadconformal.features.liquidity import compute_liquidity_features


def test_liquidity_features_monotonicity_and_no_trade_fallback() -> None:
    """More recent/frequent/larger trades produce a higher liquidity score in [0, 1]."""
    asof = date(2025, 4, 1)

    empty = compute_liquidity_features("INE_NONE", [], asof, stale_days=180)
    assert empty.days_since_last_trade >= 360.0
    assert empty.trade_count_30d == 0
    assert empty.trade_count_90d == 0
    assert empty.liquidity_score == 0.0
    assert empty.liquidity_tier == "LIQ_LOW"

    sparse_trades = [
        Trade(
            isin="INE_SPARSE", trade_date=asof - timedelta(days=75), price=99.0, ytm=8.5, volume=2e5
        )
    ]
    sparse = compute_liquidity_features("INE_SPARSE", sparse_trades, asof, stale_days=180)
    assert sparse.days_since_last_trade == 75.0
    assert sparse.trade_count_30d == 0
    assert sparse.trade_count_90d == 1

    active_trades = [
        Trade(
            isin="INE_ACTIVE",
            trade_date=asof - timedelta(days=d),
            price=100.0,
            ytm=7.8,
            volume=5_000_000.0,
        )
        for d in range(1, 35)
    ]
    # Also include a same-day trade that MUST be excluded (F-1)
    active_trades.append(
        Trade(isin="INE_ACTIVE", trade_date=asof, price=101.0, ytm=7.5, volume=9e7)
    )
    active = compute_liquidity_features("INE_ACTIVE", active_trades, asof, stale_days=180)
    assert active.days_since_last_trade == 1.0
    assert active.trade_count_30d == 30
    assert active.trade_count_90d == 34
    assert 0.0 <= sparse.liquidity_score < active.liquidity_score <= 1.0
    assert active.liquidity_tier == "LIQ_HIGH"
