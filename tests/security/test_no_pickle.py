"""Security tests for LightGBM text-only persistence and pickle rejection (B-3)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from spreadconformal.errors import DataValidationError
from spreadconformal.models.quantile_gbm import SpreadQuantileModel


def test_text_persistence_roundtrip_and_rejects_pickle(tmp_path: Path) -> None:
    """Models save/load in LightGBM text format and refuse pickle artifacts."""
    rng = np.random.default_rng(11)
    x_mat = rng.normal(size=(120, 4))
    y = 70.0 + 10.0 * x_mat[:, 0] + rng.normal(scale=5.0, size=120)

    model = SpreadQuantileModel().fit(x_mat, y, seed=7)
    save_dir = tmp_path / "model_text"
    model.save(save_dir)

    assert (save_dir / "metadata.json").exists()
    assert (save_dir / "q_lo.txt").exists()
    assert (save_dir / "q_med.txt").exists()
    assert (save_dir / "q_hi.txt").exists()
    assert "tree" in (save_dir / "q_med.txt").read_text(encoding="utf-8")

    loaded = SpreadQuantileModel.load(save_dir)
    p_orig = model.predict(x_mat[:10])
    p_load = loaded.predict(x_mat[:10])
    assert np.allclose(p_orig.q_lo, p_load.q_lo, atol=1e-12)
    assert np.allclose(p_orig.q_med, p_load.q_med, atol=1e-12)
    assert np.allclose(p_orig.q_hi, p_load.q_hi, atol=1e-12)

    # Reject .pkl path or binary pickle payload disguised in a model directory
    fake_pkl = tmp_path / "evil.pkl"
    fake_pkl.write_bytes(b"\x80\x04\x95\x00\x00\x00\x00\x00\x00\x00.")
    with pytest.raises(DataValidationError):
        SpreadQuantileModel.load(fake_pkl)

    poison_dir = tmp_path / "poison_dir"
    poison_dir.mkdir()
    (poison_dir / "metadata.json").write_text(
        (save_dir / "metadata.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (poison_dir / "q_lo.txt").write_bytes(b"\x80\x04evil_pickle_payload")
    (poison_dir / "q_med.txt").write_bytes(b"\x80\x04evil_pickle_payload")
    (poison_dir / "q_hi.txt").write_bytes(b"\x80\x04evil_pickle_payload")
    with pytest.raises(DataValidationError):
        SpreadQuantileModel.load(poison_dir)
