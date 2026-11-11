"""O gate no **pipeline**: a re-consulta da AD-1 e a janela do `/stats`.

Estes testes provam o que o `test_grounding.py` nao pode provar: que o
veredito **muda o caminho** — que um `needs_more_context` volta ao motor com
um plano ampliado, uma so vez, e que a taxa que o dono le vem do journal.

⚠️ **O `/stats` nao e testado aqui, e e' de proposito.** `athena.channel`
importa `telegram_channel`; o `conftest` deste escopo diz, com data
(2026-11-04), que a suite da Athena **nao depende** do escopo do canal — a
dependencia ja foi a causa de a resposta sair vazia no artefacto. Quem prova o
`/stats` e a suite que tem o canal: `telegram/tests/test_channel.py`
(`test_stats_reporta_degradacao_sem_inventar` corre o comando a serio).
O que se prova aqui e' a **fonte** do numero: `pipeline.grounding_window()`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from athena import grounding, pipeline
from athena.answer import Answer, grounding_note
from athena.core.memory import Turn, TurnsJournal


class _Cand:
    """O minimo que `passages()`/`_project_candidates` leem."""

    def __init__(self, note: str, snippet: str = "trecho de apoio", fused: float = 0.5) -> None:
        self.note = note
        self.snippet = snippet
        self.fused = fused
        self.chunk_id = 1
        self.rank_bm25 = 1
        self.rank_dense = None
        self.rank_graph = None
        self.heading = ""
        self.evidence_hash = "h"


class _Res:
    def __init__(self, candidates, arms=("bm25",)):
        self.candidates = candidates
        self.arms_used = list(arms)
        self.degraded: list[str] = []
        self.notes_reached = len({c.note for c in candidates})
        self.edges_traversed = 0
        self.hub_capped = False


def _llm_inventado(prompt: str, system: str | None = None, **kw):
    return type("R", (), {"text": "O autor nasceu em Vitoria em 1934 [S1]", "ms": 1.0})()


def _llm_sustentado(prompt: str, system: str | None = None, **kw):
    return type("R", (), {"text": "o trecho de apoio confirma [S1]", "ms": 1.0})()


def test_needs_more_dispara_uma_reconsulta_com_o_plano_ampliado(tmp_path, monkeypatch):
    chamadas: list[int] = []

    def fake_retrieve(question, plan, index_path=None):
        chamadas.append(int(plan.k))
        return _Res([_Cand("a.md"), _Cand("b.md")])

    monkeypatch.setattr(pipeline, "retrieve", fake_retrieve)
    out = pipeline.run("pergunta", llm=_llm_inventado,
                       journal=TurnsJournal(tmp_path / "t.jsonl"))

    assert len(chamadas) == 2, "a AD-1 tinha de voltar ao motor"
    assert chamadas[0] == 20 and chamadas[1] == 40
    assert out.turn.plan["k"] == 40
    assert out.turn.plan["hops"] == 1, "o contrato limita hops a 1"
    assert "ad-1" in out.turn.plan["reason"]
    assert out.turn.grounding["replan_count"] == 1
    assert out.turn.grounding["verdict"] == "ungrounded"


def test_a_reconsulta_e_uma_so_e_o_turno_e_gravado(tmp_path, monkeypatch):
    chamadas: list[int] = []

    def fake_retrieve(question, plan, index_path=None):
        chamadas.append(1)
        return _Res([_Cand("a.md")])

    monkeypatch.setattr(pipeline, "retrieve", fake_retrieve)
    out = pipeline.run("pergunta", llm=_llm_inventado,
                       journal=TurnsJournal(tmp_path / "t.jsonl"))

    assert len(chamadas) == 1 + grounding.MAX_REPLAN
    assert len(chamadas) == 2
    assert out.written is True, out.schema_errors
    assert out.schema_errors == []


def test_resposta_sustentada_nao_reconsulta(tmp_path, monkeypatch):
    chamadas: list[int] = []

    def fake_retrieve(question, plan, index_path=None):
        chamadas.append(1)
        return _Res([_Cand("a.md")])

    monkeypatch.setattr(pipeline, "retrieve", fake_retrieve)
    out = pipeline.run("pergunta", llm=_llm_sustentado,
                       journal=TurnsJournal(tmp_path / "t.jsonl"))

    assert len(chamadas) == 1
    assert out.turn.grounding["verdict"] == "grounded"
    assert out.answer.text == "o trecho de apoio confirma [S1]"
    assert out.turn.grounding["level"] == "lexical"
    assert out.turn.grounding["coverage"] == 1.0


def test_o_registo_leva_as_frases_removidas(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "retrieve",
                        lambda q, p, index_path=None: _Res([_Cand("a.md")]))
    out = pipeline.run("pergunta", llm=_llm_inventado,
                       journal=TurnsJournal(tmp_path / "t.jsonl"))
    assert out.turn.grounding["unsupported"] == ["O autor nasceu em Vitoria em 1934 [S1]"]
    assert out.answer.text == ""


# --------------------------------------------------------------- a janela
def _turn(n: int, verdict: str, coverage: float) -> Turn:
    return Turn(turn_id=f"t-{n:06d}", raw_query="q", grounding={
        "verdict": verdict, "level": "lexical", "coverage": coverage,
        "unsupported": [], "replan_count": 0,
    })


def test_a_taxa_vem_do_registo_e_ignora_o_que_nao_foi_julgado():
    turns = [
        _turn(1, "grounded", 1.0),
        _turn(2, "partially_grounded", 0.5),
        _turn(3, "ungrounded", 0.0),
        # ⚠️ `Turn()` traz `grounding` por omissao (`ungrounded`/`mechanical`):
        # um turno antigo TEM veredito, mas de outra pergunta. Conta como
        # `legacy`, nunca como falha deste juiz.
        Turn(turn_id="t-000004", raw_query="q"),
        Turn(turn_id="t-000005", raw_query="q", grounding={}),
    ]
    r = grounding.rate(turns)
    assert r["turns"] == 5
    assert r["judged"] == 3, "so os turnos julgados pelo juiz lexical contam"
    assert r["legacy"] == 1
    assert r["unmeasured"] == 1
    assert r["judged"] + r["legacy"] + r["unmeasured"] == r["turns"]
    assert r["grounded"] == 2
    assert r["rate"] == pytest.approx(0.6667, abs=1e-3)
    assert r["coverage"] == pytest.approx(0.5)
    assert r["level"] == "lexical"



def test_a_janela_limita_o_numero_de_turnos_lidos():
    turns = [_turn(i, "grounded", 1.0) for i in range(1, 11)]
    turns.append(_turn(11, "ungrounded", 0.0))
    r = grounding.rate(turns, window=2)
    assert r["turns"] == 2
    assert r["rate"] == 0.5


def test_sem_journal_a_janela_e_vazia_e_nao_zero(tmp_path, monkeypatch):
    """Uma janela que nao existe nao e uma taxa de 0% — e ausencia de medida."""
    monkeypatch.setenv("ATHENA_TURN_JOURNAL", str(tmp_path / "nao-existe.jsonl"))
    janela = pipeline.grounding_window()
    assert janela["judged"] == 0
    assert janela["rate"] == 0.0
    assert janela["turns"] == 0


def test_a_janela_le_o_journal_do_ambiente(tmp_path, monkeypatch):
    path = tmp_path / "turns.jsonl"
    j = TurnsJournal(path)
    j.append(_turn(1, "grounded", 1.0))
    j.append(_turn(2, "ungrounded", 0.0))
    monkeypatch.setenv("ATHENA_TURN_JOURNAL", str(path))
    janela = pipeline.grounding_window()
    assert janela["judged"] == 2
    assert janela["rate"] == 0.5


def test_o_stats_mostra_a_taxa_e_diz_o_nivel(tmp_path, monkeypatch):
    """A frase que o `/stats` compoe — o numero e o nivel, da janela."""
    path = tmp_path / "turns.jsonl"
    TurnsJournal(path).append(_turn(1, "grounded", 1.0))
    monkeypatch.setenv("ATHENA_TURN_JOURNAL", str(path))

    janela = pipeline.grounding_window()
    assert janela["judged"] == 1
    assert janela["rate"] == 1.0
    assert janela["level"] == "lexical"


# ------------------------------------------------------- a nota das superficies
def test_a_nota_diz_quantas_frases_cairam():
    a = Answer(question="q", text="x", verdict="partially_grounded", coverage=0.5,
               unsupported=["uma frase sem fonte"], claims=2)
    assert "1 frase sem trecho" in grounding_note(a)
    b = Answer(question="q", text="", verdict="ungrounded", coverage=0.0)
    assert "não fundamentada" in grounding_note(b)
    c = Answer(question="q", text="x", verdict="grounded", coverage=1.0)
    assert grounding_note(c) == ""


def test_o_journal_tem_de_ficar_no_sitio(tmp_path):
    """Guarda-costas: `journal_path` continua a respeitar a env do teste."""
    import os

    path = tmp_path / "x.jsonl"
    os.environ["ATHENA_TURN_JOURNAL"] = str(path)
    try:
        assert pipeline.journal_path() == Path(path)
    finally:
        del os.environ["ATHENA_TURN_JOURNAL"]
