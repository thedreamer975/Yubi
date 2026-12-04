"""Unit tests for day-count conventions (P-7)."""

from __future__ import annotations

from datetime import date

import pytest

from spreadconformal.errors import PricingError
from spreadconformal.pricing.daycount import year_fraction


def test_act_365f_and_act_360() -> None:
    """ACT/365F and ACT/360 count exact calendar days including leap days."""
    d1 = date(2024, 1, 1)
    d2 = date(2024, 7, 1)  # 2024 is leap year: 31+29+31+30+31+30 = 182 days
    assert year_fraction(d1, d2, "ACT/365F") == pytest.approx(182.0 / 365.0, abs=1e-12)
    assert year_fraction(d1, d2, "ACT/360") == pytest.approx(182.0 / 360.0, abs=1e-12)
    assert year_fraction(date(2025, 1, 1), date(2026, 1, 1), "ACT/365F") == pytest.approx(
        1.0, abs=1e-12
    )
    assert year_fraction(d1, d1, "ACT/365F") == 0.0


def test_thirty_360_us_month_end_and_feb29() -> None:
    """30/360 (US Bond Basis / ISDA 30U/360) handles 31st and Feb-29 month-end rules."""
    # Feb 29 -> Mar 31: Feb EOM rule turns d1=30, then d2=31 -> 30 => 30/360
    assert year_fraction(date(2024, 2, 29), date(2024, 3, 31), "30/360") == pytest.approx(
        30.0 / 360.0, abs=1e-12
    )
    # Feb 28 (non-leap EOM) -> Feb 29 (leap EOM): both EOM => exact 1.0 year
    assert year_fraction(date(2023, 2, 28), date(2024, 2, 29), "30/360") == pytest.approx(
        1.0, abs=1e-12
    )
    # Jan 31 -> Mar 31: d1=30, d2=30 => 60/360
    assert year_fraction(date(2024, 1, 31), date(2024, 3, 31), "30/360") == pytest.approx(
        60.0 / 360.0, abs=1e-12
    )
    # Jan 29 -> Mar 31: d1=29 (< 30), so d2 stays 31 => (60 + 2)/360
    assert year_fraction(date(2024, 1, 29), date(2024, 3, 31), "30/360") == pytest.approx(
        62.0 / 360.0, abs=1e-12
    )


def test_thirty_e_360_eurobond() -> None:
    """30E/360 unconditionally clamps day 31 to 30 for both dates."""
    assert year_fraction(date(2024, 1, 29), date(2024, 3, 31), "30E/360") == pytest.approx(
        61.0 / 360.0, abs=1e-12
    )
    assert year_fraction(date(2024, 1, 31), date(2024, 3, 31), "30E/360") == pytest.approx(
        60.0 / 360.0, abs=1e-12
    )


def test_act_act_icma() -> None:
    """ACT/ACT (ICMA) uses reference period days scaled by coupon frequency."""
    ref_start = date(2024, 1, 15)
    ref_end = date(2024, 7, 15)  # 182 days
    assert year_fraction(
        ref_start,
        date(2024, 4, 15),
        "ACT/ACT",
        ref_start=ref_start,
        ref_end=ref_end,
        freq=2,
    ) == pytest.approx(91.0 / (2.0 * 182.0), abs=1e-12)
    assert year_fraction(
        ref_start,
        ref_end,
        "ACT/ACT",
        ref_start=ref_start,
        ref_end=ref_end,
        freq=2,
    ) == pytest.approx(0.5, abs=1e-12)


def test_act_act_icma_multi_period() -> None:
    """ACT/ACT (ICMA) steps notional reference periods when d1..d2 spans multiple periods."""
    ref_start = date(2024, 1, 15)
    ref_end = date(2024, 7, 15)
    # 2023-07-15 -> 2025-01-15 spans 3 exact semi-annual ICMA periods = 1.5 years
    assert year_fraction(
        date(2023, 7, 15),
        date(2025, 1, 15),
        "ACT/ACT",
        ref_start=ref_start,
        ref_end=ref_end,
        freq=2,
    ) == pytest.approx(1.5, abs=1e-12)


def test_daycount_validation_errors() -> None:
    """Unknown conventions, inverted dates, or bad ICMA refs raise PricingError."""
    with pytest.raises(PricingError):
        year_fraction(date(2024, 5, 1), date(2024, 1, 1), "ACT/365F")
    with pytest.raises(PricingError):
        year_fraction(date(2024, 1, 1), date(2024, 6, 1), "BAD/CONV")
    with pytest.raises(PricingError):
        year_fraction(date(2024, 1, 1), date(2024, 6, 1), "ACT/ACT")
    with pytest.raises(PricingError):
        year_fraction(
            date(2024, 1, 1),
            date(2024, 6, 1),
            "ACT/ACT",
            ref_start=date(2024, 1, 1),
            ref_end=date(2024, 7, 1),
            freq=3,
        )
    with pytest.raises(PricingError):
        year_fraction(
            date(2024, 1, 1),
            date(2024, 6, 1),
            "ACT/ACT",
            ref_start=date(2024, 7, 1),
            ref_end=date(2024, 1, 1),
            freq=2,
        )
