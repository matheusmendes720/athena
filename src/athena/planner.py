"""Planner: consulta -> plano de retrieval (camada de memoria M2).

O plano e lido da memoria M2 e ajustado pelas regras AD-1..AD-4. O
ajuste fica no `reason` do plano, e a memoria e reescrita com o
resultado — e isso que fecha o laco.

**Spec:** docs/specs/SPEC-02-planner-and-memory.md
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Arm = Literal["bm25", "dense", "graph"]


@dataclass
class Plan:
    """O plano de retrieval de um turno."""

    arms: tuple[Arm, ...] = ("bm25", "dense", "graph")
    k: int = 20
    weights: tuple[float, ...] = (1.0, 1.0, 0.5)
    hops: int = 1
    reason: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def without(self, arm: Arm) -> "Plan":
        """Remove um braco (degradacao)."""
        idx = [i for i, a in enumerate(self.arms) if a == arm]
        if not idx:
            return self
        i = idx[0]
        return Plan(
            arms=tuple(a for j, a in enumerate(self.arms) if j != i),
            k=self.k,
            weights=tuple(w for j, w in enumerate(self.weights) if j != i),
            hops=self.hops,
            reason=self.reason,
            metadata=self.metadata,
        )


#: regras de adaptacao, com o sinal que as dispara
ADAPT_RULES = {
    "AD-1": "grounding falhou 2x na mesma classe -> sobe k, liga denso, sobe hops",
    "AD-2": "braco denso caiu -> desliga o denso (degrada, nao quebra)",
    "AD-3": "nota pouco rankeada fundamentou a resposta -> sobe o prior (M3)",
    "AD-4": "grafo nao contribuiu N turnos -> confia em bm25+denso, reduz hops",
}


def plan_for(query, policy: dict[str, Any]) -> Plan:
    """Monta o plano a partir da politica M2 e do ajuste de adaptacao.

    A politica **agora e lida**: o `default_plan` dela decide os bracos, o k,
    os pesos e os saltos. Sem politica (ou sem `default_plan`), o plano e o
    padrao medido — os tres bracos, `k=20`, pesos `1.0/1.0/0.5`, 1 salto.

    ⚠️ `TODO(SPEC-02)`: o **ajuste** de adaptacao (AD-1..AD-4) continua sendo
    prosa — as regras em `ADAPT_RULES` ainda nao sao executaveis, e o
    `grounding_fail_streak` de cada classe ainda nao tem escritor. O que o
    plano ja garante e que os pesos e os bracos **andam juntos** (o `without`
    tira um de cada).
    """
    dp = (policy or {}).get("default_plan") or {}

    arms = tuple(dp.get("arms") or ("bm25", "dense", "graph"))
    weights = list(dp.get("weights") or [])
    if len(weights) != len(arms):
        weights = [1.0] * len(arms)

    hops = dp.get("hops")
    hops = 1 if hops is None else max(0, min(1, int(hops)))
    k = int(dp.get("k") or 0) or 20

    return Plan(
        arms=arms,
        k=k,
        weights=tuple(float(w) for w in weights),
        hops=hops,
        reason="politica: default_plan" if dp else "plano padrao",
    )
