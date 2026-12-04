"""Security tests for path traversal confinement and file size/row limits (S-3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from spreadconformal.data.loader import load_bonds, load_curve, load_trades
from spreadconformal.errors import ConfigError, DataValidationError


def test_loader_rejects_path_traversal_outside_base_dir(tmp_path: Path) -> None:
    """Paths resolving outside allowed base_dir are rejected with ConfigError."""
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    outside = tmp_path / "secret.csv"
    outside.write_text("isin,issuer\nX,Y\n", encoding="utf-8")

    with pytest.raises(ConfigError):
        load_bonds(allowed / ".." / "secret.csv", base_dir=allowed)
    with pytest.raises(ConfigError):
        load_trades(outside, base_dir=allowed)
    with pytest.raises(ConfigError):
        load_curve(Path("../secret.csv"), base_dir=allowed)


def test_loader_enforces_max_rows_and_max_file_mb(tmp_path: Path) -> None:
    """Loader rejects files exceeding row cap or MB size cap before full parse."""
    csv_path = tmp_path / "many.csv"
    rows = ["date,tenor_years,yield_pct"] + [f"2025-01-01,{i * 0.5},7.0" for i in range(1, 25)]
    csv_path.write_text("\n".join(rows), encoding="utf-8")

    with pytest.raises(DataValidationError):
        load_curve(csv_path, base_dir=tmp_path, max_rows=10)

    with pytest.raises(DataValidationError):
        load_curve(csv_path, base_dir=tmp_path, max_file_mb=0)
