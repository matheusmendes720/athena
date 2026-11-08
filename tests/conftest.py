"""Fixtures do escopo athena."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# ⚠️ **A suite da Athena nao depende do escopo do canal** (medido 2026-11-04).
# Antes o `conftest` metia `telegram/src` no `sys.path` porque o cliente do
# modelo vivia la ⇒ uma **dependencia cross-scope** remendada a mao, e o
# `wheel` nao a levava ⇒ no artefacto a resposta saia vazia. ⇒ o cliente
# passou para dentro do pacote (`athena/llm.py`) ⇒ **esta linha desapareceu**.

from athena.core import paths  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _journal_isolado(tmp_path_factory):
    """A suite nao escreve no journal **real**.

    O registo do dono (`athena/memory/turns.jsonl`) nao e um destino de teste:
    um turno de teste ("embedding vector dimensions") no registo real seria
    ruido que ninguem consegue distinguir de um turno de verdade.
    """
    p = tmp_path_factory.mktemp("journal") / "turns.jsonl"
    os.environ["ATHENA_TURN_JOURNAL"] = str(p)
    yield p


@pytest.fixture(scope="session")
def repo() -> Path:
    return paths.repo_root()
