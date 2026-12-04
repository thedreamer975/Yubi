"""Unit tests for pricing error handling and solver edge cases."""

from __future__ import annotations

from datetime import date

import pytest

from spreadconformal.errors import PricingError
from spreadconformal.pricing.bond import Bond, clean_price, dirty_price
from spreadconformal.pricing.solver import yield_from_price


def _sample_bond() -> Bond:
    return Bond(
        isin="INE009A01011",
        issuer="EDGECORP",
        rating="A",
        sector="Metals",
        coupon=8.5,
        frequency=2,
        daycount="ACT/365F",
        issue_date=date(2022, 1, 15),
        maturity_date=date(2027, 1, 15),
        face=100.0,
    )


def test_settle_on_or_after_maturity_raises() -> None:
    """Pricing on or after maturity or before issue raises PricingError."""
    bond = _sample_bond()
    with pytest.raises(PricingError):
        clean_price(bond, date(2027, 1, 15), 8.0)
    with pytest.raises(PricingError):
        dirty_price(bond, date(2027, 2, 1), 8.0)
    with pytest.raises(PricingError):
        clean_price(bond, date(2021, 12, 31), 8.0)


def test_settle_after_last_coupon_one_period_left() -> None:
    """Bond with only final cashflow remaining prices and inverts cleanly."""
    bond = _sample_bond()
    settle = date(2026, 9, 15)  # after 2026-07-15 coupon, before 2027-01-15 maturity
    px = clean_price(bond, settle, 7.5)
    ytm = yield_from_price(bond, settle, px)
    assert ytm == pytest.approx(7.5, abs=1e-10)


def test_negative_and_zero_yield_roundtrip() -> None:
    """Solver handles zero and negative yields as long as 1 + y/f > 0."""
    bond = _sample_bond()
    settle = date(2024, 3, 1)
    for target_y in [0.0, -2.5]:
        px = clean_price(bond, settle, target_y)
        assert yield_from_price(bond, settle, px) == pytest.approx(target_y, abs=1e-9)


def test_solver_fails_loudly_on_unbracketable_or_nonfinite_price() -> None:
    """Impossible prices (non-positive, NaN, inf) raise PricingError loudly."""
    bond = _sample_bond()
    settle = date(2024, 3, 1)
    with pytest.raises(PricingError):
        yield_from_price(bond, settle, -5.0)
    with pytest.raises(PricingError):
        yield_from_price(bond, settle, 0.0)
    with pytest.raises(PricingError):
        yield_from_price(bond, settle, float("nan"))
    with pytest.raises(PricingError):
        yield_from_price(bond, settle, float("inf"))
    with pytest.raises(PricingError):
        dirty_price(bond, settle, -250.0)  # 1 + (-2.5 / 2) <= 0


def test_solver_extreme_yield_brackets_and_stub_pricing() -> None:
    """Solver handles deep negative and very high yields plus short first stub bonds."""
    bond = _sample_bond()
    settle = date(2024, 3, 1)
    for target_y in [-35.0, 45.0]:
        px = clean_price(bond, settle, target_y)
        assert yield_from_price(bond, settle, px) == pytest.approx(target_y, abs=1e-8)

    stub_bond = Bond(
        isin="INE009A01099",
        issuer="STUBCORP",
        rating="AA",
        sector="Infra",
        coupon=9.0,
        frequency=2,
        daycount="ACT/ACT",
        issue_date=date(2024, 5, 15),
        maturity_date=date(2026, 7, 15),
        face=100.0,
    )
    stub_px = clean_price(stub_bond, date(2024, 6, 1), 8.2)
    assert yield_from_price(stub_bond, date(2024, 6, 1), stub_px) == pytest.approx(8.2, abs=1e-9)


@pytest.mark.parametrize(
    "bad_kwargs",
    [
        {"frequency": 3},
        {"daycount": "BAD"},
        {"coupon": -1.0},
        {"coupon": 60.0},
        {"face": 0.0},
        {"maturity_date": date(2021, 1, 1)},
    ],
)
def test_invalid_bond_fields_raise_pricing_error(bad_kwargs: dict[str, object]) -> None:
    """Invalid bond static fields raise PricingError cleanly."""
    base = _sample_bond()
    params: dict[str, object] = {
        "isin": base.isin,
        "issuer": base.issuer,
        "rating": base.rating,
        "sector": base.sector,
        "coupon": base.coupon,
        "frequency": base.frequency,
        "daycount": base.daycount,
        "issue_date": base.issue_date,
        "maturity_date": base.maturity_date,
        "face": base.face,
        **bad_kwargs,
    }
    bad_bond = Bond(**params)  # type: ignore[arg-type]
    with pytest.raises(PricingError):
        clean_price(bad_bond, date(2024, 3, 1), 8.0)
