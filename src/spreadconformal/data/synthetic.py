"""Seeded synthetic corporate bond market generator with known ground truth."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from spreadconformal.config import RATING_ORDER
from spreadconformal.curve.fit import Curve, ytm_from_spread
from spreadconformal.curve.nss import NSSParams, nss_yield
from spreadconformal.data.schema import BondStatic, CurvePoint, MarketSnapshot, Trade
from spreadconformal.pricing.bond import clean_price
from spreadconformal.pricing.daycount import add_months, year_fraction

SYNTH_RATINGS: tuple[str, ...] = ("AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB")
SYNTH_SECTORS: tuple[str, ...] = ("Banking", "PSU", "NBFC", "Infra", "Power", "Telecom")
SECTOR_SPREAD_BPS: dict[str, float] = {
    "PSU": -8.0,
    "Banking": 0.0,
    "Power": 14.0,
    "Telecom": 18.0,
    "Infra": 24.0,
    "NBFC": 28.0,
}
CURVE_TENORS: tuple[float, ...] = (0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0, 15.0, 20.0)


@dataclass(frozen=True)
class ShockSpec:
    """Optional regime-shift specification injected during synthetic generation."""

    shock_date: date
    rate_shock_bps: float = 0.0
    credit_jump_bps: float = 0.0
    shocked_issuer: str | None = None


@dataclass(frozen=True)
class SyntheticDataset:
    """Synthetic market snapshot plus true latent spreads, yields, curves, and liquidity."""

    snapshot: MarketSnapshot
    true_spreads: dict[tuple[str, date], float]
    true_ytms: dict[tuple[str, date], float]
    true_curves: dict[date, Curve]
    liquidity_scores: dict[str, float]


def _generate_bond_universe(
    n_bonds: int, start_date: date, rng: np.random.Generator
) -> tuple[dict[str, BondStatic], dict[str, float], dict[str, float]]:
    n_issuers = max(3, n_bonds // 3)
    issuers = [f"SYNTH_ISSUER_{idx:02d}" for idx in range(n_issuers)]
    issuer_effects = {iss: float(rng.normal(0.0, 18.0)) for iss in issuers}

    # Stratified liquidity across [0.08, 0.95] so both illiquid and liquid tiers appear.
    base_liq = np.linspace(0.08, 0.95, n_bonds)
    rng.shuffle(base_liq)

    bonds: dict[str, BondStatic] = {}
    liquidity_scores: dict[str, float] = {}
    for idx in range(n_bonds):
        isin = f"INESYN{idx:06d}"
        issuer = issuers[idx % n_issuers]
        rating = str(SYNTH_RATINGS[int(rng.integers(0, len(SYNTH_RATINGS)))])
        sector = str(SYNTH_SECTORS[int(rng.integers(0, len(SYNTH_SECTORS)))])
        freq = int(rng.choice([1, 2, 4], p=[0.25, 0.65, 0.10]))
        daycount = "ACT/365F" if rng.random() < 0.8 else "30/360"
        issue_offset_months = int(rng.integers(6, 36))
        maturity_years = int(rng.integers(2, 13))
        issue_date = add_months(start_date, -issue_offset_months, preserve_eom=False)
        maturity_date = add_months(start_date, maturity_years * 12, preserve_eom=False)
        rating_rank = RATING_ORDER[rating]
        coupon = round(6.5 + 0.28 * rating_rank + float(rng.uniform(-0.4, 0.4)), 2)

        bonds[isin] = BondStatic(
            isin=isin,
            issuer=issuer,
            rating=rating,
            sector=sector,
            coupon=coupon,
            frequency=freq,
            daycount=daycount,
            issue_date=issue_date,
            maturity_date=maturity_date,
            face=100.0,
        )
        liquidity_scores[isin] = float(np.clip(base_liq[idx], 0.05, 0.98))

    return bonds, liquidity_scores, issuer_effects


def generate_synthetic(
    n_bonds: int = 40,
    n_days: int = 180,
    seed: int = 1337,
    *,
    shocks: ShockSpec | None = None,
    start_date: date = date(2025, 1, 1),
) -> SyntheticDataset:
    """Generate a seeded synthetic bond market with heteroscedastic Student-t spreads.

    Generative process:
        spread_{b,t} = f(rating, tenor, sector) + issuer_re + liq_prem(L_b)
                       + beta_mkt * market_factor_t + eps_{b,t}
    where `eps_{b,t}` is Student-t(df=4) scaled inversely with liquidity `L_b`.
    """
    rng = np.random.default_rng(seed)
    bonds, liquidity_scores, issuer_effects = _generate_bond_universe(n_bonds, start_date, rng)

    true_spreads: dict[tuple[str, date], float] = {}
    true_ytms: dict[tuple[str, date], float] = {}
    true_curves: dict[date, Curve] = {}
    curve_points: dict[date, tuple[CurvePoint, ...]] = {}
    trades: list[Trade] = []

    beta0 = 7.15
    beta1 = -0.95
    beta2 = 0.65
    market_factor = 0.0
    tenors_arr = np.asarray(CURVE_TENORS, dtype=np.float64)

    for day_idx in range(n_days):
        cur_date = start_date + timedelta(days=day_idx)
        beta0 = 0.96 * beta0 + 0.04 * 7.15 + float(rng.normal(0.0, 0.025))
        beta1 = 0.95 * beta1 + 0.05 * (-0.95) + float(rng.normal(0.0, 0.02))
        market_factor = 0.92 * market_factor + float(rng.normal(0.0, 6.0))

        rate_shift = (
            shocks.rate_shock_bps / 100.0
            if shocks is not None and cur_date >= shocks.shock_date
            else 0.0
        )
        params = NSSParams(
            beta0=beta0 + rate_shift,
            beta1=beta1,
            beta2=beta2,
            beta3=-0.25,
            tau1=1.4,
            tau2=5.5,
        )
        curve = Curve(params=params, is_nelson_siegel=False)
        true_curves[cur_date] = curve

        spot_yields = nss_yield(tenors_arr, params)
        curve_points[cur_date] = tuple(
            CurvePoint(
                curve_date=cur_date,
                tenor_years=float(t_yr),
                yield_pct=float(y_pct),
            )
            for t_yr, y_pct in zip(tenors_arr, spot_yields, strict=True)
        )

        for isin, bond_static in bonds.items():
            if cur_date >= bond_static.maturity_date:
                continue
            liq = liquidity_scores[isin]
            rating_rank = RATING_ORDER[bond_static.rating]
            rem_tenor = year_fraction(cur_date, bond_static.maturity_date, "ACT/365F")
            rem_tenor = max(rem_tenor, 0.05)

            structural = (
                20.0
                + 22.0 * (rating_rank - 1)
                + SECTOR_SPREAD_BPS[bond_static.sector]
                + 7.0 * math.log1p(rem_tenor)
                + issuer_effects[bond_static.issuer]
                + 55.0 * (1.0 - liq)
                + (0.6 + 0.08 * rating_rank) * market_factor
            )
            if (
                shocks is not None
                and cur_date >= shocks.shock_date
                and shocks.shocked_issuer is not None
                and bond_static.issuer == shocks.shocked_issuer
            ):
                structural += shocks.credit_jump_bps

            # Heteroscedastic heavy-tailed noise (Student-t df=4): scale rises as liquidity falls.
            noise_scale = 3.5 + 24.0 * (1.0 - liq) + 1.2 * rating_rank
            eps = noise_scale * float(rng.standard_t(df=4))
            spread_bps = float(np.clip(structural + eps, 5.0, 2500.0))
            ytm = ytm_from_spread(spread_bps, rem_tenor, curve)

            true_spreads[(isin, cur_date)] = spread_bps
            true_ytms[(isin, cur_date)] = ytm

            p_trade = 0.03 + 0.72 * (liq**1.5)
            if rng.random() < p_trade:
                px = clean_price(bond_static.to_bond(), cur_date, ytm)
                if 0.5 < px < 999.0:
                    vol = round(float(100_000.0 * (0.5 + 8.0 * liq) * rng.uniform(0.5, 2.0)), 2)
                    trades.append(
                        Trade(
                            isin=isin,
                            trade_date=cur_date,
                            price=round(px, 4),
                            ytm=round(ytm, 6),
                            volume=vol,
                        )
                    )

    snapshot = MarketSnapshot(
        bonds=bonds,
        trades=tuple(sorted(trades, key=lambda t: (t.trade_date, t.isin, t.volume))),
        curves=curve_points,
    )
    return SyntheticDataset(
        snapshot=snapshot,
        true_spreads=true_spreads,
        true_ytms=true_ytms,
        true_curves=true_curves,
        liquidity_scores=liquidity_scores,
    )


def write_sample_csvs(
    out_dir: Path,
    *,
    n_bonds: int = 30,
    n_days: int = 120,
    seed: int = 1337,
) -> SyntheticDataset:
    """Generate and write compact sample CSVs (`bonds.csv`, `trades.csv`, `curve.csv`)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    ds = generate_synthetic(n_bonds=n_bonds, n_days=n_days, seed=seed)

    with (out_dir / "bonds.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "isin",
                "issuer",
                "rating",
                "sector",
                "coupon",
                "frequency",
                "daycount",
                "issue_date",
                "maturity_date",
                "face",
            ]
        )
        for isin in sorted(ds.snapshot.bonds):
            b = ds.snapshot.bonds[isin]
            writer.writerow(
                [
                    b.isin,
                    b.issuer,
                    b.rating,
                    b.sector,
                    b.coupon,
                    b.frequency,
                    b.daycount,
                    b.issue_date.isoformat(),
                    b.maturity_date.isoformat(),
                    b.face,
                ]
            )

    with (out_dir / "trades.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["isin", "trade_date", "price", "ytm", "volume"])
        for t in ds.snapshot.trades:
            writer.writerow([t.isin, t.trade_date.isoformat(), t.price, t.ytm, t.volume])

    with (out_dir / "curve.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", "tenor_years", "yield_pct"])
        for dt in sorted(ds.snapshot.curves):
            for pt in ds.snapshot.curves[dt]:
                writer.writerow([pt.curve_date.isoformat(), pt.tenor_years, pt.yield_pct])

    return ds
