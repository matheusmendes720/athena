"""Recuperacao hibrida: BM25 + denso + grafo, fundidos por RRF.

RRF consome RANK, nao score: escala-livre e agnostico ao modelo de
embedding. O grafo entra DEPOIS da primeira fusao, com peso 0.5, para
ELEVAR um documento ja plausivel — nunca introduzir um.

O motor vive em retrieval/vaultsearch.py (W2). Este modulo e a casca
que o expoe para o bot.

**Spec:** docs/specs/SPEC-03-retrieve.md
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence


@dataclass(frozen=True)
class Candidate:
    """Um candidato, com o rank de cada braco."""

    note: str
    chunk_id: int | None = None
    rank_bm25: int | None = None
    rank_dense: int | None = None
    rank_graph: int | None = None
    fused: float = 0.0
    snippet: str = ""


@dataclass
class Result:
    """O resultado de uma recuperacao."""

    candidates: list[Candidate] = field(default_factory=list)
    arms_used: tuple[str, ...] = ()
    notes_reached: int = 0
    edges_traversed: int = 0
    degraded: list[str] = field(default_factory=list)


def retrieve(query: str, plan, index_path: Path | None = None) -> Result:
    """Recupera usando o motor promovido.

    TODO(SPEC-03): ligar no vaultsearch.py (W2). ate la, a casca existe e
    devolve vazio — sem fingir resultado.
    """
    raise NotImplementedError("SPEC-03: o motor de retrieval ainda nao foi promovido")
