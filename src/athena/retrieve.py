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
#: o embedder da consulta (o `qvec` do braco denso) — carregado uma vez
_EMBEDDER = None
_EMBEDDER_TRIED = False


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
    #: o mesmo trecho, **com estrutura** (quebras de linha do chunk) — o
    #: excerto que o Mini App mostra. O `snippet` de cima e o achatado: e o
    #: que o modelo le e o que o juiz julga, e **nao se mexe** (mudar a forma
    #: dele mudaria o prompt e o veredito).
    snippet_md: str = ""
    heading: str = ""
    #: a secao **resolvida** do chunk (o `heading` cru pode ser vazio)
    section: str = ""
    evidence_hash: str = ""


@dataclass
class Result:
    """O resultado de uma recuperacao."""

    candidates: list[Candidate] = field(default_factory=list)
    arms_used: tuple[str, ...] = ()
    notes_reached: int = 0
    edges_traversed: int = 0
    hub_capped: bool = False
    degraded: list[str] = field(default_factory=list)


#: o limite do excerto **estruturado** (o que o Mini App mostra)
SNIPPET_MD_LIMIT = 400


def _excerpt_md(text: str, limit: int = SNIPPET_MD_LIMIT) -> str:
    """O excerto **com estrutura** — o que o Mini App mostra.

    ⚠️ Medido 2026-11-09: o `snippet` (achatado numa linha) e o que o modelo
    le e o que o juiz julga — **nao se mexe**. Este e o **outro** excerto: o
    mesmo texto com as quebras de linha do chunk, cortado numa palavra
    inteira e marcado com `…`.

    A diferenca era visivel no artefacto: as bullets vinham coladas
    (`- **Nao** escrevi ... - **Nao** implementei ...`), duas cabececas do
    chunk colavam uma na outra, e o corte a 280 caia a meio da palavra
    (`nada disso aparece em nenhuma outr`).
    """
    brutos = (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    # as linhas em branco **ficam** (sao os parrafos); so as repetidas somem
    linhas: list[str] = []
    for ln in brutos:
        ln = ln.rstrip()
        if not ln.strip() and (not linhas or not linhas[-1].strip()):
            continue
        linhas.append(ln)
    while linhas and not linhas[-1].strip():
        linhas.pop()
    if not linhas:
        return ""
    out: list[str] = []
    total = 0
    for ln in linhas:
        extra = len(ln) + (1 if out else 0)
        if total + extra <= limit:
            out.append(ln)
            total += extra
            continue
        # nao cabe inteiro: corta na ultima palavra que ainda cabe
        resto = limit - total - (1 if out else 0) - 1  # -1 pelo `…`
        corte = ln[:max(0, resto)]
        if " " in corte:
            corte = corte[: corte.rfind(" ")].rstrip()
        if corte:
            corte = _fecha_marcadores(corte)
            out.append(corte + "…")
        break
    return "\n".join(out)


def _fecha_marcadores(texto: str) -> str:
    """Fecha o que o corte deixou aberto.

    O corte a meio de uma linha pode deixar um `**` (ou um backtick) por
    fechar — e o Markdown renderizado mostrava o resto do excerto inteiro em
    negrito (ou em codigo). Medido 2026-11-09: `✅ **1.954 notas indexadas
    em 2,7 s com 66 MB…` com o `**` aberto.
    """
    if texto.count("**") % 2:
        texto += "**"
    if texto.count("`") % 2:
        texto += "`"
    return texto


def _load_engine():
    """Carrega `retrieval/vaultsearch.py` por caminho (nao e pacote installed)."""
    global _ENGINE, _ENGINE_TRIED
    if _ENGINE_TRIED:
        return _ENGINE
    _ENGINE_TRIED = True
    path = Path(os.environ.get("ATHENA_ENGINE_PATH") or paths.motor_path())
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("athena_vaultsearch", path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _ENGINE = mod
    return _ENGINE


def load_engine():
    """O motor carregado (o `retrieval/` nao e' um pacote installed).

    A porta publica do motor: o reparo do SH-1 precisa de `build()` e nao
    deve chamar um nome privado de outro modulo.
    """
    return _load_engine()


#: o braco denso foi **desligado** por um detector (o reparo do SH-2). Um
#: embedder que falha a cada turno e' um custo por turno: depois do reparo, o
#: turno deixa de tentar carregar o modelo e a resposta sai degradada.
_DENSE_OFF_REASON: str | None = None


def disable_dense(reason: str = "") -> str:
    """Desliga o braco denso (o reparo do SH-2) e devolve o motivo."""
    global _DENSE_OFF_REASON
    _DENSE_OFF_REASON = reason or "desligado pelo detector SH-2"
    return _DENSE_OFF_REASON


def enable_dense() -> None:
    """Volta a ligar o braco denso (usado quando o detector o dá por sao)."""
    global _DENSE_OFF_REASON
    _DENSE_OFF_REASON = None


def dense_enabled() -> bool:
    return _DENSE_OFF_REASON is None


def dense_off_reason() -> str | None:
    """O motivo do desligamento — ou None se o braco esta ligado."""
    return _DENSE_OFF_REASON


def _load_query_embedder():
    """Carrega `retrieval/embed_index.py` por caminho, como o motor.

    Devolve None quando o ficheiro nao existe (modo **artefacto**: o wheel so
    empacota o `vaultsearch.py`) ⇒ o denso degrada em vez de quebrar, que e' a
    regra do escopo.
    """
    global _EMBEDDER, _EMBEDDER_TRIED
    if _EMBEDDER_TRIED:
        return _EMBEDDER
    _EMBEDDER_TRIED = True
    engine = _load_engine()
    if engine is None:
        return None
    path = Path(getattr(engine, "__file__", "") or "")
    path = path.parent / "embed_index.py"
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("athena_embed_index", path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception:
        return None
    _EMBEDDER = mod
    return _EMBEDDER


def _query_vector(query: str):
    """O vector da **consulta** — o `qvec` que faltava ao braco denso.

    ⚠️ Medido a 2026-11-09: `search(con, query, k=k)` era chamado **sem**
    `qvec` ⇒ `vector_arm` nunca corria em producao, mesmo com o `vec_chunk`
    cheio, e o `eval` reportava `bracos: bm25, graph` + `degraded: dense`.
    E' este o elo que faz o terceiro braco existir de facto — medido: o
    `recall_at_20` passou de **0,4762** para **0,9048**.

    O modelo e' carregado **uma vez** por processo e a consulta custa ~50 ms
    depois disso. Qualquer falha devolve None: degradar, nunca quebrar.

    `ATHENA_DENSE_QUERY=0` desliga-o. A suite usa isso: carregar 2,2 GB de
    bge-m3 para testar logica de recuperacao tornaria o `pytest` refem de um
    modelo, e o `health`/`eval` ja cobrem o caminho real.

    ⚠️ E o reparo do **SH-2** tambem o desliga: `disable_dense()` impede que
    cada turno tente carregar um embedder que ja' falhou. O braco que nao
    dispara e' o braco que degrada (`degraded: ["dense"]`).
    """
    if _DENSE_OFF_REASON is not None:
        return None
    if (os.environ.get("ATHENA_DENSE_QUERY") or "").strip().lower() in {"0", "off", "false", "no"}:
        return None
    embedder = _load_query_embedder()
    if embedder is None:
        return None
    try:
        cached = getattr(embedder, "_QUERY_MODEL", None)
        if cached is None:
            cached = embedder.load_model()
            embedder._QUERY_MODEL = cached
        tokenizer, model, device = cached
        vecs, _ = embedder.embed_texts([query], tokenizer, model, device, batch_size=1)
        return vecs[0] if vecs else None
    except Exception:
        return None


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


def _resolve_sections(con, rows: list[dict]) -> dict[int, str]:
    """A secao de cada chunk candidato — **resolvida**, sem re-indexar.

    ⚠️ O motor devolve o `heading` cru e **nao** devolve o `is_frontmatter`
    (`vaultsearch.py:661`), e o chunk de frontmatter nasce com `heading = NULL`
    **por construcao** (`vaultsearch.py:314`). Medido em 2026-11-04 no indice
    vivo: **767 de 13 509 chunks (5,7%) sem heading** — 613 de frontmatter e
    153 de **preambulo** (o conteudo antes do primeiro H1/H2, que
    `split_headings` emite com `cur_head = None`, `vaultsearch.py:163`).

    ⇒ a secao resolve-se **em tempo de consulta**, sem tocar no indice:

    1. o chunk de **frontmatter** ⇒ `"frontmatter"` — o bloco YAML e um sitio
       real no ficheiro;
    2. o **preambulo** ⇒ o **primeiro heading abaixo** (a secao que ele
       introduz) — e um heading que existe no documento, nao um rotulo
       inventado (*"a citacao nunca inventa ancora nem hash"*, `cite.py`);
    3. uma nota **sem headings** ⇒ o **titulo** da nota (o nome do ficheiro,
       `vaultsearch.py:412`); sem titulo ⇒ `"preamble"`.

    ⚠️ O `heading_path` ("H1 > H2" breadcrumb) **existe no schema mas e
    sempre NULL** (100% medido) ⇒ usá-lo exige **re-index** ⇒ fica para
    depois (a camada mais barata primeiro).
    """
    ids = [r.get("chunk_id") for r in rows if r.get("chunk_id") is not None]
    if not ids:
        return {}
    ph = ",".join("?" * len(ids))
    secoes: dict[int, str] = {}
    sem_heading: list[tuple[int, int, int]] = []
    for cid, note_id, seq, heading, is_fm in con.execute(
        f"SELECT id, note_id, seq, heading, is_frontmatter FROM chunks WHERE id IN ({ph})",
        ids,
    ).fetchall():
        h = (heading or "").strip()
        if h:
            secoes[cid] = h
        elif is_fm:
            secoes[cid] = "frontmatter"
        else:
            sem_heading.append((cid, note_id, seq))
    if not sem_heading:
        return secoes

    notas = sorted({nid for _, nid, _ in sem_heading})
    ph2 = ",".join("?" * len(notas))
    por_nota: dict[int, list[tuple[int, str]]] = {}
    for nid, seq, heading in con.execute(
        f"SELECT note_id, seq, heading FROM chunks WHERE note_id IN ({ph2}) "
        "AND heading IS NOT NULL AND TRIM(heading) <> '' ORDER BY note_id, seq",
        notas,
    ).fetchall():
        por_nota.setdefault(nid, []).append((seq, (heading or "").strip()))
    titulos = {
        nid: (title or "").strip()
        for nid, title in con.execute(
            f"SELECT id, title FROM notes WHERE id IN ({ph2})", notas
        ).fetchall()
    }
    for cid, nid, seq in sem_heading:
        abaixo = [h for s, h in por_nota.get(nid, []) if s > seq]
        if abaixo:
            secoes[cid] = abaixo[0]
        else:
            secoes[cid] = titulos.get(nid) or "preamble"
    return secoes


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
        raw, stats = engine.search(con, query, qvec=_query_vector(query), k=k)
        expand_raw = _expand_search(con, engine, expand_terms)
        # a secao resolvida de cada chunk — antes de fechar a ligacao
        secoes = _resolve_sections(con, list(raw) + list(expand_raw))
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
        bruto = r.get("text") or ""
        text = " ".join(bruto.split())
        cands.append(Candidate(
            note=r.get("path") or "",
            chunk_id=r.get("chunk_id"),
            rank_bm25=r.get("rank_bm25"),
            rank_dense=r.get("rank_dense"),
            rank_graph=r.get("rank_graph"),
            fused=float(r.get("rrf_score") or 0.0),
            snippet=text[:280],
            snippet_md=_excerpt_md(bruto),
            heading=r.get("heading") or "",
            section=secoes.get(r.get("chunk_id"), ""),
            evidence_hash=r.get("content_hash") or "",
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
                rank_bm25=r.get("rank_bm25"),
                rank_dense=r.get("rank_dense"),
                rank_graph=r.get("rank_graph"),
                fused=float(r.get("rrf_score") or 0.0),
                snippet=" ".join((r.get("text") or "").split())[:280],
                snippet_md=_excerpt_md(r.get("text") or ""),
                heading=r.get("heading") or "",
                section=secoes.get(r.get("chunk_id"), ""),
                evidence_hash=r.get("content_hash") or "",
            ))

    return Result(
        candidates=cands,
        arms_used=tuple(arms),
        notes_reached=len({r.get("note_id") for r in raw}),
        edges_traversed=int(stats.get("edges_traversed") or 0),
        hub_capped=bool(stats.get("hub_capped")),
        degraded=degraded,
    )
