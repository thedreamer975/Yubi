"""End-to-end valuation engine orchestrating curve, features, quantile GBM, CQR, and abstention."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date, timedelta

import numpy as np
import pandas as pd

from spreadconformal.config import Settings
from spreadconformal.conformal.abstain import (
    SupportBounds,
    check_support,
    decide_abstain,
    fit_support,
)
from spreadconformal.conformal.mondrian import MondrianCQR, make_segment_key
from spreadconformal.curve.fit import Curve, ytm_from_spread
from spreadconformal.data.schema import MarketSnapshot, Trade
from spreadconformal.engine.types import ComparableUsed, Valuation
from spreadconformal.errors import CurveError, DataValidationError, PricingError
from spreadconformal.features.build import build_features
from spreadconformal.features.comparables import (
    fit_historical_curves,
    resolve_curve_on_or_before,
    trade_spread_bps,
)
from spreadconformal.models.quantile_gbm import SpreadQuantileModel
from spreadconformal.pricing.bond import Bond, clean_price
from spreadconformal.pricing.daycount import year_fraction


def spread_interval_to_price_interval(
    bond: Bond,
    settle: date,
    curve: Curve,
    s_lo: float,
    s_point: float,
    s_hi: float,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Map ordered spread interval `[s_lo, s_point, s_hi]` (bps) to yield and price intervals.

    Because clean price is strictly decreasing in yield, `s_hi` maps to `price_lo`
    and `s_lo` maps to `price_hi`, preserving conformal coverage exactly.
    """
    if not (math.isfinite(s_lo) and math.isfinite(s_point) and math.isfinite(s_hi)):
        raise PricingError("Spread bounds must be finite.")
    if not (s_lo <= s_point <= s_hi):
        raise PricingError(f"Spread interval must be ordered; got ({s_lo}, {s_point}, {s_hi}).")

    tenor = max(year_fraction(settle, bond.maturity_date, "ACT/365F"), 0.01)
    y_lo = ytm_from_spread(s_lo, tenor, curve)
    y_pt = ytm_from_spread(s_point, tenor, curve)
    y_hi = ytm_from_spread(s_hi, tenor, curve)

    # Price decreases monotonically with yield: upper yield gives lower price.
    p_lo = clean_price(bond, settle, y_hi)
    p_pt = clean_price(bond, settle, y_pt)
    p_hi = clean_price(bond, settle, y_lo)

    if not (p_lo <= p_pt <= p_hi):  # pragma: no cover - guarded by monotone pricing math
        raise PricingError("Price ordering invariant violated during spread -> price mapping.")
    return (y_lo, y_pt, y_hi), (p_lo, p_pt, p_hi)


def _build_abstain_valuation(
    isin: str,
    asof: date,
    reason: str,
    nominal_coverage: float,
    *,
    comparables: list[ComparableUsed] | None = None,
    calibration_segment: str = "NONE",
) -> Valuation:
    return Valuation(
        isin=isin,
        asof=asof,
        status="ABSTAIN",
        price_point=None,
        price_lo=None,
        price_hi=None,
        yield_point=None,
        yield_lo=None,
        yield_hi=None,
        confidence_tier="ABSTAIN",
        abstain_reason=reason,
        comparables=comparables if comparables is not None else [],
        drivers=[],
        nominal_coverage=nominal_coverage,
        calibration_segment=calibration_segment,
    )


