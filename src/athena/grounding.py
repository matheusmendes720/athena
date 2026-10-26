"""Gate de grounding: por chunk, nao por resposta.

Cada chunk citado e avaliado sozinho: (a) responde a pergunta? (b) a
resposta esta grounded no chunk?

Se nenhum chunk sustenta a resposta, a resposta NAO SAI — o bot diz
que nao achou. Isso e o que separa um produto de uma demo.

**Spec:** docs/specs/SPEC-04-grounding.md
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Sequence


class Verdict(str, Enum):
    GROUNDED = "grounded"
    PARTIALLY = "partially_grounded"
    UNGROUNDED = "ungrounded"
    NEEDS_MORE = "needs_more_context"
    STUCK = "stuck"


@dataclass
class ChunkJudgement:
    """O veredito de um chunk."""

    chunk_id: int
    note: str
    verdict: Verdict
    reason: str = ""


@dataclass
class GroundingReport:
    """O veredito agregado do turno."""

    verdict: Verdict = Verdict.UNGROUNDED
    coverage: float = 0.0
    judgements: list[ChunkJudgement] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)
    replan_count: int = 0

    def may_answer(self) -> bool:
        """A resposta pode sair?"""
        return self.verdict in {Verdict.GROUNDED, Verdict.PARTIALLY}


def judge(chunks: Sequence[Any], answer: str) -> GroundingReport:
    """Julgaria os chunks citados.

    TODO(SPEC-04): depende do modelo avaliador. ate la, **nao** aprova nada:
    um grounding que nao rodou devolve UNGROUNDED, nunca GROUNDED.
    """
    return GroundingReport(verdict=Verdict.UNGROUNDED, coverage=0.0)
