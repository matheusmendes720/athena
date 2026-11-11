"""A casca de retrieve fala com o motor promovido (W2)."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from athena.planner import Plan  # noqa: E402
from athena.retrieve import _resolve_sections, retrieve  # noqa: E402


def _mini_indice():
    """Um indice minimo, em memoria, com os 3 casos sem heading.

    - nota 1: frontmatter (heading NULL) + preambulo (heading NULL) + uma
      secao com heading;
    - nota 2: so o preambulo (nenhum heading) ⇒ a secao e o **titulo**;
    - nota 3: so o preambulo e **sem titulo** ⇒ a secao e `preamble`.
    """
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, title TEXT)")
    con.execute(
        "CREATE TABLE chunks (id INTEGER PRIMARY KEY, note_id INTEGER, seq INTEGER, "
        "heading TEXT, is_frontmatter INTEGER)"
    )
    con.executemany("INSERT INTO notes(id,title) VALUES(?,?)", [(1, "a"), (2, "b"), (3, "")])
    con.executemany(
        "INSERT INTO chunks(id,note_id,seq,heading,is_frontmatter) VALUES(?,?,?,?,?)",
        [
            (1, 1, 0, None, 1),        # frontmatter
            (2, 1, 1, None, 0),        # preambulo (tem heading abaixo)
            (3, 1, 2, "Secao Real", 0),
            (4, 2, 0, None, 0),        # preambulo sem heading nenhum
            (5, 3, 0, None, 0),        # preambulo sem heading nem titulo
        ],
    )
    con.commit()
    return con


def test_a_secao_resolve_o_frontmatter_o_preambulo_e_o_titulo():
    """As 3 regras da resolucao — sem depender do indice vivo."""
    con = _mini_indice()
    try:
        secoes = _resolve_sections(con, [{"chunk_id": i} for i in (1, 2, 3, 4, 5)])
    finally:
        con.close()
    assert secoes[1] == "frontmatter", "o chunk de frontmatter aponta para o bloco YAML"
    assert secoes[2] == "Secao Real", "o preambulo aponta para o primeiro heading abaixo"
    assert secoes[3] == "Secao Real", "o heading cru nao se mexe"
    assert secoes[4] == "b", "nota sem headings ⇒ o titulo da nota"
    assert secoes[5] == "preamble", "nota sem headings nem titulo ⇒ o rotulo minimo"


def test_a_secao_esta_vazia_quando_o_chunk_nao_existe():
    con = _mini_indice()
    try:
        secoes = _resolve_sections(con, [{"chunk_id": 999}, {}])
    finally:
        con.close()
    assert secoes == {}


def test_degrada_sem_indice(tmp_path):
    r = retrieve("qualquer", Plan(), index_path=tmp_path / "nao-existe.sqlite")
    assert r.candidates == []
    assert r.degraded == ["indice"]


def test_traz_resultado_real_do_indice():
    """Se o indice existir, a recuperacao tem que devolver chunk real do vault."""
    from athena.core import paths

    if not paths.index_path().exists():
        import pytest

        pytest.skip("indice ausente (derivado, fora do git) — rode `python retrieval/vaultsearch.py --build`")

    r = retrieve("embedding vector dimensions", Plan())
    assert r.candidates, "a recuperacao devolveu vazio com o indice presente"
    assert r.arms_used, "nenhum braco reportado"
    assert all(c.note for c in r.candidates), "candidato sem caminho de nota"
    # ⚠️ Este teste fixava o defeito: exigia `"dense" in r.degraded` porque o
    # braco denso nao tinha provider. A 2026-11-09 o `vec_chunk` ficou com
    # 16.449 vectores (bge-m3 1024-d) e o recall subiu de 0,4762 para 0,9048.
    # Na suite o embedder da consulta esta desligado (`ATHENA_DENSE_QUERY=0`),
    # por isso o denso continua degradado AQUI — mas por configuracao, nao por
    # falta de provider. O caminho real e coberto por `eval measure` e pelo
    # `health.detect(SH-2)`.
    assert "dense" in r.degraded, "na suite o denso esta desligado por env"


def test_todo_o_candidato_tem_secao_no_indice_vivo():
    """A ancora do contrato e `caminho#secao` ⇒ nenhum candidato fica sem.

    Medido em 2026-11-04: 767 de 13 509 chunks (5,7%) nasciam sem heading
    (613 de frontmatter + 153 de preambulo) ⇒ a ancora degradava para o
    caminho cru. A resolucao fecha isso **sem re-indexar**.
    """
    from athena.core import paths

    if not paths.index_path().exists():
        import pytest

        pytest.skip("indice ausente (derivado, fora do git)")

    r = retrieve("embedding vector dimensions", Plan())
    assert r.candidates
    sem_secao = [c.note for c in r.candidates if not c.section]
    assert not sem_secao, f"candidatos sem seccao: {sem_secao}"
