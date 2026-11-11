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
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from . import answer as answer_mod
from . import grounding, health, intake
from .cite import evidence_of
from .core import contracts, paths
from .core.memory import EntityMemory, PolicyStore, Turn, TurnsJournal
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

    ⚠️ **2026-11-09 — o `coverage` mudou de significado, e o que estava errado
    era o codigo, nao o schema.** O `turn.schema.json:129` sempre disse
    *"Fracao das **frases** com chunk de suporte"*; esta funcao calculava
    `citados_validos / citados` — a fracao das **citacoes** que apontam para
    um id existente. Duas grandezas diferentes com o mesmo nome: um numero no
    journal que respondia a outra pergunta. Agora o `coverage` vem do juiz por
    frase (`grounding.judge`), e o `level` diz quem mediu (`lexical`).

    O grounding **mecanico** continua a existir dentro do juiz: uma citacao
    para um `S9` inexistente derruba a frase. O que mudou e que ele deixou de
    ser o unico criterio.
    """
    if not ans.verdict:
        # o caminho de quem nao passou pelo juiz (um Answer construido a mao)
        return {"verdict": "stuck", "level": grounding.LEVEL, "coverage": 0.0,
                "unsupported": [], "replan_count": 0}

    return {
        "verdict": ans.verdict,
        "level": grounding.LEVEL,
        "coverage": round(float(ans.coverage), 4),
        "unsupported": list(ans.unsupported),
        "replan_count": int(ans.replan_count),
    }


def _expanded(plan: Any) -> Any:
    """O plano ampliado da AD-1: **mais trechos**, a mesma profundidade.

    ⚠️ **O `hops` NAO sobe, e nao e esquecimento:** o `turn.schema.json` declara
    `plan/hops` com `maximum: 1`, e a caminhada do grafo e' de profundidade
    fixa (`graph.DEPTH`). Tentar `hops: 2` produzia um turno **invalido** — o
    gate de contrato recusava-o e o turno nao entrava no journal (medido
    2026-11-09). Quem manda e' o contrato: a AD-1 amplia `k`, nao a aritmetica
    do grafo. ⛔ Se um dia a profundidade tiver de subir, sobe **primeiro** no
    schema, com a razao escrita.
    """
    return replace(
        plan,
        k=max(int(getattr(plan, "k", 20)) * 2, 40),
        reason=f"ad-1: re-consulta (plano ampliado de {getattr(plan, 'reason', '') or 'default'})",
    )



def _apply_aliases(question: str, res: Any, memory: Any = None) -> list[str]:
    """M4 no caminho: um alias aprendido **fixa** a nota canónica à frente.

    ⚠️ **Sem alias, isto não toca em nada** — e é de propósito: a suite de
    avaliação mede o `recall_at_20` do motor, e um M4 vazio não pode mover um
    único candidato (o fingerprint `033da0ba53dcb6bf` continua válido). O que
    muda, quando o dono ensina um alias, é o **topo da lista** — não a lista.

    A memória é **opcional** e best-effort: uma BD ilegível não derruba a busca
    (o alias é uma ajuda, não uma dependência).
    """
    try:
        mem = memory if memory is not None else EntityMemory(paths.entities_db_path())
        alvos = mem.mentioned(question)
    except Exception:  # a memória nunca derruba a recuperação
        return []
    if not alvos:
        return []
    ordem = {alvo: i for i, alvo in enumerate(alvos)}
    res.candidates.sort(key=lambda c: ordem.get(getattr(c, "note", ""), len(ordem)))
    return alvos


def grounding_window(window: int = 50) -> dict[str, Any]:
    """A `grounding_rate` da janela, lida do **journal** (SPEC-04, checkbox 4).

    Best-effort: se o journal **nao se consegue ler**, devolve `{}` e o `/stats`
    diz que nao ha janela. Um journal que existe e esta vazio devolve a janela
    zerada (`judged: 0`) — "ninguem julgou ainda" e um facto, nao um erro, e a
    mensagem do `/stats` distingue os dois casos.

    Devolver 0% no primeiro caso seria pior do que nao devolver nada: o dono
    leria "o gate reprovou tudo" quando o que houve foi "nao consegui ler".
    """
    try:
        turns = TurnsJournal(journal_path()).read_all()
    except Exception:  # a janela nunca derruba o comando
        return {}
    return grounding.rate(turns, window=window)


def run(
    question: str,
    *,
    llm: Callable[..., Any] | None = None,
    policy: dict[str, Any] | None = None,
    journal: TurnsJournal | None = None,
    index_path: Path | None = None,
    validate: bool = True,
    heal: bool = False,
) -> Outcome:
    """Um turno, do inicio ao fim.

    O `journal` e opcional (o teste passa um `tmp_path`); sem ele, o journal
    real. O `validate`Liga a validacao de **INSTANCIA** contra o
    `turn.schema.json` — sem ela, um Turn invalido entra no registo em
    silencio (o DRIFT D-1).

    O `heal` liga os detectores de auto-cura (SPEC-06) e escreve as superficies
    doentes em `Turn.healing`. Desligado por omissao porque o SH-1 caminha o
    vault: **761 ms** medidos com `scandir` num vault no Drive, e um turno nao
    paga isso sem ser pedido. A env `ATHENA_HEALTH=1` liga-o globalmente.
    """
    started = time.perf_counter()

    # 1 · o intake classifica (heuristica local; o modelo so na duvida)
    q = intake.parse(question)

    # 2 · o plano vem da politica M2
    pol = policy if policy is not None else PolicyStore(paths.policy_path()).load()
    plan = plan_for(question, pol)

    # 3 · a recuperacao (o motor; degrada em vez de quebrar)
    res = retrieve(question, plan, index_path=index_path)
    # 3b · M4 — o alias aprendido fixa a nota canonica a frente (SPEC-05)
    alvos = _apply_aliases(question, res)
    if alvos:
        plan = replace(plan, reason=f"{plan.reason} · m4: {len(alvos)} alias")

    # 4 · a sintese + o grounding (a MESMA regra nas duas superficies)
    psg = answer_mod.passages(res.candidates)
    synth = answer_mod.answer(question, psg, degraded=list(res.degraded), llm=llm)

    # 4b · AD-1 — a re-consulta. Se o gate nao conseguiu sustentar a resposta
    # com este plano, o plano e' AMPLIADO uma vez e a pergunta volta ao motor.
    # Sem isto, "a primeira query ruim vira a resposta" (SPEC-04, o caso 3).
    replan_count = 0
    while (synth.verdict == grounding.Verdict.NEEDS_MORE.value
           and replan_count < grounding.MAX_REPLAN):
        replan_count += 1
        plan = _expanded(plan)
        res = retrieve(question, plan, index_path=index_path)
        if _apply_aliases(question, res):
            plan = replace(plan, reason=f"{plan.reason} · m4")
        psg = answer_mod.passages(res.candidates)
        synth = answer_mod.answer(question, psg, degraded=list(res.degraded),
                                  llm=llm, replan_count=replan_count)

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

    # 5b · o gatilho de auto-cura (SPEC-06). Opcional pelo custo: o SH-1
    # caminha o vault, e um vault no Drive cobra isso no turno. `heal=True`
    # ou `ATHENA_HEALTH=1` liga-o; sem isso o Turn regista `healing: []`, que
    # e' a verdade ("nao foi medido"), nao um rotulo inventado.
    #
    # ⚠️ **2026-11-09 (Fase 2b):** `heal_all()` nao e' so detetar — e' detectar,
    # **reparar** e **re-medir**. O `healing` leva as superficies que ficaram
    # doentes **depois** do reparo: uma superficie que o reparo curou nao
    # aparece, porque o dono nao tem de ver uma falha que ja' nao existe.
    healing_labels: list[str] = []
    if heal or os.environ.get("ATHENA_HEALTH") == "1":
        healing_labels = health.healing_labels(health.heal_all())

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
        # o gatilho de auto-cura (SPEC-06): as superficies que os detectores
        # acharam doentes. Vem vazio quando `heal=False` (o default), porque o
        # SH-1 caminha o vault — 761 ms medidos com `scandir` num vault no
        # Drive — e um turno nao paga isso sem ser pedido. `ATHENA_HEALTH=1`
        # liga-o sem mudar a assinatura de quem chama.
        healing=healing_labels,
    )
    # 6 · a validacao de INSTANCIA (a que nunca tinha chamador)
    schema_errors: list[str] = []
    if validate:
        schema_errors = contracts.validate_turn_instance(turn.to_dict())
        if schema_errors:
            # um Turn invalido NAO entra no registo: o gate leria lixo
            #
            # ⚠️ 2026-11-09 — este caminho nao projectava as fontes nem os
            # bracos: o envelope dizia `candidates: []` com um Turn de 40
            # candidatos dentro (o `as_envelope_data` le `self.sources`, que
            # ficava no default). O envelope e uma **projeccao** do Turn; uma
            # projeccao que perde campos mente. Passam a ir os dois.
            return Outcome(
                turn=turn, answer=synth, degraded=["contrato"],
                written=False, write_error="turn invalido contra o turn.schema.json",
                schema_errors=schema_errors,
                arms_used=list(res.arms_used),
                sources=[
                    {"note": c.note, "fused": c.fused, "snippet": c.snippet,
                     "heading": c.heading, "evidence_hash": c.evidence_hash}
                    for c in res.candidates
                ],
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
