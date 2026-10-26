"""Citacao com ancora de secao.

Uma citacao sem ancora e um caminho; com ancora, e um endereco. O
grounding julga o CHUNK, entao a citacao tem de apontar para o chunk
exato — arquivo + secao.

**Spec:** docs/specs/SPEC-01-intake-and-intent.md
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^#{1,6}\s+(?P<title>.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Citation:
    """Uma citacao ancorada."""

    path: str
    section: str = ""
    line: int = 0

    def render(self) -> str:
        if self.section:
            return f"{self.path}#{self.section}"
        return self.path


def anchor_for(path: str, content: str, needle: str) -> Citation:
    """Acha a secao e a linha onde `needle` aparece.

    TODO(SPEC-01): implementar a busca com o heading mais proximo acima.
    """
    return Citation(path=path)


def sections_of(content: str) -> list[str]:
    """Todos os headings de um documento."""
    return [m.group("title") for m in _HEADING.finditer(content)]
