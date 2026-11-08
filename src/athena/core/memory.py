"""As 4 camadas de memoria: M1, M2, M3, M4.

M1 journal (imutavel) · M2 politica de consulta · M3 memoria de nota
(prior de re-ranking) · M4 memoria de entidade (alias aprendido).

A memoria e append-only: uma resposta errada vira uma entrada nova que a
corrige, nunca uma edicao.

**Spec:** docs/specs/SPEC-02-planner-and-memory.md
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _now_iso() -> str:
    """O instante do turno em ISO-8601 UTC — o que o `turn.schema.json` exige."""
    return datetime.now(UTC).isoformat()


@dataclass
class Turn:
    """M1 — o registro de um turno.

    Os defaults sao **validos por construcao**: o schema exige `plan` com 4
    campos, `subgraph.notes_reached`, `grounding.verdict` **e** `grounding.level`,
    e `cost.ms` — um `Turn()` vazio nao pode violar o proprio contrato.
    """

    turn_id: str
    raw_query: str
    intent: str = "unknown"
    entities: list[str] = field(default_factory=list)
    keyphrases: list[str] = field(default_factory=list)
    plan: dict[str, Any] = field(
        default_factory=lambda: {"arms": ["bm25"], "k": 20, "weights": [1.0], "hops": 1}
    )
    subgraph: dict[str, Any] = field(default_factory=lambda: {"notes_reached": 0})
    candidates: list[dict[str, Any]] = field(default_factory=list)
    answer: str | None = None
    citations: list[str] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    grounding: dict[str, Any] = field(
        default_factory=lambda: {"verdict": "ungrounded", "level": "mechanical"}
    )
    cost: dict[str, Any] = field(default_factory=lambda: {"ms": 0})
    degraded: list[str] = field(default_factory=list)
    healing: list[str] = field(default_factory=list)
    ts: str = field(default_factory=_now_iso)

    def to_dict(self) -> dict[str, Any]:
        """O turno como o schema o ve."""
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)


class TurnsJournal:
    """M1 — journal append-only em JSONL."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def append(self, turn: Turn) -> None:
        """Grava um turno. **Levanta** se nao conseguir — quem chama decide
        se a falha impede a resposta (a resposta NUNCA e impedida)."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(turn.to_json() + "\n")
            fh.flush()
            os.fsync(fh.fileno())

    def count(self) -> int:
        """Quantos turnos ja foram gravados (o `turn_id` seguinte sai daqui)."""
        if not self.path.exists():
            return 0
        return sum(1 for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip())

    def next_turn_id(self) -> str:
        """O id do proximo turno — monotonico **por journal** (nao global).

        E o **maior** id ja gravado + 1, nao a contagem: assim uma purga ou um
        corte no ficheiro nao faz o contador recuar nem reusar um id.
        """
        maior = 0
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                m = re.search(r'"turn_id"\s*:\s*"t-(\d+)"', line)
                if m:
                    maior = max(maior, int(m.group(1)))
        return f"t-{maior + 1:06d}"

    def read_all(self) -> list[Turn]:
        if not self.path.exists():
            return []
        out: list[Turn] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                continue
            known = {f for f in Turn.__dataclass_fields__}
            out.append(Turn(**{k: v for k, v in raw.items() if k in known}))
        return out


class PolicyStore:
    """M2 — a politica de consulta por classe."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"version": "v0", "default_plan": {}, "classes": {}}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, policy: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(policy, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8"
        )


class NoteMemory:
    """M3 — prior por nota: hits, citacoes, ultima vez, decay."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def bump(self, note: str, cited: bool = False) -> None:
        """Registra um acerto de nota. TODO(SPEC-02): implementar em sqlite."""
        raise NotImplementedError("SPEC-02: M3 ainda nao implementada")

    def prior(self, note: str) -> float:
        """O quanto esta nota sobe no re-ranking."""
        return 0.0


class EntityMemory:
    """M4 — alias aprendido: 'como o dono escreve' -> nota canonica."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def learn(self, alias: str, target: str) -> None:
        """TODO(SPEC-05): implementar em sqlite."""
        raise NotImplementedError("SPEC-05: M4 ainda nao implementada")

    def lookup(self, alias: str) -> str | None:
        return None
