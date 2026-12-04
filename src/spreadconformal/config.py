"""Centralized, immutable configuration and path confinement helpers."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from spreadconformal.errors import ConfigError

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

# Ordinal credit rating scale (lower is higher credit quality; unmapped falls back to D).
RATING_ORDER: dict[str, int] = {
    "AAA": 1,
    "AA+": 2,
    "AA": 3,
    "AA-": 4,
    "A+": 5,
    "A": 6,
    "A-": 7,
    "BBB+": 8,
    "BBB": 9,
    "BBB-": 10,
    "BB+": 11,
    "BB": 12,
    "BB-": 13,
    "B+": 14,
    "B": 15,
    "B-": 16,
    "CCC+": 17,
    "CCC": 18,
    "CCC-": 19,
    "CC": 20,
    "C": 21,
    "D": 22,
}


class Settings(BaseSettings):
    """Single source of truth for operational limits and model parameters."""

    model_config = SettingsConfigDict(
        env_prefix="SPREADCONF_",
        env_file=".env",
        env_file_encoding="utf-8",
        frozen=True,
        extra="forbid",
    )

    log_level: LogLevel = "INFO"
    data_dir: Path = Path("./data")
    output_dir: Path = Path("./outputs")
    max_file_mb: int = Field(default=50, gt=0, le=500)
    max_rows: int = Field(default=500_000, gt=0, le=5_000_000)
    max_batch: int = Field(default=1000, gt=0, le=10_000)
    api_host: str = Field(default="127.0.0.1", min_length=1, max_length=255)
    api_port: int = Field(default=8000, ge=1, le=65535)
    rate_limit_per_min: int = Field(default=600, gt=0, le=100_000)

    alpha: float = Field(default=0.10, gt=0.0, lt=0.5)
    n_min_segment: int = Field(default=30, ge=1, le=10_000)
    comp_halflife_days: float = Field(default=30.0, gt=0.0, le=3650.0)
    comp_k: int = Field(default=10, ge=1, le=200)
    stale_days: int = Field(default=180, gt=0, le=3650)
    ess_min: float = Field(default=2.0, gt=0.0, le=1000.0)
    aci_gamma: float = Field(default=0.01, gt=0.0, lt=1.0)
    seed: int = Field(default=1337, ge=0)


def resolve_confined_path(path: Path, base_dir: Path) -> Path:
    """Resolve `path` and verify it stays strictly within `base_dir`."""
    resolved_base = base_dir.resolve()
    candidate = path if path.is_absolute() else (resolved_base / path)
    resolved_target = candidate.resolve()
    try:
        resolved_target.relative_to(resolved_base)
    except ValueError as exc:
        raise ConfigError(
            f"Path '{path}' resolves outside allowed directory '{resolved_base}'."
        ) from exc
    return resolved_target


def configure_logging(level: LogLevel) -> None:
    """Configure structured standard-library logging at the requested level."""
    logging.basicConfig(
        level=getattr(logging, level),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def log_effective_config(cfg: Settings, logger: logging.Logger) -> None:
    """Log effective non-secret configuration once at startup for reproducibility."""
    logger.info("effective_config=%s", cfg.model_dump(mode="json"))
