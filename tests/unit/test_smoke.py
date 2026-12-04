"""Smoke tests for package structure and CLI entry point."""

from __future__ import annotations


def test_package_imports() -> None:
    """Core M0 modules import cleanly and expose expected symbols."""
    import spreadconformal
    from spreadconformal import cli, config, errors

    assert hasattr(spreadconformal, "__version__")
    assert hasattr(config, "Settings")
    assert hasattr(errors, "PricingError")
    assert hasattr(errors, "DataValidationError")
    assert hasattr(errors, "InsufficientEvidence")
    assert hasattr(cli, "main")


def test_cli_stub_runs(capsys: object) -> None:
    """CLI stub exits cleanly for M0 placeholder commands."""
    from spreadconformal.cli import main

    assert main(["smoke"]) == 0
    assert main(["run"]) == 0
