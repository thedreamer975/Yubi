"""Core valuation engine contracts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from spreadconformal.conformal.abstain import ConfidenceTier
from spreadconformal.pricing.bond import Bond


@dataclass(frozen=True)
class ComparableUsed:
    """Comparable peer observation included in a bond's valuation explanation."""

    isin: str
    weight: float
    age_days: int
    spread_bps: float


@dataclass(frozen=True)
class Valuation:
    """Complete mark-to-market output contract for one bond at date `asof`."""

    isin: str
    asof: date
    status: Literal["OK", "ABSTAIN"]
    price_point: float | None
    price_lo: float | None
    price_hi: float | None
    yield_point: float | None
    yield_lo: float | None
    yield_hi: float | None
    confidence_tier: ConfidenceTier
    abstain_reason: str | None
    comparables: list[ComparableUsed]
    drivers: list[tuple[str, float]]
    nominal_coverage: float
    calibration_segment: str


__all__ = ["Bond", "ComparableUsed", "Valuation"]
