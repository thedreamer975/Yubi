"""Tests for configuration validation, immutability, and .env hygiene."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from spreadconformal.config import Settings, resolve_confined_path
from spreadconformal.errors import ConfigError


def test_settings_defaults_and_frozen() -> None:
    """Settings initializes with valid defaults and is immutable."""
    cfg = Settings(_env_file=None)
    assert cfg.alpha == pytest.approx(0.10)
    assert cfg.n_min_segment == 30
    assert cfg.seed == 1337
    with pytest.raises(ValidationError):
        cfg.alpha = 0.05  # type: ignore[misc]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"alpha": 0.0},
        {"alpha": 0.5},
        {"alpha": 0.9},
        {"alpha": -0.1},
        {"n_min_segment": 0},
        {"aci_gamma": 0.0},
        {"aci_gamma": 1.0},
        {"max_file_mb": 0},
        {"max_rows": 0},
        {"max_batch": 0},
        {"rate_limit_per_min": 0},
        {"comp_halflife_days": 0.0},
        {"comp_k": 0},
        {"stale_days": 0},
        {"ess_min": 0.0},
        {"log_level": "VERBOSE"},
    ],
)
def test_settings_rejects_invalid_values(kwargs: dict[str, object]) -> None:
    """Out-of-range parameters and invalid log levels fail at startup."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **kwargs)


def test_env_example_matches_settings(repo_root: Path) -> None:
    """Every Settings field appears in .env.example with SPREADCONF_ prefix."""
    env_example = repo_root / ".env.example"
    assert env_example.exists(), ".env.example is missing"

    defined_vars: set[str] = set()
    for raw_line in env_example.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _ = line.split("=", 1)
        defined_vars.add(key.strip())

    expected_vars = {f"SPREADCONF_{name.upper()}" for name in Settings.model_fields}
    assert expected_vars == defined_vars


def test_gitignore_ignores_env(repo_root: Path) -> None:
    """Real .env files and pickled artifacts must be git-ignored."""
    gitignore = (repo_root / ".gitignore").read_text(encoding="utf-8").splitlines()
    entries = {
        line.strip() for line in gitignore if line.strip() and not line.strip().startswith("#")
    }
    assert ".env" in entries
    assert "*.pkl" in entries
    assert "*.joblib" in entries


def test_resolve_confined_path_blocks_traversal(tmp_path: Path) -> None:
    """Path resolution rejects directory traversal outside base_dir."""
    base = tmp_path / "data"
    base.mkdir()
    inside = base / "sample.csv"
    inside.write_text("a,b\n1,2\n", encoding="utf-8")

    resolved = resolve_confined_path(inside, base)
    assert resolved == inside.resolve()

    with pytest.raises(ConfigError):
        resolve_confined_path(base / ".." / "secret.txt", base)
