"""Walk-forward evaluation, quantitative metrics, shock stress tests, and HTML reporting."""

from __future__ import annotations

from spreadconformal.eval.metrics import (
    EvalSummary,
    LiquidityWidthRow,
    SegmentEval,
    coverage_rate,
    latency_percentiles,
    mae,
    mean_width,
    pinball_loss,
    rmse,
    segment_metrics,
    winkler_score,
)
from spreadconformal.eval.report import write_html_report, write_summary_json
from spreadconformal.eval.shocks import ShockComparisonResult, run_shock_experiment
from spreadconformal.eval.walkforward import (
    ReliabilityBin,
    WalkForwardFold,
    WalkForwardResult,
    make_expanding_folds,
    run_walkforward,
)

__all__ = [
    "EvalSummary",
    "LiquidityWidthRow",
    "ReliabilityBin",
    "SegmentEval",
    "ShockComparisonResult",
    "WalkForwardFold",
    "WalkForwardResult",
    "coverage_rate",
    "latency_percentiles",
    "mae",
    "make_expanding_folds",
    "mean_width",
    "pinball_loss",
    "rmse",
    "run_shock_experiment",
    "run_walkforward",
    "segment_metrics",
    "winkler_score",
    "write_html_report",
    "write_summary_json",
]