class ValuationEngine:
    """Time-ordered, conformalized illiquid bond valuation engine."""

    def __init__(
        self,
        *,
        snapshot: MarketSnapshot,
        cfg: Settings,
        curves_by_date: dict[date, Curve],
        model: SpreadQuantileModel | None,
        mondrian: MondrianCQR | None,
        support: SupportBounds | None,
    ) -> None:
        self._snapshot = snapshot
        self._cfg = cfg
        self._curves_by_date = curves_by_date
        self._model = model
        self._mondrian = mondrian
        self._support = support

    @property
    def is_calibrated(self) -> bool:
        """Return True when both quantile model and Mondrian calibrator are ready."""
        return self._model is not None and self._mondrian is not None and self._support is not None

    @classmethod
    def fit(
        cls,
        snapshot: MarketSnapshot,
        cfg: Settings,
        *,
        seed: int | None = None,
        asof: date | None = None,
        train_frac: float = 0.65,
        curves_by_date: Mapping[date, Curve] | None = None,
    ) -> ValuationEngine:
        """Fit quantile model, support bounds, and time-ordered Mondrian CQR strictly `< asof`."""
        if not (0.2 <= train_frac <= 0.9):
            raise DataValidationError(f"train_frac must lie in [0.2, 0.9]; got {train_frac}.")

        effective_seed = cfg.seed if seed is None else int(seed)
        if asof is None:
            all_dates = [t.trade_date for t in snapshot.trades] + list(snapshot.curves.keys())
            cutoff = (max(all_dates) + timedelta(days=1)) if all_dates else date(2025, 1, 2)
        else:
            cutoff = asof

        if curves_by_date is None:
            # Fit all curve dates up to and including `cutoff` (features still enforce `< td`).
            future_cutoff = cutoff + timedelta(days=1)
            all_curves = fit_historical_curves(snapshot.curves, future_cutoff, seed=effective_seed)
        else:
            all_curves = {dt: c for dt, c in curves_by_date.items() if dt <= cutoff}

        prior_trades = sorted(
            (t for t in snapshot.trades if t.trade_date < cutoff),
            key=lambda t: (t.trade_date, t.isin, t.volume),
        )
        trades_by_date: dict[date, list[Trade]] = defaultdict(list)
        for tr in prior_trades:
            trades_by_date[tr.trade_date].append(tr)

        date_blocks: list[tuple[date, pd.DataFrame, list[float], list[str]]] = []
        for td in sorted(trades_by_date):
            curve_td = resolve_curve_on_or_before(all_curves, td)
            if curve_td is None:
                continue
            day_trades = trades_by_date[td]
            valid_day: list[tuple[str, float]] = []
            for tr in day_trades:
                bond_s = snapshot.bonds.get(tr.isin)
                if bond_s is None:
                    continue
                sp = trade_spread_bps(tr, bond_s, curve_td)
                if sp is not None and math.isfinite(sp):
                    valid_day.append((tr.isin, sp))
            if not valid_day:
                continue

            # Deduplicate same-bond multiple trades on `td` deterministically (last sorted trade).
            dedup_day: dict[str, float] = {}
            for isin, sp in valid_day:
                dedup_day[isin] = sp
            day_isins = sorted(dedup_day)
            frame = build_features(
                snapshot,
                td,
                day_isins,
                halflife_days=cfg.comp_halflife_days,
                k=cfg.comp_k,
                stale_days=cfg.stale_days,
                curves_by_date=all_curves,
            )
            day_y = [dedup_day[i] for i in day_isins]
            day_segs = [
                make_segment_key(frame.rating_buckets[i], frame.liquidity_tiers[i])
                for i in day_isins
            ]
            date_blocks.append((td, frame.X, day_y, day_segs))

        total_rows = sum(len(b[2]) for b in date_blocks)
        if total_rows < 15 or len(date_blocks) < 2:
            return cls(
                snapshot=snapshot,
                cfg=cfg,
                curves_by_date=all_curves,
                model=None,
                mondrian=None,
                support=None,
            )

        # Chronological split by trade date so calibration is strictly later than training.
        target_train_rows = int(round(train_frac * total_rows))
        split_idx = 0
        running = 0
        while split_idx < len(date_blocks) - 1 and running < target_train_rows:
            running += len(date_blocks[split_idx][2])
            split_idx += 1

        train_blocks = date_blocks[:split_idx]
        cal_blocks = date_blocks[split_idx:]
        if not train_blocks or not cal_blocks:
            return cls(
                snapshot=snapshot,
                cfg=cfg,
                curves_by_date=all_curves,
                model=None,
                mondrian=None,
                support=None,
            )

        x_train = pd.concat([b[1] for b in train_blocks], ignore_index=True)
        y_train = np.array([v for b in train_blocks for v in b[2]], dtype=np.float64)
        x_cal = pd.concat([b[1] for b in cal_blocks], ignore_index=True)
        y_cal = np.array([v for b in cal_blocks for v in b[2]], dtype=np.float64)
        cal_segs = [seg for b in cal_blocks for seg in b[3]]

        alpha = cfg.alpha
        model = SpreadQuantileModel().fit(
            x_train,
            y_train,
            alphas=(alpha / 2.0, 0.5, 1.0 - alpha / 2.0),
            seed=effective_seed,
        )
        support = fit_support(x_train)
        cal_preds = model.predict(x_cal)
        mondrian = MondrianCQR().fit(
            cal_segs,
            cal_preds.q_lo,
            cal_preds.q_hi,
            y_cal,
            alpha=alpha,
            n_min=cfg.n_min_segment,
        )
        return cls(
            snapshot=snapshot,
            cfg=cfg,
            curves_by_date=all_curves,
            model=model,
            mondrian=mondrian,
            support=support,
        )

    def value(self, isins: Sequence[str], asof: date) -> list[Valuation]:
        """Value requested ISINs as of `asof`, returning `Valuation` with intervals or ABSTAIN."""
        nominal_cov = 1.0 - self._cfg.alpha
        curve_asof = resolve_curve_on_or_before(self._curves_by_date, asof)

        valid_isins: list[str] = []
        valid_positions: list[int] = []
        results: list[Valuation | None] = [None] * len(isins)

        for idx, isin in enumerate(isins):
            bond_s = self._snapshot.bonds.get(isin)
            if (
                bond_s is None
                or asof < bond_s.issue_date
                or asof >= bond_s.maturity_date
                or curve_asof is None
            ):
                results[idx] = _build_abstain_valuation(isin, asof, "INVALID_INPUT", nominal_cov)
            elif not self.is_calibrated:
                results[idx] = _build_abstain_valuation(
                    isin, asof, "CALIB_SEGMENT_TOO_SMALL", nominal_cov
                )
            else:
                valid_isins.append(isin)
                valid_positions.append(idx)

        if (
            valid_isins
            and curve_asof is not None
            and self._model is not None
            and self._mondrian is not None
            and self._support is not None
        ):
            frame = build_features(
                self._snapshot,
                asof,
                valid_isins,
                halflife_days=self._cfg.comp_halflife_days,
                k=self._cfg.comp_k,
                stale_days=self._cfg.stale_days,
                curves_by_date=self._curves_by_date,
            )
            preds = self._model.predict(frame.X)
            segs = [
                make_segment_key(frame.rating_buckets[i], frame.liquidity_tiers[i])
                for i in valid_isins
            ]
            lo_sp, hi_sp, used_segs, seg_ns = self._mondrian.interval_batch(
                segs, preds.q_lo, preds.q_hi, q_med=preds.q_med
            )

            for row_idx, (out_pos, isin) in enumerate(
                zip(valid_positions, valid_isins, strict=True)
            ):
                x_row_df = frame.X.iloc[[row_idx]]
                feat_dict = {col: float(frame.X.iloc[row_idx][col]) for col in frame.X.columns}
                comps_used = [
                    ComparableUsed(
                        isin=c.isin,
                        weight=c.weight,
                        age_days=c.age_days,
                        spread_bps=c.spread_bps,
                    )
                    for c in frame.comparables[isin]
                ]
                used_seg = used_segs[row_idx]
                eff_seg_n = (
                    sum(self._mondrian.segment_counts.values())
                    if used_seg == "POOLED" and math.isfinite(self._mondrian.pooled_q)
                    else seg_ns[row_idx]
                )

                width = float(hi_sp[row_idx] - lo_sp[row_idx])
                sup_status = check_support(feat_dict, self._support)
                seg_med_w = self._mondrian.median_width_for_segment(segs[row_idx])
                decision = decide_abstain(
                    feat_dict,
                    ess=frame.ess[isin],
                    staleness=frame.days_since_last_trade[isin],
                    support=sup_status,
                    width=width,
                    segment_n=eff_seg_n,
                    cfg=self._cfg,
                    segment_median_width=seg_med_w,
                    liquidity_tier=frame.liquidity_tiers[isin],
                )
                if decision.abstain:
                    results[out_pos] = _build_abstain_valuation(
                        isin,
                        asof,
                        decision.reason or "ABSTAIN",
                        nominal_cov,
                        comparables=comps_used,
                        calibration_segment=used_seg,
                    )
                    continue

                bond_obj = self._snapshot.bonds[isin].to_bond()
                try:
                    (y_lo, y_pt, y_hi), (p_lo, p_pt, p_hi) = spread_interval_to_price_interval(
                        bond_obj,
                        asof,
                        curve_asof,
                        float(lo_sp[row_idx]),
                        float(preds.q_med[row_idx]),
                        float(hi_sp[row_idx]),
                    )
                except (PricingError, CurveError):
                    results[out_pos] = _build_abstain_valuation(
                        isin,
                        asof,
                        "INTERVAL_TOO_WIDE",
                        nominal_cov,
                        comparables=comps_used,
                        calibration_segment=used_seg,
                    )
                    continue

                drivers = self._model.top_drivers(x_row_df, top_n=5)
                results[out_pos] = Valuation(
                    isin=isin,
                    asof=asof,
                    status="OK",
                    price_point=float(p_pt),
                    price_lo=float(p_lo),
                    price_hi=float(p_hi),
                    yield_point=float(y_pt),
                    yield_lo=float(y_lo),
                    yield_hi=float(y_hi),
                    confidence_tier=decision.confidence_tier,
                    abstain_reason=None,
                    comparables=comps_used,
                    drivers=drivers,
                    nominal_coverage=nominal_cov,
                    calibration_segment=used_seg,
                )

        return [r for r in results if r is not None]
