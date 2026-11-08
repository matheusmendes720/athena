"""Citacao com ancora e hash de evidencia.

Uma citacao sem ancora e um caminho; com ancora, e um endereco. O
grounding julga o CHUNK, entao a citacao tem de apontar para o chunk
exato — arquivo + secao — e dizer **qual versao** daquele chunk foi lida.

O hash da evidencia vem do **indice**: `chunks.content_hash` e
`sha256(texto_do_chunk)[:16]`, calculado na construcao do indice
(`retrieval/vaultsearch.py`). O arquivo, sozinho, nao conhece o chunk
(o chunk e uma janela de tokens, com sobreposicao) — por isso a ancora
e o hash vem do indice, e nao de uma releitura do arquivo.

O formato da ancora nao muda: `caminho#secao`. O hash e um campo novo,
que viaja junto — nunca no lugar da ancora.

**Spec:** docs/specs/SPEC-01-intake-and-intent.md
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

_HEADING = re.compile(r"^#{1,6}\s+(?P<title>.+?)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Citation:
    """Uma citacao ancorada, com a versao lida."""

    path: str
    section: str = ""
    line: int = 0
    evidence_hash: str = ""

    def render(self) -> str:
        """A ancora no formato do contrato: `caminho#secao`."""
        if self.section:
            return f"{self.path}#{self.section}"
        return self.path

    @property
    def anchor(self) -> str:
        return self.render()

    def as_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "section": self.section,
            "line": self.line,
            "anchor": self.anchor,
            "evidence_hash": self.evidence_hash,
        }


def citation_from_candidate(candidate: Any) -> Citation:
    """Monta a citacao de um candidato recuperado.

    O candidato vem do motor: `note` (caminho), `heading` (secao) e
    `evidence_hash` (a versao lida, calculada no indice). A `section` e a
    secao **resolvida** (o `heading` cru e vazio no chunk de frontmatter e no
    preambulo — `retrieve._resolve_sections`). O que faltar fica vazio — a
    citacao nunca inventa ancora nem hash.
    """
    return Citation(
        path=getattr(candidate, "note", "") or "",
        section=(getattr(candidate, "section", "") or getattr(candidate, "heading", "") or ""),
        line=int(getattr(candidate, "line", 0) or 0),
        evidence_hash=getattr(candidate, "evidence_hash", "") or "",
    )


def evidence_of(candidates: Iterable[Any]) -> list[dict[str, Any]]:
    """A evidencia citada: uma entrada por chunk recuperado.

    E o que permite responder "qual versao desse trecho foi lida?" sem
    releitura do vault — o hash ja viaja com o chunk.
    """
    return [citation_from_candidate(c).as_dict() for c in candidates]


def anchor_for(path: str, content: str, needle: str) -> Citation:
    """A ancora de um trecho dentro de um arquivo.

    TODO(SPEC-01): falta a busca com o heading mais proximo acima. O
    hash da evidencia NAO sai daqui — ele vem do indice (o chunk e uma
    janela de tokens; o arquivo, sozinho, nao o conhece). Esta funcao
    serve para REANCORAR uma citacao depois de uma edicao, e nao para
    produzir a evidencia.
    """
    return Citation(path=path)


def sections_of(content: str) -> list[str]:
    """Todos os headings de um documento."""
    return [m.group("title") for m in _HEADING.finditer(content)]
