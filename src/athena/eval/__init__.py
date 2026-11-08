"""FASE 2 do plano: o harness que mede.

Este pacote e o instrumento do auto-research. Ele mede a recuperacao
contra um conjunto dourado, com metricas **deterministicas** (sem LLM), e
expoe o contrato numerico que um loop de melhoria tem de respeitar.

Por que um VETOR de metricas e nao um numero: o Karpathy loop (familia 2
da meta-analise) funciona "SO quando ha 1 metrica objetiva". A Athena tem
um conjunto (REQ-AT-EVAL-02), e escolher um escalar seria uma decisao, nao
uma medicao. Por isso o aceite aqui e por **DOMINANCIA** entre vetores.

Os tres bracos:
- `cases` — o conjunto dourado (o rotulo e o caminho da nota);
- `metrics` — as formulas do corpus e o vetor de metricas;
- `profile` — o espaco de acao, ordenado por camada (L1..L7);
- `measure` — a medicao (motor em instancia privada, indice read-only);
- `ledger` — o registro append-only do antes e depois;
- `hillclimb` — o controlador (coordenada descendente + dominancia).

Nenhum import de terceiro: o pacote roda em stdlib.

**Spec:** docs/PLAN-phases.md FASE 2 (REQ-AT-EVAL-01..05)
"""

from __future__ import annotations

from athena.eval.cases import CaseSet, EvalCase
from athena.eval.hillclimb import ClimbResult, StopCriterion, climb
from athena.eval.log import Experiment, ExperimentLog
from athena.eval.measure import CaseOutcome, Measurement
from athena.eval.measure import measure as measure_profile
from athena.eval.metrics import (
    ALL_METRICS,
    GENERATION_OBJECTIVE_ROLES,
    GUARDRAIL,
    METRIC_K,
    PRIMARY,
    Metric,
    Roles,
    ScoreVector,
    hit_rate_at_k,
    mrr,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)
from athena.eval.profile import ACTION_SPACE, Knob, TuningProfile, blocked_knobs, knob

__all__ = [
    "ACTION_SPACE",
    "ALL_METRICS",
    "CaseOutcome",
    "CaseSet",
    "ClimbResult",
    "Experiment",
    "ExperimentLog",
    "GENERATION_OBJECTIVE_ROLES",
    "GUARDRAIL",
    "Knob",
    "METRIC_K",
    "Measurement",
    "Metric",
    "PRIMARY",
    "Roles",
    "ScoreVector",
    "StopCriterion",
    "TuningProfile",
    "blocked_knobs",
    "climb",
    "hit_rate_at_k",
    "knob",
    "measure_profile",
    "mrr",
    "ndcg_at_k",
    "precision_at_k",
    "recall_at_k",
]
