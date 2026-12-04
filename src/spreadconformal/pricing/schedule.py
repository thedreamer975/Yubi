"""Coupon schedule generation backward from maturity."""

from __future__ import annotations

import calendar
from datetime import date, timedelta

from spreadconformal.errors import PricingError
from spreadconformal.pricing.daycount import add_months

VALID_FREQUENCIES: frozenset[int] = frozenset({0, 1, 2, 4, 12})
VALID_ADJUSTMENTS: frozenset[str] = frozenset({"none", "following"})


def _adjust_date(d: date, adjust: str) -> date:
    if adjust == "none":
        return d
    # Saturday (5) -> +2 days to Monday; Sunday (6) -> +1 day to Monday.
    wd = d.weekday()
    if wd == 5:
        return d + timedelta(days=2)
    if wd == 6:
        return d + timedelta(days=1)
    return d


def generate_schedule_with_anchor(
    issue: date,
    maturity: date,
    freq: int,
    *,
    adjust: str = "none",
) -> tuple[date, list[date]]:
    """Generate coupon payment dates and the notional accrual anchor <= `issue`.

    Steps backward from `maturity` in `12 // freq` month increments, preserving
    end-of-month alignment when `maturity` falls on a month's final day.
    """
    if maturity <= issue:
        raise PricingError(f"Maturity ({maturity}) must be strictly after issue ({issue}).")
    if freq not in VALID_FREQUENCIES:
        raise PricingError(f"Unsupported coupon frequency {freq}; expected one of 0,1,2,4,12.")
    if adjust not in VALID_ADJUSTMENTS:
        raise PricingError(f"Unsupported business-day adjustment '{adjust}'.")

    if freq == 0:
        return issue, [_adjust_date(maturity, adjust)]

    step_months = 12 // freq
    preserve_eom = maturity.day == calendar.monthrange(maturity.year, maturity.month)[1]

    unadjusted: list[date] = []
    k = 0
    while True:
        candidate = add_months(maturity, -k * step_months, preserve_eom=preserve_eom)
        if candidate <= issue:
            notional_start = candidate
            break
        unadjusted.append(candidate)
        k += 1

    unadjusted.reverse()
    adjusted = [_adjust_date(d, adjust) for d in unadjusted]
    return notional_start, adjusted


def generate_schedule(
    issue: date,
    maturity: date,
    freq: int,
    *,
    adjust: str = "none",
) -> list[date]:
    """Generate strictly increasing coupon payment dates ending at `maturity`."""
    _, dates = generate_schedule_with_anchor(issue, maturity, freq, adjust=adjust)
    return dates
