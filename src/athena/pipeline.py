"""A pipeline do produto: intake -> plan -> retrieve -> sintese -> grounding -> journal.

**Uma** funcao, duas superficies. O Telegram e o HTTP **adaptam o formato**;
nao repetem a orquestracao (ADR-0039 D1).

O turno que sai daqui e **a fonte**: o envelope HTTP e uma **projecao** dele,
e o `/why` le o mesmo registo. Um registo, uma verdade.

⚠️ **O journal e best-effort.** A resposta sai SEMPRE (a regra do escopo:
*"degrada, nunca quebra"*). Se a escrita falhar, o turno nao existe — e isso
e **dito**, no nivel de **servico** (o `degraded` do envelope), nunca no Turn
(o `degraded` do Turn e o do **componente**) — ADR-0040 D9.

**Spec:** docs/specs/SPEC-02-planner-and-memory.md (M1) · docs/specs/SPEC-03-retrieve.md
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import answer as answer_mod
from . import intake
from .cite import evidence_of
from .core import contracts, paths
from .core.memory import PolicyStore, Turn, TurnsJournal
from .planner import plan_for
from .retrieve import retrieve

#: onde o journal vive (fora do git — `athena/.gitignore:20`)
JOURNAL_NAME = "turns.jsonl"

#: o override do caminho do journal (o journal e **real** por omissao; a suite
#: aponta-o para um `tmp_path` para nao pollur o registo do dono)
JOURNAL_ENV = "ATHENA_TURN_JOURNAL"


@dataclass
class Outcome:
    """O resultado de um turno: a resposta **e** o registo.

    `turn.degraded` e o nivel de **componente**; `degraded` (aqui) e o nivel de
    **servico** — o que o cliente precisa de saber (ADR-0039 D3).
    """

    turn: Turn
    answer: answer_mod.Answer
    degraded: list[str] = field(default_factory=list)
    arms_used: list[str] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)
    written: bool = False
    write_error: str = ""
    schema_errors: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return self.answer.text

    @property
    def cited(self) -> list[str]:
        return self.answer.cited

    def as_envelope_data(self) -> dict[str, Any]:
        """O `data` do envelope HTTP — uma **projecao** do Turn.

        ⚠️ `cited` continua a ser os **ids** (`S1`, `S2`...) — o contrato do
        envelope nao muda. As **ancoras** (`caminho#secao`) vao em `citations`,
        e sao elas que o `turn.schema.json` exige.
        """
        return {
            "question": self.turn.raw_query,
            "answer": self.turn.answer or "",
            "intent": self.turn.intent,
            "turn_id": self.turn.turn_id,
            "grounded": self.answer.grounded,
            "grounding": self.turn.grounding,
            "cited": self.answer.cited,
            "citations": self.turn.citations,
            "passages": [p.as_dict() for p in self.answer.passages],
            "candidates": self.sources,
            "evidence": self.turn.evidence,
            "arms_used": list(self.arms_used),
            "notes_reached": int(self.turn.subgraph.get("notes_reached") or 0),
            "plan": self.turn.plan,
            "subgraph": self.turn.subgraph,
            "cost": self.turn.cost,
            "journal": {"written": self.written, "error": self.write_error},
        }


def journal_path() -> Path:
    """Onde o journal M1 vive."""
    raw = os.environ.get(JOURNAL_ENV)
    if raw:
        return Path(raw)
    return paths.memory_dir() / JOURNAL_NAME


def _project_candidates(candidates: list[Any]) -> list[dict[str, Any]]:
    """Os candidatos no **exatamente** os 6 campos que o schema declara.

    O dataclass `Candidate` tem 9 campos (3 a mais: `snippet`, `heading`,
    `evidence_hash`) e o item do schema e `additionalProperties: false` ⇒ uma
    serializacao fiel seria **rejeitada** (o DRIFT D-10).
    """
    out: list[dict[str, Any]] = []
    for c in candidates:
        out.append({
            "note": c.note,
            "chunk_id": getattr(c, "chunk_id", None),
            "rank_bm25": getattr(c, "rank_bm25", None),
            "rank_dense": getattr(c, "rank_dense", None),
            "rank_graph": getattr(c, "rank_graph", None),
            "fused": float(getattr(c, "fused", 0.0) or 0.0),
        })
    return out


def _grounding(ans: answer_mod.Answer) -> dict[str, Any]:
    """O veredito, **com o nivel que o verificou**.

    O grounding **mecanico** (o `grounded()`) prova que a citacao EXISTE —
    nao que sustente a frase. O registo diz isso (`level: mechanical`), para
    que a palavra `grounded` nunca mude de significado debaixo dos pes
    (ADR-0040 D6).
    """
    valid = {p.id for p in ans.passages}
    unsupported = [c for c in ans.cited if c not in valid]
    coverage = (len(ans.cited) - len(unsupported)) / len(ans.cited) if ans.cited else 0.0

    if not ans.text:
        verdict = "stuck"
    elif ans.grounded:
        verdict = "grounded"
    else:
        verdict = "ungrounded"

    return {
        "verdict": verdict,
        "level": "mechanical",
        "coverage": round(coverage, 4),
        "unsupported": unsupported,
        "replan_count": 0,
    }


def run(
    question: str,
    *,
    llm: Callable[..., Any] | None = None,
    policy: dict[str, Any] | None = None,
    journal: TurnsJournal | None = None,
    index_path: Path | None = None,
    validate: bool = True,
) -> Outcome:
    """Um turno, do inicio ao fim.

    O `journal` e opcional (o teste passa um `tmp_path`); sem ele, o journal
    real. O `validate`Liga a validacao de **INSTANCIA** contra o
    `turn.schema.json` — sem ela, um Turn invalido entra no registo em
    silencio (o DRIFT D-1).
    """
    started = time.perf_counter()

    # 1 · o intake classifica (heuristica local; o modelo so na duvida)
    q = intake.parse(question)

    # 2 · o plano vem da politica M2
    pol = policy if policy is not None else PolicyStore(paths.policy_path()).load()
    plan = plan_for(question, pol)

    # 3 · a recuperacao (o motor; degrada em vez de quebrar)
    res = retrieve(question, plan, index_path=index_path)

    # 4 · a sintese + o grounding (a MESMA regra nas duas superficies)
    psg = answer_mod.passages(res.candidates)
    synth = answer_mod.answer(question, psg, degraded=list(res.degraded), llm=llm)

    # 5 · o turno
    j = journal if journal is not None else TurnsJournal(journal_path())
    cited_ids = set(synth.cited)
    citations = [p.anchor for p in psg if p.id in cited_ids]
    if not citations:
        # o modelo nao citou nada: as 3 primeiras fontes sao as âncoras
        citations = [p.anchor for p in psg[:3]]

    degraded: list[str] = []
    for d in list(res.degraded) + list(synth.degraded):
        if d not in degraded:
            degraded.append(d)

    turn = Turn(
        turn_id=j.next_turn_id(),
        raw_query=question,
        intent=q.intent,
        entities=list(q.entities),
        keyphrases=list(q.keyphrases),
        plan={
            "arms": list(plan.arms),
            "k": int(plan.k),
            "weights": [float(w) for w in plan.weights],
            "hops": int(plan.hops),
            "reason": plan.reason,
        },
        subgraph={
            "notes_reached": int(res.notes_reached),
            "edges_traversed": int(res.edges_traversed),
            "hub_capped": bool(res.hub_capped),
        },
        candidates=_project_candidates(res.candidates),
        answer=synth.text or None,
        citations=citations,
        evidence=evidence_of(res.candidates),
        grounding=_grounding(synth),
        cost={
            "ms": int((time.perf_counter() - started) * 1000),
            "in": None,
            "out": None,
            "embed_calls": 0,
        },
        degraded=degraded,
        # o gatilho de auto-cura: as 4 superficies SH-1..SH-4 nao existem ainda
        # (`health.detect()` levanta NotImplementedError) ⇒ a lista e vazia,
        # e o registo diz a verdade em vez de inventar um rotulo.
        healing=[],
    )

    # 6 · a validacao de INSTANCIA (a que nunca tinha chamador)
    schema_errors: list[str] = []
    if validate:
        schema_errors = contracts.validate_turn_instance(turn.to_dict())
        if schema_errors:
            # um Turn invalido NAO entra no registo: o gate leria lixo
            return Outcome(
                turn=turn, answer=synth, degraded=["contrato"],
                written=False, write_error="turn invalido contra o turn.schema.json",
                schema_errors=schema_errors,
            )

    # 7 · o journal — best-effort. A resposta ja saiu; aqui so se REGISTA.
    written = False
    write_error = ""
    try:
        j.append(turn)
        written = True
    except Exception as exc:  # a falha vira degradacao, nao queda
        write_error = f"{type(exc).__name__}: {exc}"

    return Outcome(
        turn=turn,
        answer=synth,
        degraded=[] if written else ["journal"],
        arms_used=list(res.arms_used),
        sources=[
            {"note": c.note, "fused": c.fused, "snippet": c.snippet,
             "heading": c.heading, "evidence_hash": c.evidence_hash}
            for c in res.candidates
        ],
        written=written,
        write_error=write_error,
        schema_errors=schema_errors,
    )
