"""Recuperacao hibrida: BM25 + denso + grafo, fundidos por RRF.

RRF consome RANK, nao score: escala-livre e agnostico ao modelo de
embedding. O grafo entra DEPOIS da primeira fusao, com peso 0.5, para
ELEVAR um documento ja plausivel — nunca introduzir um.

O motor vive em retrieval/vaultsearch.py (W2, promovido em 2026-10-26).
Este modulo e a casca que o expoe para o bot.

**Spec:** docs/specs/SPEC-03-retrieve.md
"""

from __future__ import annotations

import importlib.util
import os
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from athena.core import paths
from athena import feedback

#: o motor ja carregado (import por caminho: `retrieval/` nao e pacote)
_ENGINE = None
_ENGINE_TRIED = False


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


def _load_engine():
    """Carrega `retrieval/vaultsearch.py` por caminho (nao e pacote installed)."""
    global _ENGINE, _ENGINE_TRIED
    if _ENGINE_TRIED:
        return _ENGINE
    _ENGINE_TRIED = True
    path = Path(os.environ.get("ATHENA_ENGINE_PATH") or (paths.retrieval_dir() / "vaultsearch.py"))
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("athena_vaultsearch", path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _ENGINE = mod
    return _ENGINE


def _feedback_features() -> dict:
    """As features de feedback (S6) — o log e a fonte; o derivado e cache."""
    try:
        return feedback.features()
    except Exception:
        return {}


def _expand_search(con, engine, terms: str) -> list[dict]:
    """O segundo passo do S6: a busca pelos termos da **expansao**.

    Devolve vazio quando nao ha "incompleto" — a busca extra so acontece
    quando o dono pediu.
    """
    if not terms:
        return []
    try:
        raw, _stats = engine.search(con, terms, k=10)
    except Exception:
        return []
    return list(raw)


def retrieve(query: str, plan, index_path: Path | None = None) -> Result:
    """Recupera usando o motor promovido.

    Degrada em vez de quebrar: motor ausente, indice ausente ou braco pedido
    e nao disponivel viram `degraded` — nunca resultado inventado.
    """
    engine = _load_engine()
    if engine is None:
        return Result(degraded=["motor"])

    index = Path(index_path) if index_path else paths.index_path()
    if not index.exists():
        return Result(degraded=["indice"])

    k = int(getattr(plan, "k", 0) or 0) or 20
    # o motor carrega os caps do SPEC-03 (1 hop, 12 sementes, 40 notas);
    # o plano nao pode afrouxar o hop
    if getattr(plan, "hops", 1) != 1:
        engine.GRAPH_HOPS = 1

    feats = _feedback_features()
    expand_terms = feedback.expansion_terms(feats)

    con = sqlite3.connect(f"file:{index.as_posix()}?mode=ro", uri=True)
    try:
        raw, stats = engine.search(con, query, k=k)
        expand_raw = _expand_search(con, engine, expand_terms)
    finally:
        con.close()

    arms: list[str] = []
    if stats.get("bm25_hits"):
        arms.append("bm25")
    if stats.get("vector_hits"):
        arms.append("dense")
    if stats.get("graph_notes"):
        arms.append("graph")

    wanted = set(getattr(plan, "arms", ()) or ())
    degraded = [a for a in ("bm25", "dense", "graph") if a in wanted and a not in arms]

    cands: list[Candidate] = []
    for i, r in enumerate(raw, start=1):
        text = " ".join((r.get("text") or "").split())
        cands.append(Candidate(
            note=r.get("path") or "",
            chunk_id=r.get("chunk_id"),
            rank_graph=1 if r.get("from_graph") else None,
            fused=float(r.get("rrf_score") or 0.0),
            snippet=text[:280],
        ))

    # --- S6: o feedback do dono pesa (e o indice nunca e reescrito) ------
    if feats.get("notes"):
        cands = feedback.apply_penalty(cands, feats)

    if expand_terms and expand_raw:
        vistos = {c.chunk_id for c in cands}
        for r in expand_raw:
            if r.get("chunk_id") in vistos:
                continue
            vistos.add(r.get("chunk_id"))
            cands.append(Candidate(
                note=r.get("path") or "",
                chunk_id=r.get("chunk_id"),
                rank_graph=1 if r.get("from_graph") else None,
                fused=float(r.get("rrf_score") or 0.0),
                snippet=" ".join((r.get("text") or "").split())[:280],
            ))

    return Result(
        candidates=cands,
        arms_used=tuple(arms),
        notes_reached=len({r.get("note_id") for r in raw}),
        edges_traversed=0,  # o motor nao expoe a contagem de arestas
        degraded=degraded,
    )
