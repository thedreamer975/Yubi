"""Tests for strict dependency pinning, lockfile hashes, and container image pins (E-2)."""

from __future__ import annotations

import re
from pathlib import Path

PIN_PATTERN = re.compile(r"^[A-Za-z0-9_.\-]+(\[[A-Za-z0-9_,\-]+\])?==[A-Za-z0-9_.+!\-]+$")


def _check_requirements_in(path: Path) -> None:
    assert path.exists(), f"Missing {path.name}"
    lines = path.read_text(encoding="utf-8").splitlines()
    pkg_lines = []
    for raw in lines:
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-r ") or line.startswith("--"):
            continue
        pkg_lines.append(line)
        assert PIN_PATTERN.match(line), (
            f"Unpinned or invalid dependency spec in {path.name}: {line}"
        )
        assert "git+" not in line and "http://" not in line and "https://" not in line
    assert pkg_lines, f"{path.name} contains no pinned packages"


def _check_lockfile_hashes(path: Path) -> None:
    assert path.exists(), f"Missing lockfile {path.name}"
    text = path.read_text(encoding="utf-8")
    assert text.strip(), f"Empty lockfile {path.name}"
    assert "--hash=sha256:" in text, f"Lockfile {path.name} lacks sha256 hashes"

    # Every top-level package line must be followed by at least one hash line.
    lines = text.splitlines()
    i = 0
    found_pkg = False
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("-"):
            i += 1
            continue
        if not lines[i].startswith(" "):
            found_pkg = True
            block = [lines[i]]
            j = i + 1
            while j < len(lines) and (
                lines[j].startswith(" ") or lines[j].strip().startswith("--hash=")
            ):
                block.append(lines[j])
                j += 1
            block_text = "\n".join(block)
            assert "==" in block[0], f"Lock entry missing == in {path.name}: {block[0]}"
            assert "--hash=sha256:" in block_text, (
                f"Lock entry missing hash in {path.name}: {block[0]}"
            )
            i = j
        else:
            i += 1
    assert found_pkg, f"No locked packages parsed in {path.name}"


def test_requirements_pinned_and_hashed(repo_root: Path) -> None:
    """requirements*.in use == pins and requirements*.lock include sha256 hashes."""
    _check_requirements_in(repo_root / "requirements.in")
    _check_requirements_in(repo_root / "requirements-dev.in")
    _check_lockfile_hashes(repo_root / "requirements.lock")
    _check_lockfile_hashes(repo_root / "requirements-dev.lock")


def test_dockerfile_pins_base_image(repo_root: Path) -> None:
    """Dockerfile must pin base image explicitly and never use :latest."""
    dockerfile = repo_root / "Dockerfile"
    assert dockerfile.exists(), "Missing Dockerfile"
    from_lines = [
        line.strip()
        for line in dockerfile.read_text(encoding="utf-8").splitlines()
        if line.strip().upper().startswith("FROM ")
    ]
    assert from_lines, "Dockerfile has no FROM instruction"
    for line in from_lines:
        assert ":latest" not in line.lower(), f"Dockerfile uses unpinned :latest: {line}"
        image_ref = line.split()[1]
        assert ":" in image_ref or "@sha256:" in image_ref, f"Unpinned base image: {line}"
