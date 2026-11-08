"""O portao da memoria: A-1, A-2 e A-4 — com o **limite declarado**.

Duas provas, **uma verdade** (ADR-0040 D8):

1. **A verdade** — o registo real (`athena/memory/turns.jsonl`, fora do git).
   `athena gate --json` le-o e diz o que ele prova.
2. **A regressao** — uma amostra versionada
   (`athena/tests/fixtures/turns.sample.jsonl`) sobre a qual a CI corre os
   **mesmos** testes.

⚠️ **O limite, declarado:** o portao prova as **PROPRIEDADES** do que foi
gravado. Nao prova que **nada se perdeu** — um turno que nunca chegou ao disco
e invisivel. A ausencia so e detetavel contra um **contra-ponto** (uma linha
por turno esperado); sem ele, o portao DIZ que nao pode detetar. Um gate que
reprova e sai 0 e pior do que um gate ausente — aqui, `ok=False` quando nao ha
prova.

⚠️ **O A-3 nao esta aqui.** O grounding semantico (`grounding.py`) e um
falha-fechado sem chamador: o veredito que **bloqueia** a resposta ainda nao
existe. O portao diz isso em vez de fingir.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .core import contracts
from .core.memory import Turn, TurnsJournal

#: O limite do portao — a frase que viaja com o resultado.
LIMIT = (
    "prova as PROPRIEDADES do que foi gravado; nao prova que nada se perdeu "
    "(um turno que nunca chegou ao disco e invisivel)"
)


@dataclass
class GateResult:
    """O veredito de um portao. `ok=None` = inconclusivo (nao ha prova)."""

    gate: str
    ok: bool | None
    detail: str
    measured: dict[str, Any] = field(default_factory=dict)

    def render(self) -> str:
        marca = {True: "OK  ", False: "FALHA", None: "N/D "}[self.ok]
        return f"{marca} {self.gate} · {self.detail}"


@dataclass
class GateReport:
    """O resultado do portao — com o limite e a ausencia ao lado."""

    results: list[GateResult] = field(default_factory=list)
    turns: int = 0
    turnos_invalidos: list[str] = field(default_factory=list)
    absence: dict[str, Any] = field(default_factory=dict)
    ts: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @property
    def ok(self) -> bool:
        """Verdade so quando **todos** os portoes tem veredito e todos sao `ok`."""
        return bool(self.results) and all(r.ok is True for r in self.results)

    def render(self) -> str:
        linhas = [f"portao da memoria · {self.turns} turno(s) · {self.ts}"]
        linhas += [r.render() for r in self.results]
        linhas.append(f"limite · {LIMIT}")
        linhas.append(
            "ausencia · " + (
                "detetavel" if self.absence.get("detectavel")
                else f"NAO detetavel ({self.absence.get('motivo', 'sem contra-ponto')})"
            )
        )
        if self.turnos_invalidos:
            linhas.append(f"turnos invalidos · {len(self.turnos_invalidos)}")
            linhas += [f"  - {t}" for t in self.turnos_invalidos[:10]]
        return "\n".join(linhas)

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "turns": self.turns,
            "gates": [
                {"gate": r.gate, "ok": r.ok, "detail": r.detail, "measured": r.measured}
                for r in self.results
            ],
            "invalid_turns": self.turnos_invalidos,
            "absence": self.absence,
            "limit": LIMIT,
            "ts": self.ts,
        }


# ------------------------------------------------------------------ os portoes
def _check_a1(turns: Sequence[Turn]) -> GateResult:
    """A-1 · a pergunta real sai com citacao de arquivo **e de sitio**.

    ⚠️ **A ancora tem de ter seccao.** O `turn.schema.json` declara o formato
    `caminho#secao` (`citations[]`) — logo, uma ancora sem `#` viola o
    contrato. Medido em 2026-11-04: **767 de 13 509 chunks (5,7%)** nasciam sem
    heading (613 de frontmatter + 153 de preambulo) e o runtime degradava a
    ancora para o caminho cru. ⇒ a secao passou a ser **resolvida** na
    recuperacao (`retrieve._resolve_sections`) e o portao passa a exigir o
    que o schema ja exigia.
    """
    com_resposta = [t for t in turns if t.answer]
    if not com_resposta:
        return GateResult("A-1", None, "nenhum turno com resposta — sem prova",
                          {"turnos": len(turns)})

    problemas: list[str] = []
    for t in com_resposta:
        if not t.citations:
            problemas.append(f"{t.turn_id}: resposta sem citacao")
            continue
        anchors = {e.get("anchor") for e in (t.evidence or [])}
        for c in t.citations:
            if not str(c).strip():
                problemas.append(f"{t.turn_id}: citacao vazia")
            elif "#" not in str(c):
                problemas.append(f"{t.turn_id}: ancora sem seccao ({c})")
            elif anchors and c not in anchors:
                problemas.append(f"{t.turn_id}: ancora sem evidencia ({c})")

    return GateResult(
        "A-1", not problemas,
        f"{len(com_resposta)} turno(s) com resposta · {len(problemas)} problema(s)",
        {"turnos_com_resposta": len(com_resposta), "problemas": problemas[:20]},
    )


def _check_a2(turns: Sequence[Turn]) -> GateResult:
    """A-2 · a ordem dos candidatos **nao** e a ordem do FTS por path."""
    com_cands = [t for t in turns if len(t.candidates) >= 2]
    if not com_cands:
        return GateResult("A-2", None, "nenhum turno com 2+ candidatos — sem prova",
                          {"turnos": len(turns)})

    em_path = 0
    com_score = 0
    for t in com_cands:
        notas = [str(c.get("note") or "") for c in t.candidates]
        if notas == sorted(notas):
            em_path += 1
        scores = [float(c.get("fused") or 0.0) for c in t.candidates]
        if scores == sorted(scores, reverse=True):
            com_score += 1

    ok = em_path < len(com_cands)
    return GateResult(
        "A-2", ok,
        f"{len(com_cands)} turno(s) com candidatos · {em_path} em ordem de path",
        {
            "turnos_com_candidatos": len(com_cands),
            "em_ordem_de_path": em_path,
            "em_ordem_de_score": com_score,
        },
    )


def _check_a4(turns: Sequence[Turn]) -> GateResult:
    """A-4 · o grafo **adiciona** contexto que o lexical nao tinha.

    ⚠️ **A propriedade e sobre o top-k, nao sobre o braco inteiro.** O braco
    lexical devolve os **50** melhores (`bm25_arm(limit=50)`), mas o resultado
    final e o **top-k** (`k=20`). Um candidato que o lexical brought no rank 45
    **nao estava** no top-20 ⇒ o grafo **promoveu** algo que o resultado
    lexical nao tinha ⇒ isso e o A-4.

    ⇒ measured 2026-11-02: com a definicao mais estreita ("o braco lexical nao
    trouxe **nada**"), o portao reprovava um turno **com** grafo a trabalhar — a
    medicao estava errada, nao o motor.
    """
    com_cands = [t for t in turns if t.candidates]
    if not com_cands:
        # sem candidatos nao ha nada medido ⇒ **inconclusivo**. Dizer "o grafo
        # nao acrescenta nada" seria afirmar uma coisa que nao foi observada.
        return GateResult("A-4", None, "nenhum turno com candidatos — sem prova",
                          {"turnos": len(turns)})

    achados: list[str] = []
    promovidos = 0
    for t in com_cands:
        k = int((t.plan or {}).get("k") or 20)
        for c in t.candidates:
            rg = c.get("rank_graph")
            if not rg:
                continue
            rb = c.get("rank_bm25")
            if rb is None or int(rb) > k:
                promovidos += 1
                achados.append(
                    f"{t.turn_id}: {c.get('note')} (rank_graph={rg}, rank_bm25={rb}, k={k})"
                )
    return GateResult(
        "A-4", bool(achados),
        f"{len(achados)} candidato(s) promovidos pelo grafo (fora do top-k lexical)",
        {"candidatos_promovidos": achados[:20], "promovidos": promovidos},
    )


# ------------------------------------------------------------------ a ausencia
def check_absence(turns: Sequence[Turn], expected: int | None) -> dict[str, Any]:
    """A ausencia e detetavel **so** contra um contra-ponto.

    Sem um contra-ponto (uma linha por turno esperado), nao ha como saber que
    um turno se perdeu ⇒ o portao DIZ que nao pode, em vez de passar em verde.
    """
    if expected is None:
        return {
            "detectavel": False,
            "motivo": "sem contra-ponto (nada que diga quantos turnos deviam existir)",
            "turnos_gravados": len(turns),
        }
    return {
        "detectavel": True,
        "esperados": int(expected),
        "gravados": len(turns),
        "perdidos": int(expected) - len(turns),
        "motivo": "comparado com o contra-ponto",
    }


# ------------------------------------------------------------------ a montagem
def check_turns(turns: Sequence[Turn], expected: int | None = None) -> GateReport:
    """O portao da memoria, sobre um conjunto de turnos ja lidos."""
    invalidos: list[str] = []
    for t in turns:
        erros = contracts.validate_turn_instance(t.to_dict())
        if erros:
            invalidos.append(f"{t.turn_id}: {erros[0]}")

    return GateReport(
        results=[_check_a1(turns), _check_a2(turns), _check_a4(turns)],
        turns=len(turns),
        turnos_invalidos=invalidos,
        absence=check_absence(turns, expected),
    )


def check_journal(journal: TurnsJournal, expected: int | None = None) -> GateReport:
    """O portao sobre o journal **real** (a verdade)."""
    return check_turns(journal.read_all(), expected=expected)


def check_ledger(path: Path) -> int | None:
    """O contra-ponto: quantos turnos *deviam* existir.

    Um arquivo com **uma linha por turno esperado** (o `eval` e um exemplo).
    Devolve `None` se o arquivo nao existir ⇒ o portao declara que nao pode
    detetar a ausencia.
    """
    if not path or not Path(path).exists():
        return None
    return sum(1 for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip())


def turns_from_lines(lines: Iterable[str]) -> list[Turn]:
    """Turnos de um JSONL (a amostra da CI e o journal real sao a mesma forma)."""
    out: list[Turn] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError:
            continue
        known = {f for f in Turn.__dataclass_fields__}
        out.append(Turn(**{k: v for k, v in raw.items() if k in known}))
    return out
