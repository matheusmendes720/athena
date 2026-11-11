"""O controlador — exercitado com um medidor falso, para rodar offline.

O controlador recebe o medidor por injecao. E por isso que o algoritmo
e testavel sem indice e sem motor: o teste verifica a LOGICA (ordem,
aceite, esgotamento, orcamento, ledger), nao a recuperacao.
"""

from __future__ import annotations

from athena.eval.hillclimb import StopCriterion, climb
from athena.eval.log import ExperimentLog
from athena.eval.measure import Measurement
from athena.eval.metrics import ScoreVector
from athena.eval.profile import ACTION_SPACE, LAYERS, TuningProfile, blocked_knobs

#: a qualidade em funcao do `graph_weight`
QUALITY = {0.0: 0.90, 0.25: 0.85, 0.5: 0.60, 0.75: 0.50, 1.0: 0.45, 1.5: 0.40}
FLAT = {k: 10.0 for k in QUALITY}


class FakeMeasurer:
    """O `graph_weight` e o unico Eixo que mexe na qualidade."""

    def __init__(self, quality=None, latency=None):
        self.quality = dict(QUALITY if quality is None else quality)
        self.latency = dict(FLAT if latency is None else latency)
        self.calls = []

    def __call__(self, profile) -> Measurement:
        self.calls.append(profile)
        recall = self.quality[profile.graph_weight]
        scores = ScoreVector(
            recall_at_20=recall,
            mrr=round(recall * 0.9, 4),
            hit_rate_at_20=min(1.0, round(recall + 0.1, 4)),
            precision_at_20=0.5,
            p95_latency_ms=self.latency[profile.graph_weight],
        )
        paths = frozenset(f"note-{i}" for i in range(int(recall * 100)))
        return Measurement(profile=profile, scores=scores, retrieved_paths=paths, cases=())


def test_o_loop_sobe_o_eixo_que_dominia():
    fake = FakeMeasurer()
    result = climb(TuningProfile(), fake, stop=StopCriterion(max_rounds=2))
    assert result.profile.graph_weight == 0.0
    assert ("graph_weight", 0.5, 0.0) in result.improvements
    assert result.scores.recall_at_20 == 0.90
    assert result.improved


def test_o_eixo_que_nao_muda_o_resultado_fica_esgotado():
    fake = FakeMeasurer()
    result = climb(TuningProfile(), fake, stop=StopCriterion(max_rounds=2))
    # no medidor falso so o `graph_weight` muda alguma coisa
    assert "bm25_weights" in result.exhausted
    assert "top_k" in result.exhausted
    assert "graph_weight" not in result.exhausted


def test_guardrail_recusa_o_candidato_mais_bom():
    # o melhor recall vem com 1 s de latencia — acima da tolerancia
    lat = dict(FLAT)
    lat[0.0] = 1000.0
    fake = FakeMeasurer(latency=lat)
    result = climb(TuningProfile(), fake, stop=StopCriterion(max_rounds=2))
    assert result.profile.graph_weight == 0.25
    assert result.scores.p95_latency_ms == 10.0


def test_o_orcamento_de_medicoes_para_o_loop():
    fake = FakeMeasurer()
    result = climb(TuningProfile(), fake, stop=StopCriterion(max_rounds=5, max_measurements=2))
    assert result.measurements <= 3  # a da linha de base + ate 2
    assert "orcamento" in result.stopped_because


def test_o_ledger_registra_cada_medicao(tmp_path):
    ledger = ExperimentLog(tmp_path / "experiments.jsonl")
    fake = FakeMeasurer()
    climb(TuningProfile(), fake, ledger=ledger, stop=StopCriterion(max_rounds=1))
    entries = list(ledger.read())
    assert len(entries) >= 1
    assert entries[-1].seq == len(entries)
    assert all(e.kind == "athena.eval.measurement" for e in entries)
    # a ultima linha do ledger e a ultima medicao — e o ledger nao reescreve
    before = ledger.path.read_text(encoding="utf-8")
    ledger.append(entries[0])
    after = ledger.path.read_text(encoding="utf-8")
    assert len(after) > len(before)
    assert after.startswith(before)


