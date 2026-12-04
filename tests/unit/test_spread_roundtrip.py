"""Unit tests for spread <-> yield round-trip arithmetic (C-2)."""

from __future__ import annotations

import numpy as np
import pytest

from spreadconformal.curve.fit import fit_nss, to_spread_bps, ytm_from_spread


@pytest.mark.parametrize("ytm", [4.5, 7.25, 12.8, 18.0])
@pytest.mark.parametrize("tenor", [0.5, 2.0, 5.5, 12.0])
def test_spread_yield_roundtrip(ytm: float, tenor: float) -> None:
    """ytm_from_spread(to_spread_bps(y)) recovers y within floating-point precision."""
    tenors = np.array([0.5, 1.0, 2.0, 5.0, 10.0, 15.0, 20.0])
    yields = np.array([6.2, 6.4, 6.65, 6.95, 7.15, 7.25, 7.30])
    curve = fit_nss(tenors, yields, seed=1337)

    spread_bps = to_spread_bps(ytm, tenor, curve)
    recovered = ytm_from_spread(spread_bps, tenor, curve)
    assert recovered == pytest.approx(ytm, abs=1e-12)
    assert spread_bps == pytest.approx((ytm - float(curve.yield_at(tenor))) * 100.0, abs=1e-12)
