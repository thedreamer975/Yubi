"""Invariant test for pull-to-par convergence as settle approaches maturity (P-3)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from spreadconformal.pricing.bond import Bond, clean_price


@pytest.mark.parametrize("ytm", [4.0, 12.0])
def test_pull_to_par_near_maturity(ytm: float) -> None:
    """As settle approaches maturity, clean price converges monotonically toward par (100)."""
    bond = Bond(
        isin="INE000P00003",
        issuer="PARPULL_ISSUER",
        rating="AA",
        sector="Telecom",
        coupon=8.0,
        frequency=2,
        daycount="ACT/365F",
        issue_date=date(2020, 6, 15),
        maturity_date=date(2026, 6, 15),
        face=100.0,
    )
    # Check across the final coupon period: 150, 60, 10, 1 days before maturity
    offsets = [150, 60, 10, 1]
    errors_from_par = [
        abs(clean_price(bond, bond.maturity_date - timedelta(days=d), ytm) - 100.0) for d in offsets
    ]
    assert all(errors_from_par[i] > errors_from_par[i + 1] for i in range(len(offsets) - 1))
    assert errors_from_par[-1] < 0.05
