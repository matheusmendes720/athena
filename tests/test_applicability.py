"""O portao de aplicabilidade — o filtro que torna a busca state-aware.

O indice ja carrega `notes.fm_keys` e `notes.fm_values`; este modulo
descobre que isso e um portao, e nao um dado morto.
"""

from __future__ import annotations

import json
import sqlite3

from athena.applicability import (
    ApplicabilityPolicy,
    NoteMeta,
    apply_policy,
    load_meta,
)


def _meta(path="3_indice/a.md", keys=(), values=None, note_id=1):
    return NoteMeta(note_id=note_id, path=path, fm_keys=tuple(keys),
                    fm_values=dict(values or {}))


def test_o_status_sai_do_frontmatter():
    m = _meta(values={"status": "Archived"})
    assert m.status == "archived"
    m2 = _meta(values={"Status": "WIP"})
    assert m2.status == "wip"
    assert _meta().status == ""


def test_a_chave_do_frontmatter_e_case_insensitive():
    m = _meta(keys=("Type", "Status"), values={"type": "note"})
    assert m.has_key("type")
    assert m.has_key("TYPE")
    assert not m.has_key("missing")


def test_a_politica_vazia_nao_filtra_nada():
    p = ApplicabilityPolicy()
    assert p.is_empty()
    assert p.allows(_meta(path="3_indice/a.md", values={"status": "archived"}))


def test_status_excluido_barrra_a_nota():
    p = ApplicabilityPolicy(exclude_status=("archived",))
    assert not p.allows(_meta(values={"status": "archived"}))
    assert p.allows(_meta(values={"status": "active"}))
    assert not p.is_empty()


def test_prefixo_de_entrada_e_de_saida():
    p = ApplicabilityPolicy(include_prefix=("3_indice/",))
    assert p.allows(_meta(path="3_indice/a.md"))
    assert not p.allows(_meta(path="2_outro/b.md"))

    q = ApplicabilityPolicy(exclude_prefix=("arquivo/",))
    assert not q.allows(_meta(path="arquivo/c.md"))
    assert q.allows(_meta(path="3_indice/c.md"))


def test_a_heuristica_de_nota_diaria():
    p = ApplicabilityPolicy(exclude_daily=True)
    assert not p.allows(_meta(path="3_indice/daily/2026-01-02.md"))
    assert not p.allows(_meta(path="daily/2026-01-02.md"))
    assert not p.allows(_meta(path="3_indice/2026-01-02-anything.md"))
    assert p.allows(_meta(path="3_indice/notes/idea.md"))


def test_chaves_obrigatorias_e_proibidas():
    p = ApplicabilityPolicy(require_keys=("type",))
    assert p.allows(_meta(keys=("type",)))
    assert not p.allows(_meta(keys=("other",)))

    q = ApplicabilityPolicy(exclude_keys=("secret",))
    assert not q.allows(_meta(keys=("secret",)))
    assert q.allows(_meta(keys=("public",)))


def test_apply_policy_separa_permitidos_e_barrados():
    results = [
        {"chunk_id": 1, "note_id": 10, "path": "a.md"},
        {"chunk_id": 2, "note_id": 11, "path": "b.md"},
    ]
    meta = {
        10: _meta(note_id=10, path="a.md", values={"status": "archived"}),
        11: _meta(note_id=11, path="b.md"),
    }
    kept, blocked = apply_policy(results, meta, ApplicabilityPolicy(exclude_status=("archived",)))
    assert [r["path"] for r in kept] == ["b.md"]
    assert [r["path"] for r in blocked] == ["a.md"]


def test_nota_sem_metadado_nao_e_barrada():
    """Se o indice nao trouxer a nota, o filtro nao inventa um motivo."""
    kept, blocked = apply_policy(
        [{"chunk_id": 1, "note_id": 99, "path": "a.md"}], {},
        ApplicabilityPolicy(exclude_status=("archived",)),
    )
    assert len(kept) == 1
    assert not blocked


def test_load_meta_le_o_indice_em_uma_consulta():
    con = sqlite3.connect(":memory:")
    con.execute(
        "CREATE TABLE notes (id INTEGER PRIMARY KEY, path TEXT, fm_keys TEXT, fm_values TEXT)"
    )
    con.execute(
        "INSERT INTO notes VALUES (1, 'a.md', ?, ?)",
        (json.dumps(["type", "status"]), json.dumps({"status": "archived"})),
    )
    con.execute(
        "INSERT INTO notes VALUES (2, 'b.md', ?, ?)",
        (json.dumps(["type"]), json.dumps({"type": "note"})),
    )
    meta = load_meta(con, [1, 2, 999])
    assert set(meta) == {1, 2}
    assert meta[1].status == "archived"
    assert meta[1].has_key("type")
    assert meta[2].status == ""
    con.close()


def test_load_meta_tolerera_json_quebrado():
    con = sqlite3.connect(":memory:")
    con.execute(
        "CREATE TABLE notes (id INTEGER PRIMARY KEY, path TEXT, fm_keys TEXT, fm_values TEXT)"
    )
    con.execute("INSERT INTO notes VALUES (1, 'a.md', 'nao é json', 'nao é json')")
    meta = load_meta(con, [1])
    assert meta[1].fm_keys == ()
    assert meta[1].fm_values == {}
    con.close()


def test_describe_resume_a_politica():
    p = ApplicabilityPolicy(exclude_status=("archived",), exclude_daily=True)
    desc = p.describe()
    assert "archived" in desc
    assert "diarias" in desc
    assert ApplicabilityPolicy().describe() == "sem filtro"