def test_a_sugestao_de_promocao_nao_promove_sozinha():
    fake = FakeMeasurer()
    result = climb(TuningProfile(), fake, stop=StopCriterion(max_rounds=2))
    note = result.promotion_note()
    assert "SUGESTAO" in note
    assert "G0" in note
    assert "nao aplicada" in note


def test_sem_melhoria_a_sugestao_diz_que_nao_ha_o_que_promover():
    fake = FakeMeasurer(quality={k: 0.5 for k in QUALITY})
    result = climb(TuningProfile(), fake, stop=StopCriterion(max_rounds=1))
    assert not result.improved
    assert "Nada a promover" in result.promotion_note()


# --------------------------------------------------------------------------
# invariantes do espaco de acao
# --------------------------------------------------------------------------

def test_o_espaco_de_acao_segue_a_ordem_das_camadas():
    """A ordem do corpus (`01_master_index.md` §1) fica no codigo, nao na
    promessa. Se alguem reordenar os eixos, este teste quebra."""
    positions = [LAYERS.index(k.layer) for k in ACTION_SPACE]
    assert positions == sorted(positions)


def test_todo_eixo_bloqueado_explica_o_motivo():
    for k in blocked_knobs():
        assert k.reason, f"{k.name} esta bloqueado sem motivo"
        assert len(k.reason) > 20


def test_o_caminho_padrao_tem_o_que_o_motor_usa():
    p = TuningProfile()
    assert p.bm25_weights == (5.0, 1.0)
    assert p.graph_weight == 0.5
    assert p.graph_max_seeds == 12
    assert p.graph_max_notes == 40
    assert p.top_k == 20
    # MEDIDO 2026-11-09: k=15 (medido no conjunto dourado) levou o mrr de
    # 0,4852 para 0,6791 e o hit_rate de 0,9048 para 1,0000.
    assert p.rrf_k == 15
    assert p.candidate_k == 50


def test_o_rrf_k_foi_desbloqueado_e_o_motor_le_em_tempo_de_chamada():
    """O `rrf_k` estava BLOQUEADO porque `rrf(rank_lists, k=RRF_K)` ligava o k
    em TEMPO DE DEFINICAO — mudar o global do modulo nao mudava nada.

    Agora o k le-se em tempo de CHAMADA (como o `GRAPH_WEIGHT`), e por isso
    o Eixo do perfil deixou de estar bloqueado. O `DESIGN.md` §5.1 previa a
    condicao exacta: *"Keep 60 unless you have a labelled set to tune
    against"* — e o conjunto dourado ja existe.
    """
    from athena.eval.measure import apply_profile, load_engine

    engine = load_engine()
    assert engine is not None, "o motor nao carregou"

    eixo = next(k for k in ACTION_SPACE if k.name == "rrf_k")
    assert eixo.tunable, "o rrf_k voltou a estar bloqueado — e' o que media o mrr"

    apply_profile(engine, TuningProfile())
    assert engine.RRF_K == 15
    assert engine.CANDIDATE_K == 50

    # o motor LE o global: mudar o global muda o score
    engine.RRF_K = 15
    com_15 = engine.rrf([({1: (1, 0.0)}, 1.0)])[1]
    engine.RRF_K = 60
    com_60 = engine.rrf([({1: (1, 0.0)}, 1.0)])[1]
    assert com_15 != com_60, "o k continua ligado em tempo de definicao"


def test_o_candidate_k_e_o_que_o_contrato_ja_declara():
    """`policy.schema.json` -> `globals.candidate_k` (max 200) ja existia e
    NINGUEM o lia. Agora e' uma constante do motor lida em tempo de chamada."""
    from athena.eval.measure import apply_profile, load_engine

    engine = load_engine()
    apply_profile(engine, TuningProfile())
    assert engine.CANDIDATE_K == 50

    eixo = next(k for k in ACTION_SPACE if k.name == "candidate_k")
    assert eixo.tunable
    assert 200 in eixo.candidates, "a faixa do contrato (max 200) tem de estar"
