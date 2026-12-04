"""Tests for expanding walk-forward splits, shock experiments, and HTML report."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from spreadconformal.config import Settings
from spreadconformal.data.synthetic import generate_synthetic
from spreadconformal.eval.report import write_html_report
from spreadconformal.eval.shocks import run_shock_experiment
from spreadconformal.eval.walkforward import make_expanding_folds, run_walkforward


def test_expanding_walkforward_folds_are_strictly_time_ordered() -> None:
    """Every fold satisfies max(train) < min(cal) <= max(cal) < min(test) with expanding train."""
    start = date(2025, 1, 1)
    dates = [start + timedelta(days=i) for i in range(120)]
    folds = make_expanding_folds(dates, n_folds=3, min_train_days=40, cal_days=20, test_days=15)

    assert len(folds) == 3
    for idx, fold in enumerate(folds):
        assert max(fold.train_dates) < min(fold.cal_dates)
        assert max(fold.cal_dates) < min(fold.test_dates)
        if idx > 0:
            assert len(fold.train_dates) > len(folds[idx - 1].train_dates)


def test_walkforward_shocks_and_self_contained_html_report(tmp_path: Path) -> None:
    """Walk-forward, shock ACI comparison, and self-contained HTML report run cleanly."""
    cfg = Settings(_env_file=None, n_min_segment=20, aci_gamma=0.02, seed=1337)
    ds = generate_synthetic(n_bonds=35, n_days=120, seed=1337, start_date=date(2025, 1, 1))

    wf = run_walkforward(ds, cfg, n_folds=2, min_train_days=45, cal_days=25, test_days=15)
    assert 0.84 <= wf.summary.marginal_coverage <= 0.96
    assert wf.summary.avg_width_bps > 0.0
    assert len(wf.reliability_bins) >= 4
    assert len(wf.summary.segment_rows) > 0

    shock = run_shock_experiment(cfg, n_bonds=25, n_days=110, seed=1337)
    assert shock.post_shock_aci_cov >= shock.post_shock_static_cov
    assert shock.post_shock_aci_cov >= 0.80

    html_path = write_html_report(wf, shock, cfg, tmp_path / "report.html")
    assert html_path.exists()
    html = html_path.read_text(encoding="utf-8")
    assert "Spread-Conformal Evaluation Report" in html
    assert "<svg" in html
    assert "http://" not in html and "https://" not in html
