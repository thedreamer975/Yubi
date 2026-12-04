"""Command-line interface for Spread-Conformal."""

from __future__ import annotations

import argparse
import json
import logging
from collections.abc import Sequence
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import Any

from spreadconformal.config import (
    Settings,
    configure_logging,
    log_effective_config,
    resolve_confined_path,
)
from spreadconformal.data.loader import build_snapshot, load_bonds, load_curve, load_trades
from spreadconformal.data.synthetic import generate_synthetic
from spreadconformal.engine.valuation import ValuationEngine
from spreadconformal.eval.report import write_html_report, write_summary_json
from spreadconformal.eval.shocks import run_shock_experiment
from spreadconformal.eval.walkforward import run_walkforward


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="spreadconformal",
        description="Distribution-free conformal valuation for illiquid bonds.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("smoke", help="Verify package configuration and exit.")
    subparsers.add_parser("run", help="Run the end-to-end sample pipeline.")

    val_parser = subparsers.add_parser("value", help="Value bonds from CSV inputs as of a date.")
    val_parser.add_argument("--bonds", required=True, help="Path to bonds CSV inside data_dir.")
    val_parser.add_argument("--trades", required=True, help="Path to trades CSV inside data_dir.")
    val_parser.add_argument("--curve", required=True, help="Path to curve CSV inside data_dir.")
    val_parser.add_argument("--asof", required=True, help="Valuation date (YYYY-MM-DD).")
    val_parser.add_argument("--out", required=True, help="Output JSON path inside output_dir.")
    val_parser.add_argument("--alpha", type=float, default=None, help="Override miscoverage alpha.")
    val_parser.add_argument("--seed", type=int, default=None, help="Override random seed.")
    return parser


def _json_default(obj: Any) -> Any:
    if isinstance(obj, date):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def _run_value(args: argparse.Namespace, cfg: Settings) -> int:
    overrides: dict[str, Any] = {}
    if args.alpha is not None:
        overrides["alpha"] = float(args.alpha)
    if args.seed is not None:
        overrides["seed"] = int(args.seed)
    effective_cfg = Settings(**{**cfg.model_dump(), **overrides}) if overrides else cfg

    asof = date.fromisoformat(str(args.asof))
    data_dir = effective_cfg.data_dir.resolve()
    out_dir = effective_cfg.output_dir.resolve()

    b_res = load_bonds(
        Path(str(args.bonds)),
        base_dir=data_dir,
        max_file_mb=effective_cfg.max_file_mb,
        max_rows=effective_cfg.max_rows,
        strict=True,
    )
    t_res = load_trades(
        Path(str(args.trades)),
        base_dir=data_dir,
        max_file_mb=effective_cfg.max_file_mb,
        max_rows=effective_cfg.max_rows,
        strict=True,
    )
    c_res = load_curve(
        Path(str(args.curve)),
        base_dir=data_dir,
        max_file_mb=effective_cfg.max_file_mb,
        max_rows=effective_cfg.max_rows,
        strict=True,
    )
    snapshot = build_snapshot(b_res, t_res, c_res)
    engine = ValuationEngine.fit(snapshot, effective_cfg, seed=effective_cfg.seed, asof=asof)
    valuations = engine.value(sorted(snapshot.bonds.keys()), asof)

    out_path = resolve_confined_path(Path(str(args.out)), out_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "asof": asof.isoformat(),
        "alpha": effective_cfg.alpha,
        "seed": effective_cfg.seed,
        "valuations": [asdict(v) for v in valuations],
    }
    out_path.write_text(json.dumps(payload, indent=2, default=_json_default), encoding="utf-8")
    return 0


def _run_pipeline(cfg: Settings, logger: logging.Logger) -> int:
    """Run end-to-end sample ingestion, walk-forward calibration, shock stress, and reporting."""
    sample_dir = cfg.data_dir.resolve() / "sample"
    if (sample_dir / "bonds.csv").is_file():
        snap = build_snapshot(
            load_bonds(Path("bonds.csv"), base_dir=sample_dir, strict=True),
            load_trades(Path("trades.csv"), base_dir=sample_dir, strict=True),
            load_curve(Path("curve.csv"), base_dir=sample_dir, strict=True),
        )
        asof = max(snap.curves.keys())
        eng = ValuationEngine.fit(snap, cfg, seed=cfg.seed, asof=asof)
        sample_vals = eng.value(sorted(snap.bonds.keys()), asof)
        logger.info("sample_csv_valuations=%d", len(sample_vals))

    ds = generate_synthetic(n_bonds=40, n_days=120, seed=cfg.seed)
    wf = run_walkforward(ds, cfg, n_folds=3, min_train_days=45, cal_days=25, test_days=12)
    shock = run_shock_experiment(cfg, n_bonds=25, n_days=105, seed=cfg.seed)

    out_dir = cfg.output_dir.resolve()
    report_path = resolve_confined_path(Path("report.html"), out_dir)
    summary_path = resolve_confined_path(Path("summary.json"), out_dir)
    write_html_report(wf, shock, cfg, report_path)
    write_summary_json(wf, shock, summary_path)

    s = wf.summary
    print(
        f"marginal_coverage={s.marginal_coverage:.4f} "
        f"answered_coverage={s.coverage_on_answered:.4f} "
        f"abstention_rate={s.abstention_rate:.4f} "
        f"avg_width_bps={s.avg_width_bps:.2f} "
        f"mae_spread_bps={s.mae_spread_bps:.2f} "
        f"last_trade_mae={s.last_trade_mae_spread_bps:.2f} "
        f"matrix_mae={s.matrix_mae_spread_bps:.2f}"
    )
    print("ok")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning process exit code."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    cfg = Settings()
    configure_logging(cfg.log_level)
    logger = logging.getLogger("spreadconformal.cli")
    log_effective_config(cfg, logger)

    if args.command == "smoke":
        print("ok")
        return 0

    if args.command == "run":
        return _run_pipeline(cfg, logger)

    if args.command == "value":
        return _run_value(args, cfg)

    return 2  # pragma: no cover


if __name__ == "__main__":
    raise SystemExit(main())
