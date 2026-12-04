"""Deterministic fixed-rate bond pricing, accrued interest, and risk Greeks."""

from __future__ import annotations

import calendar
import math
from dataclasses import dataclass
from datetime import date

from spreadconformal.errors import PricingError
from spreadconformal.pricing.daycount import SUPPORTED_CONVENTIONS, add_months, year_fraction
from spreadconformal.pricing.schedule import VALID_FREQUENCIES, generate_schedule_with_anchor


@dataclass(frozen=True)
class Bond:
    """Static specification of a fixed-rate or zero-coupon corporate bond."""

    isin: str
    issuer: str
    rating: str
    sector: str
    coupon: float  # % p.a., e.g. 9.25
    frequency: int  # 0 (zero-coupon), 1, 2, 4, 12
    daycount: str  # "ACT/365F" | "ACT/360" | "30/360" | "30E/360" | "ACT/ACT"
    issue_date: date
    maturity_date: date
    face: float = 100.0


def _validate_bond_and_settle(bond: Bond, settle: date) -> None:
    if bond.frequency not in VALID_FREQUENCIES:
        raise PricingError(f"Invalid frequency {bond.frequency} for bond {bond.isin}.")
    if bond.daycount not in SUPPORTED_CONVENTIONS:
        raise PricingError(f"Unsupported daycount '{bond.daycount}' for bond {bond.isin}.")
    if not math.isfinite(bond.coupon) or bond.coupon < 0.0 or bond.coupon > 50.0:
        raise PricingError(f"Invalid coupon {bond.coupon} for bond {bond.isin}.")
    if not math.isfinite(bond.face) or bond.face <= 0.0:
        raise PricingError(f"Invalid face value {bond.face} for bond {bond.isin}.")
    if bond.maturity_date <= bond.issue_date:
        raise PricingError(f"Bond {bond.isin} has maturity <= issue_date.")
    if settle < bond.issue_date:
        raise PricingError(f"Settle ({settle}) precedes issue_date ({bond.issue_date}).")
    if settle >= bond.maturity_date:
        raise PricingError(f"Settle ({settle}) >= maturity_date ({bond.maturity_date}).")


def _build_full_cashflows(bond: Bond) -> tuple[date, list[tuple[date, float, float]]]:
    """Return (notional_start, [(pay_date, total_cf, coupon_only), ...])."""
    notional_start, sched = generate_schedule_with_anchor(
        bond.issue_date, bond.maturity_date, bond.frequency
    )
    if bond.frequency == 0:
        return notional_start, [(sched[0], float(bond.face), 0.0)]

    reg_coupon = float(bond.face) * (float(bond.coupon) / 100.0) / float(bond.frequency)
    first_dt = sched[0]
    if notional_start < bond.issue_date:
        first_cpn = (
            float(bond.face)
            * (float(bond.coupon) / 100.0)
            * year_fraction(
                bond.issue_date,
                first_dt,
                bond.daycount,
                ref_start=notional_start,
                ref_end=first_dt,
                freq=bond.frequency,
            )
        )
    else:
        first_cpn = reg_coupon

    entries: list[tuple[date, float, float]] = []
    last_idx = len(sched) - 1
    for idx, dt in enumerate(sched):
        cpn = first_cpn if idx == 0 else reg_coupon
        total = cpn + (float(bond.face) if idx == last_idx else 0.0)
        entries.append((dt, total, cpn))
    return notional_start, entries


def _current_period(
    bond: Bond, settle: date, notional_start: date, sched_dates: list[date]
) -> tuple[date, date, date]:
    """Return (prev_cpn, next_cpn, icma_ref_start) bracketing `settle`."""
    prev_cpn = bond.issue_date
    for dt in sched_dates:
        if dt > settle:
            next_cpn = dt
            break
        prev_cpn = dt
    icma_ref_start = notional_start if prev_cpn == bond.issue_date else prev_cpn
    return prev_cpn, next_cpn, icma_ref_start


def cashflows(bond: Bond, settle: date) -> list[tuple[date, float]]:
    """Return remaining future `(payment_date, amount)` pairs strictly after `settle`."""
    _validate_bond_and_settle(bond, settle)
    _, full = _build_full_cashflows(bond)
    return [(dt, amt) for dt, amt, _ in full if dt > settle]


def accrued_interest(bond: Bond, settle: date) -> float:
    """Compute accrued interest from the prior coupon (or issue) date to `settle`."""
    _validate_bond_and_settle(bond, settle)
    if bond.frequency == 0 or bond.coupon == 0.0:
        return 0.0

    notional_start, full = _build_full_cashflows(bond)
    sched_dates = [dt for dt, _, _ in full]
    prev_cpn, next_cpn, ref_start = _current_period(bond, settle, notional_start, sched_dates)
    if settle == prev_cpn:
        return 0.0

    next_idx = sched_dates.index(next_cpn)
    period_coupon = full[next_idx][2]
    raw = (
        float(bond.face)
        * (float(bond.coupon) / 100.0)
        * year_fraction(
            prev_cpn,
            settle,
            bond.daycount,
            ref_start=ref_start,
            ref_end=next_cpn,
            freq=bond.frequency,
        )
    )
    # Cap at period_coupon so 184-day ACT/365F or ACT/360 half-years satisfy 0 <= accrued <= coupon.
    return float(min(raw, period_coupon))


