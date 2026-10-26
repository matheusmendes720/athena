"""Resolucao fuzzy das arestas quebradas do grafo.

35,9% das arestas de wikilink nao resolvem (2.239 de 6.231). Resolver
e o que devolve um terco do acervo a travessia de grafo.

A ordem: titulo normalizado -> similaridade trigram. E o que se aprende
vira memoria de entidade (M4).

**Spec:** docs/specs/SPEC-05-resolve-fuzzy.md
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Resolution:
    """O resultado de tentar resolver um link."""

    link: str
    target: str | None
    method: str  # "exact" | "normalized" | "trigram" | "unresolved"
    score: float = 0.0


def normalize(title: str) -> str:
    """Normaliza um titulo para comparacao: minusculas, sem diacriticos, sem espacos."""
    import unicodedata

    txt = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    return "".join(txt.lower().split())


def trigram_similarity(a: str, b: str) -> float:
    """Similaridade de trigramas (0..1). Implementacao propria, sem dependencia."""
    ta = {a[i : i + 3] for i in range(max(1, len(a) - 2))}
    tb = {b[i : i + 3] for i in range(max(1, len(b) - 2))}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def resolve(link: str, vault: Path) -> Resolution:
    """Resolve um wikilink para um arquivo do vault.

    TODO(SPEC-05): implementar exato -> normalizado -> trigram, e registrar o
    alias aprendido na memoria M4.
    """
    return Resolution(link=link, target=None, method="unresolved")
