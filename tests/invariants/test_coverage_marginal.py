"""Invariant test for held-out time-ordered marginal coverage within +-3 pp (M-3)."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pandas as pd

from spreadconformal.conformal.cqr import apply_cqr, cqr_correction
from spreadconformal.data.synthetic import generate_synthetic
from spreadconformal.features.build import build_features
from spreadconformal.models.quantile_gbm import SpreadQuantileModel


def _collect_block(
    start_offset: int,
    end_offset: int,
    *,
    ds_start: date,
    isins: list[str],
    snap: object,
    curves: dict[date, object],
    true_spreads: dict[tuple[str, date], float],
) -> tuple[pd.DataFrame, np.ndarray]:
    frames: list[pd.DataFrame] = []
    targets: list[float] = []
    for offset in range(start_offset, end_offset, 2):
        asof = ds_start + timedelta(days=offset)
        frame = build_features(snap, asof, isins, curves_by_date=curves)  # type: ignore[arg-type]
        frames.append(frame.X)
        targets.extend(true_spreads[(isin, asof)] for isin in isins)
    return pd.concat(frames, ignore_index=True), np.array(targets, dtype=np.float64)


def test_held_out_time_ordered_marginal_coverage_within_3pp() -> None:
    """Time-ordered train -> calibrate -> test CQR achieves coverage within 90% +- 3 pp."""
    start = date(2025, 1, 1)
    ds = generate_synthetic(n_bonds=30, n_days=100, seed=1337, start_date=start)
    isins = sorted(ds.snapshot.bonds.keys())

    x_train, y_train = _collect_block(
        15,
        55,
        ds_start=start,
        isins=isins,
        snap=ds.snapshot,
        curves=ds.true_curves,  # type: ignore[arg-type]
        true_spreads=ds.true_spreads,
    )
    x_cal, y_cal = _collect_block(
        56,
        78,
        ds_start=start,
        isins=isins,
        snap=ds.snapshot,
        curves=ds.true_curves,  # type: ignore[arg-type]
        true_spreads=ds.true_spreads,
    )
    x_test, y_test = _collect_block(
        79,
        99,
        ds_start=start,
        isins=isins,
        snap=ds.snapshot,
        curves=ds.true_curves,  # type: ignore[arg-type]
        true_spreads=ds.true_spreads,
    )

    alpha = 0.10
    model = SpreadQuantileModel(n_estimators=120).fit(
        x_train, y_train, alphas=(alpha / 2.0, 0.5, 1.0 - alpha / 2.0), seed=1337
    )
    cal_preds = model.predict(x_cal)
    q_corr = cqr_correction(cal_preds.q_lo, cal_preds.q_hi, y_cal, alpha)

    test_preds = model.predict(x_test)
    lo, hi = apply_cqr(test_preds.q_lo, test_preds.q_hi, q_corr, q_med=test_preds.q_med)
    coverage = float(np.mean((y_test >= lo) & (y_test <= hi)))

    assert abs(coverage - (1.0 - alpha)) <= 0.03