def _discount_schedule(bond: Bond, settle: date) -> tuple[list[tuple[float, float]], int]:
    """Return `([(tau_years, cf_amount), ...], compounding_freq)` under ICMA street convention."""
    _validate_bond_and_settle(bond, settle)
    notional_start, full = _build_full_cashflows(bond)
    if bond.frequency == 0:
        if bond.daycount == "ACT/ACT":
            # Zero-coupon bonds lack coupons; anchor notional annual ICMA periods at maturity.
            preserve_eom = (
                bond.maturity_date.day
                == calendar.monthrange(bond.maturity_date.year, bond.maturity_date.month)[1]
            )
            ref_start = add_months(bond.maturity_date, -12, preserve_eom=preserve_eom)
            tau = year_fraction(
                settle,
                bond.maturity_date,
                bond.daycount,
                ref_start=ref_start,
                ref_end=bond.maturity_date,
                freq=1,
            )
        else:
            tau = year_fraction(settle, bond.maturity_date, bond.daycount)
        return [(tau, float(bond.face))], 1

    f = bond.frequency
    sched_dates = [dt for dt, _, _ in full]
    prev_cpn, next_cpn, ref_start = _current_period(bond, settle, notional_start, sched_dates)

    if prev_cpn == bond.issue_date and notional_start < bond.issue_date:
        # Short/long first stub: measure remaining fraction against a full notional coupon period.
        full_period_yf = year_fraction(
            notional_start,
            next_cpn,
            bond.daycount,
            ref_start=notional_start,
            ref_end=next_cpn,
            freq=f,
        )
        rem_yf = year_fraction(
            settle,
            next_cpn,
            bond.daycount,
            ref_start=notional_start,
            ref_end=next_cpn,
            freq=f,
        )
        w = rem_yf / full_period_yf
    else:
        full_period_yf = year_fraction(
            prev_cpn,
            next_cpn,
            bond.daycount,
            ref_start=ref_start,
            ref_end=next_cpn,
            freq=f,
        )
        rem_yf = year_fraction(
            settle,
            next_cpn,
            bond.daycount,
            ref_start=ref_start,
            ref_end=next_cpn,
            freq=f,
        )
        w = rem_yf / full_period_yf

    future_cfs = [(dt, amt) for dt, amt, _ in full if dt > settle]
    discounted: list[tuple[float, float]] = [
        ((w + float(k)) / float(f), amt) for k, (_, amt) in enumerate(future_cfs)
    ]
    return discounted, f


def _validate_yield(ytm: float, f: int) -> float:
    if not math.isfinite(ytm):
        raise PricingError(f"Yield must be finite; got {ytm}.")
    y_dec = float(ytm) / 100.0
    if 1.0 + y_dec / float(f) <= 0.0:
        raise PricingError(f"Yield {ytm}% violates compounding domain 1 + y/f > 0.")
    return y_dec


def dirty_price(bond: Bond, settle: date, ytm: float) -> float:
    """Compute dirty price per 100 face using periodic compounding `DF = (1 + y/f)^(-f*tau)`.

    `ytm` is expressed in percent per annum (e.g. `8.5` for 8.5%).
    """
    cfs, f = _discount_schedule(bond, settle)
    y_dec = _validate_yield(ytm, f)
    base = 1.0 + y_dec / float(f)
    total = sum(amt * (base ** (-float(f) * tau)) for tau, amt in cfs)
    return float(total)


def clean_price(bond: Bond, settle: date, ytm: float) -> float:
    """Compute clean price (`dirty_price - accrued_interest`) for `ytm` in % p.a."""
    return float(dirty_price(bond, settle, ytm) - accrued_interest(bond, settle))


def macaulay_duration(bond: Bond, settle: date, ytm: float) -> float:
    """Compute Macaulay duration in years: `(1 / P_dirty) * sum(tau * CF * DF)`."""
    cfs, f = _discount_schedule(bond, settle)
    y_dec = _validate_yield(ytm, f)
    base = 1.0 + y_dec / float(f)
    pv_weighted = 0.0
    dirty = 0.0
    for tau, amt in cfs:
        pv = amt * (base ** (-float(f) * tau))
        dirty += pv
        pv_weighted += tau * pv
    return float(pv_weighted / dirty)


def modified_duration(bond: Bond, settle: date, ytm: float) -> float:
    """Compute modified duration in years: `D_mac / (1 + y/f)`."""
    f = 1 if bond.frequency == 0 else bond.frequency
    y_dec = _validate_yield(ytm, f)
    return float(macaulay_duration(bond, settle, ytm) / (1.0 + y_dec / float(f)))


def convexity(bond: Bond, settle: date, ytm: float) -> float:
    """Compute analytical convexity in years^2: `(1/P) * d^2P / dy^2`."""
    cfs, f = _discount_schedule(bond, settle)
    y_dec = _validate_yield(ytm, f)
    base = 1.0 + y_dec / float(f)
    dirty = 0.0
    weighted = 0.0
    for tau, amt in cfs:
        pv = amt * (base ** (-float(f) * tau))
        dirty += pv
        weighted += pv * tau * (tau + 1.0 / float(f))
    return float(weighted / (dirty * base * base))


def dv01(bond: Bond, settle: date, ytm: float) -> float:
    """Compute dollar value of 1 bp (`0.01%`) yield move: `P_dirty * D_mod * 1e-4`."""
    return float(dirty_price(bond, settle, ytm) * modified_duration(bond, settle, ytm) * 1e-4)
