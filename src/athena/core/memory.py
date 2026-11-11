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
import unicodedata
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
    """M4 — alias aprendido: 'como o dono escreve' -> nota canonica.

    ⚠️ **Era um `NotImplementedError` ate 2026-11-09.** O que esta classe e',
    e o que ela nao e':

    - **Append-only, como o resto da memoria.** Um alias corrigido **acrescenta**
      uma linha; `lookup()` le a mais recente (`ORDER BY seq DESC`). Um
      `forget()` **nao apaga**: escreve um *tombstone* (`target` NULL), e o
      resultado continua auditavel — a alternativa (`DELETE`) destruiria a
      historia que a regra do repo manda preservar.
    - **O ficheiro e' o escopo** (`Q3` da SPEC-05: *"por vault e' mais seguro"*):
      dois vaults, dois ficheiros, dois M4. `paths.entities_db_path()` ja
      apontava para `memory/entities.sqlite` antes de existir codigo.
    - **A normalizacao e' propria, e nao a do `resolve.normalize()`.** Aquela
      apaga os espacos (certo para **titulos**, `os-quatro-momentos`), e um alias
      e' uma **frase** ("o vault", "a nota do grafo"): apagar os espacos tornaria
      a busca por subcadeia um gerador de falsos positivos.
    """

    SCHEMA = """
    CREATE TABLE IF NOT EXISTS aliases (
        seq       INTEGER PRIMARY KEY AUTOINCREMENT,
        alias     TEXT NOT NULL,
        target    TEXT,
        raw_alias TEXT NOT NULL,
        source    TEXT NOT NULL DEFAULT 'owner',
        ts        TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS ix_aliases_alias ON aliases(alias);
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    # ------------------------------------------------------------------ infra
    def _con(self):
        import sqlite3

        self.path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(self.path, timeout=5)
        con.executescript(self.SCHEMA)
        return con

    @staticmethod
    def fold(alias: str) -> str:
        """A forma de comparacao: sem diacritico, minusculo, espaco unico."""
        decomposed = unicodedata.normalize("NFKD", str(alias or ""))
        limpo = "".join(c for c in decomposed if not unicodedata.combining(c)).lower()
        return " ".join(limpo.split())

    # ----------------------------------------------------------------- escrita
    def learn(self, alias: str, target: str, source: str = "owner") -> None:
        """Aprende (ou corrige) um alias. Acrescenta — nunca edita."""
        chave = self.fold(alias)
        alvo = str(target or "").strip()
        if not chave:
            raise ValueError("alias vazio")
        if not alvo:
            raise ValueError("target vazio: para remover use forget()")
        with self._con() as con:
            con.execute(
                "INSERT INTO aliases (alias, target, raw_alias, source, ts) "
                "VALUES (?, ?, ?, ?, ?)",
                (chave, alvo, str(alias).strip(), source, _now_iso()),
            )

    def forget(self, alias: str) -> bool:
        """Remove pela frente, sem apagar a historia. `True` se havia algo."""
        chave = self.fold(alias)
        if not chave or self.lookup(alias) is None:
            return False
        with self._con() as con:
            con.execute(
                "INSERT INTO aliases (alias, target, raw_alias, source, ts) "
                "VALUES (?, NULL, ?, 'owner', ?)",
                (chave, str(alias).strip(), _now_iso()),
            )
        return True

    # ----------------------------------------------------------------- leitura
    def lookup(self, alias: str) -> str | None:
        chave = self.fold(alias)
        if not chave or not self.path.exists():
            return None
        with self._con() as con:
            row = con.execute(
                "SELECT target FROM aliases WHERE alias = ? ORDER BY seq DESC LIMIT 1",
                (chave,),
            ).fetchone()
        return row[0] if row and row[0] else None

    def entries(self) -> list[dict[str, Any]]:
        """O alias vivo de cada chave — o que o dono ve no `alias list`."""
        if not self.path.exists():
            return []
        with self._con() as con:
            rows = con.execute(
                "SELECT alias, target, raw_alias, source, ts FROM aliases "
                "WHERE seq IN (SELECT MAX(seq) FROM aliases GROUP BY alias) "
                "ORDER BY alias"
            ).fetchall()
        return [
            {"alias": r[0], "target": r[1], "raw": r[2], "source": r[3], "ts": r[4]}
            for r in rows
            if r[1]
        ]

    def mentioned(self, text: str) -> list[str]:
        """As notas canonicas que o texto **menciona** por alias.

        O alias mais **longo** ganha: "a nota do grafo" tem de vencer "o grafo",
        senao a escolha do dono seria anulada por um alias mais curto.
        """
        alvo = self.fold(text)
        if not alvo:
            return []
        vivos = [(e["alias"], e["target"]) for e in self.entries() if e["alias"]]
        vivos.sort(key=lambda par: len(par[0]), reverse=True)
        achados: list[str] = []
        for chave, target in vivos:
            if chave and chave in alvo and target not in achados:
                achados.append(target)
        return achados

