"""Invariant test verifying interval widths increase as liquidity falls (M-5)."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from spreadconformal.conformal.mondrian import MondrianCQR, make_segment_key
from spreadconformal.data.synthetic import generate_synthetic
from spreadconformal.features.build import build_features
from spreadconformal.models.quantile_gbm import SpreadQuantileModel


def test_intervals_widen_as_liquidity_falls() -> None:
    """On a stress grid varying only liquidity features/tiers, width widens as liquidity falls."""
    start = date(2025, 1, 1)
    ds = generate_synthetic(n_bonds=50, n_days=120, seed=1337, start_date=start)
    isins = sorted(ds.snapshot.bonds.keys())

    train_frames: list[pd.DataFrame] = []
    train_y: list[float] = []
    for offset in range(15, 65, 2):
        asof = start + timedelta(days=offset)
        fr = build_features(ds.snapshot, asof, isins, curves_by_date=ds.true_curves)
        train_frames.append(fr.X)
        train_y.extend(ds.true_spreads[(i, asof)] for i in isins)

    cal_frames: list[pd.DataFrame] = []
    cal_y: list[float] = []
    cal_segs: list[str] = []
    for offset in range(66, 116, 2):
        asof = start + timedelta(days=offset)
        fr = build_features(ds.snapshot, asof, isins, curves_by_date=ds.true_curves)
        cal_frames.append(fr.X)
        cal_y.extend(ds.true_spreads[(i, asof)] for i in isins)
        cal_segs.extend(
            make_segment_key(fr.rating_buckets[i], fr.liquidity_tiers[i]) for i in isins
        )

    x_train = pd.concat(train_frames, ignore_index=True)
    y_train = np.asarray(train_y, dtype=np.float64)
    x_cal = pd.concat(cal_frames, ignore_index=True)
    y_cal = np.asarray(cal_y, dtype=np.float64)

    model = SpreadQuantileModel(n_estimators=120).fit(x_train, y_train, seed=1337)
    cal_preds = model.predict(x_cal)
    mondrian = MondrianCQR().fit(
        cal_segs, cal_preds.q_lo, cal_preds.q_hi, y_cal, alpha=0.10, n_min=30
    )

    # Hold all non-liquidity features fixed across sample rows and vary ONLY liquidity inputs.
    stress_base = x_cal.iloc[:30].copy().reset_index(drop=True)

    def mean_width_for_liquidity(
        days_since: float, cnt_30: float, cnt_90: float, log_vol: float, liq_score: float, tier: str
    ) -> float:
        df = stress_base.copy()
        df["days_since_last_trade"] = days_since
        df["trade_count_30d"] = cnt_30
        df["trade_count_90d"] = cnt_90
        df["log_volume_90d"] = log_vol
        df["liquidity_score"] = liq_score
        preds = model.predict(df)
        segs = [make_segment_key("A", tier) for _ in range(len(df))]
        lo, hi, _, _ = mondrian.interval_batch(segs, preds.q_lo, preds.q_hi, q_med=preds.q_med)
        return float(np.mean(hi - lo))

    w_high = mean_width_for_liquidity(1.0, 22.0, 65.0, 17.5, 0.90, "LIQ_HIGH")
    w_med = mean_width_for_liquidity(15.0, 4.0, 12.0, 14.0, 0.50, "LIQ_MED")
    w_low = mean_width_for_liquidity(120.0, 0.0, 1.0, 10.0, 0.10, "LIQ_LOW")

    assert w_high < w_med < w_low
