"""Typed domain exceptions for Spread-Conformal."""

from __future__ import annotations


class SpreadConformalError(Exception):
    """Base exception for all domain failures in Spread-Conformal."""


class ConfigError(SpreadConformalError):
    """Raised when configuration values or filesystem paths are invalid."""


class PricingError(SpreadConformalError):
    """Raised when deterministic bond math or root-finding fails."""


class CurveError(SpreadConformalError):
    """Raised when yield curve fitting or evaluation fails."""


class DataValidationError(SpreadConformalError):
    """Raised when input data violates schema, bounds, or safety checks."""


class InsufficientEvidence(SpreadConformalError):  # noqa: N818 - name mandated by spec
    """Raised when evidence is too sparse to produce a valid interval."""
