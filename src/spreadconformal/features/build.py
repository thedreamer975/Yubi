"""Leak-free feature matrix builder combining static, liquidity, comparables, and market state."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from spreadconformal.config import RATING_ORDER
from spreadconformal.curve.fit import Curve
from spreadconformal.data.schema import BondStatic, MarketSnapshot, Trade
from spreadconformal.errors import DataValidationError
from spreadconformal.features.comparables import (
    Comparable,
    find_comparables,
    fit_historical_curves,
    resolve_curve_on_or_before,
    summarize_comparables,
    trade_spread_bps,
)
from spreadconformal.features.liquidity import compute_liquidity_features
from spreadconformal.pricing.daycount import year_fraction

FEATURE_COLUMNS: tuple[str, ...] = (
    "rating_ord",
    "sector_code",
    "tenor_years",
    "age_years",
    "coupon",
    "frequency",
    "days_since_last_trade",
    "has_prior_trade",
    "last_own_spread_bps",
    "trade_count_30d",
    "trade_count_90d",
    "log_volume_90d",
    "liquidity_score",
    "issuer_trade_count_90d",
    "issuer_mean_spread_bps",
    "comp_spread_bps",
    "comp_std_bps",
    "comp_ess",
    "comp_count",
    "market_spread_proxy_bps",
    "curve_level_pct",
    "curve_slope_pct",
)

SECTOR_CODES: dict[str, float] = {
    "PSU": 0.0,
    "Banking": 1.0,
    "Power": 2.0,
    "Telecom": 3.0,
    "Infra": 4.0,
    "NBFC": 5.0,
}


def rating_bucket(rating: str) -> str:
    """Group granular ratings into coarse Mondrian buckets."""
    rank = RATING_ORDER.get(rating.upper(), 22)
    if rank <= 4:
        return "AAA_AA"
    if rank <= 7:
        return "A"
    return "BBB_HY"


@dataclass(frozen=True)
class FeatureFrame:
    """Deterministic, leak-free feature matrix and evidence metadata at `asof`."""

    isins: tuple[str, ...]
    asof: date
    X: pd.DataFrame
    comparables: dict[str, tuple[Comparable, ...]]
    ess: dict[str, float]
    days_since_last_trade: dict[str, float]
    liquidity_tiers: dict[str, str]
    rating_buckets: dict[str, str]


def _sector_to_code(sector: str) -> float:
    if sector in SECTOR_CODES:
        return SECTOR_CODES[sector]
    # Deterministic stable hash fallback for unseen sector names.
    return float(10 + (sum(ord(ch) for ch in sector) % 50))


def build_features(
    snapshot: MarketSnapshot,
    asof: date,
    isins: Sequence[str],
    *,
    halflife_days: float = 30.0,
    k: int = 10,
    stale_days: int = 180,
    curves_by_date: Mapping[date, Curve] | None = None,
) -> FeatureFrame:
    """Build leak-free feature matrix for `isins` using strictly `< asof` market data."""
    target_isins = tuple(isins)
    for isin in target_isins:
        if isin not in snapshot.bonds:
            raise DataValidationError(f"Unknown ISIN '{isin}' in feature build.")

    # Enforce F-1 even if caller passes curves containing dates >= asof.
    strict_trades = sorted(
        (t for t in snapshot.trades if t.trade_date < asof),
        key=lambda t: (t.trade_date, t.volume, t.isin),
    )
    if curves_by_date is None:
        needed_dates = {t.trade_date for t in strict_trades}
        if snapshot.curves:
            prior_curve_dates = [dt for dt in snapshot.curves if dt < asof]
            if prior_curve_dates:
                needed_dates.add(max(prior_curve_dates))
        strict_curves = fit_historical_curves(snapshot.curves, asof, dates_needed=needed_dates)
    else:
        strict_curves = {dt: c for dt, c in curves_by_date.items() if dt < asof}

    trades_by_isin: dict[str, list[Trade]] = defaultdict(list)
    trades_by_issuer: dict[str, list[tuple[Trade, BondStatic]]] = defaultdict(list)
    recent_market_spreads: list[float] = []

    for tr in strict_trades:
        trades_by_isin[tr.isin].append(tr)
        b_static = snapshot.bonds.get(tr.isin)
        if b_static is None:
            continue
        trades_by_issuer[b_static.issuer].append((tr, b_static))
        if (asof - tr.trade_date).days <= 30:
            c = resolve_curve_on_or_before(strict_curves, tr.trade_date, strict_before=asof)
            if c is not None:
                sp = trade_spread_bps(tr, b_static, c)
                if sp is not None and math.isfinite(sp):
                    recent_market_spreads.append(sp)

    market_proxy = float(np.median(recent_market_spreads)) if recent_market_spreads else 0.0
    latest_curve = resolve_curve_on_or_before(strict_curves, asof, strict_before=asof)
    curve_level = float(latest_curve.yield_at(10.0)) if latest_curve is not None else 0.0
    curve_slope = (
        float(latest_curve.yield_at(10.0) - latest_curve.yield_at(1.0))
        if latest_curve is not None
        else 0.0
    )

    latest_by_isin = {isin: trs[-1] for isin, trs in trades_by_isin.items()}

    rows: list[dict[str, float]] = []
    comp_map: dict[str, tuple[Comparable, ...]] = {}
    ess_map: dict[str, float] = {}
    stale_map: dict[str, float] = {}
    liq_tier_map: dict[str, str] = {}
    rat_bucket_map: dict[str, str] = {}

    for isin in target_isins:
        bond = snapshot.bonds[isin]
        own_trades = trades_by_isin.get(isin, [])
        liq = compute_liquidity_features(isin, own_trades, asof, stale_days=stale_days)

        comps = find_comparables(
            bond,
            snapshot,
            asof,
            halflife_days=halflife_days,
            k=k,
            max_age_days=stale_days,
            curves_by_date=strict_curves,
            latest_trade_by_isin=latest_by_isin,
        )
        comp_mean, comp_std, comp_ess = summarize_comparables(comps)

        own_spread: float | None = None
        if own_trades:
            last_tr = own_trades[-1]
            c = resolve_curve_on_or_before(strict_curves, last_tr.trade_date, strict_before=asof)
            if c is not None:
                own_spread = trade_spread_bps(last_tr, bond, c)

        issuer_recent = [
            (tr, b_s)
            for tr, b_s in trades_by_issuer.get(bond.issuer, [])
            if (asof - tr.trade_date).days <= 90
        ]
        issuer_spreads: list[float] = []
        for tr, b_s in issuer_recent:
            c = resolve_curve_on_or_before(strict_curves, tr.trade_date, strict_before=asof)
            if c is not None:
                sp = trade_spread_bps(tr, b_s, c)
                if sp is not None and math.isfinite(sp):
                    issuer_spreads.append(sp)
        issuer_mean = float(np.mean(issuer_spreads)) if issuer_spreads else comp_mean

        tenor_years = (
            max(year_fraction(asof, bond.maturity_date, "ACT/365F"), 0.0)
            if asof < bond.maturity_date
            else 0.0
        )
        age_years = (
            max(year_fraction(bond.issue_date, asof, "ACT/365F"), 0.0)
            if asof >= bond.issue_date
            else 0.0
        )

        rows.append(
            {
                "rating_ord": float(RATING_ORDER[bond.rating]),
                "sector_code": _sector_to_code(bond.sector),
                "tenor_years": float(tenor_years),
                "age_years": float(age_years),
                "coupon": float(bond.coupon),
                "frequency": float(bond.frequency),
                "days_since_last_trade": float(liq.days_since_last_trade),
                "has_prior_trade": 1.0 if own_spread is not None else 0.0,
                "last_own_spread_bps": float(own_spread if own_spread is not None else comp_mean),
                "trade_count_30d": float(liq.trade_count_30d),
                "trade_count_90d": float(liq.trade_count_90d),
                "log_volume_90d": float(math.log1p(liq.volume_90d)),
                "liquidity_score": float(liq.liquidity_score),
                "issuer_trade_count_90d": float(len(issuer_recent)),
                "issuer_mean_spread_bps": float(issuer_mean),
                "comp_spread_bps": float(comp_mean),
                "comp_std_bps": float(comp_std),
                "comp_ess": float(comp_ess),
                "comp_count": float(len(comps)),
                "market_spread_proxy_bps": float(market_proxy),
                "curve_level_pct": float(curve_level),
                "curve_slope_pct": float(curve_slope),
            }
        )
        comp_map[isin] = tuple(comps)
        ess_map[isin] = float(comp_ess)
        stale_map[isin] = float(liq.days_since_last_trade)
        liq_tier_map[isin] = liq.liquidity_tier
        rat_bucket_map[isin] = rating_bucket(bond.rating)

    frame_df = pd.DataFrame(rows, columns=list(FEATURE_COLUMNS), dtype=np.float64)
    return FeatureFrame(
        isins=target_isins,
        asof=asof,
        X=frame_df,
        comparables=comp_map,
        ess=ess_map,
        days_since_last_trade=stale_map,
        liquidity_tiers=liq_tier_map,
        rating_buckets=rat_bucket_map,
    )
