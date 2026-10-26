"""A casca de retrieve fala com o motor promovido (W2)."""

from __future__ import annotations

import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from athena.planner import Plan  # noqa: E402
from athena.retrieve import retrieve  # noqa: E402


def test_degrada_sem_indice(tmp_path):
    r = retrieve("qualquer", Plan(), index_path=tmp_path / "nao-existe.sqlite")
    assert r.candidates == []
    assert r.degraded == ["indice"]


def test_traz_resultado_real_do_indice():
    """Se o indice existir, a recuperacao tem que devolver chunk real do vault."""
    from athena.core import paths

    if not paths.index_path().exists():
        import pytest

        pytest.skip("indice ausente (derivado, fora do git) — rode `python retrieval/vaultsearch.py --build`")

    r = retrieve("embedding vector dimensions", Plan())
    assert r.candidates, "a recuperacao devolveu vazio com o indice presente"
    assert r.arms_used, "nenhum braco reportado"
    assert all(c.note for c in r.candidates), "candidato sem caminho de nota"
    # o braco denso nao tem provider ainda (D-3): tem que aparecer como degradado
    assert "dense" in r.degraded
