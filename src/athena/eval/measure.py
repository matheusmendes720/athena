"""A medicao: roda um perfil contra o conjunto dourado.

Tres decisoes que mudam o resultado, todas medidas em 2026-10-26:

1. **O motor e carregado numa INSTANCIA PRIVADA** por medicao. O motor
   vive em `retrieval/vaultsearch.py` e e importado por caminho; o
   `retrieve.py` da casca cacheia um unico modulo e por isso o `AGENTS.md`
   do escopo registra o vaza de `engine.GRAPH_HOPS` entre requisicoes. Aqui
   o harness nao muta nada global: cada medicao tem o seu motor, e os
   Eixos que o motor le em tempo de chamada sao ajustados **nessa**
   instancia.

2. **A primeira passada e a de aquecimento, e ela e medida tambem.** O
   indice tem **112.082.944 bytes**; a primeira vez que o processo o
   percorre, as paginas nao estao no cache do SO:

       1a passada (fria)   p50 = 163 ms   p95 = 348 ms
       2a passada (quente) p50 =  23 ms   p95 =  40 ms

   Um numero de latencia sem dizer se e frio ou quente nao significa
   nada — a diferenca e de **7×**. ⇒ O harness descarta a primeira
   passada para o numero de regime, e **guarda os numeros do frio** (que
   sao o custo da primeira requisicao de um servico recem-subido).

3. **A medicao e o instrumento nao podem compartilhar a mesma conexao.**
   O `load_meta` e o `_fingerprint` leem paginas do indice; se usarem a
   conexao cronometrada, expulsam do cache do SQLite as paginas quentes
   do FTS5. (Medido: com a instrumentacao na MESMA conexao p50 = 22 ms;
   com conexoes separadas p50 = 23 ms — a instrumentacao **nao** era o
   problema, mas a separacao continua sendo a coisa certa a fazer.)

O que o harness **nao** faz: chamar o motor mais de uma vez por caso sem
motivo, chamar modelo, ou tocar o vault. O indice e aberto read-only.

**Spec:** docs/PLAN-phases.md FASE 2 (REQ-AT-EVAL-02, REQ-AT-EVAL-04)
"""

from __future__ import annotations

import importlib.util
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

from athena.applicability import apply_policy, load_meta
from athena.core import paths
from athena.eval.cases import CaseSet
from athena.eval.metrics import METRIC_K, ScoreVector
from athena.eval.metrics import (
    hit_rate_at_k,
    mrr,
    precision_at_k,
    recall_at_k,
)


@dataclass(frozen=True)
class CaseOutcome:
    """O que aconteceu com uma pergunta."""
    id: str
    retrieved_paths: tuple[str, ...] = ()
    relevant_paths: tuple[str, ...] = ()
    latency_ms: float = 0.0
    arms: tuple[str, ...] = ()
    degraded: tuple[str, ...] = ()
    blocked: int = 0

    @property
    def hit(self) -> bool:
        rel = set(self.relevant_paths)
        return any(p in rel for p in self.retrieved_paths)


@dataclass(frozen=True)
class Measurement:
    """Uma medicao completa de um perfil."""
    profile: Any
    scores: ScoreVector
    cases: tuple[CaseOutcome, ...] = ()
    retrieved_paths: frozenset[str] = frozenset()
    chunking_fingerprint: str = ""
    case_set_hash: str = ""
    measurements: int = 1
    cold_p50_ms: float = 0.0
    cold_p95_ms: float = 0.0

    def render(self) -> str:
        lines = [f"perfil: {getattr(self.profile, 'describe', lambda: '?')()}",
                 f"medicoes: {self.measurements}  "
                 f"fingerprint: {self.chunking_fingerprint or '(sem)'}"]
        lines.append(self.scores.render())
        lines.append(f"  latencia quente    p50/p95 = {self.scores.p95_latency_ms:.1f} ms (p95)")
        lines.append(f"  latencia FRIA      p50 {self.cold_p50_ms:.1f} ms  "
                     f"p95 {self.cold_p95_ms:.1f} ms  (1a requisicao de um servico novo)")
        missing = self.scores.missing_targets()
        if missing:
            lines.append("  alvos NAO atingidos: " + ", ".join(missing))
        else:
            lines.append("  alvos: todos atingidos")
        return "\n".join(lines)


