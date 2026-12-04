"""Invariant test for strict monotonicity of bond price in yield (P-2)."""

from __future__ import annotations

from datetime import date

import pytest

from spreadconformal.pricing.bond import Bond, clean_price, dirty_price


@pytest.mark.parametrize("freq", [0, 1, 2, 4, 12])
@pytest.mark.parametrize("daycount", ["ACT/365F", "30/360", "ACT/ACT"])
def test_price_strictly_decreasing_in_yield(freq: int, daycount: str) -> None:
    """Both clean and dirty prices strictly decrease as yield increases."""
    bond = Bond(
        isin="INE000P00002",
        issuer="MONO_ISSUER",
        rating="AAA",
        sector="PSU",
        coupon=0.0 if freq == 0 else 8.0,
        frequency=freq,
        daycount=daycount,
        issue_date=date(2022, 3, 15),
        maturity_date=date(2030, 3, 15),
        face=100.0,
    )
    settle = date(2025, 5, 20)
    yields = [-2.0, 0.0, 3.5, 7.0, 10.5, 18.0]
    dirty_prices = [dirty_price(bond, settle, y) for y in yields]
    clean_prices = [clean_price(bond, settle, y) for y in yields]

    assert all(dirty_prices[i] > dirty_prices[i + 1] for i in range(len(yields) - 1))
    assert all(clean_prices[i] > clean_prices[i + 1] for i in range(len(yields) - 1))
