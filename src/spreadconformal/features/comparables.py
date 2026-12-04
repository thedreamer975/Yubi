"""Time-decayed peer comparables selection and Kish effective sample size."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np

from spreadconformal.config import RATING_ORDER
from spreadconformal.curve.fit import Curve, fit_nss, to_spread_bps
from spreadconformal.data.schema import BondStatic, CurvePoint, MarketSnapshot, Trade
from spreadconformal.pricing.daycount import year_fraction
from spreadconformal.pricing.solver import yield_from_price


@dataclass(frozen=True)
class Comparable:
    """Single comparable peer observation contributing to spread estimation."""

    isin: str
    weight: float
    age_days: int
    spread_bps: float
    similarity: float


def fit_historical_curves(
    curves: Mapping[date, Sequence[CurvePoint]],
    asof: date,
    *,
    dates_needed: set[date] | None = None,
    seed: int = 1337,
) -> dict[date, Curve]:
    """Fit NSS curves strictly for dates `< asof`, deterministic and order-independent."""
    fitted: dict[date, Curve] = {}
    for dt in sorted(curves):
        if dt >= asof:
            continue
        if dates_needed is not None and dt not in dates_needed:
            continue
        pts = sorted(curves[dt], key=lambda p: p.tenor_years)
        if len(pts) < 2:
            continue
        tenors = np.array([p.tenor_years for p in pts], dtype=np.float64)
        yields = np.array([p.yield_pct for p in pts], dtype=np.float64)
        fitted[dt] = fit_nss(tenors, yields, seed=seed)
    return fitted


def resolve_curve_on_or_before(
    curves_by_date: Mapping[date, Curve],
    target_date: date,
    *,
    strict_before: date | None = None,
) -> Curve | None:
    """Return curve on `target_date` or most recent prior date strictly `< strict_before`."""
    candidates = [
        dt
        for dt in curves_by_date
        if dt <= target_date and (strict_before is None or dt < strict_before)
    ]
    if not candidates:
        return None
    return curves_by_date[max(candidates)]


def trade_spread_bps(
    trade: Trade,
    bond: BondStatic,
    curve: Curve,
) -> float | None:
    """Compute spread in bps over `curve` for an observed trade (using ytm or clean price)."""
    if trade.trade_date >= bond.maturity_date or trade.trade_date < bond.issue_date:
        return None
    if trade.ytm is not None:
        ytm = float(trade.ytm)
    elif trade.price is not None:
        ytm = yield_from_price(bond.to_bond(), trade.trade_date, float(trade.price))
    else:  # pragma: no cover - guarded by Trade validator
        return None
    tenor = max(year_fraction(trade.trade_date, bond.maturity_date, "ACT/365F"), 0.01)
    return to_spread_bps(ytm, tenor, curve)


def find_comparables(
    target: BondStatic,
    snapshot: MarketSnapshot,
    asof: date,
    *,
    halflife_days: float = 30.0,
    k: int = 10,
    max_age_days: int = 180,
    curves_by_date: Mapping[date, Curve] | None = None,
    latest_trade_by_isin: Mapping[str, Trade] | None = None,
) -> list[Comparable]:
    """Find top-`k` peer trades strictly before `asof`, weighted by decay x similarity."""
    if asof >= target.maturity_date:
        return []

    target_rating = RATING_ORDER[target.rating]
    target_tenor = max(year_fraction(asof, target.maturity_date, "ACT/365F"), 0.01)
    max_tenor_gap = max(3.0, 0.6 * target_tenor)

    # Latest trade strictly before `asof` per eligible peer ISIN (order-independent tie-break).
    latest_peer_trade: dict[str, Trade] = {}
    if latest_trade_by_isin is not None:
        candidate_trades: list[Trade] = [
            tr for isin, tr in sorted(latest_trade_by_isin.items()) if isin != target.isin
        ]
    else:
        candidate_trades = sorted(snapshot.trades, key=lambda t: (t.trade_date, t.volume, t.isin))

    for tr in candidate_trades:
        if tr.trade_date >= asof or tr.isin == target.isin:
            continue
        age_days = (asof - tr.trade_date).days
        if age_days <= 0 or age_days > max_age_days:
            continue
        peer_bond = snapshot.bonds.get(tr.isin)
        if peer_bond is None or asof >= peer_bond.maturity_date:
            continue
        if abs(RATING_ORDER[peer_bond.rating] - target_rating) > 2:
            continue
        peer_tenor = max(year_fraction(asof, peer_bond.maturity_date, "ACT/365F"), 0.01)
        if abs(peer_tenor - target_tenor) > max_tenor_gap:
            continue
        latest_peer_trade[tr.isin] = tr

    if not latest_peer_trade:
        return []

    if curves_by_date is None:
        needed_dates = {tr.trade_date for tr in latest_peer_trade.values()}
        curves_strict = fit_historical_curves(snapshot.curves, asof, dates_needed=needed_dates)
    else:
        curves_strict = {dt: c for dt, c in curves_by_date.items() if dt < asof}

    ln2 = math.log(2.0)
    scored: list[Comparable] = []
    for peer_isin in sorted(latest_peer_trade):
        tr = latest_peer_trade[peer_isin]
        peer_bond = snapshot.bonds[peer_isin]
        curve = resolve_curve_on_or_before(curves_strict, tr.trade_date, strict_before=asof)
        if curve is None:
            continue
        spread = trade_spread_bps(tr, peer_bond, curve)
        if spread is None or not math.isfinite(spread):
            continue

        age_days = (asof - tr.trade_date).days
        rating_diff = abs(RATING_ORDER[peer_bond.rating] - target_rating)
        peer_tenor = max(year_fraction(asof, peer_bond.maturity_date, "ACT/365F"), 0.01)
        tenor_diff = abs(peer_tenor - target_tenor)
        sector_mult = 1.0 if peer_bond.sector == target.sector else 0.55
        issuer_mult = 1.2 if peer_bond.issuer == target.issuer else 1.0
        similarity = (
            math.exp(-0.7 * float(rating_diff))
            * math.exp(-0.25 * tenor_diff)
            * sector_mult
            * issuer_mult
        )
        decay = math.exp(-float(age_days) * ln2 / max(halflife_days, 1e-6))
        weight = decay * similarity
        if weight > 0.0 and math.isfinite(weight):
            scored.append(
                Comparable(
                    isin=peer_isin,
                    weight=float(weight),
                    age_days=age_days,
                    spread_bps=float(spread),
                    similarity=float(similarity),
                )
            )

    scored.sort(key=lambda c: (-c.weight, c.isin))
    return scored[:k]


def summarize_comparables(comps: Sequence[Comparable]) -> tuple[float, float, float]:
    """Return `(weighted_mean_spread_bps, weighted_std_bps, kish_ess)` for comparables."""
    if not comps:
        return 0.0, 0.0, 0.0

    weights = np.array([c.weight for c in comps], dtype=np.float64)
    spreads = np.array([c.spread_bps for c in comps], dtype=np.float64)
    w_sum = float(np.sum(weights))
    if w_sum <= 0.0:
        return 0.0, 0.0, 0.0

    norm_w = weights / w_sum
    mean_sp = float(np.sum(norm_w * spreads))
    var_sp = float(np.sum(norm_w * np.square(spreads - mean_sp)))
    ess = float((w_sum * w_sum) / float(np.sum(np.square(weights))))
    return mean_sp, math.sqrt(max(var_sp, 0.0)), ess
