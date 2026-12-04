"""Unit tests verifying statistical and structural properties of synthetic data (D-4)."""

from __future__ import annotations

from datetime import date

import numpy as np

from spreadconformal.data.synthetic import ShockSpec, generate_synthetic


def test_synthetic_noise_is_heteroscedastic_with_liquidity() -> None:
    """Empirical residual spread variance grows strictly as bond liquidity falls."""
    ds = generate_synthetic(n_bonds=30, n_days=90, seed=42)
    isins = list(ds.snapshot.bonds.keys())

    # Sort bonds by intrinsic liquidity score and compare residual day-to-day spread volatility
    by_liq = sorted(isins, key=lambda k: ds.liquidity_scores[k])
    low_liq = by_liq[:8]
    high_liq = by_liq[-8:]

    def mean_diff_std(group: list[str]) -> float:
        stds: list[float] = []
        dates = sorted(ds.true_curves.keys())
        for isin in group:
            series = np.array([ds.true_spreads[(isin, d)] for d in dates], dtype=np.float64)
            stds.append(float(np.std(np.diff(series))))
        return float(np.mean(stds))

    assert mean_diff_std(low_liq) > mean_diff_std(high_liq) * 1.3

    # High-liquidity bonds should also generate significantly more observed trades
    counts = {isin: 0 for isin in isins}
    for tr in ds.snapshot.trades:
        counts[tr.isin] += 1
    avg_low_trades = float(np.mean([counts[i] for i in low_liq]))
    avg_high_trades = float(np.mean([counts[i] for i in high_liq]))
    assert avg_high_trades > avg_low_trades * 2.0


def test_synthetic_shocks_apply_after_shock_date() -> None:
    """Rate shock shifts curve yields and credit jump widens shocked issuer spread."""
    shock_dt = date(2025, 2, 1)
    base = generate_synthetic(n_bonds=8, n_days=50, seed=7, start_date=date(2025, 1, 1))
    shocked_issuer = base.snapshot.bonds[sorted(base.snapshot.bonds)[0]].issuer
    shocked = generate_synthetic(
        n_bonds=8,
        n_days=50,
        seed=7,
        start_date=date(2025, 1, 1),
        shocks=ShockSpec(
            shock_date=shock_dt,
            rate_shock_bps=100.0,
            credit_jump_bps=400.0,
            shocked_issuer=shocked_issuer,
        ),
    )

    pre_day = date(2025, 1, 20)
    post_day = date(2025, 2, 10)
    assert shocked.true_curves[pre_day].yield_at(5.0) == base.true_curves[pre_day].yield_at(5.0)
    assert (
        shocked.true_curves[post_day].yield_at(5.0) - base.true_curves[post_day].yield_at(5.0)
    ) > 0.99

    target_isin = sorted(base.snapshot.bonds)[0]
    assert (
        shocked.true_spreads[(target_isin, post_day)] - base.true_spreads[(target_isin, post_day)]
    ) > 399.0
