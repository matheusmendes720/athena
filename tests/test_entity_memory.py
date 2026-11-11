"""M4 — o alias aprendido (SPEC-05), e o que ele faz no caminho do produto.

O M4 era um `NotImplementedError` ate 2026-11-09. O que estes testes provam:

1. a memoria guarda, normaliza, corrige e **esquece sem apagar** (append-only);
2. o alias **mais longo** ganha (a escolha do dono nao pode ser anulada);
3. o alias chega ao **caminho** — fixa a nota canonica a frente dos candidatos;
4. **sem alias, nada muda** (o fingerprint da avaliacao nao pode mexer).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from athena import pipeline
from athena.core.memory import EntityMemory


@pytest.fixture()
def mem(tmp_path):
    return EntityMemory(tmp_path / "entities.sqlite")


# ------------------------------------------------------------------ a memoria
def test_aprende_e_devolve_o_alvo(mem):
    assert mem.lookup("o vault") is None
    mem.learn("o vault", "3_indice/00_INDICE.md")
    assert mem.lookup("o vault") == "3_indice/00_INDICE.md"


def test_a_chave_e_normalizada_e_o_alvo_nao(mem):
    """O dono escreve de varias maneiras; a **nota** tem de ficar intacta."""
    mem.learn("O Vault", "3_Índice/00_ÍNDICE.md")
    assert mem.lookup("o vault") == "3_Índice/00_ÍNDICE.md"
    assert mem.lookup("  O   Vault  ") == "3_Índice/00_ÍNDICE.md"
    assert mem.lookup("o  vault") == "3_Índice/00_ÍNDICE.md"


def test_um_alias_corrigido_nao_edita_a_linha_antiga(mem):
    """A memoria e' append-only: a historia fica, a leitura pega a ultima."""
    mem.learn("hiperfoco", "notas/a.md")
    mem.learn("hiperfoco", "notas/b.md")
    assert mem.lookup("hiperfoco") == "notas/b.md"
    with sqlite3.connect(mem.path) as con:
        linhas = con.execute("SELECT target FROM aliases WHERE alias='hiperfoco'").fetchall()
    assert linhas == [("notas/a.md",), ("notas/b.md",)]


def test_esquecer_grava_um_tombstone_e_nao_apaga(mem):
    mem.learn("o grafo", "notas/grafo.md")
    assert mem.forget("o grafo") is True
    assert mem.lookup("o grafo") is None
    assert mem.entries() == []
    with sqlite3.connect(mem.path) as con:
        total = con.execute("SELECT COUNT(*) FROM aliases").fetchone()[0]
        tombstone = con.execute(
            "SELECT target FROM aliases ORDER BY seq DESC LIMIT 1").fetchone()[0]
    assert total == 2, "as duas linhas continuam la' — a remocao e' auditavel"
    assert tombstone is None


def test_esquecer_o_que_nao_existe_devolve_false(mem):
    assert mem.forget("nunca aprendido") is False


def test_alias_vazio_ou_alvo_vazio_sao_recusados(mem):
    with pytest.raises(ValueError):
        mem.learn("", "notas/a.md")
    with pytest.raises(ValueError):
        mem.learn("o vault", "  ")


def test_o_alias_mais_longo_ganha(mem):
    """«a nota do grafo» tem de vencer «grafo» — senao o dono perde o comando."""
    mem.learn("grafo", "notas/grafo.md")
    mem.learn("a nota do grafo", "notas/grafo-detalhado.md")
    assert mem.mentioned("quero a nota do grafo, por favor") == [
        "notas/grafo-detalhado.md", "notas/grafo.md",
    ]


def test_mentioned_nao_repete_o_mesmo_alvo(mem):
    mem.learn("blocagem", "notas/tempo.md")
    mem.learn("bloco de tempo", "notas/tempo.md")
    assert mem.mentioned("blocagem e bloco de tempo") == ["notas/tempo.md"]


def test_a_memoria_nao_existe_antes_de_haver_algo(mem):
    assert mem.lookup("x") is None
    assert mem.entries() == []
    assert mem.mentioned("qualquer coisa") == []


