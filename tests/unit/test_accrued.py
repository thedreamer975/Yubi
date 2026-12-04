"""Unit tests for accrued interest and clean/dirty identity (P-6)."""

from __future__ import annotations

from datetime import date

import pytest

from spreadconformal.pricing.bond import Bond, accrued_interest, clean_price, dirty_price


@pytest.mark.parametrize("daycount", ["ACT/365F", "ACT/360", "30/360", "30E/360", "ACT/ACT"])
def test_accrued_bounds_and_dirty_clean_identity(daycount: str) -> None:
    """Accrued is in [0, one coupon], zero on coupon date, and dirty == clean + accrued."""
    bond = Bond(
        isin="INE002A01019",
        issuer="ACCRUEDCORP",
        rating="AA+",
        sector="Power",
        coupon=9.0,
        frequency=2,
        daycount=daycount,
        issue_date=date(2023, 5, 15),
        maturity_date=date(2028, 5, 15),
        face=100.0,
    )
    one_coupon = 100.0 * 0.09 / 2.0

    # On coupon date -> zero accrued
    assert accrued_interest(bond, date(2024, 5, 15)) == 0.0
    # One day before next coupon in a 184-day half-year (May 15 -> Nov 15)
    for settle in [date(2024, 5, 16), date(2024, 8, 15), date(2024, 11, 14)]:
        acc = accrued_interest(bond, settle)
        assert 0.0 <= acc <= one_coupon
        dirty = dirty_price(bond, settle, 8.25)
        clean = clean_price(bond, settle, 8.25)
        assert dirty == pytest.approx(clean + acc, abs=1e-12)


def test_accrued_in_short_stub_period() -> None:
    """Accrued in a short first stub uses issue_date as accrual start, not notional prev date."""
    bond = Bond(
        isin="INE003A01017",
        issuer="STUBCORP",
        rating="A+",
        sector="Infra",
        coupon=10.0,
        frequency=2,
        daycount="ACT/365F",
        issue_date=date(2024, 5, 15),
        maturity_date=date(2026, 7, 15),
        face=100.0,
    )
    # First coupon is 2024-07-15 (61 days from issue). At 2024-06-14 (30 days): ~30/365 * 10.
    acc = accrued_interest(bond, date(2024, 6, 14))
    assert acc == pytest.approx(100.0 * 0.10 * (30.0 / 365.0), abs=1e-10)