def load_engine(engine_path: Path | None = None):
    """Uma instancia PRIVADA do motor.

    Carregar por caminho e o mesmo mecanismo de `retrieve.py` — o motor
    promovido nao e pacote. A diferenca e o escopo: esta instancia
    pertence a esta medicao e some com ela.
    """
    path = Path(engine_path) if engine_path else paths.motor_path()
    if not path.exists():
        return None
    spec = importlib.util.spec_from_file_location("athena_eval_vaultsearch", path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def apply_profile(engine, profile) -> None:
    """Ajusta os Eixos que o motor le em TEMPO DE CHAMADA.

    `GRAPH_WEIGHT`, `GRAPH_MAX_SEEDS`, `GRAPH_MAX_NOTES`, `RRF_K` e
    `CANDIDATE_K` sao lidos como globais dentro do corpo das funcoes ⇒
    ajustaveis.

    ⚠️ **`RRF_K` deixou de estar ligado em tempo de definicao** (2026-11-09).
    Era `rrf(rank_lists, k: int = RRF_K)`, o que tornava o Eixo `rrf_k`
    BLOQUEADO no perfil — mudar o global do modulo nao mudava o default.
    Agora `rrf(rank_lists, k=None)` le o global quando `k` nao e' dado, e o
    perfil consegue mexer nele. O `DESIGN.md` §5.1 previa a condicao:
    *"Keep 60 unless you have a labelled set to tune against"* — o conjunto
    dourado (21 casos) ja existe, e o `k` foi medido: **15**. Medido: 21 casos
    => `mrr 0,4852 -> 0,6791`; 35 casos (2026-11-10) => `recall 0,9943` ·
    `mrr 0,7203` · `hit_rate 1,0000` — o portao fecha (`rc=0`).
    """
    engine.GRAPH_WEIGHT = float(profile.graph_weight)
    engine.GRAPH_MAX_SEEDS = int(profile.graph_max_seeds)
    engine.GRAPH_MAX_NOTES = int(profile.graph_max_notes)
    engine.RRF_K = int(profile.rrf_k)
    engine.CANDIDATE_K = int(profile.candidate_k)


def _percentile(values: Sequence[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    pos = (len(ordered) - 1) * pct / 100.0
    low = int(pos)
    high = min(low + 1, len(ordered) - 1)
    return float(ordered[low] + (ordered[high] - ordered[low]) * (pos - low))


@dataclass
class _Pass:
    """O resultado de uma passada sobre o conjunto."""
    outcomes: list[CaseOutcome] = field(default_factory=list)
    latencies: list[float] = field(default_factory=list)
    paths: set[str] = field(default_factory=set)
    arms: set[str] = field(default_factory=set)
    degraded: set[str] = field(default_factory=set)
    fingerprints: set[str] = field(default_factory=set)


def _run_pass(profile, cases: CaseSet, con, meta_con, engine) -> _Pass:
    """Uma passada: as consultas do conjunto, e nada mais."""
    # ⚠️ **O `qvec` tem de ser passado aqui tambem** (medido 2026-11-09). Este
    # harness chama o motor **directamente**, sem passar pelo `retrieve.py` da
    # casca. Sem o vector da consulta, o `vector_arm` devolve {} e o `eval`
    # reporta `bracos: bm25, graph` + `degraded: dense` — ou seja, media dois
    # bracos e atribuia a falta de recall a um alvo definido para tres. Import
    # tardio de proposito: `retrieve` nao depende deste modulo e evita-se ciclo.
    from athena.retrieve import _query_vector

    out = _Pass()
    for case in cases:
        t0 = time.perf_counter()
        raw, stats = engine.search(
            con, case.query, qvec=_query_vector(case.query),
            k=profile.top_k, weights=profile.bm25_weights
        )
        latency = (time.perf_counter() - t0) * 1000.0

        arms = tuple(
            a for a, hit in (
                ("bm25", stats.get("bm25_hits")),
                ("dense", stats.get("vector_hits")),
                ("graph", stats.get("graph_notes")),
            ) if hit
        )
        out.arms.update(arms)

        note_ids = [r.get("note_id") for r in raw if r.get("note_id") is not None]
        meta = load_meta(meta_con, note_ids)
        kept, blocked = apply_policy(raw, meta, profile.filters)

        out.paths.update(str(r.get("path") or "") for r in kept)
        out.latencies.append(latency)
        if blocked:
            out.degraded.add("filter")
        if "dense" not in arms:
            out.degraded.add("dense")

        for r in kept:
            fh = _fingerprint(meta_con, int(r.get("chunk_id") or 0))
            if fh:
                out.fingerprints.add(fh)
                break

        out.outcomes.append(CaseOutcome(
            id=case.id,
            retrieved_paths=tuple(str(r.get("path") or "") for r in kept),
            relevant_paths=case.relevant_paths,
            latency_ms=round(latency, 3),
            arms=arms,
            degraded=(),
            blocked=len(blocked),
        ))
    return out


def measure(
    profile,
    cases: CaseSet,
    index_path: Path | None = None,
    engine_path: Path | None = None,
) -> Measurement:
    """Mede um perfil contra o conjunto dourado.

    Faz **duas** passadas: a primeira e o aquecimento (e seus numeros de
    latencia sao o custo da primeira requisicao), a segunda e o regime.

    Nao levanta por falta de indice: devolve uma medicao com `degraded`
    preenchido, porque "nao medido" e "medido e ruim" sao coisas
    diferentes — e o repo ja tem esse precedente (`degradado: dense`).
    """
    engine = load_engine(engine_path)
    if engine is None:
        return _empty_measurement(profile, cases, "motor")
    index = Path(index_path) if index_path else paths.index_path()
    if not index.exists():
        return _empty_measurement(profile, cases, "indice")

    apply_profile(engine, profile)

    con = sqlite3.connect(f"file:{index.as_posix()}?mode=ro", uri=True)
    meta_con = sqlite3.connect(f"file:{index.as_posix()}?mode=ro", uri=True)
    try:
        cold = _run_pass(profile, cases, con, meta_con, engine)
        warm = _run_pass(profile, cases, con, meta_con, engine)
    finally:
        con.close()
        meta_con.close()

    scores = _score(warm, tuple(sorted(warm.arms)), tuple(sorted(warm.degraded)))
    return Measurement(
        profile=profile,
        scores=scores,
        cases=tuple(warm.outcomes),
        retrieved_paths=frozenset(warm.paths),
        chunking_fingerprint=(sorted(warm.fingerprints)[0][:16] if warm.fingerprints else ""),
        case_set_hash=cases.content_hash(),
        measurements=2,
        cold_p50_ms=round(_percentile(cold.latencies, 50), 3),
        cold_p95_ms=round(_percentile(cold.latencies, 95), 3),
    )


def _fingerprint(con: sqlite3.Connection, chunk_id: int) -> str:
    """O `embed_hash` do primeiro chunk: a marca do chunking.

    O indice guarda `sha256(embed_text)[:16]` e nao usa para nada. E
    exatamente a impressao digital que o painel de regressao do corpus
    pede ("Caused by: chunking change") — e ela detecta que o CHUNKING
    mudou, que e a classe de regressao que o indice derivado torna
    alcanavel.
    """
    if chunk_id <= 0:
        return ""
    row = con.execute("SELECT embed_hash FROM chunks WHERE id = ?", (chunk_id,)).fetchone()
    return str(row[0]) if row and row[0] else ""


def _score(pass_: _Pass, arms: tuple[str, ...], degraded: tuple[str, ...]) -> ScoreVector:
    """As metricas do corpus (`10_evaluation.md` §2) sobre os casos."""
    outcomes = pass_.outcomes
    if not outcomes:
        return ScoreVector(arms_used=arms, degraded=degraded)
    recalls, precisions, hits, mrrs = [], [], [], []
    for o in outcomes:
        rel = o.relevant_paths
        recalls.append(recall_at_k(o.retrieved_paths, rel, METRIC_K))
        precisions.append(precision_at_k(o.retrieved_paths, rel, METRIC_K))
        hits.append(hit_rate_at_k(o.retrieved_paths, rel, METRIC_K))
        mrrs.append(mrr(o.retrieved_paths, rel))
    n = len(outcomes)
    return ScoreVector(
        recall_at_20=sum(recalls) / n,
        mrr=sum(mrrs) / n,
        hit_rate_at_20=sum(hits) / n,
        precision_at_20=sum(precisions) / n,
        p95_latency_ms=_percentile(pass_.latencies, 95),
        notes_reached=len(pass_.paths),
        arms_used=arms,
        degraded=degraded,
    )


def _empty_measurement(profile, cases: CaseSet, why: str) -> Measurement:
    """O harness nao mediu. Isso e um resultado, nao uma excecao."""
    return Measurement(
        profile=profile,
        scores=ScoreVector(degraded=(why,)),
        cases=(),
        retrieved_paths=frozenset(),
        chunking_fingerprint="",
    )
