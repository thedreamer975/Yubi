"""Shared pytest fixtures for Spread-Conformal."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture()
def repo_root() -> Path:
    """Return the repository root path."""
    return REPO_ROOT
