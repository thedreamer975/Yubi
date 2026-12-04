"""Invariant test for bit-for-bit determinism of synthetic market generation (D-3)."""

from __future__ import annotations

from datetime import date

from spreadconformal.data.synthetic import ShockSpec, generate_synthetic


def test_synthetic_generator_is_bitwise_deterministic() -> None:
    """Same seed produces identical bonds, trades, curves, and ground-truth spreads."""
    shock = ShockSpec(
        shock_date=date(2025, 2, 15),
        rate_shock_bps=100.0,
        credit_jump_bps=350.0,
        shocked_issuer="SYNTH_ISSUER_00",
    )
    ds1 = generate_synthetic(n_bonds=12, n_days=40, seed=1337, shocks=shock)
    ds2 = generate_synthetic(n_bonds=12, n_days=40, seed=1337, shocks=shock)

    assert ds1.snapshot == ds2.snapshot
    assert ds1.true_spreads == ds2.true_spreads
    assert ds1.true_ytms == ds2.true_ytms
    assert ds1.liquidity_scores == ds2.liquidity_scores
    assert ds1.true_curves == ds2.true_curves

    ds3 = generate_synthetic(n_bonds=12, n_days=40, seed=999, shocks=shock)
    assert ds1.true_spreads != ds3.true_spreads
