"""A superficie do Telegram da Athena.

Import de `aiogram` preguicoso: o `doctor` roda sem o bot instalado.

**Spec:** docs/specs/SPEC-07-telegram-surface.md
"""

from __future__ import annotations

COMMANDS: dict[str, str] = {
    "/start": "onboarding",
    "/help": "lista de comandos",
    "/ask": "consulta com retrieval hibrido + grounding + citacao",
    "/why": "por que esta nota apareceu (rank por braco + subgraph)",
    "/notes": "o subgrafo de 1 hop em torno da entidade",
    "/forget": "remove o alias aprendido (correcao do dono)",
    "/sources": "as notas mais citadas na sessao",
    "/stats": "grounding_rate, latencia, hits por braco, memoria por camada",
    "/write": "proposta de nota (grava SO apos /approve)",
}


def run(dry_run: bool = False) -> int:
    """Sobe o bot. Importa aiogram aqui dentro, de proposito."""
    try:
        from aiogram import Bot, Dispatcher  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            f"aiogram nao instalado: {exc}. Rode: pip install -e ."
        ) from exc
    raise NotImplementedError("SPEC-07: o bot ainda nao foi implementado")
