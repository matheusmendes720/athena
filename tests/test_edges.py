"""O `edge_type`: **o motivo da promessa** (a coluna que faltava).

O motor de retrieval (`athena/retrieval/vaultsearch.py`) nao tinha cobertura
de teste: a aresta era montada por um `setdefault` que guardava o **primeiro**
nome a aparecer, e 252 arestas do indice vivo (medido 2026-11-08) acabavam
apontadas para um vencedor **arbitrario** — o `[[README]]` de uma nota que
queria dizer "o README disto" ia para o primeiro README do `os.walk`, e a
ordem do `os.walk` nao e a mesma em todas as maquinas.

Estes testes fixam o contrato do `EdgeResolver`:

  - uma promessa cumprida diz **como** foi cumprida (`exacto`, `basename`,
    `basename+pasta`);
  - uma promessa nao cumprida diz **porque** nao foi (`caminho`, `entidade`,
    `generico`, `ambíguo`);
  - **um nome que colide nao resolve** — resolve e o dono que decide.
"""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest

from athena.core import paths


def _engine():
    """O motor vive em `retrieval/vaultsearch.py` e **nao e pacote**."""
    path = Path(os.environ.get("ATHENA_ENGINE_PATH") or paths.motor_path())
    spec = importlib.util.spec_from_file_location("athena_vaultsearch_teste", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def vs():
    return _engine()


@pytest.fixture(scope="module")
def notas():
    """Um acervo minimo, com **colisoes** de nome."""
    return [
        (1, "3_indice/alvo.md", "Alvo"),
        (2, "3_indice/pasta/overview.md", "overview"),
        (3, "9_projeto/business/overview.md", "overview"),
        (4, "9_projeto/business/case.md", "Case Study"),
        (5, "3_indice/K8s Operators.md", "K8s Operators"),
    ]


@pytest.fixture(scope="module")
def resolver(vs, notas):
    return vs.EdgeResolver(notas)


# --------------------------------------------------------------- o `fold`
def test_fold_dobra_acentos_e_tira_espacos(vs):
    assert vs.fold("K8s Operators") == vs.fold("k8s operators")
    assert vs.fold("Índice") == vs.fold("indice")
    assert vs.fold("README") == "readme"


# ------------------------------------------------------- promessa cumprida
def test_exacto_pelo_titulo(resolver):
    assert resolver.resolve("Alvo") == (1, "exacto")


def test_exacto_pelo_path(resolver):
    """O link e o **caminho** da nota ⇒ resolve sem ambiguidade."""
    assert resolver.resolve("3_indice/alvo") == (1, "exacto")


def test_basename_quando_o_nome_e_unico(resolver):
    """O basename de um link **com pasta** casa com UM titulo.

    Sem pasta, `[[k8s operators]]` e `exacto`: o `fold` tira os espacos e o
    titulo casa inteiro.
    """
    assert resolver.resolve("outro/k8s operators") == (5, "basename")
    assert resolver.resolve("k8s operators") == (5, "exacto")


def test_basename_com_a_pasta_que_decide(resolver):
    """`overview` casa com DUAS notas; a pasta do link escolhe uma.

    O link `pasta/overview` nao e o path da nota (`3_indice/pasta/overview.md`)
    ⇒ nao e `exacto`: e a **pasta** que decide, e so uma das duas candidatas
    a tem.
    """
    assert resolver.resolve("pasta/overview") == (2, "basename+pasta")
    assert resolver.resolve("business/overview") == (3, "basename+pasta")


def test_o_path_exacto_ganha_a_basename(vs, notas):
    """Quando o link E o path da nota, isso e `exacto` — e tem prioridade
    sobre a desambiguacao por pasta."""
    r = vs.EdgeResolver(notas)
    assert r.resolve("3_indice/pasta/overview") == (2, "exacto")


# ------------------------------------------------- promessa nao cumprida
def test_ambiguo_nao_resolve(resolver):
    """**O contrato do dono**: um nome que colide nao aponta para ninguem.

    Este e o teste que o `setdefault` antigo nao podia passar: a nota
    `overview` (id 2) e a `overview` (id 3) — o link `[[overview]]` nao
    decide, e a promessa fica sem `dst_id` para o dono desambiguar.
    """
    assert resolver.resolve("overview") == (None, "ambíguo")


def test_caminho_quando_o_link_tem_pasta_mas_nada_casa(resolver):
    assert resolver.resolve("3_indice/nao-existe") == (None, "caminho")


def test_entidade_quando_o_nome_simples_nao_foi_escrito(resolver):
    assert resolver.resolve("Nota Que Nao Existe") == (None, "entidade")


def test_generico_quando_o_nome_e_placeholder(resolver):
    """`Project 1` nao e uma nota: e um placeholder de template."""
    assert resolver.resolve("Project 1") == (None, "generico")
    assert resolver.resolve("wikilinks") == (None, "generico")


def test_o_forma_decide_antes_do_placeholder(resolver):
    """Um link **com pasta** e uma promessa por repairing, mesmo que o
    basename seja um palavra de placeholder (`3_indice/osint/Note`)."""
    assert resolver.resolve("3_indice/osint/Note") == (None, "caminho")


def test_link_vazio_nao_resolve(resolver):
    assert resolver.resolve("   ") == (None, "entidade")


# ------------------------------------------------ a coluna no indice
def test_a_coluna_edge_type_existe_no_schema(vs):
    """O DDL declara a coluna — e o `NOT NULL` garante que **toda** a
    aresta tem um motivo (uma promessa sem motivo e um booleano)."""
    assert "edge_type TEXT NOT NULL" in vs.SCHEMA
    assert "ix_edges_type" in vs.SCHEMA


def test_o_resolver_nao_precisa_do_indice(vs):
    """O resolver e uma funcao pura das notas: nao le o indice, nao o escreve."""
    assert not hasattr(vs.EdgeResolver, "connect")
    assert "resolve" in dir(vs.EdgeResolver)
