"""A memoria que se prova: o Turn valido, o journal e o portao.

Duas provas, **uma verdade** (ADR-0040 D8):

- a **verdade** e o journal real (`athena/memory/turns.jsonl`), lido por
  `athena gate`;
- a **regressao** e a amostra versionada (`fixtures/turns.sample.jsonl`), sobre
  a qual correm **estes** testes — os mesmos que o gate vivo usa.

⚠️ a amostra e **sintetica**: nao contem uma pergunta do dono, nem um caminho
do vault. O fixture tem de poder ser versionado sem vazar nada.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from athena import gate, intake, pipeline
from athena.core import contracts
from athena.core.memory import Turn, TurnsJournal

SAMPLE = Path(__file__).resolve().parent / "fixtures" / "turns.sample.jsonl"


def _sample_turns() -> list[Turn]:
    return gate.turns_from_lines(SAMPLE.read_text(encoding="utf-8").splitlines())


# --------------------------------------------------------------- a amostra
def test_a_amostra_existe_e_nao_e_vazia() -> None:
    assert SAMPLE.exists(), "a amostra da CI sumiu"
    assert _sample_turns(), "a amostra nao tem turnos"


def test_cada_turno_da_amostra_valida_contra_o_schema() -> None:
    """A amostra so vale se o **contrato** a aceitar — o mesmo schema que o
    runtime satisfaz."""
    for t in _sample_turns():
        erros = contracts.validate_turn_instance(t.to_dict())
        assert not erros, f"{t.turn_id}: {erros}"


def test_a_amostra_nao_contem_o_turno_do_dono() -> None:
    """A amostra e versionada no git ⇒ nao pode trazer nada do vault real."""
    for t in _sample_turns():
        for nota in (c.get("note") or "" for c in t.candidates):
            assert nota.startswith("notas/"), f"caminho de fora da amostra: {nota}"
            assert "3_indice" not in nota


# --------------------------------------------------------------- o portao
def test_o_portao_passa_na_amostra() -> None:
    rep = gate.check_turns(_sample_turns())
    assert rep.ok, rep.render()
    assert {r.gate for r in rep.results} == {"A-1", "A-2", "A-4"}


def test_o_portao_declara_a_ausencia_quando_nao_ha_contra_ponto() -> None:
    rep = gate.check_turns(_sample_turns())
    assert rep.absence["detectavel"] is False
    assert "contra-ponto" in rep.absence["motivo"]


def test_o_portao_deteta_a_ausencia_com_contra_ponto() -> None:
    rep = gate.check_turns(_sample_turns(), expected=99)
    assert rep.absence["detectavel"] is True
    assert rep.absence["perdidos"] == 96


def test_o_portao_nao_passa_sem_turnos() -> None:
    """Sem turnos nao ha prova ⇒ o portao e **inconclusivo**, nunca verde."""
    rep = gate.check_turns([])
    assert rep.ok is False
    assert all(r.ok is None for r in rep.results)


def test_o_portao_reprova_um_turno_sem_citacao() -> None:
    """Um turno com resposta e sem citacao viola o A-1."""
    turnos = _sample_turns()
    turnos[0].citations = []
    rep = gate.check_turns(turnos)
    a1 = next(r for r in rep.results if r.gate == "A-1")
    assert a1.ok is False


def test_o_portao_reprova_uma_ancora_sem_seccao() -> None:
    """O schema declara o formato `caminho#secao` ⇒ uma ancora sem `#` viola o
    contrato, e o portao tem de o ver.

    Medido em 2026-11-04: **767 de 13 509 chunks (5,7%)** nasciam sem heading
    (613 de frontmatter + 153 de preambulo) ⇒ a ancora degradava para o
    caminho cru, e o A-1 so via que a ancora *existia*.
    """
    turnos = _sample_turns()
    turnos[0].citations = ["notas/zeta.md"]
    rep = gate.check_turns(turnos)
    a1 = next(r for r in rep.results if r.gate == "A-1")
    assert a1.ok is False
    assert any("sem seccao" in p for p in a1.measured["problemas"])


def test_o_portao_reprova_a_ordem_de_path() -> None:
    """A ordem do FTS por path e o modo de falha silencioso: se a ordem
    degenera nela, o rank nao esta a fazer nada."""
    turnos = _sample_turns()
    turnos[0].candidates = [
        {"note": "notas/alfa.md", "chunk_id": 1, "rank_bm25": 1,
         "rank_dense": None, "rank_graph": None, "fused": 0.03},
        {"note": "notas/zeta.md", "chunk_id": 2, "rank_bm25": 2,
         "rank_dense": None, "rank_graph": None, "fused": 0.02},
    ]
    rep = gate.check_turns(turnos)
    a2 = next(r for r in rep.results if r.gate == "A-2")
    assert a2.ok is False


def test_o_portao_reprova_quando_o_grafo_nao_acrescenta_nada() -> None:
    """O A-4 e a propriedade que o grafo **adiciona** contexto."""
    turnos = _sample_turns()
    for c in turnos[0].candidates:
        c["rank_graph"] = None
    rep = gate.check_turns(turnos)
    a4 = next(r for r in rep.results if r.gate == "A-4")
    assert a4.ok is False


def test_o_a4_e_sobre_o_top_k_e_nao_sobre_o_braco_inteiro() -> None:
    """O braco lexical devolve os 50 melhores, mas o resultado e o top-k.

    Um candidato que o lexical brought no rank 45 **nao estava** no top-20 ⇒ o
    grafo **promoveu** algo ⇒ o A-4 conta. (Com a definicao mais estreita, o
    portao reprovava um turno em que o grafo estava a trabalhar — medido
    2026-11-02.)
    """
    turnos = _sample_turns()
    # so o candidato promovido (rank_bm25=45 > k=20) sobrevive
    turnos[0].candidates = [turnos[0].candidates[2]]
    rep = gate.check_turns(turnos)
    a4 = next(r for r in rep.results if r.gate == "A-4")
    assert a4.ok is True, a4.detail

    # e um candidato que o lexical ja trazia dentro do top-k **nao** conta
    turnos[0].candidates = [
        {"note": "notas/alfa.md", "chunk_id": 88, "rank_bm25": 15,
         "rank_dense": None, "rank_graph": 309, "fused": 0.0147},
    ]
    rep = gate.check_turns(turnos)
    a4 = next(r for r in rep.results if r.gate == "A-4")
    assert a4.ok is False


# --------------------------------------------------------------- a pipeline
def test_o_intent_nunca_e_unknown() -> None:
    """O `unknown` bloqueava 100% dos turnos (o `is_answerable`)."""
    for pergunta in ("como funciona o motor?", "quais as notas?", "compara A com B",
                     "o que e um grafo?", "escreve um rascunho", "xyz"):
        q = intake.parse(pergunta)
        assert q.intent != "unknown", pergunta
        assert q.is_answerable()


def test_a_classificacao_do_intent() -> None:
    assert intake.classify("quais as notas do indice?") == "enumerate"
    assert intake.classify("compara o antes e o depois") == "compare"
    assert intake.classify("explora o grafo de ligacoes") == "explore_graph"
    assert intake.classify("escreve um rascunho") == "write_proposal"
    assert intake.classify("qual o numero de notas?") == "lookup_fact"
    assert intake.classify("como funciona o motor?") == "explain_with_citations"


def test_a_resposta_sai_mesmo_sem_journal(tmp_path: Path) -> None:
    """O journal e **best-effort**: a resposta sai sempre (ADR-0040 D9)."""
    from athena.core import paths

    if not paths.index_path().exists():
        pytest.skip("indice ausente (derivado, fora do git)")

    class _Quebrado:
        def next_turn_id(self) -> str:
            return "t-000001"

        def append(self, turn) -> None:
            raise OSError("disco cheio")

        def read_all(self):
            return []

    out = pipeline.run("embedding vector dimensions",
                       llm=lambda p, system=None, **k: type("R", (), {"text": "x [S1]", "ms": 1.0})(),
                       journal=_Quebrado())
    assert out.answer.text, "a resposta nao saiu porque o journal falhou"
    assert out.written is False
    assert out.degraded == ["journal"]
    assert out.write_error


def test_o_turno_gravado_e_valido(tmp_path: Path) -> None:
    """O que o journal grava tem de satisfazer o schema — e o portao passa."""
    from athena.core import paths

    if not paths.index_path().exists():
        pytest.skip("indice ausente (derivado, fora do git)")

    j = TurnsJournal(tmp_path / "turns.jsonl")
    out = pipeline.run("embedding vector dimensions",
                       llm=lambda p, system=None, **k: type("R", (), {"text": "x [S1]", "ms": 1.0})(),
                       journal=j)
    assert out.written is True
    turnos = j.read_all()
    assert len(turnos) == 1
    erros = contracts.validate_turn_instance(turnos[0].to_dict())
    assert not erros, erros


def test_o_journal_nunca_reescreve(tmp_path: Path) -> None:
    j = TurnsJournal(tmp_path / "turns.jsonl")
    j.append(Turn(turn_id="t-000001", raw_query="a"))
    primeiro = j.path.read_text(encoding="utf-8")
    j.append(Turn(turn_id="t-000002", raw_query="b"))
    segundo = j.path.read_text(encoding="utf-8")
    assert segundo.startswith(primeiro)
    assert len(segundo.strip().splitlines()) == 2


def test_o_turn_id_e_monotonico_por_journal(tmp_path: Path) -> None:
    j = TurnsJournal(tmp_path / "turns.jsonl")
    assert j.next_turn_id() == "t-000001"
    j.append(Turn(turn_id="t-000001", raw_query="a"))
    assert j.next_turn_id() == "t-000002"
