"""Expanding-window, strictly time-ordered walk-forward evaluation."""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd

from spreadconformal.config import Settings
from spreadconformal.conformal.abstain import check_support, decide_abstain, fit_support
from spreadconformal.conformal.cqr import apply_cqr, cqr_correction
from spreadconformal.conformal.mondrian import MondrianCQR, make_segment_key
from spreadconformal.curve.fit import ytm_from_spread
from spreadconformal.data.synthetic import SyntheticDataset
from spreadconformal.engine.valuation import spread_interval_to_price_interval
from spreadconformal.errors import DataValidationError, PricingError
from spreadconformal.eval.metrics import (
    EvalSummary,
    LiquidityWidthRow,
    coverage_rate,
    latency_percentiles,
    mae,
    mean_width,
    pinball_loss,
    rmse,
    segment_metrics,
    winkler_score,
)
from spreadconformal.features.build import FeatureFrame, build_features
from spreadconformal.models.baselines import LastTradeBaseline, MatrixPricingBaseline
from spreadconformal.models.quantile_gbm import SpreadQuantileModel
from spreadconformal.pricing.bond import clean_price
from spreadconformal.pricing.daycount import year_fraction


@dataclass(frozen=True)
class WalkForwardFold:
    """Single expanding time-ordered fold (`train < cal < test`)."""

    fold_id: int
    train_dates: tuple[date, ...]
    cal_dates: tuple[date, ...]
    test_dates: tuple[date, ...]


@dataclass(frozen=True)
class ReliabilityBin:
    """Nominal vs empirical coverage point for reliability plotting."""

    nominal: float
    empirical: float


@dataclass(frozen=True)
class WalkForwardResult:
    """Full walk-forward evaluation outputs and diagnostics."""

    summary: EvalSummary
    reliability_bins: tuple[ReliabilityBin, ...]
    n_folds: int


