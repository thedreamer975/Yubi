"""Static AST checks for forbidden calls and environment variable reads (S-2)."""

from __future__ import annotations

import ast
from pathlib import Path

FORBIDDEN_BUILTINS = {"eval", "exec"}
FORBIDDEN_IMPORTS = {"pickle", "_pickle", "marshal"}


def _iter_src_files(repo_root: Path) -> list[Path]:
    src_dir = repo_root / "src" / "spreadconformal"
    assert src_dir.exists(), "Source directory missing"
    return sorted(src_dir.rglob("*.py"))


def test_no_forbidden_calls_in_src(repo_root: Path) -> None:
    """No eval, exec, pickle, marshal, unsafe yaml.load, or shell=True in src/."""
    for path in _iter_src_files(repo_root):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in FORBIDDEN_IMPORTS, (
                        f"Forbidden import {alias.name} in {path}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in FORBIDDEN_IMPORTS, (
                    f"Forbidden import from {node.module} in {path}"
                )
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_BUILTINS:
                    raise AssertionError(f"Forbidden call {node.func.id}() in {path}")
                if isinstance(node.func, ast.Attribute):
                    if (
                        isinstance(node.func.value, ast.Name)
                        and node.func.value.id == "yaml"
                        and node.func.attr == "load"
                    ):
                        raise AssertionError(f"Unsafe yaml.load() in {path}; use safe_load")
                    if isinstance(node.func.value, ast.Name) and node.func.value.id == "subprocess":
                        for kw in node.keywords:
                            is_shell_true = (
                                kw.arg == "shell"
                                and isinstance(kw.value, ast.Constant)
                                and kw.value.value is True
                            )
                            if is_shell_true:
                                raise AssertionError(f"subprocess(..., shell=True) in {path}")


def test_no_os_environ_outside_config(repo_root: Path) -> None:
    """All environment variable reads must go through config.py Settings."""
    for path in _iter_src_files(repo_root):
        if path.name == "config.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "os"
                and node.attr in {"environ", "getenv"}
            ):
                raise AssertionError(f"Direct os.{node.attr} read outside config.py in {path}")
