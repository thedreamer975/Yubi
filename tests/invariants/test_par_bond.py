"""Invariant test for par-bond pricing on coupon dates (P-5)."""

from __future__ import annotations

from datetime import date

import pytest

from spreadconformal.pricing.bond import Bond, clean_price, dirty_price


@pytest.mark.parametrize("freq", [1, 2, 4, 12])
@pytest.mark.parametrize("daycount", ["ACT/365F", "ACT/360", "30/360", "30E/360", "ACT/ACT"])
@pytest.mark.parametrize("rate", [4.5, 8.75, 11.2])
def test_par_bond_prices_at_hundred_on_coupon_date(freq: int, daycount: str, rate: float) -> None:
    """When coupon == yield and settle is a coupon date, clean and dirty price equal 100."""
    bond = Bond(
        isin="INE000P00005",
        issuer="PAR_ISSUER",
        rating="AAA",
        sector="Banking",
        coupon=rate,
        frequency=freq,
        daycount=daycount,
        issue_date=date(2023, 1, 15),
        maturity_date=date(2028, 1, 15),
        face=100.0,
    )
    settle = date(2025, 1, 15)  # exact coupon date for all frequencies 1, 2, 4, 12
    assert dirty_price(bond, settle, rate) == pytest.approx(100.0, abs=1e-10)
    assert clean_price(bond, settle, rate) == pytest.approx(100.0, abs=1e-10)
