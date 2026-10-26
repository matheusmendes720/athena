"""Fixtures do escopo athena."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# o cliente do modelo (MiniMax) mora no escopo do canal
TELEGRAM_SRC = Path(__file__).resolve().parents[2] / "telegram" / "src"
if TELEGRAM_SRC.exists() and str(TELEGRAM_SRC) not in sys.path:
    sys.path.insert(0, str(TELEGRAM_SRC))

from athena.core import paths  # noqa: E402


@pytest.fixture(scope="session")
def repo() -> Path:
    return paths.repo_root()
