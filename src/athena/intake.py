"""Intake: pergunta -> intencao, entidades e keyphrases.

A intencao decide o plano. `unknown` nao gera resposta: gera pergunta
de volta.

As keyphrases alimentam o FTS5 — e o FTS5 e **OR**, nunca AND.

**Spec:** docs/specs/SPEC-01-intake-and-intent.md
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Intent = Literal[
    "explain_with_citations",
    "lookup_fact",
    "enumerate",
    "compare",
    "explore_graph",
    "write_proposal",
    "unknown",
]


@dataclass(frozen=True)
class Query:
    """Uma pergunta normalizada."""

    raw: str
    intent: Intent = "unknown"
    entities: tuple[str, ...] = ()
    keyphrases: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)

    def is_answerable(self) -> bool:
        return self.intent != "unknown" and bool(self.keyphrases)


def parse(raw: str) -> Query:
    """Normaliza a pergunta.

    TODO(SPEC-01): a extracao de entidades e keyphrases depende do modelo.
    ate la, so o intent e as keyphrases lexicas sao preenchidos.
    """
    keyphrases = tuple(w for w in raw.lower().split() if len(w) > 2)
    return Query(raw=raw, intent="unknown", keyphrases=keyphrases)
