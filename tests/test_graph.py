"""O export do ego-graph (S5) — o indice derivado, em modo leitura.

Os testes usam um **mini indice** (SQLite em `tmp_path`), nao o indice real:
o teste nao pode depender do vault nem escrever nele. O `mode=ro` tambem e
verificado — o arquivo do indice nao pode ser reescrito.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from athena import graph


def _mini_index(path: Path) -> None:
    """Um indice com 3 notas e 2 arestas resolvidas + 1 pendurada."""
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE notes (
          id INTEGER PRIMARY KEY, path TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
          bytes INTEGER, mtime REAL, frontmatter TEXT, fm_keys TEXT, fm_values TEXT,
          n_chunks INTEGER DEFAULT 0, content_hash TEXT);
        CREATE TABLE edges (
          src_id INTEGER NOT NULL, dst_raw TEXT NOT NULL, dst_id INTEGER,
          dst_norm TEXT NOT NULL);
    """)
    con.executemany(
        "INSERT INTO notes (id, path, title, mtime, fm_values) VALUES (?,?,?,?,?)",
        [
            (1, "2_projeto/um.md", "Um", 1792285618.0, json.dumps({"type": "moc"})),
            (2, "2_projeto/sub/dois.md", "Dois", 1792285619.0, None),
            (3, "3_indice/tres.md", "Tres", 1792285620.0, json.dumps({"type": None})),
        ],
    )
    con.executemany(
        "INSERT INTO edges (src_id, dst_raw, dst_id, dst_norm) VALUES (?,?,?,?)",
        [
            (1, "Dois", 2, "dois"),
            (1, "Pendurado", None, "pendurado"),
            (3, "Um", 1, "um"),
        ],
    )
    con.commit()
    con.close()


@pytest.fixture()
def index_path(tmp_path) -> Path:
    path = tmp_path / "index.sqlite"
    _mini_index(path)
    return path


def test_export_devolve_o_contrato(index_path):
    result = graph.export("2_projeto", index_path=index_path)
    payload = result.payload
    assert payload["version"] == "graph-export.v1"
    assert payload["scope"] == {"kind": "path-prefix", "prefix": "2_projeto"}
    assert payload["depth"] == 1
    assert payload["index"]["notes"] == 2
    assert payload["index"]["truncated"] is False
    assert [n["id"] for n in payload["nodes"]] == [2, 1]  # ORDER BY path
    assert payload["edges"] == [{"source": 1, "target": 2}]


def test_aresta_pendurada_nao_entra(index_path):
    """A aresta sem `dst_id` nao e exportada — e o grafo e mais ralo que os wikilinks."""
    payload = graph.export("2_projeto", index_path=index_path).payload
    assert len(payload["edges"]) == 1
    assert all(e["target"] is not None for e in payload["edges"])


def test_type_anulavel(index_path):
    payload = graph.export("2_projeto", index_path=index_path).payload
    tipos = {n["path"]: n["type"] for n in payload["nodes"]}
    assert tipos["2_projeto/um.md"] == "moc"
    assert tipos["2_projeto/sub/dois.md"] is None


def test_prefixo_inexistente_da_scope_not_found(index_path):
    with pytest.raises(graph.ScopeNotFound):
        graph.export("9_nada", index_path=index_path)


def test_depth_diferente_de_1_da_invalid_depth(index_path):
    with pytest.raises(graph.InvalidDepth):
        graph.export("2_projeto", depth=2, index_path=index_path)


def test_o_indice_nao_e_reescrito(index_path):
    """O export e **leitura**: o arquivo do indice nao muda."""
    antes = index_path.read_bytes()
    graph.export("2_projeto", index_path=index_path)
    assert index_path.read_bytes() == antes


def test_o_payload_valida_contra_o_schema(index_path):
    """O JSON do contrato (2020-12) aceita o payload."""
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(
        (Path(__file__).resolve().parents[1] / "contracts" / "graph-export.v1.json")
        .read_text(encoding="utf-8")
    )
    payload = graph.export("2_projeto", index_path=index_path).payload
    jsonschema.validate(payload, schema)
