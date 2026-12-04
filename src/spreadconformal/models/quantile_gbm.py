"""Deterministic LightGBM quantile spread regressor with text-only persistence."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import lightgbm as lgb
import numpy as np
import pandas as pd
from numpy.typing import NDArray

from spreadconformal.errors import DataValidationError

FORBIDDEN_MODEL_SUFFIXES: frozenset[str] = frozenset({".pkl", ".pickle", ".joblib"})


@dataclass(frozen=True)
class QuantilePreds:
    """Monotone-ordered quantile spread predictions (in bps)."""

    q_lo: NDArray[np.float64]
    q_med: NDArray[np.float64]
    q_hi: NDArray[np.float64]


def _to_matrix(
    X: pd.DataFrame | NDArray[np.float64],  # noqa: N803
) -> tuple[NDArray[np.float64], tuple[str, ...] | None]:
    if isinstance(X, pd.DataFrame):
        arr = np.ascontiguousarray(X.to_numpy(dtype=np.float64), dtype=np.float64)
        names = tuple(str(c) for c in X.columns)
    else:
        arr = np.ascontiguousarray(np.asarray(X, dtype=np.float64), dtype=np.float64)
        names = None
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    if arr.ndim != 2 or arr.shape[0] == 0 or arr.shape[1] == 0:
        raise DataValidationError("Feature matrix X must be a non-empty 2D array.")
    if not np.all(np.isfinite(arr)):
        raise DataValidationError("Feature matrix X contains NaN or infinite values.")
    return arr, names


def _train_quantile_booster(
    X_arr: NDArray[np.float64],  # noqa: N803
    y_arr: NDArray[np.float64],
    alpha: float,
    seed: int,
    n_estimators: int,
) -> lgb.Booster:
    min_leaf = min(15, max(2, len(y_arr) // 6))
    params: dict[str, Any] = {
        "objective": "quantile",
        "alpha": float(alpha),
        "metric": "quantile",
        "learning_rate": 0.05,
        "num_leaves": 31,
        "min_data_in_leaf": int(min_leaf),
        "feature_fraction": 0.9,
        "bagging_fraction": 0.9,
        "bagging_freq": 1,
        "deterministic": True,
        "force_row_wise": True,
        "num_threads": 1,
        "seed": int(seed),
        "data_random_seed": int(seed),
        "feature_fraction_seed": int(seed),
        "bagging_seed": int(seed),
        "verbose": -1,
    }
    dataset = lgb.Dataset(X_arr, label=y_arr, free_raw_data=False)
    return lgb.train(params, dataset, num_boost_round=n_estimators)


def _check_text_model_file(path: Path) -> None:
    if path.suffix.lower() in FORBIDDEN_MODEL_SUFFIXES:
        raise DataValidationError(f"Refusing binary/pickle model file '{path.name}'.")
    if not path.is_file():
        raise DataValidationError(f"Missing LightGBM text model file '{path.name}'.")
    raw_head = path.read_bytes()[:32]
    if raw_head.startswith(b"\x80"):
        raise DataValidationError(f"Refusing pickle payload detected in '{path.name}'.")
    try:
        head_text = raw_head.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise DataValidationError(f"Model file '{path.name}' is not valid UTF-8 text.") from exc
    if not head_text.startswith("tree"):
        raise DataValidationError(f"Model file '{path.name}' is not a LightGBM text model.")


class SpreadQuantileModel:
    """Three-booster LightGBM quantile regressor for credit spreads (bps)."""

    def __init__(self, *, n_estimators: int = 150) -> None:
        self._n_estimators = n_estimators
        self._boosters: dict[str, lgb.Booster] = {}
        self._alphas: tuple[float, float, float] = (0.05, 0.5, 0.95)
        self._seed: int = 0
        self._n_features: int = 0
        self._feature_names: tuple[str, ...] = ()

    @property
    def feature_names(self) -> tuple[str, ...]:
        """Return ordered feature names recorded at fit time."""
        return self._feature_names

    @property
    def alphas(self) -> tuple[float, float, float]:
        """Return `(alpha_lo, alpha_med, alpha_hi)` used to train the boosters."""
        return self._alphas

    def fit(
        self,
        X: pd.DataFrame | NDArray[np.float64],  # noqa: N803
        y: NDArray[np.float64] | pd.Series,
        *,
        alphas: tuple[float, float, float] = (0.05, 0.5, 0.95),
        seed: int = 0,
    ) -> SpreadQuantileModel:
        """Fit lower, median, and upper LightGBM quantile boosters deterministically."""
        a_lo, a_med, a_hi = alphas
        if not (0.0 < a_lo < a_med < a_hi < 1.0):
            raise DataValidationError(f"alphas must satisfy 0 < lo < med < hi < 1; got {alphas}.")

        X_arr, col_names = _to_matrix(X)  # noqa: N806
        y_arr = np.asarray(y, dtype=np.float64).reshape(-1)
        if y_arr.shape[0] != X_arr.shape[0] or y_arr.shape[0] < 5:
            raise DataValidationError("Target y must match X row count and have >= 5 samples.")
        if not np.all(np.isfinite(y_arr)):
            raise DataValidationError("Target y contains NaN or infinite values.")

        self._alphas = (float(a_lo), float(a_med), float(a_hi))
        self._seed = int(seed)
        self._n_features = X_arr.shape[1]
        self._feature_names = col_names or tuple(f"f_{i}" for i in range(self._n_features))
        self._boosters = {
            "q_lo": _train_quantile_booster(X_arr, y_arr, a_lo, seed, self._n_estimators),
            "q_med": _train_quantile_booster(X_arr, y_arr, a_med, seed, self._n_estimators),
            "q_hi": _train_quantile_booster(X_arr, y_arr, a_hi, seed, self._n_estimators),
        }
        return self

    def predict(
        self,
        X: pd.DataFrame | NDArray[np.float64],  # noqa: N803
    ) -> QuantilePreds:
        """Predict spread quantiles and enforce `q_lo <= q_med <= q_hi` via rearrangement."""
        if not self._boosters:
            raise DataValidationError("SpreadQuantileModel must be fit or loaded before predict.")
        X_arr, _ = _to_matrix(X)  # noqa: N806
        if X_arr.shape[1] != self._n_features:
            raise DataValidationError(
                f"Feature count mismatch: expected {self._n_features}, got {X_arr.shape[1]}."
            )

        raw_lo = np.asarray(self._boosters["q_lo"].predict(X_arr), dtype=np.float64)
        raw_med = np.asarray(self._boosters["q_med"].predict(X_arr), dtype=np.float64)
        raw_hi = np.asarray(self._boosters["q_hi"].predict(X_arr), dtype=np.float64)

        stacked = np.sort(np.column_stack([raw_lo, raw_med, raw_hi]), axis=1)
        return QuantilePreds(
            q_lo=np.ascontiguousarray(stacked[:, 0], dtype=np.float64),
            q_med=np.ascontiguousarray(stacked[:, 1], dtype=np.float64),
            q_hi=np.ascontiguousarray(stacked[:, 2], dtype=np.float64),
        )

    def top_drivers(
        self,
        X_row: pd.DataFrame | NDArray[np.float64],  # noqa: N803
        *,
        top_n: int = 5,
    ) -> list[tuple[str, float]]:
        """Return top `top_n` TreeSHAP feature contributions (bps) from median booster."""
        if not self._boosters:
            raise DataValidationError("SpreadQuantileModel must be fit or loaded first.")
        X_arr, _ = _to_matrix(X_row)  # noqa: N806
        if X_arr.shape[0] != 1 or X_arr.shape[1] != self._n_features:
            raise DataValidationError(
                "top_drivers expects a single row matching training features."
            )
        contrib = np.asarray(
            self._boosters["q_med"].predict(X_arr, pred_contrib=True), dtype=np.float64
        )[0]
        # Final entry is the baseline intercept; slice only feature contributions.
        feat_contribs = contrib[: self._n_features]
        ranked = sorted(
            zip(self._feature_names, (float(v) for v in feat_contribs), strict=True),
            key=lambda item: (-abs(item[1]), item[0]),
        )
        return ranked[:top_n]

    def save(self, directory: Path) -> None:
        """Persist boosters in LightGBM text format alongside JSON metadata."""
        if not self._boosters:
            raise DataValidationError("Cannot save an unfitted SpreadQuantileModel.")
        if directory.suffix.lower() in FORBIDDEN_MODEL_SUFFIXES:
            raise DataValidationError("Pickle/joblib model formats are forbidden.")
        directory.mkdir(parents=True, exist_ok=True)
        for key in ("q_lo", "q_med", "q_hi"):
            self._boosters[key].save_model(str(directory / f"{key}.txt"))
        meta = {
            "alphas": list(self._alphas),
            "seed": self._seed,
            "n_features": self._n_features,
            "n_estimators": self._n_estimators,
            "feature_names": list(self._feature_names),
        }
        (directory / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> SpreadQuantileModel:
        """Load boosters strictly from LightGBM text format; rejects pickle files."""
        if directory.suffix.lower() in FORBIDDEN_MODEL_SUFFIXES:
            raise DataValidationError("Refusing to load pickle/joblib model files.")
        meta_path = directory / "metadata.json"
        if not directory.is_dir() or not meta_path.is_file():
            raise DataValidationError(f"Invalid model directory '{directory}'.")

        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        instance = cls(n_estimators=int(meta["n_estimators"]))
        alphas_list = [float(a) for a in meta["alphas"]]
        if len(alphas_list) != 3:
            raise DataValidationError("Corrupted metadata.json: expected 3 alphas.")
        instance._alphas = (alphas_list[0], alphas_list[1], alphas_list[2])
        instance._seed = int(meta["seed"])
        instance._n_features = int(meta["n_features"])
        instance._feature_names = tuple(str(name) for name in meta["feature_names"])

        boosters: dict[str, lgb.Booster] = {}
        for key in ("q_lo", "q_med", "q_hi"):
            model_path = directory / f"{key}.txt"
            _check_text_model_file(model_path)
            booster = lgb.Booster(model_file=str(model_path))
            if math.isnan(float(booster.predict(np.zeros((1, instance._n_features)))[0])):
                raise DataValidationError(f"Loaded booster '{key}' produced NaN.")
            boosters[key] = booster
        instance._boosters = boosters
        return instance
