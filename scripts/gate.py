"""Cross-platform task runner mirroring Makefile targets for local/CI gates."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

SECRET_PATTERNS = [
    re.compile(r"(?i)(api_key|secret_key|password|token)\s*=\s*['\"][^'\"]{8,}['\"]"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
]


def _run(cmd: list[str]) -> None:
    print(f"+ {' '.join(cmd)}", flush=True)
    result = subprocess.run(cmd, cwd=REPO_ROOT, check=False)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def cmd_lint() -> None:
    _run([sys.executable, "-m", "ruff", "check", "src", "tests"])
    _run([sys.executable, "-m", "ruff", "format", "--check", "src", "tests"])
    _run([sys.executable, "-m", "mypy", "--strict", "src/spreadconformal"])


def cmd_test() -> None:
    _run(
        [
            sys.executable,
            "-m",
            "pytest",
            "--cov=spreadconformal",
            "--cov-report=term-missing",
        ]
    )


def cmd_secret_scan() -> None:
    """Scan tracked source, test, and config files for accidental secrets."""
    scan_dirs = [REPO_ROOT / "src", REPO_ROOT / "tests", REPO_ROOT / "scripts"]
    findings: list[str] = []
    for folder in scan_dirs:
        if not folder.exists():
            continue
        for path in sorted(folder.rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for idx, line in enumerate(text.splitlines(), start=1):
                for pat in SECRET_PATTERNS:
                    if pat.search(line):
                        findings.append(f"{path.relative_to(REPO_ROOT)}:{idx}")
    if findings:
        print("Potential secrets detected:", ", ".join(findings), file=sys.stderr)
        raise SystemExit(1)
    print("Secret scan passed (0 findings).")


def cmd_security(*, skip_pip_audit: bool = False) -> None:
    _run([sys.executable, "-m", "bandit", "-r", "src", "-q"])
    _run([sys.executable, "-m", "pytest", "tests/security"])
    cmd_secret_scan()
    if not skip_pip_audit:
        _run(
            [
                sys.executable,
                "-m",
                "pip_audit",
                "--no-deps",
                "--disable-pip",
                "-r",
                "requirements.lock",
            ]
        )


def cmd_deps_check() -> None:
    _run([sys.executable, "-m", "pip", "check"])


def cmd_run() -> None:
    _run([sys.executable, "-m", "spreadconformal.cli", "run"])


def cmd_lock(upgrade: bool = False) -> None:
    extra = ["--upgrade"] if upgrade else []
    _run(
        [
            sys.executable,
            "-m",
            "piptools",
            "compile",
            "--generate-hashes",
            "--allow-unsafe",
            *extra,
            "-o",
            "requirements.lock",
            "requirements.in",
        ]
    )
    _run(
        [
            sys.executable,
            "-m",
            "piptools",
            "compile",
            "--generate-hashes",
            "--allow-unsafe",
            *extra,
            "-o",
            "requirements-dev.lock",
            "requirements-dev.in",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Spread-Conformal gate runner")
    parser.add_argument(
        "target",
        choices=["lint", "test", "security", "gate", "run", "deps-check", "lock", "lock-upgrade"],
    )
    parser.add_argument(
        "--skip-pip-audit",
        action="store_true",
        help="Skip online pip-audit (run separately when network is restricted).",
    )
    args = parser.parse_args()

    if args.target == "lint":
        cmd_lint()
    elif args.target == "test":
        cmd_test()
    elif args.target == "security":
        cmd_security(skip_pip_audit=args.skip_pip_audit)
    elif args.target == "gate":
        cmd_lint()
        cmd_test()
        cmd_security(skip_pip_audit=args.skip_pip_audit)
    elif args.target == "run":
        cmd_run()
    elif args.target == "deps-check":
        cmd_deps_check()
    elif args.target == "lock":
        cmd_lock(upgrade=False)
    elif args.target == "lock-upgrade":
        cmd_lock(upgrade=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
