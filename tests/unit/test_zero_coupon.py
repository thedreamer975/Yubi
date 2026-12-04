"""Unit tests for zero-coupon bond pricing (P-4)."""

from __future__ import annotations

from datetime import date

import pytest

from spreadconformal.pricing.bond import Bond, accrued_interest, clean_price, dirty_price
from spreadconformal.pricing.daycount import year_fraction


@pytest.mark.parametrize("ytm", [-1.5, 0.0, 5.25, 12.0])
@pytest.mark.parametrize("daycount", ["ACT/365F", "ACT/360", "30/360"])
def test_zero_coupon_matches_closed_form(ytm: float, daycount: str) -> None:
    """Zero-coupon price matches 100 * (1 + y/f)^(-f * tau) with f=1 and zero accrued."""
    bond = Bond(
        isin="INE000Z00001",
        issuer="ZCB_ISSUER",
        rating="AAA",
        sector="Sovereign",
        coupon=0.0,
        frequency=0,
        daycount=daycount,
        issue_date=date(2023, 1, 1),
        maturity_date=date(2028, 7, 1),
        face=100.0,
    )
    settle = date(2025, 4, 15)
    tau = year_fraction(settle, bond.maturity_date, daycount)
    expected = 100.0 * (1.0 + ytm / 100.0) ** (-tau)

    assert accrued_interest(bond, settle) == 0.0
    assert dirty_price(bond, settle, ytm) == pytest.approx(expected, abs=1e-10)
    assert clean_price(bond, settle, ytm) == pytest.approx(expected, abs=1e-10)
