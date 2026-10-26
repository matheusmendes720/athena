"""O export do ego-graph (S5) — o indice derivado, em **modo leitura**.

O Mini App quer desenhar o grafo do vault: as notas vizinhas de um escopo,
por wikilink. O export nao serve o grafo inteiro — serve o **escopo** (um
prefixo de `notes.path`) e as arestas **internas** dele (`depth=1`).

Tres medidas do anexo (`telegram/docs/specs/SPEC-10-anexo-viabilidade.md` §2)
moldaram este modulo:

- o indice **nao tem** coluna de escopo — o `scope` aqui e um **prefixo de
  `notes.path`**, reusando o criterio de `athena/src/athena/applicability.py`;
- o `scope.mode` do contrato e `"runtime"` ("nunca lista fixa de pastas") —
  por isso o prefixo vem da **requisicao**, nao do indice;
- 36% das arestas estao **penduradas** (`dst_id IS NULL`): o grafo e mais
  ralo que os wikilinks, e o export diz so o que o indice **resolve**.

**O indice nunca e reescrito** — o mesmo `mode=ro` do retrieve
(`athena/src/athena/retrieve.py`).
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from athena.core import paths

#: a versao do contrato do export (o arquivo versionado e o JSON Schema)
VERSION = "graph-export.v1"

#: o motor e 1-hop (GRAPH_HOPS=1 no motor promovido) — `depth != 1` e erro
DEPTH = 1

#: tetos do payload (o motor usa 40; o escopo inteiro tem hundreds)
MAX_NODES = 400
MAX_EDGES = 800


class ScopeNotFound(Exception):
    """O prefixo nao casa com nenhuma nota do indice."""


class InvalidDepth(Exception):
    """`depth` diferente de 1 — o motor nao tem o que oferecer."""


@dataclass
class GraphExport:
    """O export pronto para o JSON."""

    payload: dict[str, Any]
    truncated: bool = False

    def to_json(self) -> str:
        return json.dumps(self.payload, ensure_ascii=False, sort_keys=True)


def _note_type(fm_values: str | None) -> str | None:
    """O `type` do frontmatter — **anulavel**: so 42% das notas tem."""
    if not fm_values:
        return None
    try:
        data = json.loads(fm_values)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    value = data.get("type")
    return str(value) if value else None


def export(prefix: str, depth: int = DEPTH, index_path: Path | None = None) -> GraphExport:
    """O ego-graph do escopo: as notas do prefixo e as arestas internas.

    Devolve o payload do contrato `graph-export.v1`.
    """
    if int(depth) != DEPTH:
        raise InvalidDepth(f"depth={depth}: o motor e {DEPTH}-hop")

    index = Path(index_path) if index_path else paths.index_path()
    if not index.exists():
        raise ScopeNotFound(f"indice ausente: {index}")

    like = f"{prefix.rstrip('/')}/%" if prefix.strip("/") else "%"
    con = sqlite3.connect(f"file:{index.as_posix()}?mode=ro", uri=True)
    try:
        total = con.execute(
            "SELECT COUNT(*) FROM notes WHERE path LIKE ?", (like,)
        ).fetchone()[0]
        if not total:
            raise ScopeNotFound(f"prefixo sem notas: {prefix}")

        rows = con.execute(
            "SELECT id, path, title, fm_values FROM notes WHERE path LIKE ? "
            "ORDER BY path LIMIT ?",
            (like, MAX_NODES + 1),
        ).fetchall()
        mtime = con.execute(
            "SELECT MAX(mtime) FROM notes WHERE path LIKE ?", (like,)
        ).fetchone()[0]

        truncated = len(rows) > MAX_NODES
        rows = rows[:MAX_NODES]
        ids = [r[0] for r in rows]

        nodes = [
            {"id": r[0], "path": r[1], "title": r[2], "type": _note_type(r[3])}
            for r in rows
        ]

        edges = _edges(con, ids)
        if len(edges) > MAX_EDGES:
            edges = edges[:MAX_EDGES]
            truncated = True
    finally:
        con.close()

    payload = {
        "version": VERSION,
        "scope": {"kind": "path-prefix", "prefix": prefix},
        "depth": DEPTH,
        "index": {
            "notes": int(total),
            "mtime": _iso(mtime),
            "truncated": bool(truncated),
        },
        "nodes": nodes,
        "edges": edges,
    }
    return GraphExport(payload=payload, truncated=bool(truncated))


def _iso(epoch: float | None) -> str | None:
    """O `mtime` do indice (epoch) em ISO-8601 UTC — legivel no payload."""
    if not epoch:
        return None
    from datetime import datetime, timezone

    return datetime.fromtimestamp(float(epoch), tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _edges(con: sqlite3.Connection, ids: list[int]) -> list[dict[str, int]]:
    """As arestas **internas** ao escopo, so as resolvidas."""
    if not ids:
        return []
    marks = ",".join("?" * len(ids))
    rows = con.execute(
        f"SELECT src_id, dst_id FROM edges WHERE dst_id IS NOT NULL "
        f"AND src_id IN ({marks}) AND dst_id IN ({marks})",
        (*ids, *ids),
    ).fetchall()
    return [{"source": int(a), "target": int(b)} for a, b in rows]
