"""Invariant test for deterministic end-to-end ValuationEngine outputs (M-6)."""

from __future__ import annotations

from datetime import date, timedelta

from spreadconformal.config import Settings
from spreadconformal.data.synthetic import generate_synthetic
from spreadconformal.engine.valuation import ValuationEngine


def test_engine_end_to_end_is_deterministic_and_safe() -> None:
    """Same snapshot, config, and seed produce identical Valuation lists."""
    start = date(2025, 1, 1)
    ds = generate_synthetic(n_bonds=24, n_days=80, seed=1337, start_date=start)
    cfg = Settings(_env_file=None, n_min_segment=20, seed=1337)
    asof = start + timedelta(days=75)
    isins = sorted(ds.snapshot.bonds.keys())[:8]

    eng1 = ValuationEngine.fit(
        ds.snapshot, cfg, seed=1337, asof=asof, curves_by_date=ds.true_curves
    )
    eng2 = ValuationEngine.fit(
        ds.snapshot, cfg, seed=1337, asof=asof, curves_by_date=ds.true_curves
    )

    vals1 = eng1.value(isins, asof)
    vals2 = eng2.value(isins, asof)
    assert vals1 == vals2
    assert any(v.status == "OK" for v in vals1)

    for v in vals1:
        if v.status == "OK":
            assert v.price_lo is not None and v.price_point is not None and v.price_hi is not None
            assert v.yield_lo is not None and v.yield_point is not None and v.yield_hi is not None
            assert v.price_lo <= v.price_point <= v.price_hi
            assert v.yield_lo <= v.yield_point <= v.yield_hi
            assert v.confidence_tier in {"HIGH", "MEDIUM", "LOW"}
        else:
            assert v.confidence_tier == "ABSTAIN"
            assert v.abstain_reason is not None

    # Unknown or garbage ISIN returns ABSTAIN without crashing
    unknown_res = eng1.value(["NONEXISTENT_ISIN"], asof)
    assert len(unknown_res) == 1
    assert unknown_res[0].status == "ABSTAIN"
    assert unknown_res[0].abstain_reason == "INVALID_INPUT"
