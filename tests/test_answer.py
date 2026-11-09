"""A sintese compartilhada: uma regra, dois clientes (Telegram e HTTP).

O que este teste prova: o grounding e **mecanico** (os ids citados existem
nos trechos?), o modelo que falha **degrada** (nao levanta), e a resposta
inventa nada.
"""

from __future__ import annotations

import logging
import sys

import pytest

from athena.answer import Answer, Passage, answer, grounded, passages


class _Candidate:
    """O minimo que `passages()` le."""

    def __init__(self, note: str, snippet: str = "trecho", fused: float = 0.1) -> None:
        self.note = note
        self.snippet = snippet
        self.fused = fused
        self.rank_graph = None


def test_passages_numeram_os_candidatos():
    psg = passages([_Candidate("a.md"), _Candidate("b.md")])
    assert [p.id for p in psg] == ["S1", "S2"]
    assert psg[0].note == "a.md"


def test_grounded_confere_mecanicamente():
    psg = passages([_Candidate("a.md"), _Candidate("b.md")])
    ok, cited = grounded("segundo [S2] e [S1]", psg)
    assert ok is True
    assert cited == ["S1", "S2"]


def test_citacao_inventada_nao_e_fundamentada():
    psg = passages([_Candidate("a.md")])
    ok, cited = grounded("o texto diz [S9]", psg)
    assert ok is False
    assert cited == ["S9"]


def test_resposta_sem_citacao_nao_e_fundamentada():
    psg = passages([_Candidate("a.md")])
    ok, _ = grounded("resposta sem nenhuma citacao", psg)
    assert ok is False


def test_llm_que_cita_um_id_valido_grounded():
    psg = passages([_Candidate("a.md"), _Candidate("b.md")])

    def fake_llm(prompt: str, system: str | None = None):
        assert "PERGUNTA" in prompt
        return type("R", (), {"text": "resposta com [S1]", "ms": 1.0})()

    res = answer("q", psg, llm=fake_llm)
    assert res.grounded is True
    assert res.text == "resposta com [S1]"
    assert "grounding" not in res.degraded


def test_llm_que_cita_um_id_inexistente_marca_degradado():
    psg = passages([_Candidate("a.md")])

    def fake_llm(prompt: str, system: str | None = None):
        return type("R", (), {"text": "inventou [S7]", "ms": 1.0})()

    res = answer("q", psg, llm=fake_llm)
    assert res.grounded is False
    assert "grounding" in res.degraded


def test_llm_que_falha_degrada_e_nao_levanta():
    psg = passages([_Candidate("a.md")])

    def fake_llm(prompt: str, system: str | None = None):
        raise RuntimeError("HTTP 401")

    res = answer("q", psg, llm=fake_llm)
    assert res.text == ""
    assert res.error == "HTTP 401"
    assert "llm" in res.degraded
    assert res.grounded is False


def test_o_motivo_da_falha_do_modelo_e_dito_no_log(caplog):
    """A razão da falha tem de SAIR — o journal não a pode guardar.

    ⚠️ **Medido a 2026-11-09 na caixa:** 12 dos 18 turnos com
    `verdict: "stuck"` e `degraded: ["llm"]`, e **nenhum** dizia porquê. O
    `Answer.error` guardava a mensagem e ninguém a lia; o `Turn` não a pode
    guardar (o schema fecha `degraded` a um enum e o objecto é
    `additionalProperties: false`). `docker logs` passou a ser a superfície
    onde ela aparece.

    Sem este teste, o `_LOG.warning` pode desaparecer numa limpeza e o
    produto volta a falhar em silêncio — que é o defeito, não o sintoma.
    """
    psg = passages([_Candidate("a.md")])

    def fake_llm(prompt: str, system: str | None = None):
        raise RuntimeError("o modelo respondeu HTTP 401")

    with caplog.at_level(logging.WARNING, logger="athena.answer"):
        res = answer("q", psg, llm=fake_llm)

    #: O veredicto não muda: continua a degradar e a não levantar.
    assert res.text == ""
    assert "llm" in res.degraded
    #: O que passa a existir: a mensagem, no registo de quem opera.
    assert "HTTP 401" in caplog.text
    assert "athena.answer" in caplog.text


def test_cliente_do_modelo_ausente_degrada_e_nao_levanta(monkeypatch):
    """Sem o cliente do modelo, a sintese DEGRADA — nao levanta.

    O `llm` quebrado e o cliente ausente sao dois modos de falha: o
    primeiro ja tinha prova; o segundo levantava `ModuleNotFoundError`
    para fora do `answer()`, quebrando a promessa de nao levantar.

    ⚠️ **2026-11-04:** o cliente passou para dentro do pacote
    (`athena.llm`) ⇒ o que se tira de `sys.modules` e `athena.llm` (e nao
    `telegram_channel`) ⇒ e o `except` continua a apanhar o `ImportError`.
    """
    psg = passages([_Candidate("a.md")])
    monkeypatch.setitem(sys.modules, "athena.llm", None)

    res = answer("q", psg)
    assert res.text == ""
    assert "llm" in res.degraded
    assert res.grounded is False


def test_as_fontes_sao_os_citados_ou_os_tres_primeiros():
    psg = passages([_Candidate("a.md"), _Candidate("b.md"), _Candidate("c.md"),
                    _Candidate("d.md")])
    res = Answer(question="q", text="[S2]", passages=psg, cited=["S2"], grounded=True)
    assert [s.id for s in res.sources] == ["S2"]

    res = Answer(question="q", text="", passages=psg, cited=[], grounded=False)
    assert [s.id for s in res.sources] == ["S1", "S2", "S3"]


@pytest.mark.parametrize("bad", [[], [Passage(id="S1", note="a", snippet="x")]])
def test_passage_exige_os_campos(bad):
    assert all(isinstance(p, Passage) for p in bad)