def make_expanding_folds(
    dates: Sequence[date],
    *,
    n_folds: int = 3,
    min_train_days: int = 45,
    cal_days: int = 25,
    test_days: int = 20,
) -> list[WalkForwardFold]:
    """Create strictly non-overlapping expanding chronological folds."""
    ordered = sorted(set(dates))
    required = min_train_days + cal_days + test_days
    if len(ordered) < required:
        raise DataValidationError(
            f"Need at least {required} dates for walk-forward; got {len(ordered)}."
        )

    available_extra = len(ordered) - required
    step = max(1, available_extra // max(n_folds - 1, 1)) if n_folds > 1 else 0

    folds: list[WalkForwardFold] = []
    for idx in range(n_folds):
        train_end = min_train_days + idx * step
        cal_end = train_end + cal_days
        test_end = cal_end + test_days
        if test_end > len(ordered):
            break
        folds.append(
            WalkForwardFold(
                fold_id=idx,
                train_dates=tuple(ordered[:train_end]),
                cal_dates=tuple(ordered[train_end:cal_end]),
                test_dates=tuple(ordered[cal_end:test_end]),
            )
        )
    if not folds:
        raise DataValidationError("Unable to construct any valid walk-forward fold.")
    return folds


def run_walkforward(
    dataset: SyntheticDataset,
    cfg: Settings,
    *,
    n_folds: int = 3,
    min_train_days: int = 45,
    cal_days: int = 25,
    test_days: int = 15,
) -> WalkForwardResult:
    """Run expanding-window walk-forward evaluation across synthetic ground truth."""
    all_dates = sorted(dataset.true_curves.keys())
    # Skip earliest warm-up days so liquidity/comparables have initial history.
    usable_dates = all_dates[10:] if len(all_dates) > 70 else all_dates
    folds = make_expanding_folds(
        usable_dates,
        n_folds=n_folds,
        min_train_days=min_train_days,
        cal_days=cal_days,
        test_days=test_days,
    )
    isins = sorted(dataset.snapshot.bonds.keys())

    # Pre-build leak-free features once per date (still strictly < asof per date).
    needed_dates = {dt for f in folds for dt in (*f.train_dates, *f.cal_dates, *f.test_dates)}
    frames: dict[date, FeatureFrame] = {}
    for dt in sorted(needed_dates):
        frames[dt] = build_features(
            dataset.snapshot,
            dt,
            isins,
            halflife_days=cfg.comp_halflife_days,
            k=cfg.comp_k,
            stale_days=cfg.stale_days,
            curves_by_date=dataset.true_curves,
        )

    all_y_true_sp: list[float] = []
    all_q_lo: list[float] = []
    all_q_med: list[float] = []
    all_q_hi: list[float] = []
    all_c_lo: list[float] = []
    all_c_hi: list[float] = []
    all_segs: list[str] = []
    all_liq_tiers: list[str] = []
    all_answered: list[bool] = []

    all_p_true: list[float] = []
    all_p_pred: list[float] = []
    all_last_sp: list[float] = []
    all_last_px: list[float] = []
    all_mat_sp: list[float] = []
    all_mat_px: list[float] = []
    bond_latencies: list[float] = []
    reliability_bins: list[ReliabilityBin] = []

    alpha = cfg.alpha
    for fold_idx, fold in enumerate(folds):
        x_train = pd.concat([frames[d].X for d in fold.train_dates], ignore_index=True)
        y_train = np.array(
            [dataset.true_spreads[(i, d)] for d in fold.train_dates for i in isins],
            dtype=np.float64,
        )

        x_cal = pd.concat([frames[d].X for d in fold.cal_dates], ignore_index=True)
        y_cal = np.array(
            [dataset.true_spreads[(i, d)] for d in fold.cal_dates for i in isins],
            dtype=np.float64,
        )
        cal_segs = [
            make_segment_key(frames[d].rating_buckets[i], frames[d].liquidity_tiers[i])
            for d in fold.cal_dates
            for i in isins
        ]

        model = SpreadQuantileModel(n_estimators=120).fit(
            x_train,
            y_train,
            alphas=(alpha / 2.0, 0.5, 1.0 - alpha / 2.0),
            seed=cfg.seed + fold_idx,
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

        # Baselines fit strictly before test dates.
        test_start = min(fold.test_dates)
        last_baseline = LastTradeBaseline().fit(
            dataset.snapshot, test_start, curves_by_date=dataset.true_curves
        )
        hist_dates = (*fold.train_dates, *fold.cal_dates)
        hist_bonds = [dataset.snapshot.bonds[i] for d in hist_dates for i in isins]
        hist_tenors = np.concatenate(
            [frames[d].X["tenor_years"].to_numpy(dtype=np.float64) for d in hist_dates]
        )
        hist_spreads = np.concatenate([y_train, y_cal])
        matrix_baseline = MatrixPricingBaseline().fit(hist_bonds, hist_tenors, hist_spreads)

        fold_test_preds_lo: list[float] = []
        fold_test_preds_hi: list[float] = []
        fold_test_y: list[float] = []

        for dt in fold.test_dates:
            fr = frames[dt]
            curve_dt = dataset.true_curves[dt]
            t0 = time.perf_counter()
            preds = model.predict(fr.X)
            segs = [make_segment_key(fr.rating_buckets[i], fr.liquidity_tiers[i]) for i in isins]
            lo_sp, hi_sp, used_segs, seg_ns = mondrian.interval_batch(
                segs, preds.q_lo, preds.q_hi, q_med=preds.q_med
            )
            batch_dt = (time.perf_counter() - t0) / max(len(isins), 1)

            test_bonds = [dataset.snapshot.bonds[i] for i in isins]
            last_sp = last_baseline.predict_spreads(isins)
            last_px = last_baseline.predict_clean_prices(test_bonds, dt, curve_dt)
            mat_tenors = fr.X["tenor_years"].to_numpy(dtype=np.float64)
            mat_sp = matrix_baseline.predict_spreads(test_bonds, mat_tenors)
            mat_px = matrix_baseline.predict_clean_prices(test_bonds, dt, curve_dt)

            for row_idx, isin in enumerate(isins):
                bond_t0 = time.perf_counter()
                bond_obj = dataset.snapshot.bonds[isin].to_bond()
                y_true_sp = dataset.true_spreads[(isin, dt)]
                y_true_ytm = dataset.true_ytms[(isin, dt)]
                p_true = clean_price(bond_obj, dt, y_true_ytm)

                feat_dict = {col: float(fr.X.iloc[row_idx][col]) for col in fr.X.columns}
                sup_status = check_support(feat_dict, support)
                used_seg = used_segs[row_idx]
                eff_seg_n = (
                    sum(mondrian.segment_counts.values())
                    if used_seg == "POOLED" and np.isfinite(mondrian.pooled_q)
                    else seg_ns[row_idx]
                )
                decision = decide_abstain(
                    feat_dict,
                    ess=fr.ess[isin],
                    staleness=fr.days_since_last_trade[isin],
                    support=sup_status,
                    width=float(hi_sp[row_idx] - lo_sp[row_idx]),
                    segment_n=eff_seg_n,
                    cfg=cfg,
                    segment_median_width=mondrian.median_width_for_segment(segs[row_idx]),
                    liquidity_tier=fr.liquidity_tiers[isin],
                )
                try:
                    _, (_, p_med, _) = spread_interval_to_price_interval(
                        bond_obj,
                        dt,
                        curve_dt,
                        float(lo_sp[row_idx]),
                        float(preds.q_med[row_idx]),
                        float(hi_sp[row_idx]),
                    )
                except PricingError:
                    tenor = max(year_fraction(dt, bond_obj.maturity_date, "ACT/365F"), 0.01)
                    p_med = clean_price(
                        bond_obj, dt, ytm_from_spread(float(preds.q_med[row_idx]), tenor, curve_dt)
                    )

                bond_latencies.append(batch_dt + (time.perf_counter() - bond_t0))

                all_y_true_sp.append(y_true_sp)
                all_q_lo.append(float(preds.q_lo[row_idx]))
                all_q_med.append(float(preds.q_med[row_idx]))
                all_q_hi.append(float(preds.q_hi[row_idx]))
                all_c_lo.append(float(lo_sp[row_idx]))
                all_c_hi.append(float(hi_sp[row_idx]))
                all_segs.append(segs[row_idx])
                all_liq_tiers.append(fr.liquidity_tiers[isin])
                all_answered.append(not decision.abstain)

                all_p_true.append(p_true)
                all_p_pred.append(float(p_med))
                all_last_sp.append(float(last_sp[row_idx]))
                all_last_px.append(float(last_px[row_idx]))
                all_mat_sp.append(float(mat_sp[row_idx]))
                all_mat_px.append(float(mat_px[row_idx]))

                fold_test_preds_lo.append(float(preds.q_lo[row_idx]))
                fold_test_preds_hi.append(float(preds.q_hi[row_idx]))
                fold_test_y.append(y_true_sp)

        if fold_idx == len(folds) - 1:
            t_lo_a = np.asarray(fold_test_preds_lo, dtype=np.float64)
            t_hi_a = np.asarray(fold_test_preds_hi, dtype=np.float64)
            t_y_a = np.asarray(fold_test_y, dtype=np.float64)
            for nom in (0.50, 0.70, 0.80, 0.90, 0.95):
                q_lvl = cqr_correction(cal_preds.q_lo, cal_preds.q_hi, y_cal, 1.0 - nom)
                if np.isfinite(q_lvl):
                    b_lo, b_hi = apply_cqr(t_lo_a, t_hi_a, q_lvl)
                    emp = coverage_rate(t_y_a, b_lo, b_hi)
                    reliability_bins.append(ReliabilityBin(nominal=nom, empirical=emp))

    y_arr = np.asarray(all_y_true_sp, dtype=np.float64)
    q_lo_arr = np.asarray(all_q_lo, dtype=np.float64)
    q_med_arr = np.asarray(all_q_med, dtype=np.float64)
    q_hi_arr = np.asarray(all_q_hi, dtype=np.float64)
    c_lo_arr = np.asarray(all_c_lo, dtype=np.float64)
    c_hi_arr = np.asarray(all_c_hi, dtype=np.float64)
    ans_mask = np.asarray(all_answered, dtype=bool)

    finite_mask = np.isfinite(c_lo_arr) & np.isfinite(c_hi_arr)
    marg_cov = coverage_rate(y_arr[finite_mask], c_lo_arr[finite_mask], c_hi_arr[finite_mask])

    n_total = int(y_arr.shape[0])
    n_answered = int(np.sum(ans_mask & finite_mask))
    if n_answered > 0:
        ans_eval_mask = ans_mask & finite_mask
        cov_answered = coverage_rate(
            y_arr[ans_eval_mask], c_lo_arr[ans_eval_mask], c_hi_arr[ans_eval_mask]
        )
        avg_w = mean_width(c_lo_arr[ans_eval_mask], c_hi_arr[ans_eval_mask])
        wink = winkler_score(
            y_arr[ans_eval_mask], c_lo_arr[ans_eval_mask], c_hi_arr[ans_eval_mask], alpha
        )
    else:  # pragma: no cover
        cov_answered = 0.0
        avg_w = float("inf")
        wink = float("inf")

    seg_rows = tuple(
        segment_metrics(
            y_arr[finite_mask],
            c_lo_arr[finite_mask],
            c_hi_arr[finite_mask],
            [s for s, m in zip(all_segs, finite_mask, strict=True) if m],
            alpha=alpha,
        )
    )
    large_segs = [r for r in seg_rows if r.n >= cfg.n_min_segment]
    worst_seg_cov = min(r.coverage for r in large_segs) if large_segs else None

    liq_rows: list[LiquidityWidthRow] = []
    for tier in ("LIQ_HIGH", "LIQ_MED", "LIQ_LOW"):
        t_mask = np.array([lt == tier for lt in all_liq_tiers], dtype=bool) & finite_mask
        if np.any(t_mask):
            liq_rows.append(
                LiquidityWidthRow(
                    liquidity_tier=tier,
                    n=int(np.sum(t_mask)),
                    coverage=coverage_rate(y_arr[t_mask], c_lo_arr[t_mask], c_hi_arr[t_mask]),
                    mean_width=mean_width(c_lo_arr[t_mask], c_hi_arr[t_mask]),
                )
            )

    p50, p95, p99, tput = latency_percentiles(bond_latencies)
    summary = EvalSummary(
        nominal_coverage=1.0 - alpha,
        marginal_coverage=marg_cov,
        coverage_on_answered=cov_answered,
        abstention_rate=1.0 - float(n_answered) / float(n_total),
        worst_segment_coverage=worst_seg_cov,
        avg_width_bps=avg_w,
        winkler_score=wink,
        pinball_lo=pinball_loss(y_arr, q_lo_arr, alpha / 2.0),
        pinball_hi=pinball_loss(y_arr, q_hi_arr, 1.0 - alpha / 2.0),
        mae_spread_bps=mae(y_arr, q_med_arr),
        rmse_spread_bps=rmse(y_arr, q_med_arr),
        mae_price=mae(
            np.asarray(all_p_true, dtype=np.float64), np.asarray(all_p_pred, dtype=np.float64)
        ),
        last_trade_mae_spread_bps=mae(y_arr, np.asarray(all_last_sp, dtype=np.float64)),
        last_trade_mae_price=mae(
            np.asarray(all_p_true, dtype=np.float64), np.asarray(all_last_px, dtype=np.float64)
        ),
        matrix_mae_spread_bps=mae(y_arr, np.asarray(all_mat_sp, dtype=np.float64)),
        matrix_mae_price=mae(
            np.asarray(all_p_true, dtype=np.float64), np.asarray(all_mat_px, dtype=np.float64)
        ),
        latency_p50_ms=p50,
        latency_p95_ms=p95,
        latency_p99_ms=p99,
        throughput_bonds_per_sec=tput,
        n_test_total=n_total,
        n_test_answered=n_answered,
        segment_rows=seg_rows,
        liquidity_width_rows=tuple(liq_rows),
    )
    return WalkForwardResult(
        summary=summary,
        reliability_bins=tuple(reliability_bins),
        n_folds=len(folds),
    )
