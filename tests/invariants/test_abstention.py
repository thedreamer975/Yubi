"""Invariant tests for abstention rules, OOD support detection, and confidence tiers (M-7)."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from spreadconformal.config import Settings
from spreadconformal.conformal.abstain import check_support, decide_abstain, fit_support


def _cfg() -> Settings:
    return Settings(_env_file=None)


def test_abstention_reason_codes_and_adversarial_cases() -> None:
    """Every abstention rule triggers deterministically without crashing or returning NaN."""
    cfg = _cfg()
    base_feats = {"has_prior_trade": 1.0, "comp_count": 4.0, "tenor_years": 5.0}

    # Adversarial #1: zero comparables and no prior trades -> NO_COMPARABLES
    d_no_comp = decide_abstain(
        {"has_prior_trade": 0.0, "comp_count": 0.0},
        ess=0.0,
        staleness=360.0,
        support=True,
        width=80.0,
        segment_n=50,
        cfg=cfg,
    )
    assert d_no_comp.abstain is True
    assert d_no_comp.confidence_tier == "ABSTAIN"
    assert d_no_comp.reason == "NO_COMPARABLES"

    # Adversarial #2: last trade 400 days old with weak peers -> STALE_DATA
    d_stale = decide_abstain(
        {"has_prior_trade": 1.0, "comp_count": 1.0},
        ess=1.2,
        staleness=400.0,
        support=True,
        width=90.0,
        segment_n=50,
        cfg=cfg,
    )
    assert d_stale.abstain is True
    assert d_stale.reason == "STALE_DATA"

    # Adversarial #3: 45-year tenor outside training range [1, 15] -> OUT_OF_SUPPORT
    rng = np.random.default_rng(12)
    train_df = pd.DataFrame(
        {
            "tenor_years": rng.uniform(1.0, 15.0, size=100),
            "rating_ord": rng.integers(1, 10, size=100).astype(float),
            "liquidity_score": rng.uniform(0.1, 0.9, size=100),
        }
    )
    bounds = fit_support(train_df)
    in_row = {"tenor_years": 6.0, "rating_ord": 3.0, "liquidity_score": 0.5}
    ood_row = {"tenor_years": 45.0, "rating_ord": 3.0, "liquidity_score": 0.5}
    assert check_support(in_row, bounds).in_support is True
    ood_status = check_support(ood_row, bounds)
    assert ood_status.in_support is False
    assert "tenor_years" in ood_status.out_of_support_features

    d_ood = decide_abstain(
        base_feats,
        ess=5.0,
        staleness=10.0,
        support=ood_status,
        width=80.0,
        segment_n=50,
        cfg=cfg,
    )
    assert d_ood.abstain is True
    assert d_ood.reason == "OUT_OF_SUPPORT"

    # Adversarial #8: tiny calibration set / +inf width -> CALIB_SEGMENT_TOO_SMALL
    d_small = decide_abstain(
        base_feats,
        ess=5.0,
        staleness=10.0,
        support=True,
        width=math.inf,
        segment_n=5,
        cfg=cfg,
    )
    assert d_small.abstain is True
    assert d_small.reason == "CALIB_SEGMENT_TOO_SMALL"

    # Low ESS without recent own trade -> LOW_ESS
    d_ess = decide_abstain(
        {"has_prior_trade": 1.0, "comp_count": 2.0},
        ess=0.8,
        staleness=60.0,
        support=True,
        width=80.0,
        segment_n=50,
        cfg=cfg,
    )
    assert d_ess.abstain is True
    assert d_ess.reason == "LOW_ESS"

    # Interval too wide -> INTERVAL_TOO_WIDE
    d_wide = decide_abstain(
        base_feats,
        ess=5.0,
        staleness=5.0,
        support=True,
        width=650.0,
        segment_n=50,
        cfg=cfg,
    )
    assert d_wide.abstain is True
    assert d_wide.reason == "INTERVAL_TOO_WIDE"

    # Garbage / NaN input -> INVALID_INPUT (never NaN, never crashes)
    d_nan = decide_abstain(
        {"has_prior_trade": float("nan"), "comp_count": 3.0},
        ess=float("nan"),
        staleness=-5.0,
        support=True,
        width=80.0,
        segment_n=50,
        cfg=cfg,
    )
    assert d_nan.abstain is True
    assert d_nan.reason == "INVALID_INPUT"


def test_confidence_tiers_high_medium_low() -> None:
    """Answered valuations map cleanly to HIGH, MEDIUM, and LOW confidence tiers."""
    cfg = _cfg()
    feats = {"has_prior_trade": 1.0, "comp_count": 6.0}

    high = decide_abstain(
        feats,
        ess=5.0,
        staleness=2.0,
        support=True,
        width=40.0,
        segment_n=100,
        cfg=cfg,
        segment_median_width=45.0,
        liquidity_tier="LIQ_HIGH",
    )
    assert high.abstain is False
    assert high.confidence_tier == "HIGH"
    assert high.reason is None

    medium = decide_abstain(
        feats,
        ess=4.0,
        staleness=15.0,
        support=True,
        width=65.0,
        segment_n=80,
        cfg=cfg,
        segment_median_width=50.0,
        liquidity_tier="LIQ_MED",
    )
    assert medium.abstain is False
    assert medium.confidence_tier == "MEDIUM"

    low = decide_abstain(
        feats,
        ess=3.0,
        staleness=90.0,
        support=True,
        width=160.0,
        segment_n=40,
        cfg=cfg,
        segment_median_width=60.0,
        liquidity_tier="LIQ_LOW",
    )
    assert low.abstain is False
    assert low.confidence_tier == "LOW"
