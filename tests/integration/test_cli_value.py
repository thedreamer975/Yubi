"""Integration test for CLI `value` command using sample CSVs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spreadconformal.cli import main
from spreadconformal.errors import ConfigError


def test_cli_value_command_produces_valid_json(
    repo_root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`spreadconformal value` loads CSVs, fits engine, values bonds, and writes JSON."""
    sample_dir = repo_root / "data" / "sample"
    out_file = tmp_path / "valuations.json"

    monkeypatch.setenv("SPREADCONF_DATA_DIR", str(sample_dir))
    monkeypatch.setenv("SPREADCONF_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("SPREADCONF_N_MIN_SEGMENT", "20")

    rc = main(
        [
            "value",
            "--bonds",
            "bonds.csv",
            "--trades",
            "trades.csv",
            "--curve",
            "curve.csv",
            "--asof",
            "2025-04-25",
            "--out",
            "valuations.json",
            "--alpha",
            "0.10",
            "--seed",
            "1337",
        ]
    )
    assert rc == 0
    assert out_file.exists()
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["asof"] == "2025-04-25"
    assert len(payload["valuations"]) == 30
    assert any(v["status"] == "OK" for v in payload["valuations"])

    # Path traversal out of DATA_DIR must fail with ConfigError
    with pytest.raises(ConfigError):
        main(
            [
                "value",
                "--bonds",
                "../../outside.csv",
                "--trades",
                "trades.csv",
                "--curve",
                "curve.csv",
                "--asof",
                "2025-04-25",
                "--out",
                "valuations.json",
            ]
        )
