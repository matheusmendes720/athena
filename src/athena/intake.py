"""Intake: pergunta -> intencao, entidades e keyphrases.

A intencao decide o plano. `unknown` nao gera resposta: gera pergunta
de volta.

As keyphrases alimentam o FTS5 — e o FTS5 e **OR**, nunca AND.

**Spec:** docs/specs/SPEC-01-intake-and-intent.md
"""

from __future__ import annotations

import re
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

#: As regras do classificador **local**, por ordem. A primeira que casa decide.
#: O modelo so e chamado na duvida (ADR-0039 D4) — e hoje a duvida nao existe:
#: o fallback e `explain_with_citations`, o intent padrao do produto, e o bot
#: nunca cala. (Com `unknown` como fallback, o `is_answerable()` bloqueava
#: 100% dos turnos — medido 2026-11-02.)
_RULES: tuple[tuple[Intent, str], ...] = (
    ("enumerate", r"\b(quais|lista|liste|listar|mostre|mostrar|enumere|enumera)\b"),
    ("compare", r"\b(vs\.?|versus|compar\w*|diferen\w*|melhor|pior)\b"),
    ("explore_graph", r"\b(grafo|conex\w*|ligac\w*|relacionad\w*|vizinh\w*|explor\w*)\b"),
    ("write_proposal", r"\b(escrev\w*|escrit\w*|rascunh\w*|redig\w*|proposta)\b"),
    ("lookup_fact", r"\b(qual|quando|onde|quem|quanto|defin\w*|signific\w*)\b"),
    ("explain_with_citations", r"\b(explic\w*|por que|porque|como|o que)\b"),
)

#: O intent de ultima linha: a pergunta e uma pergunta.
DEFAULT_INTENT: Intent = "explain_with_citations"

_COMPILED = tuple((intent, re.compile(pattern, re.IGNORECASE)) for intent, pattern in _RULES)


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


def classify(raw: str) -> Intent:
    """O intent, pela heuristica local. **Nunca** `unknown`."""
    for intent, pattern in _COMPILED:
        if pattern.search(raw or ""):
            return intent
    return DEFAULT_INTENT


def parse(raw: str) -> Query:
    """Normaliza a pergunta.

    O intent sai da **heuristica local** (a tabela acima) e as keyphrases do
    lexical. O `TODO(SPEC-01)` — extracao de entidades por modelo — fica para
    a fase de research; o que importa agora e o intent deixar de ser `unknown`
    sempre, para que o `plan` possa ser escolhido (ADR-0039 D4).
    """
    keyphrases = tuple(w for w in raw.lower().split() if len(w) > 2)
    return Query(raw=raw, intent=classify(raw), keyphrases=keyphrases)
