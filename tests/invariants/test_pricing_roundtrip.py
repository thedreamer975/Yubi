"""Property-based invariant test for price <-> yield round-trip (P-1)."""

from __future__ import annotations

from datetime import date, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from spreadconformal.pricing.bond import Bond, clean_price
from spreadconformal.pricing.solver import yield_from_price


@settings(max_examples=80, deadline=None)
@given(
    coupon=st.floats(min_value=0.0, max_value=18.0, allow_nan=False, allow_infinity=False),
    freq=st.sampled_from([0, 1, 2, 4, 12]),
    daycount=st.sampled_from(["ACT/365F", "ACT/360", "30/360", "30E/360", "ACT/ACT"]),
    tenor_years=st.integers(min_value=1, max_value=20),
    settle_offset_days=st.integers(min_value=0, max_value=300),
    ytm=st.floats(min_value=-2.0, max_value=25.0, allow_nan=False, allow_infinity=False),
)
def test_price_yield_roundtrip_property(
    coupon: float,
    freq: int,
    daycount: str,
    tenor_years: int,
    settle_offset_days: int,
    ytm: float,
) -> None:
    """yield_from_price(clean_price(y)) recovers y within 1e-8 across valid bonds."""
    effective_coupon = 0.0 if freq == 0 else coupon
    issue = date(2022, 1, 15)
    maturity = date(2022 + tenor_years, 1, 15)
    settle = min(issue + timedelta(days=settle_offset_days), maturity - timedelta(days=1))

    bond = Bond(
        isin="INE000P00001",
        issuer="PROP_ISSUER",
        rating="AA",
        sector="NBFC",
        coupon=effective_coupon,
        frequency=freq,
        daycount=daycount,
        issue_date=issue,
        maturity_date=maturity,
        face=100.0,
    )
    px = clean_price(bond, settle, ytm)
    if px <= 0.0:
        return
    recovered = yield_from_price(bond, settle, px)
    assert abs(recovered - ytm) < 1e-8
