"""Invariant tests for monotone spread -> yield -> price interval mapping (M-2)."""

from __future__ import annotations

from datetime import date

import numpy as np
import pytest

from spreadconformal.curve.fit import fit_nss, ytm_from_spread
from spreadconformal.engine.valuation import spread_interval_to_price_interval
from spreadconformal.pricing.bond import Bond, clean_price
from spreadconformal.pricing.daycount import year_fraction


def test_spread_interval_maps_monotonically_to_inverted_price_interval() -> None:
    """Upper spread maps to lower price (price_lo = P(y_hi)) and preserves ordering."""
    curve = fit_nss(
        np.array([0.5, 1.0, 2.0, 5.0, 10.0, 20.0]),
        np.array([6.2, 6.4, 6.7, 7.0, 7.2, 7.35]),
        seed=1337,
    )
    bond = Bond(
        isin="INE001M02001",
        issuer="MAPCORP",
        rating="AA",
        sector="NBFC",
        coupon=8.75,
        frequency=2,
        daycount="ACT/365F",
        issue_date=date(2023, 1, 15),
        maturity_date=date(2029, 1, 15),
        face=100.0,
    )
    settle = date(2025, 4, 15)
    tenor = year_fraction(settle, bond.maturity_date, "ACT/365F")

    s_lo, s_point, s_hi = 95.0, 130.0, 175.0
    (y_lo, y_pt, y_hi), (p_lo, p_pt, p_hi) = spread_interval_to_price_interval(
        bond, settle, curve, s_lo, s_point, s_hi
    )

    assert y_lo <= y_pt <= y_hi
    assert p_lo <= p_pt <= p_hi
    assert y_lo == pytest.approx(ytm_from_spread(s_lo, tenor, curve), abs=1e-12)
    assert y_hi == pytest.approx(ytm_from_spread(s_hi, tenor, curve), abs=1e-12)
    assert p_lo == pytest.approx(clean_price(bond, settle, y_hi), abs=1e-12)
    assert p_pt == pytest.approx(clean_price(bond, settle, y_pt), abs=1e-12)
    assert p_hi == pytest.approx(clean_price(bond, settle, y_lo), abs=1e-12)
