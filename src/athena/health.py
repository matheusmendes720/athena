"""Auto-cura: as 4 superficies que podem cair.

Cada superficie tem DETECTOR -> REPARO -> PROVA.

SH-3 tem uma armadilha medida: o watchdog relanca o headless noutra porta,
mas a rota do `tailscale serve` NAO acompanha => 502 silencioso com o
servidor vivo no PC. Por isso a porta e PINADA e a rota e VERIFICADA.

**Spec:** docs/specs/SPEC-06-health-selfhealing.md
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class Surface(str, Enum):
    """As 4 superficies de falha."""

    SH1_INDEX = "SH-1"   # indice velho
    SH2_DENSE = "SH-2"   # braco denso caiu
    SH3_TRANSPORT = "SH-3"  # transporte MCP caiu
    SH4_QUALITY = "SH-4"  # qualidade desabou


@dataclass
class HealResult:
    """O que a auto-cura fez."""

    surface: Surface
    healed: bool
    detail: str = ""
    evidence: dict[str, Any] = None  # type: ignore[assignment]


def detect(surface: Surface) -> HealResult:
    """Detecta a falha de uma superficie.

    TODO(SPEC-06): cada detector tem que medir o PLANO DE DADOS. Um check
    que mede superficie e pior que nenhum check (contrato C-2).
    """
    raise NotImplementedError("SPEC-06: detectors de auto-cura ainda nao implementados")
