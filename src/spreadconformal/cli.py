"""Command-line interface for Spread-Conformal."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Sequence

from spreadconformal.config import Settings, configure_logging, log_effective_config


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="spreadconformal",
        description="Distribution-free conformal valuation for illiquid bonds.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("smoke", help="Verify package configuration and exit.")
    subparsers.add_parser("run", help="Run the end-to-end sample pipeline.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning process exit code."""
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    cfg = Settings()
    configure_logging(cfg.log_level)
    logger = logging.getLogger("spreadconformal.cli")
    log_effective_config(cfg, logger)

    if args.command in {"smoke", "run"}:
        # M0 stub; full end-to-end valuation pipeline lands in M7/M8.
        print("ok")
        return 0

    return 2  # pragma: no cover


if __name__ == "__main__":
    raise SystemExit(main())
