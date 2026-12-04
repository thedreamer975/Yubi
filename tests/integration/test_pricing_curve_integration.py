"""Integration test connecting M2 yield curve with M1 pricing core."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from spreadconformal.curve import fit_nss, to_spread_bps, ytm_from_spread
from spreadconformal.pricing import Bond, clean_price, year_fraction, yield_from_price


def test_spread_to_price_to_spread_roundtrip_with_bond_pricing() -> None:
    """Spread -> yield -> clean_price -> yield_from_price -> spread round-trips accurately."""
    tenors = np.array([0.5, 1.0, 2.0, 3.0, 5.0, 7.0, 10.0])
    yields = np.array([6.45, 6.60, 6.80, 6.95, 7.12, 7.22, 7.30])
    curve = fit_nss(tenors, yields, seed=1337)

    bond = Bond(
        isin="INE001I01012",
        issuer="INTEGRATED_CORP",
        rating="AA",
        sector="NBFC",
        coupon=8.65,
        frequency=2,
        daycount="ACT/365F",
        issue_date=date(2023, 3, 15),
        maturity_date=date(2029, 3, 15),
        face=100.0,
    )
    settle = date(2025, 6, 20)
    tenor_yrs = year_fraction(settle, bond.maturity_date, "ACT/365F")
    true_spread_bps = 145.0

    ytm = ytm_from_spread(true_spread_bps, tenor_yrs, curve)
    px = clean_price(bond, settle, ytm)
    recovered_ytm = yield_from_price(bond, settle, px)
    recovered_spread = to_spread_bps(recovered_ytm, tenor_yrs, curve)

    assert recovered_spread == pytest.approx(true_spread_bps, abs=1e-7)
