"""Invariant tests for duration, convexity, and DV01 (P-9)."""

from __future__ import annotations

from datetime import date

import pytest

from spreadconformal.pricing.bond import (
    Bond,
    convexity,
    dirty_price,
    dv01,
    macaulay_duration,
    modified_duration,
)


@pytest.mark.parametrize("freq", [0, 1, 2, 4])
@pytest.mark.parametrize("ytm", [3.0, 8.5, 14.0])
def test_modified_duration_matches_finite_diff_and_convexity_positive(
    freq: int, ytm: float
) -> None:
    """Modified duration matches -(1/P) dP/dy within 1e-6; convexity > 0; dv01 > 0."""
    bond = Bond(
        isin="INE000P00009",
        issuer="GREEKS_ISSUER",
        rating="AA-",
        sector="Energy",
        coupon=0.0 if freq == 0 else 8.25,
        frequency=freq,
        daycount="ACT/365F",
        issue_date=date(2022, 6, 15),
        maturity_date=date(2030, 6, 15),
        face=100.0,
    )
    settle = date(2025, 8, 10)
    p = dirty_price(bond, settle, ytm)
    # Yield in decimal units: h_dec = 1e-5 => h_pct = 1e-3 (% p.a.)
    h_dec = 1e-5
    h_pct = h_dec * 100.0
    p_up = dirty_price(bond, settle, ytm + h_pct)
    p_dn = dirty_price(bond, settle, ytm - h_pct)
    fd_mod_dur = -(p_up - p_dn) / (2.0 * h_dec * p)

    mod_dur = modified_duration(bond, settle, ytm)
    mac_dur = macaulay_duration(bond, settle, ytm)
    conv = convexity(bond, settle, ytm)
    bond_dv01 = dv01(bond, settle, ytm)

    assert mod_dur == pytest.approx(fd_mod_dur, abs=1e-6)
    assert mac_dur >= mod_dur > 0.0
    assert conv > 0.0
    assert bond_dv01 == pytest.approx(p * mod_dur * 1e-4, abs=1e-4)
