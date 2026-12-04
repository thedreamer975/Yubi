"""Integration test connecting M4 feature engineering with M3 sample CSV data."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from spreadconformal.data import build_snapshot, load_bonds, load_curve, load_trades
from spreadconformal.errors import DataValidationError
from spreadconformal.features import FEATURE_COLUMNS, build_features


def test_build_features_on_sample_csvs(repo_root: Path) -> None:
    """Feature matrix builds cleanly on data/sample/ with expected schema and finite float64."""
    sample_dir = repo_root / "data" / "sample"
    snap = build_snapshot(
        load_bonds(Path("bonds.csv"), base_dir=sample_dir, strict=True),
        load_trades(Path("trades.csv"), base_dir=sample_dir, strict=True),
        load_curve(Path("curve.csv"), base_dir=sample_dir, strict=True),
    )
    asof = max(snap.curves.keys())
    isins = sorted(snap.bonds.keys())

    frame = build_features(snap, asof, isins)
    assert list(frame.X.columns) == list(FEATURE_COLUMNS)
    assert len(frame.X) == len(isins)
    assert np.all(np.isfinite(frame.X.to_numpy(dtype=np.float64)))
    assert all(
        tier in {"LIQ_LOW", "LIQ_MED", "LIQ_HIGH"} for tier in frame.liquidity_tiers.values()
    )

    with pytest.raises(DataValidationError):
        build_features(snap, asof, ["NONEXISTENT_ISIN"])
