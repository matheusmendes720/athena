"""O controlador: coordenada descendente com aceite por dominancia.

Este e o "heartbeat" da Athena — e **nao e RL**.

O Karpathy loop (familia 2 da meta-analise) e "1 metrica + git". Ele
funciona "SO quando ha 1 metrica objetiva" — e o proprio corpus diz que
ele "nao escala pra multi-feature". A Athena tem um **conjunto**
(REQ-AT-EVAL-02: Recall@20 >= 0,80 | MRR >= 0,65 | Hit Rate@20 >= 0,95),
e escolher um escalar seria uma **decisao**, nao uma medicao. Logo:

- o aceite e por **DOMINANCIA** entre vetores — melhora uma primaria e
  nao regride nenhuma guarda — e nao por recompensa escalar;
- o espaco de acao e **discreto e pequeno** (os Eixos com faixa), entao
  a maquinaria continua de exploracao do RL seria desproporcional;
- a ordem do espaco e por **camada** (L1..L7), e por isso o loop nao
  consegue mexer numa camada alta antes de esgotar a baixa.

O que o loop NAO faz: tocar o vault, chamar modelo, ou se promover. A
**promocao e humana** (G0) — o loop mede e sugere; o dono decide.

**Spec:** docs/PLAN-phases.md FASE 2 (REQ-AT-EVAL-02, REQ-AT-EVAL-05)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

from athena.eval.log import Experiment, ExperimentLog
from athena.eval.metrics import ScoreVector
from athena.eval.profile import ACTION_SPACE, Knob, TuningProfile

#: o que mede um perfil. Injetado: e o que torna o controlador testavel
#: OFFLINE, sem indice e sem motor (o motor so entra na implementacao
#: real, em `measure.py`).
Measurer = Callable[[TuningProfile], Any]


@dataclass(frozen=True)
class StopCriterion:
    """Quando parar. Os tres motivos que a meta-analise aponta.

    - `max_rounds` e o `--max-iterations` (loop brittleness: o loop gira
      eternamente sem progredir);
    - `max_measurements` e o hard cap de custo (runaway cost);
    - `epsilon` e a tolerancia do aceite por dominancia.
    """
    max_rounds: int = 3
    max_measurements: int = 60
    epsilon: float = 0.0


@dataclass(frozen=True)
class ClimbResult:
    """O que o loop aprendeu."""
    profile: TuningProfile
    scores: ScoreVector
    baseline_scores: ScoreVector
    rounds: int = 0
    measurements: int = 0
    improvements: tuple[tuple[str, Any, Any], ...] = ()
    exhausted: tuple[str, ...] = ()
    skipped: tuple[tuple[str, str], ...] = ()
    stopped_because: str = ""
    fingerprints: tuple[str, ...] = ()

    @property
    def improved(self) -> bool:
        return bool(self.improvements)

    def render(self) -> str:
        lines = [f"paradas: {self.stopped_because}",
                 f"rodadas: {self.rounds}  medicoes: {self.measurements}",
                 f"melhorou: {'sim' if self.improved else 'nao'}"]
        if self.improvements:
            lines.append("  eixos movidos:")
            for name, old, new in self.improvements:
                lines.append(f"    {name}: {old} -> {new}")
        if self.skipped:
            lines.append("  eixos nao tocados:")
            for name, why in self.skipped:
                lines.append(f"    {name}: {why}")
        if self.exhausted:
            lines.append("  eixos esgotados (nenhuma mudanca no resultado): "
                         + ", ".join(self.exhausted))
        lines.append("  baseline:")
        lines.extend("    " + ln for ln in self.baseline_scores.render().splitlines())
        lines.append("  final:")
        lines.extend("    " + ln for ln in self.scores.render().splitlines())
        return "\n".join(lines)

    def promotion_note(self) -> str:
        """O texto da sugestao de promocao. O humano decide (G0)."""
        if not self.improved:
            return ("Nenhuma mudanca de parametro dominou a linha de base. "
                    "Nada a promover.")
        delta = self.scores.delta(self.baseline_scores)
        bits = ", ".join(f"{k} {v:+.4f}" for k, v in delta.items() if v)
        return (
            "SUGESTAO (nao aplicada): o perfil medido dominou a linha de base "
            f"({bits}). O perfil continua o do dono ate que ele aprove — o "
            "G0 e humano por desenho.\n"
            "⚠️ O perfil foi otimizado contra O MESMO conjunto que mede "
            "(ADR-0008 D3). O numero subiu; a verdade nao necessariamente. "
            "Promover exige um conjunto de held-out, disjunto deste — e um "
            "conjunto que cubra mais de uma pasta."
        )


def _dominates(a: ScoreVector, b: ScoreVector, epsilon: float) -> bool:
    return a.dominates(b, epsilon)


def _pareto_best(candidates: Sequence[tuple[Any, ScoreVector]]) -> tuple[Any, ScoreVector] | None:
    """Entre os candidatos que dominam a linha de base, o que NAO e dominado
    por nenhum outro.

    Sem um escalar para "qual e o melhor", a escolha honesta e a ordem
    parcial: sobram os indifferententes, e o primeiro da varredura
    (deterministico) vence o empate.
    """
    if not candidates:
        return None
    survivors: list[tuple[Any, ScoreVector]] = []
    for cand in candidates:
        dominated_by_another = False
        for other, other_scores in candidates:
            if other is cand:
                continue
            if _dominates(other_scores, cand[1], 0.0):
                dominated_by_another = True
                break
        if not dominated_by_another:
            survivors.append(cand)
    return survivors[0] if survivors else None


def climb(
    baseline: TuningProfile,
    measurer: Measurer,
    action_space: Sequence[Knob] = ACTION_SPACE,
    ledger: ExperimentLog | None = None,
    stop: StopCriterion | None = None,
    case_set: str = "",
) -> ClimbResult:
    """Sobe o perfil, um Eixo por vez, na ordem das camadas.

    A cada Eixo: varre a grade, mede cada ponto, e aceita o ponto que
    **domina** a linha de base. Um Eixo que nao muda o conjunto de
    resultados para nenhum ponto fica **esgotado** e sai das rodadas
    seguintes — e o criterio de parada que nao precisa de juiz.
    """
    stop = stop or StopCriterion()
    current = baseline
    current_meas = measurer(current)
    baseline_scores = current_meas.scores

    improvements: list[tuple[str, Any, Any]] = []
    skipped: list[tuple[str, str]] = []
    exhausted: set[str] = set()
    fingerprints: list[str] = []
    measurements = 1
    rounds = 0
    #: o motivo da parada. Vazio = ainda rodando. Nao e sobrescrito por
    #: um motivo mais fraco — o orcamento esgotado NAO e "convergiu".
    stopped = ""

    for knob in action_space:
        if not knob.tunable:
            skipped.append((knob.name, knob.reason or "nao ajustavel"))
            continue

    for _round in range(stop.max_rounds):
        rounds += 1
        improved_this_round = False

        for knob in action_space:
            if not knob.tunable or knob.name in exhausted:
                continue
            if measurements >= stop.max_measurements:
                stopped = "orcamento de medicoes esgotado"
                break

            winners: list[tuple[Any, ScoreVector]] = []
            changed_paths = False

            for value in knob.grid():
                if value == current.get(knob.name):
                    continue
                if measurements >= stop.max_measurements:
                    stopped = "orcamento de medicoes esgotado"
                    break
                candidate = current.with_(knob.name, value)
                meas = measurer(candidate)
                measurements += 1
                if meas.retrieved_paths != current_meas.retrieved_paths:
                    changed_paths = True
                if meas.chunking_fingerprint:
                    fingerprints.append(meas.chunking_fingerprint)
                _log(ledger, knob, candidate, meas, _dominates(
                    meas.scores, current_meas.scores, stop.epsilon),
                    case_set, len(meas.cases))
                if _dominates(meas.scores, current_meas.scores, stop.epsilon):
                    winners.append((value, meas.scores))

            if not changed_paths:
                # o Eixo nao muda NADA no resultado: nao ha o que aprender
                exhausted.add(knob.name)
                continue

            best = _pareto_best(winners)
            if best is not None:
                value, scores = best
                old = current.get(knob.name)
                current = current.with_(knob.name, value)
                current_meas = _re_measure(measurer, current)
                measurements += 1
                improvements.append((knob.name, old, value))
                improved_this_round = True

        if not improved_this_round:
            if not stopped:
                stopped = "nenhum Eixo dominou a linha de base"
            break
        if measurements >= stop.max_measurements:
            stopped = "orcamento de medicoes esgotado"
            break

    return ClimbResult(
        profile=current,
        scores=current_meas.scores,
        baseline_scores=baseline_scores,
        rounds=rounds,
        measurements=measurements,
        improvements=tuple(improvements),
        exhausted=tuple(sorted(exhausted)),
        skipped=tuple(skipped),
        stopped_because=stopped or "convergiu",
        fingerprints=tuple(sorted(set(fingerprints))),
    )


def _re_measure(measurer: Measurer, profile: TuningProfile):
    return measurer(profile)


def _log(
    ledger: ExperimentLog | None,
    knob: Knob,
    profile: TuningProfile,
    meas,
    dominates: bool,
    case_set: str,
    cases: int,
) -> None:
    """Cada medicao entra no ledger. Inclusive as que nao dominaram."""
    if ledger is None:
        return
    ledger.append(Experiment(
        label=f"{knob.layer}:{knob.name}",
        profile=profile.as_dict(),
        scores=meas.scores.as_dict(),
        dominates=dominates,
        fingerprint=meas.chunking_fingerprint,
        case_set=case_set,
        case_set_hash=meas.case_set_hash,
        cases=cases,
        degraded=tuple(meas.scores.degraded),
    ))
