"""Invariant test for Mondrian segment-conditional coverage (M-4)."""

from __future__ import annotations

import numpy as np

from spreadconformal.conformal.mondrian import MondrianCQR


def test_mondrian_segment_coverage_holds_for_each_large_segment() -> None:
    """Every segment with calibration n >= n_min achieves coverage near nominal 1 - alpha."""
    rng = np.random.default_rng(707)
    alpha = 0.10
    n_min = 30
    segment_scales = {
        "AAA_AA|LIQ_HIGH": 4.0,
        "AAA_AA|LIQ_LOW": 16.0,
        "A|LIQ_MED": 10.0,
        "BBB_HY|LIQ_LOW": 32.0,
    }

    cal_segs: list[str] = []
    cal_lo: list[float] = []
    cal_hi: list[float] = []
    cal_y: list[float] = []

    test_segs: list[str] = []
    test_lo: list[float] = []
    test_hi: list[float] = []
    test_y: list[float] = []

    for seg, scale in segment_scales.items():
        n_cal = 250
        n_tst = 400
        # Deliberately constant uncalibrated base width so Mondrian must adapt per segment
        noise_cal = scale * rng.standard_t(df=4, size=n_cal)
        noise_tst = scale * rng.standard_t(df=4, size=n_tst)
        cal_segs.extend([seg] * n_cal)
        cal_lo.extend([-5.0] * n_cal)
        cal_hi.extend([5.0] * n_cal)
        cal_y.extend((100.0 + noise_cal - 100.0).tolist())

        test_segs.extend([seg] * n_tst)
        test_lo.extend([-5.0] * n_tst)
        test_hi.extend([5.0] * n_tst)
        test_y.extend((100.0 + noise_tst - 100.0).tolist())

    calibrator = MondrianCQR().fit(
        cal_segs,
        np.asarray(cal_lo, dtype=np.float64),
        np.asarray(cal_hi, dtype=np.float64),
        np.asarray(cal_y, dtype=np.float64),
        alpha=alpha,
        n_min=n_min,
    )

    lo, hi, used_segs, _ = calibrator.interval_batch(
        test_segs,
        np.asarray(test_lo, dtype=np.float64),
        np.asarray(test_hi, dtype=np.float64),
    )
    test_y_arr = np.asarray(test_y, dtype=np.float64)
    test_segs_arr = np.asarray(test_segs)

    for seg in segment_scales:
        mask = test_segs_arr == seg
        assert all(u == seg for u, m in zip(used_segs, mask, strict=True) if m)
        seg_cov = float(np.mean((test_y_arr[mask] >= lo[mask]) & (test_y_arr[mask] <= hi[mask])))
        assert abs(seg_cov - (1.0 - alpha)) <= 0.045
