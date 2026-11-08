"""O conjunto dourado — formato, ida e volta e validacao."""

from __future__ import annotations

import json

from athena.eval.cases import CaseSet, EvalCase


def _case(cid="q001", query="quem cura o tunel?", paths=("a.md",), tags=()):
    return EvalCase(id=cid, query=query, relevant_paths=paths, tags=tuple(tags))


def test_ida_e_volta_do_jsonl(tmp_path):
    path = tmp_path / "cases.jsonl"
    original = CaseSet(cases=(
        _case("q001", "quem cura o tunel?", ("3_indice/a.md", "3_indice/b.md")),
        _case("q002", "o que e uma costura?", ("3_indice/c.md",)),
    ), name="demo")
    original.write(path)
    loaded = CaseSet.load(path)
    assert loaded.ids == ("q001", "q002")
    assert loaded.cases[0].relevant_paths == ("3_indice/a.md", "3_indice/b.md")
    assert loaded.cases[0].query == "quem cura o tunel?"


def test_linha_quebrada_e_erro_e_nao_caso_pulado(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text('{"id": "q1", "query": "x", "relevant_paths": ["a.md"]}\n{nao é json}\n',
                    encoding="utf-8")
    try:
        CaseSet.load(path)
    except ValueError as exc:
        assert "JSON invalido" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("esperava ValueError")


def test_comentarios_e_linhas_vazias_sao_ignorados(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text('# um comentario\n\n{"id":"q1","query":"x","relevant_paths":["a.md"]}\n',
                    encoding="utf-8")
    assert len(CaseSet.load(path)) == 1


def test_validacao_aponta_cada_problema():
    cases = CaseSet(cases=(
        _case("q001"),
        _case("q001"),  # id duplicado
        EvalCase(id="q002", query="", relevant_paths=("a.md",)),
        EvalCase(id="q003", query="x", relevant_paths=()),
        EvalCase(id="q004", query="x", relevant_paths=("/abs/a.md",)),
        EvalCase(id="q005", query="x", relevant_paths=("./a.md",)),
    ))
    problems = cases.validate()
    joined = " | ".join(problems)
    assert "id duplicado: q001" in joined
    assert "q002: query vazia" in joined
    assert "q003: sem relevant_paths" in joined
    assert "q004: caminho nao relativo" in joined
    assert "q005: caminho com './'" in joined
    assert not cases.ok()


def test_conjunto_valido_nao_acha_problema():
    cases = CaseSet(cases=(_case("q001", paths=("3_indice/a.md",)),))
    assert cases.validate() == []
    assert cases.ok()


def test_conjunto_vazio_e_invalido():
    assert not CaseSet(cases=()).ok()


def test_render_mostra_o_resumo_e_os_problemas():
    cases = CaseSet(cases=(_case("q001", tags=("rede",)),), name="demo")
    out = cases.render()
    assert "1 perguntas" in out
    assert "rede=1" in out
    assert "PROBLEMAS" not in out


def test_to_dict_omite_campos_vazios():
    data = _case().to_dict()
    assert "relevant_chunk_ids" not in data
    assert "tags" not in data
    assert json.loads(json.dumps(data))["id"] == "q001"


def test_o_hash_do_conjunto_muda_com_o_conteudo():
    """O `eval_version` e o hash do conteudo: uma versao escrita a mao
    divergiria do arquivo assim que alguem editasse uma linha."""
    a = CaseSet(cases=(_case("q001", paths=("a.md",)),))
    b = CaseSet(cases=(_case("q001", paths=("b.md",)),))
    assert a.content_hash() != b.content_hash()
    assert a.content_hash() == a.content_hash()
    assert len(a.content_hash()) == 16
