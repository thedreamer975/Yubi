"""Unit tests for SupportBounds edge cases and numpy array support checks."""

from __future__ import annotations

import numpy as np
import pytest

from spreadconformal.config import Settings
from spreadconformal.conformal.abstain import check_support, decide_abstain, fit_support
from spreadconformal.errors import DataValidationError


def test_support_bounds_ndarray_and_error_guards() -> None:
    """fit_support and check_support handle numpy arrays, missing keys, NaNs, and Mahalanobis."""
    with pytest.raises(DataValidationError):
        fit_support(np.ones((1, 2)))
    with pytest.raises(DataValidationError):
        fit_support(np.array([[1.0, float("nan")], [2.0, 3.0]]))

    # Correlated 2D normal training data: point inside box corners can still fail Mahalanobis.
    rng = np.random.default_rng(10)
    x_corr = rng.multivariate_normal([0.0, 0.0], [[1.0, 0.98], [0.98, 1.0]], size=200)
    bounds = fit_support(x_corr, feature_names=("f0", "f1"))
    assert check_support(np.array([0.0, 0.0]), bounds).in_support is True

    # Corner point (2.0, -2.0) lies inside marginal bounds but far off correlation axis
    off_axis = check_support(np.array([2.5, -2.5]), bounds)
    assert off_axis.in_support is False
    assert "MAHALANOBIS_DISTANCE" in off_axis.out_of_support_features

    # Missing dict key, wrong vector length, and NaN row
    assert check_support({"f0": 0.0}, bounds).in_support is False
    assert check_support(np.array([0.0]), bounds).in_support is False
    nan_status = check_support(np.array([0.0, float("nan")]), bounds)
    assert nan_status.in_support is False
    assert "f1" in nan_status.out_of_support_features

    dec = decide_abstain(
        np.array([1.0, 2.0]),
        ess=5.0,
        staleness=5.0,
        support=True,
        width=50.0,
        segment_n=40,
        cfg=Settings(_env_file=None),
    )
    assert dec.abstain is False
