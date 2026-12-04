"""Bracketed Brent yield-to-maturity solver with safeguarded Newton polish."""

from __future__ import annotations

import math
from datetime import date

from scipy.optimize import brentq  # type: ignore[import-untyped]

from spreadconformal.errors import PricingError
from spreadconformal.pricing.bond import Bond, clean_price, dirty_price, modified_duration


def _find_bracket(bond: Bond, settle: date, target_clean: float) -> tuple[float, float]:
    """Locate `[lo_pct, hi_pct]` bracketing `clean_price(y) - target_clean = 0`."""
    f = 1 if bond.frequency == 0 else bond.frequency
    domain_floor = -100.0 * float(f) + 1e-4

    lo = max(-5.0, domain_floor * 0.5)
    hi = 20.0

    # Price is strictly decreasing in yield: f(y) > 0 when y < y*, f(y) < 0 when y > y*.
    for _ in range(40):
        if clean_price(bond, settle, lo) - target_clean >= 0.0:
            break
        next_lo = 0.5 * (lo + domain_floor)
        if abs(next_lo - lo) < 1e-10:
            break
        lo = next_lo

    for _ in range(30):
        if clean_price(bond, settle, hi) - target_clean <= 0.0:
            break
        hi = hi * 2.0 + 10.0

    f_lo = clean_price(bond, settle, lo) - target_clean
    f_hi = clean_price(bond, settle, hi) - target_clean
    if f_lo < 0.0 or f_hi > 0.0:
        raise PricingError(
            f"Unable to bracket yield for bond {bond.isin} at clean price {target_clean}."
        )
    return lo, hi


def yield_from_price(bond: Bond, settle: date, clean: float) -> float:
    """Invert clean price to yield-to-maturity (% p.a.) via Brent + Newton polish.

    Raises `PricingError` on non-finite/non-positive price, invalid settlement, or no bracket.
    """
    if not math.isfinite(clean) or clean <= 0.0:
        raise PricingError(f"Clean price must be finite and > 0; got {clean}.")

    lo, hi = _find_bracket(bond, settle, float(clean))

    def objective(y_pct: float) -> float:
        return clean_price(bond, settle, y_pct) - float(clean)

    root = float(brentq(objective, lo, hi, xtol=1e-12, rtol=1e-12, maxiter=200))

    # Up to 3 safeguarded Newton steps using dP/d(y_pct) = -P_dirty * D_mod / 100.
    for _ in range(3):
        err = objective(root)
        if abs(err) < 1e-12:
            break
        deriv = -dirty_price(bond, settle, root) * modified_duration(bond, settle, root) / 100.0
        if deriv >= 0.0 or not math.isfinite(deriv):
            break
        candidate = root - err / deriv
        if lo < candidate < hi:
            root = candidate

    if not math.isfinite(root) or abs(objective(root)) > 1e-7:
        raise PricingError(f"Yield solver failed to converge for bond {bond.isin}.")
    return root
