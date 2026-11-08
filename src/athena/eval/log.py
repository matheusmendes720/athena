"""O log de experimentos — o antes e depois, em vez de uma promessa.

⚠️ **O nome e proposital: `log`, nao `ledger`.** O ADR-0002 D3 da um dono por
estado, e o escopo da Athena ja tem um ledger: o **journal do turno** (M1,
`athena/memory/turns.jsonl`). Este arquivo nao e esse — e o registro das
**medicoes do harness**. Dois "ledgers" no mesmo escopo seria dois donos
para um estado.

O REQ-AT-EVAL-05 pede que toda mudanca de motor meca **antes e depois**.
Isto e o registro: cada medicao vira uma linha, e a linha nunca se
reescreve. Uma medicao errada **nao se edita** — entra outra que a
corrige.

O que torna a linha util depois e o `fingerprint`: o `embed_hash` do
chunk que o indice gravou. Se o fingerprint muda entre duas medicoes, o
CHUNKING mudou — e nenhuma mudanca de parametro explica isso. Sem a
impressao digital, um numero depois de outro e so ruido. E o
`case_set_hash` congela o gabarito (ADR-0008 D2/D5).

**Spec:** docs/PLAN-phases.md FASE 2 (REQ-AT-EVAL-05)
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator


@dataclass(frozen=True)
class Experiment:
    """Uma medicao registrada."""
    kind: str = "athena.eval.measurement"
    ts: float = field(default_factory=time.time)
    seq: int = 0
    label: str = ""
    profile: dict[str, Any] = field(default_factory=dict)
    scores: dict[str, float] = field(default_factory=dict)
    dominates: bool = False
    fingerprint: str = ""
    case_set: str = ""
    case_set_hash: str = ""
    cases: int = 0
    degraded: tuple[str, ...] = ()

    def to_json(self) -> str:
        data = asdict(self)
        data["degraded"] = list(self.degraded)
        return json.dumps(data, ensure_ascii=False, sort_keys=True)


class ExperimentLog:
    """Journal append-only em JSONL, com fsync por entrada."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._seq = 0

    def append(self, exp: Experiment) -> Experiment:
        """Acrescenta. NUNCA reescreve uma entrada existente."""
        self._seq += 1
        record = Experiment(**{**asdict(exp), "seq": self._seq})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(record.to_json() + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        return record

    def read(self) -> Iterator[Experiment]:
        """Le o log inteiro, tolerando uma ultima linha truncada."""
        if not self.path.exists():
            return
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                continue
            yield Experiment(
                kind=str(raw.get("kind", "?")),
                ts=float(raw.get("ts", 0.0)),
                seq=int(raw.get("seq", 0)),
                label=str(raw.get("label", "")),
                profile=dict(raw.get("profile", {})),
                scores=dict(raw.get("scores", {})),
                dominates=bool(raw.get("dominates", False)),
                fingerprint=str(raw.get("fingerprint", "")),
                case_set=str(raw.get("case_set", "")),
                case_set_hash=str(raw.get("case_set_hash", "")),
                cases=int(raw.get("cases", 0)),
                degraded=tuple(raw.get("degraded", ())),
            )

    def last(self) -> Experiment | None:
        """A ultima entrada — o incumbent."""
        last: Experiment | None = None
        for exp in self.read():
            last = exp
        return last
