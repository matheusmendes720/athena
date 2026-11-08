"""O portao de aplicabilidade — a REGRA, e o instrumento que a mede.

O corpus (`14_obsidian_rag.md` §11) lista os modos de falha de um RAG
sobre Obsidian, e o primeiro e literal:

    "Retrieves archived / WIP notes | No filter on `status` frontmatter"

O indice JA carrega o dado: `notes.fm_keys` (JSON array de chaves) e
`notes.fm_values` (JSON map chave -> valor). **Ninguem le.**

⚠️ **ESTE E O INSTRUMENTO, NAO A FORMA PROMOVIDA.** O
[`ADR-0007`](../../docs/adr/ADR-0007-filtro-de-aplicabilidade-frontmatter.md)
D1 promove o filtro a **coluna tipada e indexada**, com a condicao sendo um
`WHERE` na consulta — e rejeita explicitamente *"uma heuristica em Python
pos-retrieval"*, que e o que este modulo faz. A diferenca nao e academica:
aqui o filtro encurta o resultado (o top-k ja vem hidratado), enquanto um
`WHERE` devolve o top-k cheio.

Entao este modulo tem **duas** funcoes, e elas sao diferentes:
1. **O modelo da regra** — `ApplicabilityPolicy` — que e o que o plano
   (M2) vai carregar. O `fail-open` do ADR-0007 D3 ja e o comportamento
   daqui: a ausencia de metadado NAO e inaplicabilidade.
2. **O instrumento** — o harness mede o efeito de cada politica sobre o
   conjunto dourado. E o que o ADR-0008 exige: *"o filtro precisa ser
   medido"* antes de virar filtro promoted.

A forma promovida (colunas tipadas + `WHERE`) e uma mudanca no motor
promovido, que tem o `DESIGN.md` como contrato — e um rebuild do indice.

Isto e a **aplicabilidade** — o campo `C` do tripulo de skill (`M`, `R`,
`C`) em `Mastery_of_Agentic_Skills` §2 — e a "state-aware selection" do
§5 do mesmo documento: *"nearest neighbors in a vector space are not
necessarily nearest neighbors in **applicability**"*.

**Spec:** docs/PLAN-phases.md FASE 2 (REQ-AT-EVAL-01, REQ-AT-EVAL-02)
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

#: chaves de frontmatter que tipicamente carregam estado
STATUS_KEYS = ("status", "state", "draft")


@dataclass(frozen=True)
class NoteMeta:
    """Os metadados de uma nota, como o indice os guarda."""
    note_id: int
    path: str
    fm_keys: tuple[str, ...] = ()
    fm_values: Mapping[str, Any] = field(default_factory=dict)

    @property
    def status(self) -> str:
        """O status declarado, em minusculas. Vazio se nao houver."""
        for key in STATUS_KEYS:
            for k, v in self.fm_values.items():
                if str(k).strip().lower() == key:
                    return str(v).strip().lower()
        return ""

    def has_key(self, key: str) -> bool:
        low = key.strip().lower()
        return any(str(k).strip().lower() == low for k in self.fm_keys)


@dataclass(frozen=True)
class ApplicabilityPolicy:
    """O que entra e o que sai da busca.

    Uma politica vazia nao filtra nada — e o estado padrao, para que o
    harness meca o motor como ele e, e a politica seja um Eixo a parte.
    """
    exclude_status: tuple[str, ...] = ()
    include_prefix: tuple[str, ...] = ()
    exclude_prefix: tuple[str, ...] = ()
    exclude_daily: bool = False
    require_keys: tuple[str, ...] = ()
    exclude_keys: tuple[str, ...] = ()

    def allows(self, meta: NoteMeta) -> bool:
        """A nota pode entrar no resultado?"""
        status = meta.status
        if status and status in {s.lower() for s in self.exclude_status}:
            return False
        if self.include_prefix:
            if not any(meta.path.startswith(p) for p in self.include_prefix):
                return False
        if any(meta.path.startswith(p) for p in self.exclude_prefix):
            return False
        if self.exclude_daily and _looks_daily(meta.path):
            return False
        for key in self.require_keys:
            if not meta.has_key(key):
                return False
        for key in self.exclude_keys:
            if meta.has_key(key):
                return False
        return True

    def describe(self) -> str:
        """A politica em uma linha — vai para o ledger."""
        bits: list[str] = []
        if self.exclude_status:
            bits.append("sem status " + "/".join(self.exclude_status))
        if self.include_prefix:
            bits.append("so " + "/".join(self.include_prefix))
        if self.exclude_prefix:
            bits.append("sem " + "/".join(self.exclude_prefix))
        if self.exclude_daily:
            bits.append("sem notas diarias")
        if self.require_keys:
            bits.append("exige " + "/".join(self.require_keys))
        if self.exclude_keys:
            bits.append("sem chave " + "/".join(self.exclude_keys))
        return "; ".join(bits) if bits else "sem filtro"

    def is_empty(self) -> bool:
        return self == ApplicabilityPolicy()


def _looks_daily(path: str) -> bool:
    """Heuristica de nota diaria: pasta `daily/` ou arquivo `AAAA-MM-DD*`."""
    low = path.lower()
    if "/daily/" in low or low.startswith("daily/"):
        return True
    name = low.rsplit("/", 1)[-1]
    return len(name) >= 10 and name[4] == "-" and name[7] == "-" and name[:4].isdigit()


def load_meta(con: sqlite3.Connection, note_ids: Iterable[int]) -> dict[int, NoteMeta]:
    """Os metadados das notas, em UMA consulta.

    O `hydrate` do motor nao traz o frontmatter; por isso o filtro
    busca os metadados das notas ja selecionadas. Uma consulta por
    medicao, nao uma por chunk.
    """
    ids = sorted({int(i) for i in note_ids})
    if not ids:
        return {}
    out: dict[int, NoteMeta] = {}
    chunk = 400
    for start in range(0, len(ids), chunk):
        part = ids[start:start + chunk]
        ph = ",".join("?" * len(part))
        for nid, path, keys, values in con.execute(
            f"SELECT id, path, fm_keys, fm_values FROM notes WHERE id IN ({ph})", part
        ):
            out[int(nid)] = NoteMeta(
                note_id=int(nid),
                path=str(path),
                fm_keys=tuple(_as_list(keys)),
                fm_values=_as_map(values),
            )
    return out


def _as_list(raw: Any) -> list[str]:
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []
    if isinstance(data, list):
        return [str(x) for x in data]
    return []


def _as_map(raw: Any) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return {}
    if isinstance(data, dict):
        return {str(k): v for k, v in data.items()}
    return {}


def apply_policy(
    results: Sequence[Mapping[str, Any]],
    meta: Mapping[int, NoteMeta],
    policy: ApplicabilityPolicy,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separa o resultado em (permitidos, barrados).

    O motor hidrata so o top-k; barrar depois da hidratacao **encurta** o
    resultado. Isso e o comportamento honesto de um filtro de estado: uma
    nota arquivada nao deve responder, e o conjunto que sobra e menor.
    O custo e visivel no harness (o recall cai se o conjunto dourado
    espera notas barradas) — e por isso que a politica tambem e um Eixo
    do auto-research: ela muda, e a mudanca e medida.
    """
    kept: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    for r in results:
        note_id = r.get("note_id")
        info = meta.get(int(note_id)) if note_id is not None else None
        if info is None or policy.allows(info):
            kept.append(dict(r))
        else:
            blocked.append(dict(r))
    return kept, blocked
