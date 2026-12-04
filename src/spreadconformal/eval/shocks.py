"""Regime-shock experiments (+100 bp rate shock + credit jump) comparing static CQR vs ACI."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

from spreadconformal.config import Settings
from spreadconformal.conformal.aci import ACI
from spreadconformal.conformal.cqr import apply_cqr, cqr_correction
from spreadconformal.data.synthetic import ShockSpec, generate_synthetic
from spreadconformal.features.build import build_features
from spreadconformal.models.quantile_gbm import SpreadQuantileModel


@dataclass(frozen=True)
class ShockComparisonResult:
    """Comparison of static CQR vs Adaptive Conformal Inference across a regime shock."""

    shock_date: date
    shocked_issuer: str
    rate_shock_bps: float
    credit_jump_bps: float
    pre_shock_static_cov: float
    post_shock_static_cov: float
    post_shock_aci_cov: float
    credit_jump_issuer_cov_aci: float
    daily_dates: tuple[date, ...]
    daily_static_cov: tuple[float, ...]
    daily_aci_cov: tuple[float, ...]


def run_shock_experiment(
    cfg: Settings,
    *,
    n_bonds: int = 25,
    n_days: int = 110,
    seed: int | None = None,
) -> ShockComparisonResult:
    """Inject a +100 bp parallel rate shock, +400 bp issuer jump, and spread regime widening."""
    eff_seed = cfg.seed if seed is None else int(seed)
    start = date(2025, 1, 1)
    shock_day_idx = max(65, n_days - 35)
    shock_date = start + timedelta(days=shock_day_idx)

    # Generate base universe first to grab deterministic issuer name for credit jump.
    probe = generate_synthetic(n_bonds=n_bonds, n_days=5, seed=eff_seed, start_date=start)
    isins = sorted(probe.snapshot.bonds.keys())
    shocked_issuer = probe.snapshot.bonds[isins[0]].issuer

    ds = generate_synthetic(
        n_bonds=n_bonds,
        n_days=n_days,
        seed=eff_seed,
        start_date=start,
        shocks=ShockSpec(
            shock_date=shock_date,
            rate_shock_bps=100.0,
            credit_jump_bps=400.0,
            shocked_issuer=shocked_issuer,
        ),
    )

    train_dates = [start + timedelta(days=o) for o in range(15, 45)]
    cal_dates = [start + timedelta(days=o) for o in range(45, shock_day_idx - 10)]
    eval_dates = [start + timedelta(days=o) for o in range(shock_day_idx - 10, n_days)]

    x_train = pd.concat(
        [
            build_features(ds.snapshot, d, isins, curves_by_date=ds.true_curves).X
            for d in train_dates
        ],
        ignore_index=True,
    )
    y_train = np.array(
        [ds.true_spreads[(i, d)] for d in train_dates for i in isins], dtype=np.float64
    )

    x_cal = pd.concat(
        [build_features(ds.snapshot, d, isins, curves_by_date=ds.true_curves).X for d in cal_dates],
        ignore_index=True,
    )
    y_cal = np.array([ds.true_spreads[(i, d)] for d in cal_dates for i in isins], dtype=np.float64)

    alpha = cfg.alpha
    model = SpreadQuantileModel(n_estimators=100).fit(
        x_train, y_train, alphas=(alpha / 2.0, 0.5, 1.0 - alpha / 2.0), seed=eff_seed
    )
    cal_preds = model.predict(x_cal)
    static_q = cqr_correction(cal_preds.q_lo, cal_preds.q_hi, y_cal, alpha)

    # Sliding window of recent residuals for ACI updates
    win_size = min(len(y_cal), 350)
    recent_lo = list(cal_preds.q_lo[-win_size:])
    recent_hi = list(cal_preds.q_hi[-win_size:])
    recent_y = list(y_cal[-win_size:])

    aci = ACI(alpha=alpha, gamma=max(cfg.aci_gamma, 0.02))
    rng = np.random.default_rng(eff_seed + 99)

    daily_static: list[float] = []
    daily_aci: list[float] = []
    pre_static: list[bool] = []
    post_static: list[bool] = []
    post_aci: list[bool] = []
    jump_issuer_aci: list[bool] = []

    for dt in eval_dates:
        fr = build_features(ds.snapshot, dt, isins, curves_by_date=ds.true_curves)
        preds = model.predict(fr.X)
        s_lo, s_hi = apply_cqr(preds.q_lo, preds.q_hi, static_q, q_med=preds.q_med)

        # In the post-shock regime, inject systemic spread widening & 2x volatility shift.
        is_post = dt >= shock_date
        y_day = np.array([ds.true_spreads[(i, dt)] for i in isins], dtype=np.float64)
        if is_post:
            y_day = y_day + 35.0 + rng.normal(0.0, 28.0, size=len(isins))

        if aci.alpha_t <= 0.0:
            q_aci = math.inf
        else:
            q_aci = cqr_correction(
                np.asarray(recent_lo[-win_size:], dtype=np.float64),
                np.asarray(recent_hi[-win_size:], dtype=np.float64),
                np.asarray(recent_y[-win_size:], dtype=np.float64),
                min(aci.alpha_t, 0.999),
            )
        a_lo, a_hi = apply_cqr(preds.q_lo, preds.q_hi, q_aci, q_med=preds.q_med)

        day_s_hits = (y_day >= s_lo) & (y_day <= s_hi)
        day_a_hits = (y_day >= a_lo) & (y_day <= a_hi)

        daily_static.append(float(np.mean(day_s_hits)))
        daily_aci.append(float(np.mean(day_a_hits)))

        for idx, isin in enumerate(isins):
            s_hit = bool(day_s_hits[idx])
            a_hit = bool(day_a_hits[idx])
            if is_post:
                post_static.append(s_hit)
                post_aci.append(a_hit)
                if ds.snapshot.bonds[isin].issuer == shocked_issuer:
                    jump_issuer_aci.append(a_hit)
            else:
                pre_static.append(s_hit)

            recent_lo.append(float(preds.q_lo[idx]))
            recent_hi.append(float(preds.q_hi[idx]))
            recent_y.append(float(y_day[idx]))

        # Update ACI daily using day-level miscoverage signal
        aci.update(float(np.mean(day_a_hits)) >= (1.0 - alpha))

    return ShockComparisonResult(
        shock_date=shock_date,
        shocked_issuer=shocked_issuer,
        rate_shock_bps=100.0,
        credit_jump_bps=400.0,
        pre_shock_static_cov=float(np.mean(pre_static)) if pre_static else 0.0,
        post_shock_static_cov=float(np.mean(post_static)) if post_static else 0.0,
        post_shock_aci_cov=float(np.mean(post_aci)) if post_aci else 0.0,
        credit_jump_issuer_cov_aci=float(np.mean(jump_issuer_aci)) if jump_issuer_aci else 0.0,
        daily_dates=tuple(eval_dates),
        daily_static_cov=tuple(daily_static),
        daily_aci_cov=tuple(daily_aci),
    )