# ------------------------------------------------- o caminho do produto (M4)
class _Cand:
    def __init__(self, note: str) -> None:
        self.note = note
        self.snippet = "trecho de apoio"
        self.fused = 0.5
        self.chunk_id = 1
        self.rank_bm25 = 1
        self.rank_dense = None
        self.rank_graph = None
        self.heading = ""
        self.evidence_hash = "h"


class _Res:
    def __init__(self, notas):
        self.candidates = [_Cand(n) for n in notas]
        self.arms_used = ["bm25"]
        self.degraded: list[str] = []
        self.notes_reached = len(notas)
        self.edges_traversed = 0
        self.hub_capped = False


def test_o_alias_fixa_a_nota_canonica_a_frente(mem):
    mem.learn("o vault", "indice.md")
    res = _Res(["outra.md", "indice.md", "terceira.md"])
    alvos = pipeline._apply_aliases("fala-me do vault", res, memory=mem)
    assert alvos == ["indice.md"]
    assert next(c.note for c in res.candidates) == "indice.md"


def test_sem_alias_a_ordem_nao_muda_um_unico_lugar(mem):
    res = _Res(["a.md", "b.md", "c.md"])
    assert pipeline._apply_aliases("fala-me do vault", res, memory=mem) == []
    assert [c.note for c in res.candidates] == ["a.md", "b.md", "c.md"]


def test_uma_memoria_ilegivel_nao_derruba_a_busca(tmp_path):
    class Quebrada:
        def mentioned(self, texto):
            raise RuntimeError("BD trancada")

    res = _Res(["a.md", "b.md"])
    assert pipeline._apply_aliases("q", res, memory=Quebrada()) == []
    assert [c.note for c in res.candidates] == ["a.md", "b.md"]


def test_o_alias_aparece_no_plano_do_turno(tmp_path, monkeypatch):
    """O registo tem de dizer que foi o M4 a mexer na ordem."""
    mem = EntityMemory(tmp_path / "entities.sqlite")
    mem.learn("o vault", "indice.md")

    monkeypatch.setattr(pipeline, "EntityMemory", lambda _p: mem)
    monkeypatch.setattr(pipeline, "retrieve", lambda q, p, index_path=None: _Res(
        ["outra.md", "indice.md"]))
    out = pipeline.run("fala-me do vault",
                       llm=lambda p, system=None: type(
                           "R", (), {"text": "o trecho de apoio confirma [S1]", "ms": 1.0})(),
                       journal=pipeline.TurnsJournal(tmp_path / "t.jsonl"))
    assert "m4: 1 alias" in out.turn.plan["reason"]
    assert out.turn.candidates[0]["note"] == "indice.md"


# -------------------------------------------------------------------- o CLI
def test_o_cli_aprende_lista_e_esquece(tmp_path, monkeypatch, capsys):
    from athena import __main__ as cli

    monkeypatch.setattr("athena.core.paths.entities_db_path",
                        lambda: Path(tmp_path) / "e.sqlite")
    assert cli.main(["alias", "list"]) == 0
    assert "nenhum alias" in capsys.readouterr().out

    assert cli.main(["alias", "learn", "o vault", "indice.md"]) == 0
    saida = capsys.readouterr().out
    assert "o vault" in saida and "indice.md" in saida

    assert cli.main(["alias", "list"]) == 0
    assert "indice.md" in capsys.readouterr().out

    assert cli.main(["alias", "forget", "o vault"]) == 0
    assert "tombstone" in capsys.readouterr().out
    assert cli.main(["alias", "forget", "o vault"]) == 1


def test_o_cli_recusa_um_alvo_vazio(tmp_path, monkeypatch, capsys):
    from athena import __main__ as cli

    monkeypatch.setattr("athena.core.paths.entities_db_path",
                        lambda: Path(tmp_path) / "e.sqlite")
    assert cli.main(["alias", "learn", "x", "   "]) == 2
    assert "nao aprendi" in capsys.readouterr().err
