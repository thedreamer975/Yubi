"""Validated Pydantic contracts for bond static data, trades, curves, and market snapshots."""

from __future__ import annotations

import math
import unicodedata
from datetime import date
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from spreadconformal.config import RATING_ORDER
from spreadconformal.pricing.bond import Bond
from spreadconformal.pricing.daycount import SUPPORTED_CONVENTIONS
from spreadconformal.pricing.schedule import VALID_FREQUENCIES

MIN_DATE = date(1950, 1, 1)
MAX_DATE = date(2150, 1, 1)
MAX_TEXT_LEN = 128
FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r")

T = TypeVar("T")


def sanitize_text_cell(raw: str, field_name: str, *, max_len: int = MAX_TEXT_LEN) -> str:
    """Normalize text and reject empty strings, control characters, and CSV formula prefixes."""
    if not isinstance(raw, str):
        raise ValueError(f"{field_name} must be a string.")
    if raw.startswith(FORMULA_PREFIXES):
        raise ValueError(f"{field_name} rejected: potential CSV formula injection prefix.")
    normalized = unicodedata.normalize("NFC", raw).strip()
    if normalized.startswith(FORMULA_PREFIXES):
        raise ValueError(f"{field_name} rejected: potential CSV formula injection prefix.")
    if not normalized:
        raise ValueError(f"{field_name} must be non-empty.")
    if len(normalized) > max_len:
        raise ValueError(f"{field_name} exceeds max length {max_len}.")
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in normalized):
        raise ValueError(f"{field_name} contains disallowed control characters.")
    return normalized


def _check_finite_range(
    val: float, name: str, lo: float, hi: float, *, strict_lo: bool = False
) -> float:
    if not math.isfinite(val):
        raise ValueError(f"{name} must be finite.")
    if (val <= lo if strict_lo else val < lo) or val > hi:
        raise ValueError(f"{name}={val} outside allowed range.")
    return float(val)


def _check_date_bounds(d: date, name: str) -> date:
    if d < MIN_DATE or d > MAX_DATE:
        raise ValueError(f"{name}={d} outside plausible date range [{MIN_DATE}, {MAX_DATE}].")
    return d


