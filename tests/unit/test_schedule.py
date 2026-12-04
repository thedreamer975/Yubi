"""Unit tests for coupon schedule generation (P-8)."""

from __future__ import annotations

from datetime import date

import pytest

from spreadconformal.errors import PricingError
from spreadconformal.pricing.bond import Bond, cashflows
from spreadconformal.pricing.schedule import generate_schedule


@pytest.mark.parametrize("freq", [1, 2, 4, 12])
def test_schedule_strictly_increasing_and_cashflow_sum(freq: int) -> None:
    """Schedule dates strictly increase, end at maturity, and cashflows sum to coupons*n + face."""
    issue = date(2024, 1, 15)
    maturity = date(2027, 1, 15)
    sched = generate_schedule(issue, maturity, freq)
    assert sched[-1] == maturity
    assert all(sched[i] < sched[i + 1] for i in range(len(sched) - 1))
    assert len(sched) == 3 * freq

    bond = Bond(
        isin="INE001A01012",
        issuer="TESTCORP",
        rating="AA",
        sector="Financials",
        coupon=8.0,
        frequency=freq,
        daycount="ACT/365F",
        issue_date=issue,
        maturity_date=maturity,
        face=100.0,
    )
    cfs = cashflows(bond, issue)
    expected_total = len(sched) * (100.0 * 0.08 / freq) + 100.0
    assert sum(amt for _, amt in cfs) == pytest.approx(expected_total, abs=1e-10)


def test_schedule_month_end_and_feb29() -> None:
    """Month-end schedules preserve EOM across leap and non-leap February dates."""
    sched = generate_schedule(date(2023, 2, 28), date(2025, 2, 28), 2)
    assert sched == [
        date(2023, 8, 31),
        date(2024, 2, 29),
        date(2024, 8, 31),
        date(2025, 2, 28),
    ]


def test_schedule_zero_coupon_and_stub_and_following() -> None:
    """Zero-coupon returns maturity; stub adds short first date; following skips weekends."""
    assert generate_schedule(date(2024, 1, 1), date(2026, 1, 1), 0) == [date(2026, 1, 1)]

    # Stub: 2024-01-10 -> 2025-07-15 semi-annual produces short first coupon on 2024-01-15
    stub_sched = generate_schedule(date(2024, 1, 10), date(2025, 7, 15), 2)
    assert stub_sched == [
        date(2024, 1, 15),
        date(2024, 7, 15),
        date(2025, 1, 15),
        date(2025, 7, 15),
    ]

    # 2026-01-10 is Saturday -> following adjusts to Monday 2026-01-12
    adj_sat = generate_schedule(date(2025, 1, 10), date(2026, 1, 10), 1, adjust="following")
    assert adj_sat == [date(2026, 1, 12)]
    # 2026-01-11 is Sunday -> following adjusts to Monday 2026-01-12
    adj_sun = generate_schedule(date(2025, 1, 11), date(2026, 1, 11), 1, adjust="following")
    assert adj_sun == [date(2026, 1, 12)]


def test_schedule_invalid_inputs() -> None:
    """Invalid frequency, inverted dates, or unknown adjustment raise PricingError."""
    with pytest.raises(PricingError):
        generate_schedule(date(2025, 1, 1), date(2025, 1, 1), 2)
    with pytest.raises(PricingError):
        generate_schedule(date(2024, 1, 1), date(2026, 1, 1), 3)
    with pytest.raises(PricingError):
        generate_schedule(date(2024, 1, 1), date(2026, 1, 1), 2, adjust="modified_following")
