"""A sintese com grounding — a MESMA resposta no Telegram e no HTTP.

A Athena tem dois clientes (o bot do Telegram e o TUI do celular) e **uma**
regra: a resposta só vale se os ids citados ([S1], [S2]...) existem nos
trechos recuperados. Essa regra estava escrita dentro do handler do
Telegram — e a superficie HTTP, que nasceu depois, ficou sem sintese
(só os trechos crus).

Aqui mora a regra, **uma vez**:

- `passages()` transforma os candidatos em trechos numerados (S1, S2...);
- `grounded()` confere mecanicamente os ids citados;
- `answer()` chama o modelo, confere o grounding e devolve o resultado
  **mesmo quando o modelo falha** (o erro vai no `degraded`, a resposta
  some, os trechos ficam).

O modelo e opcional: `answer(..., llm=...)` recebe a funcao (para o teste
nao tocar a rede).

**Spec:** docs/specs/SPEC-03-retrieve.md (o motor) · docs/specs/SPEC-07-telegram-surface.md
"""

from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable

#: O log desta camada. ⚠️ **Existe por causa de um defeito medido**, não por
#: gosto: ver o `except` do `answer()`.
_LOG = logging.getLogger("athena.answer")

#: quantos trechos vao para o modelo
PASSAGES = 6

#: o prompt do sistema: so os trechos, so citacao
SYSTEM = (
    "Você responde em português do Brasil, com base EXCLUSIVA nos trechos "
    "fornecidos. Cite os trechos usados com [S1], [S2]... Se os trechos não "
    "respondem à pergunta, diga exatamente isso e não invente. Seja direto."
)

_CITE = re.compile(r"\[S(\d+)\]")


@dataclass(frozen=True)
class Passage:
    """Um trecho numerado, citavel."""

    id: str
    note: str
    snippet: str
    fused: float = 0.0
    from_graph: bool = False
    heading: str = ""
    #: a secao **resolvida** (o `heading` cru e vazio no frontmatter/preambulo).
    #: ⚠️ **nao vai para o `as_dict()`** — o envelope nao muda de forma.
    section: str = ""
    evidence_hash: str = ""

    @property
    def anchor(self) -> str:
        """A ancora do contrato: `caminho#secao`."""
        secao = self.section or self.heading
        return f"{self.note}#{secao}" if secao else self.note

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "note": self.note, "snippet": self.snippet,
                "fused": self.fused, "from_graph": self.from_graph,
                "heading": self.heading, "evidence_hash": self.evidence_hash}


@dataclass(frozen=True)
class Answer:
    """O resultado da sintese — com o veredito do grounding."""

    question: str
    text: str
    passages: list[Passage] = field(default_factory=list)
    cited: list[str] = field(default_factory=list)
    grounded: bool = False
    degraded: list[str] = field(default_factory=list)
    error: str = ""
    ms: float = 0.0

    @property
    def sources(self) -> list[Passage]:
        """Os trechos citados — ou os 3 primeiros, se o modelo nao cited."""
        chosen = [p for p in self.passages if p.id in self.cited]
        return chosen or self.passages[:3]


def passages(candidates: list[Any]) -> list[Passage]:
    """Numerar os candidatos (S1, S2...). O Slice e o mesmo do canal."""
    out: list[Passage] = []
    for i, c in enumerate(candidates[:PASSAGES], start=1):
        out.append(Passage(
            id=f"S{i}",
            note=c.note,
            snippet=c.snippet,
            fused=c.fused,
            from_graph=getattr(c, "rank_graph", None) is not None,
            heading=getattr(c, "heading", "") or "",
            section=getattr(c, "section", "") or "",
            evidence_hash=getattr(c, "evidence_hash", "") or "",
        ))
    return out


def grounded(text: str, psg: list[Passage]) -> tuple[bool, list[str]]:
    """Grounding **mecanico**: os ids citados existem nos trechos?"""
    cited = sorted({f"S{n}" for n in _CITE.findall(text or "")}, key=lambda s: int(s[1:]))
    valid = {p.id for p in psg}
    return bool(cited) and all(c in valid for c in cited), cited


def build_prompt(question: str, psg: list[Passage]) -> str:
    """O prompt: os trechos numerados e a pergunta."""
    body = "\n\n".join(f"[{p.id}] {p.note}\n{p.snippet}" for p in psg)
    return f"TRECHOS:\n{body}\n\nPERGUNTA: {question}"


def answer(question: str, psg: list[Passage], degraded: list[str] | None = None,
           llm: Callable[..., Any] | None = None) -> Answer:
    """Sintetiza e confere. **Nunca levanta**: o erro vai no resultado."""
    degraded = list(degraded or [])
    started = time.perf_counter()

    try:
        if llm is None:
            from athena.llm import chat as llm_chat

            llm = llm_chat
        result = llm(build_prompt(question, psg), system=SYSTEM)
        text = result.text
        error = ""
    except Exception as exc:  # noqa: BLE001 — o erro vira degradacao, nao queda
        text = ""
        error = str(exc)
        degraded.append("llm")
        # ⚠️ **A razão tem de SAIR daqui, e não saía.**
        #
        # Medido a 2026-11-09 na caixa: 12 dos 18 turnos do journal com
        # `verdict: "stuck"` e `degraded: ["llm"]` — e **nenhum** dizia porquê.
        # O `Answer.error` guarda a mensagem, mas ele não cabe no `Turn` (o
        # `turn.schema.json` fecha `degraded` a um enum e o objecto tem
        # `additionalProperties: false`) e ninguém o lia ⇒ a única pista era
        # um rótulo. Investigar aquilo custou uma sessão inteira.
        #
        # O nível é WARNING porque é isso que ele é: o produto respondeu, mas
        # respondeu **sem síntese**. `str(exc)` nunca traz a chave — o
        # `llm.py` levanta `LLMError("o modelo respondeu HTTP 401")`, nunca o
        # valor da credencial.
        _LOG.warning(
            "sintese falhou (%s): %s — a resposta sai sem texto e o veredicto "
            "sera 'stuck'", type(exc).__name__, exc,
        )

    ms = (time.perf_counter() - started) * 1000
    ok, cited = grounded(text, psg)
    if text and not ok:
        degraded.append("grounding")
    return Answer(
        question=question,
        text=text,
        passages=psg,
        cited=cited,
        grounded=ok,
        degraded=degraded,
        error=error,
        ms=ms,
    )