class BondStatic(BaseModel):
    """Validated bond static record."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    isin: str
    issuer: str
    rating: str
    sector: str
    coupon: float
    frequency: int
    daycount: str
    issue_date: date
    maturity_date: date
    face: float = 100.0

    @field_validator("isin", "issuer", "sector")
    @classmethod
    def _validate_text(cls, v: str, info: object) -> str:
        field_name = getattr(info, "field_name", "text")
        return sanitize_text_cell(v, str(field_name))

    @field_validator("rating")
    @classmethod
    def _validate_rating(cls, v: str) -> str:
        cleaned = sanitize_text_cell(v, "rating", max_len=16).upper()
        if cleaned not in RATING_ORDER:
            raise ValueError(f"Unsupported rating '{cleaned}'.")
        return cleaned

    @field_validator("daycount")
    @classmethod
    def _validate_daycount(cls, v: str) -> str:
        cleaned = sanitize_text_cell(v, "daycount", max_len=16).upper()
        if cleaned not in SUPPORTED_CONVENTIONS:
            raise ValueError(f"Unsupported daycount '{cleaned}'.")
        return cleaned

    @field_validator("frequency")
    @classmethod
    def _validate_freq(cls, v: int) -> int:
        if v not in VALID_FREQUENCIES:
            raise ValueError(f"Unsupported frequency {v}.")
        return v

    @field_validator("coupon")
    @classmethod
    def _validate_coupon(cls, v: float) -> float:
        return _check_finite_range(v, "coupon", 0.0, 50.0)

    @field_validator("face")
    @classmethod
    def _validate_face(cls, v: float) -> float:
        return _check_finite_range(v, "face", 0.0, 1_000_000.0, strict_lo=True)

    @field_validator("issue_date", "maturity_date")
    @classmethod
    def _validate_dates(cls, v: date, info: object) -> date:
        field_name = getattr(info, "field_name", "date")
        return _check_date_bounds(v, str(field_name))

    @model_validator(mode="after")
    def _validate_order(self) -> BondStatic:
        if self.maturity_date <= self.issue_date:
            raise ValueError("maturity_date must be strictly after issue_date.")
        return self

    def to_bond(self) -> Bond:
        """Convert validated static record into an immutable `pricing.Bond`."""
        return Bond(
            isin=self.isin,
            issuer=self.issuer,
            rating=self.rating,
            sector=self.sector,
            coupon=self.coupon,
            frequency=self.frequency,
            daycount=self.daycount,
            issue_date=self.issue_date,
            maturity_date=self.maturity_date,
            face=self.face,
        )


class Trade(BaseModel):
    """Validated observed secondary-market trade."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    isin: str
    trade_date: date
    price: float | None = None
    ytm: float | None = None
    volume: float

    @field_validator("isin")
    @classmethod
    def _validate_isin(cls, v: str) -> str:
        return sanitize_text_cell(v, "isin")

    @field_validator("trade_date")
    @classmethod
    def _validate_trade_date(cls, v: date) -> date:
        return _check_date_bounds(v, "trade_date")

    @field_validator("price")
    @classmethod
    def _validate_price(cls, v: float | None) -> float | None:
        if v is None:
            return None
        val = _check_finite_range(v, "price", 0.0, 1000.0, strict_lo=True)
        if val >= 1000.0:
            raise ValueError("price must be strictly < 1000.")
        return val

    @field_validator("ytm")
    @classmethod
    def _validate_ytm(cls, v: float | None) -> float | None:
        if v is None:
            return None
        return _check_finite_range(v, "ytm", -10.0, 50.0)

    @field_validator("volume")
    @classmethod
    def _validate_volume(cls, v: float) -> float:
        return _check_finite_range(v, "volume", 0.0, 1e13, strict_lo=True)

    @model_validator(mode="after")
    def _require_price_or_ytm(self) -> Trade:
        if self.price is None and self.ytm is None:
            raise ValueError("Trade requires at least one of price or ytm.")
        return self


class CurvePoint(BaseModel):
    """Single benchmark G-sec curve observation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    curve_date: date
    tenor_years: float
    yield_pct: float

    @field_validator("curve_date")
    @classmethod
    def _validate_curve_date(cls, v: date) -> date:
        return _check_date_bounds(v, "curve_date")

    @field_validator("tenor_years")
    @classmethod
    def _validate_tenor(cls, v: float) -> float:
        return _check_finite_range(v, "tenor_years", 0.0, 100.0)

    @field_validator("yield_pct")
    @classmethod
    def _validate_yield(cls, v: float) -> float:
        return _check_finite_range(v, "yield_pct", -10.0, 50.0)


class MarketSnapshot(BaseModel):
    """Canonical immutable market state passed to feature and valuation layers."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    bonds: dict[str, BondStatic]
    trades: tuple[Trade, ...]
    curves: dict[date, tuple[CurvePoint, ...]]


class RowError(BaseModel):
    """Single row-level validation failure."""

    model_config = ConfigDict(frozen=True)

    row_number: int = Field(ge=1)
    field: str
    message: str


class ValidationReport(BaseModel):
    """Aggregated validation outcome across all rows of an input file."""

    model_config = ConfigDict(frozen=True)

    valid_count: int = Field(ge=0)
    errors: tuple[RowError, ...]

    @property
    def is_valid(self) -> bool:
        """Return True iff zero row errors were recorded."""
        return len(self.errors) == 0


class LoadResult(BaseModel, Generic[T]):
    """Loaded valid records paired with the complete row-level validation report."""

    model_config = ConfigDict(frozen=True)

    records: tuple[T, ...]
    report: ValidationReport
