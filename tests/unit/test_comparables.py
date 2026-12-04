"""Unit tests for peer comparables selection, age decay, and effective sample size."""

from __future__ import annotations

from datetime import date

import pytest

from spreadconformal.data.schema import BondStatic, CurvePoint, MarketSnapshot, Trade
from spreadconformal.features.comparables import find_comparables, summarize_comparables


def _bond(isin: str, issuer: str, rating: str, sector: str, mat_yr: int) -> BondStatic:
    return BondStatic(
        isin=isin,
        issuer=issuer,
        rating=rating,
        sector=sector,
        coupon=8.5,
        frequency=2,
        daycount="ACT/365F",
        issue_date=date(2022, 1, 1),
        maturity_date=date(mat_yr, 1, 1),
        face=100.0,
    )


def test_comparables_weighting_ess_and_price_only_trade() -> None:
    """Closer/more-recent peers receive higher weight; Kish ESS is in [1, k]."""
    asof = date(2025, 4, 1)
    d1 = date(2025, 3, 25)
    d2 = date(2025, 2, 1)

    target = _bond("TARGET", "ISS_T", "AA", "NBFC", 2029)
    close_peer = _bond("PEER_CLOSE", "ISS_1", "AA", "NBFC", 2029)
    stale_diff_sector = _bond("PEER_OLD", "ISS_2", "AA-", "Power", 2030)
    far_rating = _bond("PEER_JUNK", "ISS_3", "BBB-", "Power", 2029)

    curve_pts = (
        CurvePoint(curve_date=d1, tenor_years=1.0, yield_pct=6.5),
        CurvePoint(curve_date=d1, tenor_years=5.0, yield_pct=7.0),
        CurvePoint(curve_date=d1, tenor_years=10.0, yield_pct=7.2),
    )
    curve_pts_d2 = (
        CurvePoint(curve_date=d2, tenor_years=1.0, yield_pct=6.5),
        CurvePoint(curve_date=d2, tenor_years=5.0, yield_pct=7.0),
        CurvePoint(curve_date=d2, tenor_years=10.0, yield_pct=7.2),
    )

    snap = MarketSnapshot(
        bonds={
            "TARGET": target,
            "PEER_CLOSE": close_peer,
            "PEER_OLD": stale_diff_sector,
            "PEER_JUNK": far_rating,
        },
        trades=(
            # Price-only trade on close peer; ytm solved from price -> spread computed against curve
            Trade(isin="PEER_CLOSE", trade_date=d1, price=100.0, ytm=None, volume=1_000_000.0),
            Trade(isin="PEER_OLD", trade_date=d2, price=None, ytm=8.9, volume=500_000.0),
            Trade(isin="PEER_JUNK", trade_date=d1, price=None, ytm=12.0, volume=500_000.0),
            # Target's own trade must not appear as a peer comparable
            Trade(isin="TARGET", trade_date=d1, price=None, ytm=8.2, volume=500_000.0),
        ),
        curves={d1: curve_pts, d2: curve_pts_d2},
    )

    comps = find_comparables(target, snap, asof, halflife_days=30.0, k=5)
    assert [c.isin for c in comps] == ["PEER_CLOSE", "PEER_OLD"]
    assert comps[0].weight > comps[1].weight

    mean_spread, std_spread, ess = summarize_comparables(comps)
    assert 1.0 < ess <= len(comps)
    assert comps[1].spread_bps < mean_spread < comps[0].spread_bps or (
        comps[0].spread_bps <= mean_spread <= comps[1].spread_bps
    )
    assert std_spread >= 0.0


def test_no_comparables_returns_empty_and_zero_ess() -> None:
    """When no eligible peer trades exist, find_comparables returns empty and ESS == 0."""
    asof = date(2025, 4, 1)
    target = _bond("LONELY", "ISS_L", "AA", "NBFC", 2029)
    snap = MarketSnapshot(bonds={"LONELY": target}, trades=(), curves={})
    comps = find_comparables(target, snap, asof, halflife_days=30.0, k=5)
    assert comps == []
    mean_sp, std_sp, ess = summarize_comparables(comps)
    assert mean_sp == pytest.approx(0.0)
    assert std_sp == pytest.approx(0.0)
    assert ess == pytest.approx(0.0)
