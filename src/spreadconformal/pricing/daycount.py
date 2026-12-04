"""Deterministic day-count convention arithmetic."""

from __future__ import annotations

import calendar
from datetime import date

from spreadconformal.errors import PricingError

SUPPORTED_CONVENTIONS: frozenset[str] = frozenset(
    {"ACT/365F", "ACT/360", "30/360", "30E/360", "ACT/ACT"}
)
VALID_ICMA_FREQS: frozenset[int] = frozenset({1, 2, 4, 12})


def _is_last_day_of_feb(d: date) -> bool:
    return d.month == 2 and d.day == calendar.monthrange(d.year, 2)[1]


def add_months(anchor: date, months: int, *, preserve_eom: bool) -> date:
    """Shift `anchor` by `months` calendar months, clamping or preserving month-end."""
    total_months = (anchor.year * 12 + (anchor.month - 1)) + months
    year, zero_month = divmod(total_months, 12)
    month = zero_month + 1
    last_day = calendar.monthrange(year, month)[1]
    day = last_day if preserve_eom else min(anchor.day, last_day)
    return date(year, month, day)


def _thirty_360_us(d1: date, d2: date) -> float:
    """ISDA 30U/360 (US bond basis) with end-of-February rule."""
    day1 = d1.day
    day2 = d2.day
    if _is_last_day_of_feb(d1) and _is_last_day_of_feb(d2):
        day2 = 30
    if _is_last_day_of_feb(d1):
        day1 = 30
    if day2 == 31 and day1 >= 30:
        day2 = 30
    if day1 == 31:
        day1 = 30
    days = (d2.year - d1.year) * 360 + (d2.month - d1.month) * 30 + (day2 - day1)
    return float(days) / 360.0


def _thirty_e_360(d1: date, d2: date) -> float:
    """ISDA 30E/360 (Eurobond basis)."""
    day1 = 30 if d1.day == 31 else d1.day
    day2 = 30 if d2.day == 31 else d2.day
    days = (d2.year - d1.year) * 360 + (d2.month - d1.month) * 30 + (day2 - day1)
    return float(days) / 360.0


def _act_act_icma(
    d1: date,
    d2: date,
    ref_start: date | None,
    ref_end: date | None,
    freq: int | None,
) -> float:
    """ACT/ACT (ICMA) across one or more notional coupon reference periods."""
    if ref_start is None or ref_end is None or freq is None:
        raise PricingError("ACT/ACT (ICMA) requires ref_start, ref_end, and freq.")
    if freq not in VALID_ICMA_FREQS:
        raise PricingError(
            f"Unsupported ICMA frequency {freq}; expected one of {VALID_ICMA_FREQS}."
        )
    if ref_end <= ref_start:
        raise PricingError("ACT/ACT reference period must satisfy ref_end > ref_start.")

    if d1 >= ref_start and d2 <= ref_end:
        return float((d2 - d1).days) / float(freq * (ref_end - ref_start).days)

    # Step notional regular periods of (12 // freq) months to span [d1, d2].
    step_months = 12 // freq
    preserve_eom = ref_end.day == calendar.monthrange(ref_end.year, ref_end.month)[1]
    cur_start, cur_end = ref_start, ref_end
    while cur_start > d1:
        cur_end = cur_start
        cur_start = add_months(cur_start, -step_months, preserve_eom=preserve_eom)

    total = 0.0
    while cur_start < d2:
        overlap_start = max(d1, cur_start)
        overlap_end = min(d2, cur_end)
        if overlap_end > overlap_start:
            period_days = (cur_end - cur_start).days
            total += float((overlap_end - overlap_start).days) / float(freq * period_days)
        cur_start = cur_end
        cur_end = add_months(cur_end, step_months, preserve_eom=preserve_eom)
    return total


def year_fraction(
    d1: date,
    d2: date,
    convention: str,
    *,
    ref_start: date | None = None,
    ref_end: date | None = None,
    freq: int | None = None,
) -> float:
    """Compute year fraction between `d1` and `d2` (`d2 >= d1`) under `convention`.

    Supported conventions: ``ACT/365F``, ``ACT/360``, ``30/360`` (US bond basis),
    ``30E/360``, and ``ACT/ACT`` (ICMA).
    """
    if d2 < d1:
        raise PricingError(f"Invalid date order: d2 ({d2}) < d1 ({d1}).")
    if convention not in SUPPORTED_CONVENTIONS:
        raise PricingError(f"Unsupported day-count convention '{convention}'.")
    if d1 == d2:
        return 0.0

    if convention == "ACT/365F":
        return float((d2 - d1).days) / 365.0
    if convention == "ACT/360":
        return float((d2 - d1).days) / 360.0
    if convention == "30/360":
        return _thirty_360_us(d1, d2)
    if convention == "30E/360":
        return _thirty_e_360(d1, d2)
    return _act_act_icma(d1, d2, ref_start, ref_end, freq)
