"""Integration test for one-command end-to-end sample evaluation (E-1)."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from spreadconformal.cli import main


def test_cli_module_entrypoint_executes_main() -> None:
    """Running `python -m spreadconformal.cli smoke` actually executes main()."""
    proc = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "spreadconformal.cli", "smoke"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "ok" in proc.stdout


def test_one_command_run_completes_under_180s_and_writes_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`spreadconformal run` executes end-to-end in < 180s and writes HTML & JSON artifacts."""
    monkeypatch.setenv("SPREADCONF_OUTPUT_DIR", str(tmp_path))
    monkeypatch.setenv("SPREADCONF_N_MIN_SEGMENT", "25")

    t0 = time.perf_counter()
    rc = main(["run"])
    elapsed = time.perf_counter() - t0

    assert rc == 0
    assert elapsed < 180.0

    report_path = tmp_path / "report.html"
    summary_path = tmp_path / "summary.json"
    assert report_path.exists()
    assert summary_path.exists()

    html = report_path.read_text(encoding="utf-8")
    assert "<svg" in html
    assert "http://" not in html and "https://" not in html

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert 0.80 <= summary["marginal_coverage"] <= 0.98
    assert summary["mae_spread_bps"] < summary["last_trade_mae_spread_bps"]
