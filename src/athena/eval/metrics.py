"""Metricas de recuperacao — deterministicas, sem LLM.

As formulas sao as de `10_evaluation.md` §2 (a referencia offline do
corpus). Os alvos vem de REQ-AT-EVAL-02:

    Recall@20 >= 0,80   |   MRR >= 0,65   |   Hit Rate@20 >= 0,95

O que este modulo NAO faz: chamar modelo. REQ-AT-EVAL-04 exige que o
harness rode offline; a metrica de geracao (RAGAS, REQ-AT-EVAL-03) exige
LLM e por isso NAO esta aqui. O que falta e **dito**, nunca fingido.

A unidade de recuperacao e o CHUNK (k = 20 chunks, como no corpus). O
rotulo e o CAMINHO DA NOTA: um chunk e relevante se a nota dele for
relevante. Isso mantem as formulas do corpus intactas sem duplicar a
medida em dois niveis.

**Spec:** docs/PLAN-phases.md FASE 2 (REQ-AT-EVAL-02, REQ-AT-EVAL-04)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Iterable, Sequence

#: k fixo das metricas — o alvo do REQ-AT-EVAL-02 e @20.
METRIC_K = 20


# --------------------------------------------------------------------------
# formulas (fonte: `10_evaluation.md` §2)
# --------------------------------------------------------------------------

def recall_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int) -> float:
    """`|recuperados[:k] ∩ relevantes| / |relevantes|` — recall por NOTA."""
    rel = set(relevant)
    if not rel:
        return 0.0
    return len(set(retrieved[:k]) & rel) / len(rel)


def precision_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int) -> float:
    """`|recuperados[:k] ∩ relevantes| / k` — o `context_precision` do RAGAS.

    Conta por CHUNK: uma nota relevante que-devolve 3 chunks conta 3.
    """
    rel = set(relevant)
    if k <= 0:
        return 0.0
    return sum(1 for r in retrieved[:k] if r in rel) / k


def hit_rate_at_k(retrieved: Sequence[str], relevant: Iterable[str], k: int) -> float:
    """`1[algum relevante no top-k]` — a taxa de sucesso visada ao dono."""
    rel = set(relevant)
    return 1.0 if any(r in rel for r in retrieved[:k]) else 0.0


def mrr(retrieved: Sequence[str], relevant: Iterable[str]) -> float:
    """`mean(1/rank_do_primeiro_relevante)`."""
    rel = set(relevant)
    for i, r in enumerate(retrieved, start=1):
        if r in rel:
            return 1.0 / i
    return 0.0


def ndcg_at_k(retrieved: Sequence[str], relevance: dict[str, int], k: int) -> float:
    """nDCG@k com relevancia graduada (0/1/2/3)."""
    dcg = sum(relevance.get(r, 0) / math.log2(i + 2)
              for i, r in enumerate(retrieved[:k]))
    ideal = sorted(relevance.values(), reverse=True)[:k]
    idcg = sum(rel / math.log2(i + 2) for i, rel in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


# --------------------------------------------------------------------------
# o contrato numerico: um VETOR, nao um escalar
# --------------------------------------------------------------------------

@dataclass(frozen=True)
class Metric:
    """Uma metrica do contrato, com a direcao e o alvo.

    `direction` = +1 quando MAIOR e melhor; -1 quando MENOR e melhor.
    `tolerance` = quanto a metrica pode andar sem contar como regressao.
    """
    name: str
    direction: int
    target: float | None = None
    tolerance: float = 0.0


#: PRIMARY — podem melhorar. Substituem a "recompensa escalar" do RL.
#:
#: ⛔ **RATIFICADO pelo dono em 2026-11-10** contra o conjunto dourado de
#: **35 casos** (`athena/eval/cases.jsonl`, `case_set_hash` = `860a357a1dfff0d1`),
#: medido no índice com `chunking_fingerprint` = `0da5a544e2262129`.
#:
#: Os alvos são os **valores medidos**, não os arredondados:
#:
#: | métrica | medido (exacto) | arredondado | porquê não o arredondado |
#: |---|---|---|---|
#: | `recall_at_20` | `0.9942857142857142` (34,8/35) | 0,9943 | **0,9943 > medido** — o portão reprovaria uma métrica que CUMPRE o contrato |
#: | `mrr` | `0.7203327228327229` | 0,7203 | o arredondado é menor; punia um empate técnico |
#: | `hit_rate_at_20` | `1.0` | 1,0000 | todos os 35 casos acertam |
#:
#: O `REQ-AT-EVAL-02` continua a definir o **piso** do requisito (0,80 · 0,65 ·
#: 0,95). O portão passou a exigir o **medido**: a partir de agora uma alteração
#: ao motor tem de manter estes números, e lowered-los passa a ser um acto
#: explícito — um commit que diz porquê — e não um efeito colateral.
PRIMARY: tuple[Metric, ...] = (
    Metric("recall_at_20", +1, target=0.9942857142857142),
    Metric("mrr", +1, target=0.7203327228327229),
    Metric("hit_rate_at_20", +1, target=1.0),
)

#: GUARDRAIL — nao podem regredir alem da tolerancia.
GUARDRAIL: tuple[Metric, ...] = (
    Metric("precision_at_20", +1, tolerance=0.01),
    Metric("p95_latency_ms", -1, tolerance=250.0),
)

ALL_METRICS: tuple[Metric, ...] = PRIMARY + GUARDRAIL


@dataclass(frozen=True)
class Roles:
    """Quem e OBJETIVO e quem e GUARDA.

    Os papeis sao uma DECISAO, nao uma medicao — e por isso sao
    explicitos e trocáveis. O padrao e o estado de hoje: sem juiz, a
    unica metrica que existe e a de recuperacao, entao ela e o objetivo.
    Quando o verificador chegar (ADR-0005), o papel troca: a geracao
    vira objetivo e a recuperacao vira guarda.
    """
    primary: tuple[Metric, ...] = PRIMARY
    guardrail: tuple[Metric, ...] = GUARDRAIL


#: O papel do ADR-0008 D4: **objetivo = geracao** (faithfulness, a
#: metrica que o `product.md` §4.4 ja promete), **guarda = recuperacao**
#: (barata e deterministica). ⚠️ A `faithfulness` ainda NAO e medida — este
#: papel so passa a valer quando o verificador existir (ADR-0005).
GENERATION_OBJECTIVE_ROLES = Roles(
    primary=(Metric("faithfulness", +1, target=0.85),),
    guardrail=(
        Metric("recall_at_20", +1, tolerance=0.05),
        Metric("precision_at_20", +1, tolerance=0.05),
    ),
)


@dataclass(frozen=True)
class ScoreVector:
    """O vetor de metricas de uma medicao.

    Frio e imutavel: dois vetores sao comparaveis, e a comparacao e a
    DOMINANCIA (melhora uma primaria sem regredir uma guarda).
    """
    recall_at_20: float = 0.0
    mrr: float = 0.0
    hit_rate_at_20: float = 0.0
    precision_at_20: float = 0.0
    p95_latency_ms: float = 0.0
    notes_reached: int = 0
    faithfulness: float = 0.0
    arms_used: tuple[str, ...] = ()
    degraded: tuple[str, ...] = ()

    # -- leitura ----------------------------------------------------------
    def as_dict(self) -> dict[str, float]:
        return {
            "recall_at_20": self.recall_at_20,
            "mrr": self.mrr,
            "hit_rate_at_20": self.hit_rate_at_20,
            "precision_at_20": self.precision_at_20,
            "p95_latency_ms": self.p95_latency_ms,
            "notes_reached": float(self.notes_reached),
            "faithfulness": self.faithfulness,
        }

    def get(self, name: str) -> float:
        return float(self.as_dict().get(name, 0.0))

    def meets_targets(self, roles: "Roles | None" = None) -> bool:
        """Os alvos das primarias sao todos atingidos?"""
        for m in (roles or Roles()).primary:
            if m.target is None:
                continue
            if self.get(m.name) < m.target:
                return False
        return True

    def missing_targets(self, roles: "Roles | None" = None) -> list[str]:
        """Os alvos nao atingidos, pelo nome da metrica."""
        out: list[str] = []
        for m in (roles or Roles()).primary:
            if m.target is None:
                continue
            if self.get(m.name) < m.target:
                out.append(m.name)
        return out

    # -- a relacao que substitui a recompensa escalar ---------------------
    def dominates(
        self,
        other: "ScoreVector | None",
        epsilon: float = 0.0,
        roles: "Roles | None" = None,
    ) -> bool:
        """O candidato entra se MELHORA uma primaria e nao regride uma guarda.

        E o criterio de aceite do auto-research. Em vez de somar numeros
        com pesos escolhidos a mao (a "recompensa" do RL), o aceite e uma
        relacao de ordem parcial: nao existe um unico numero que resuma
        "recall subiu 0,02 mas a latencia dobrou" — a dominancia recusa
        esse caso em vez de escolher um lado.
        """
        if other is None:
            return True
        r = roles or Roles()
        improved = any(
            self.get(m.name) > other.get(m.name) + max(epsilon, m.tolerance)
            for m in r.primary
        )
        if not improved:
            return False
        for m in r.guardrail:
            mine, theirs = self.get(m.name), other.get(m.name)
            tol = max(epsilon, m.tolerance)
            if m.direction > 0 and mine < theirs - tol:
                return False
            if m.direction < 0 and mine > theirs + tol:
                return False
        return True

    def delta(self, other: "ScoreVector") -> dict[str, float]:
        """A diferenca contra outro vetor, metrica a metrica."""
        mine, theirs = self.as_dict(), other.as_dict()
        return {k: round(mine[k] - theirs[k], 6) for k in mine}

    # -- apresentacao -----------------------------------------------------
    def render(self) -> str:
        """Uma linha por metrica, com o alvo quando existe.

        Valor e alvo aparecem **com a mesma precisao** (6 algarismos
        significativos). Com 2 casas, o alvo ratificado de recall
        (0,9942857142857142) aparecia como "alvo >= 0.99" ao lado de uma
        medicao de "0.9943" — e nao se via se o contrato era cumprido. Com
        6 algarismos nos DOIS lados, "0.994286 >= 0.994286" le-se como
        cumprido e "0.994286 >= 0.9943" le-se como falhado, que e' o que
        acontece.
        """
        lines: list[str] = []
        for m in ALL_METRICS:
            val = self.get(m.name)
            tgt = f"  alvo >= {m.target:.6g}" if m.target is not None else ""
            arrow = ">" if m.direction > 0 else "<"
            lines.append(f"  {m.name:<18} {val:>9.6g}{tgt}")
        if self.arms_used:
            lines.append(f"  {'bracos':<18} {', '.join(self.arms_used)}")
        if self.degraded:
            lines.append(f"  {'degraded':<18} {', '.join(self.degraded)}")
        return "\n".join(lines)
