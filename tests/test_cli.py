"""O CLI da Athena responde sem as deps de runtime."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"


def _run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "athena", *args],
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin:/usr/local/bin"},
    )


def test_help_exits_zero() -> None:
    r = _run("--help")
    assert r.returncode == 0


def test_version_exits_zero() -> None:
    r = _run("--version")
    assert r.returncode == 0


def test_validate_contracts_exits_zero() -> None:
    r = _run("validate-contracts")
    assert r.returncode == 0, r.stdout + r.stderr


def test_paths_exits_zero_and_shows_the_vault() -> None:
    r = _run("paths")
    assert r.returncode == 0
    assert "vault" in r.stdout.lower()
