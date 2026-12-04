"""Benchmark pricing baselines: last-traded spread carry and rating x tenor matrix."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date

import numpy as np
from numpy.typing import NDArray

from spreadconformal.curve.fit import Curve, ytm_from_spread
from spreadconformal.data.schema import BondStatic, MarketSnapshot
from spreadconformal.errors import DataValidationError
from spreadconformal.features.build import rating_bucket
from spreadconformal.features.comparables import (
    fit_historical_curves,
    resolve_curve_on_or_before,
    trade_spread_bps,
)
from spreadconformal.pricing.bond import clean_price
from spreadconformal.pricing.daycount import year_fraction


def _tenor_bucket(tenor_years: float) -> str:
    if tenor_years <= 2.0:
        return "SHORT"
    if tenor_years <= 5.0:
        return "MID"
    if tenor_years <= 10.0:
        return "LONG"
    return "ULTRA"


def _spreads_to_clean_prices(
    bonds: Sequence[BondStatic],
    spreads_bps: NDArray[np.float64],
    asof: date,
    curve: Curve,
) -> NDArray[np.float64]:
    prices = np.empty(len(bonds), dtype=np.float64)
    for idx, (bond_s, sp) in enumerate(zip(bonds, spreads_bps, strict=True)):
        tenor = max(year_fraction(asof, bond_s.maturity_date, "ACT/365F"), 0.01)
        ytm = ytm_from_spread(float(sp), tenor, curve)
        prices[idx] = clean_price(bond_s.to_bond(), asof, ytm)
    return prices


class LastTradeBaseline:
    """Carries each bond's latest observed spread `< asof` forward (or market median)."""

    def __init__(self) -> None:
        self._last_spread_by_isin: dict[str, float] = {}
        self._fallback_spread: float = 0.0

    def fit(
        self,
        snapshot: MarketSnapshot,
        asof: date,
        *,
        curves_by_date: Mapping[date, Curve] | None = None,
    ) -> LastTradeBaseline:
        """Record latest observed spread strictly `< asof` per ISIN."""
        prior_trades = sorted(
            (t for t in snapshot.trades if t.trade_date < asof),
            key=lambda t: (t.trade_date, t.volume, t.isin),
        )
        if curves_by_date is None:
            needed = {t.trade_date for t in prior_trades}
            strict_curves = fit_historical_curves(snapshot.curves, asof, dates_needed=needed)
        else:
            strict_curves = {dt: c for dt, c in curves_by_date.items() if dt < asof}

        last_spreads: dict[str, float] = {}
        all_spreads: list[float] = []
        for tr in prior_trades:
            bond_s = snapshot.bonds.get(tr.isin)
            if bond_s is None:
                continue
            curve = resolve_curve_on_or_before(strict_curves, tr.trade_date, strict_before=asof)
            if curve is None:
                continue
            sp = trade_spread_bps(tr, bond_s, curve)
            if sp is not None and math.isfinite(sp):
                last_spreads[tr.isin] = sp
                all_spreads.append(sp)

        self._last_spread_by_isin = last_spreads
        self._fallback_spread = float(np.median(all_spreads)) if all_spreads else 0.0
        return self

    def predict_spreads(self, isins: Sequence[str]) -> NDArray[np.float64]:
        """Return carried-forward spread (bps) for each requested ISIN."""
        return np.array(
            [self._last_spread_by_isin.get(isin, self._fallback_spread) for isin in isins],
            dtype=np.float64,
        )

    def predict_clean_prices(
        self, bonds: Sequence[BondStatic], asof: date, curve: Curve
    ) -> NDArray[np.float64]:
        """Re-price carried-forward spreads on `asof`'s curve."""
        spreads = self.predict_spreads([b.isin for b in bonds])
        return _spreads_to_clean_prices(bonds, spreads, asof, curve)


class MatrixPricingBaseline:
    """Rating-bucket x tenor-bucket median spread lookup matrix."""

    def __init__(self) -> None:
        self._cell_medians: dict[tuple[str, str], float] = {}
        self._rating_medians: dict[str, float] = {}
        self._global_median: float = 0.0

    def fit(
        self,
        bonds: Sequence[BondStatic],
        tenors: NDArray[np.float64],
        spreads_bps: NDArray[np.float64],
    ) -> MatrixPricingBaseline:
        """Fit median spreads per `(rating_bucket, tenor_bucket)` cell."""
        if len(bonds) == 0 or len(bonds) != len(tenors) or len(bonds) != len(spreads_bps):
            raise DataValidationError(
                "MatrixPricingBaseline.fit requires non-empty aligned inputs."
            )

        cells: dict[tuple[str, str], list[float]] = defaultdict(list)
        by_rating: dict[str, list[float]] = defaultdict(list)
        valid_spreads: list[float] = []

        for bond_s, tenor, sp in zip(bonds, tenors, spreads_bps, strict=True):
            sp_f = float(sp)
            if not math.isfinite(sp_f):
                continue
            r_bkt = rating_bucket(bond_s.rating)
            t_bkt = _tenor_bucket(float(tenor))
            cells[(r_bkt, t_bkt)].append(sp_f)
            by_rating[r_bkt].append(sp_f)
            valid_spreads.append(sp_f)

        if not valid_spreads:
            raise DataValidationError("No finite spreads available to fit MatrixPricingBaseline.")

        self._cell_medians = {k: float(np.median(v)) for k, v in cells.items()}
        self._rating_medians = {k: float(np.median(v)) for k, v in by_rating.items()}
        self._global_median = float(np.median(valid_spreads))
        return self

    def predict_spreads(
        self, bonds: Sequence[BondStatic], tenors: NDArray[np.float64]
    ) -> NDArray[np.float64]:
        """Predict cell median spread (bps) with rating-bucket then global fallback."""
        if len(bonds) != len(tenors):
            raise DataValidationError("bonds and tenors lengths must match.")
        out = np.empty(len(bonds), dtype=np.float64)
        for idx, (bond_s, tenor) in enumerate(zip(bonds, tenors, strict=True)):
            r_bkt = rating_bucket(bond_s.rating)
            t_bkt = _tenor_bucket(float(tenor))
            val = self._cell_medians.get(
                (r_bkt, t_bkt),
                self._rating_medians.get(r_bkt, self._global_median),
            )
            out[idx] = val
        return out

    def predict_clean_prices(
        self, bonds: Sequence[BondStatic], asof: date, curve: Curve
    ) -> NDArray[np.float64]:
        """Convert predicted matrix spreads to clean prices on `asof`'s curve."""
        tenors = np.array(
            [max(year_fraction(asof, b.maturity_date, "ACT/365F"), 0.01) for b in bonds],
            dtype=np.float64,
        )
        spreads = self.predict_spreads(bonds, tenors)
        return _spreads_to_clean_prices(bonds, spreads, asof, curve)
