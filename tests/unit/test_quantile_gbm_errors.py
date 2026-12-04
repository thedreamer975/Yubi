"""Unit tests for SpreadQuantileModel and baseline validation guards."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from spreadconformal.data.schema import BondStatic
from spreadconformal.errors import DataValidationError
from spreadconformal.models.baselines import MatrixPricingBaseline
from spreadconformal.models.quantile_gbm import SpreadQuantileModel


def test_quantile_model_validation_and_persistence_guards(tmp_path: Path) -> None:
    """Unfitted calls, NaNs, shape mismatches, and invalid text files raise DataValidationError."""
    unfitted = SpreadQuantileModel()
    x_valid = np.ones((10, 3), dtype=np.float64)
    y_valid = np.linspace(50.0, 100.0, 10)

    with pytest.raises(DataValidationError):
        unfitted.predict(x_valid)
    with pytest.raises(DataValidationError):
        unfitted.top_drivers(x_valid[0])
    with pytest.raises(DataValidationError):
        unfitted.save(tmp_path / "unfitted")

    with pytest.raises(DataValidationError):
        SpreadQuantileModel().fit(x_valid, y_valid, alphas=(0.5, 0.5, 0.9))
    with pytest.raises(DataValidationError):
        SpreadQuantileModel().fit(x_valid[:4], y_valid[:4])
    with pytest.raises(DataValidationError):
        SpreadQuantileModel().fit(np.empty((0, 3)), np.empty(0))

    x_nan = x_valid.copy()
    x_nan[0, 0] = float("nan")
    with pytest.raises(DataValidationError):
        SpreadQuantileModel().fit(x_nan, y_valid)

    y_nan = y_valid.copy()
    y_nan[0] = float("nan")
    with pytest.raises(DataValidationError):
        SpreadQuantileModel().fit(x_valid, y_nan)

    model = SpreadQuantileModel(n_estimators=10).fit(x_valid, y_valid, seed=1)
    assert model.alphas == (0.05, 0.5, 0.95)
    assert model.feature_names == ("f_0", "f_1", "f_2")

    with pytest.raises(DataValidationError):
        model.predict(np.ones((5, 2), dtype=np.float64))
    with pytest.raises(DataValidationError):
        model.top_drivers(np.ones((2, 3), dtype=np.float64))
    with pytest.raises(DataValidationError):
        model.save(tmp_path / "bad.pkl")

    good_dir = tmp_path / "good_model"
    model.save(good_dir)
    (good_dir / "q_lo.txt").write_text("not_a_lightgbm_model", encoding="utf-8")
    with pytest.raises(DataValidationError):
        SpreadQuantileModel.load(good_dir)

    (good_dir / "q_lo.txt").write_bytes(b"\xff\xfe\xfd")
    with pytest.raises(DataValidationError):
        SpreadQuantileModel.load(good_dir)

    with pytest.raises(DataValidationError):
        SpreadQuantileModel.load(tmp_path / "missing_dir")


def test_matrix_baseline_validation_guards() -> None:
    """MatrixPricingBaseline rejects empty, mismatched, or all-NaN training inputs."""
    with pytest.raises(DataValidationError):
        MatrixPricingBaseline().fit([], np.empty(0), np.empty(0))

    from datetime import date

    bond = BondStatic(
        isin="INE_MAT",
        issuer="MATCORP",
        rating="AA",
        sector="NBFC",
        coupon=8.0,
        frequency=2,
        daycount="ACT/365F",
        issue_date=date(2023, 1, 1),
        maturity_date=date(2028, 1, 1),
    )
    with pytest.raises(DataValidationError):
        MatrixPricingBaseline().fit([bond], np.array([3.0]), np.array([float("nan")]))

    fitted = MatrixPricingBaseline().fit([bond], np.array([3.0]), np.array([120.0]))
    with pytest.raises(DataValidationError):
        fitted.predict_spreads([bond], np.array([1.0, 2.0]))
