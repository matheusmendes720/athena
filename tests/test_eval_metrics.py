"""Metricas do harness — as formulas do corpus e a relacao de dominancia.

As formulas sao as de `10_evaluation.md` §2. Os numeros esperados aqui
sao calculados a mao, para o teste nao repetir a implementacao.
"""

from __future__ import annotations

from athena.eval.metrics import (
    ScoreVector,
    hit_rate_at_k,
    mrr,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


def test_recall_usa_o_corte_em_k():
    # recuperados[:2] = {a, b}; relevantes = {b, d} => 1/2
    assert recall_at_k(["a", "b", "c", "d"], {"b", "d"}, 2) == 0.5
    # sem corte: 2/2
    assert recall_at_k(["a", "b", "c", "d"], {"b", "d"}, 4) == 1.0


def test_recall_sem_relevantes_e_zero_e_nao_erro():
    assert recall_at_k(["a"], set(), 5) == 0.0


def test_precision_conta_por_chunk():
    # "b" aparece duas vezes no top-2 => 2/2 de chunks uteis
    assert precision_at_k(["b", "b"], {"b"}, 2) == 1.0
    assert precision_at_k(["a", "b"], {"b"}, 2) == 0.5


def test_hit_rate_responde_presenca():
    assert hit_rate_at_k(["a", "z"], {"z"}, 2) == 1.0
    assert hit_rate_at_k(["a", "b"], {"z"}, 2) == 0.0


def test_mrr_usa_a_primeira_ocorrencia():
    assert mrr(["a", "b", "c"], {"b"}) == 0.5
    assert mrr(["a", "b"], {"z"}) == 0.0


def test_ndcg_com_relevancia_graduada():
    # dcg = 2/log2(2) + 1/log2(3); idcg = 2/log2(2) + 1/log2(3)
    dcg = 2 / 1.0 + 1 / 1.5849625007211562
    assert ndcg_at_k(["a", "b"], {"a": 2, "b": 1}, 2) == 1.0
    assert ndcg_at_k(["b", "a"], {"a": 2, "b": 1}, 2) < 1.0
    assert dcg > 0


def test_ndcg_sem_relevancia_ideal_e_zero():
    assert ndcg_at_k(["a"], {}, 5) == 0.0


# --------------------------------------------------------------------------
# a relacao que substitui a recompensa escalar
# --------------------------------------------------------------------------

def _scores(recall=0.5, mrr_v=0.5, hit=0.8, precision=0.3, latency=100.0):
    return ScoreVector(
        recall_at_20=recall, mrr=mrr_v, hit_rate_at_20=hit,
        precision_at_20=precision, p95_latency_ms=latency,
    )


def test_dominancia_exige_melhora_em_uma_primaria():
    base = _scores()
    igual = _scores()
    melhor = _scores(recall=0.9)
    assert not base.dominates(igual)
    assert melhor.dominates(base)


def test_dominancia_recusa_regressao_de_guarda():
    base = _scores()
    rapido_mas_preciso = _scores(recall=0.9, latency=900.0)
    assert not rapido_mas_preciso.dominates(base)


def test_dominancia_respeita_a_tolerancia_da_guarda():
    base = _scores(latency=100.0)
    # +100 ms cabe na tolerancia de 250 ms do p95
    quase = _scores(recall=0.9, latency=200.0)
    assert quase.dominates(base)
    # +400 ms estoura
    longe = _scores(recall=0.9, latency=500.0)
    assert not longe.dominates(base)


def test_dominancia_contra_none_e_true():
    assert _scores().dominates(None)


def test_alvos_do_req_at_eval_02():
    """O piso do REQ-AT-EVAL-02 (0,80 · 0,65 · 0,95) nao cumpre mais o portao.

    O piso continua a ser o piso do requisito — mas o portao foi elevado ao
    valor medido em 2026-11-10. O que o requisito pede e o que o portao
    exige sao coisas diferentes, e o segundo e mais apertado.
    """
    baixo = _scores(recall=0.5, mrr_v=0.5, hit=0.8)
    assert not baixo.meets_targets()
    assert baixo.missing_targets() == ["recall_at_20", "mrr", "hit_rate_at_20"]
    piso = _scores(recall=0.80, mrr_v=0.65, hit=0.95)
    assert not piso.meets_targets()
    assert piso.missing_targets() == ["recall_at_20", "mrr", "hit_rate_at_20"]


def test_alvos_ratificados_pelo_dono_em_2026_11_10():
    """O contrato ratificado: o portao exige o MEDIDO, nao o piso do REQ.

    Medido contra o conjunto de 35 casos (`athena/eval/cases.jsonl`,
    `case_set_hash` = 860a357a1dfff0d1) no indice com chunking
    `0da5a544e2262129`.

    Este teste existe para que baixar o contrato seja um ACTO: tem de falhar
    aqui, num commit que diz porque, e nao passar em silencio porque alguem
    mexeu no motor.
    """
    from athena.eval.metrics import PRIMARY

    alvos = {m.name: m.target for m in PRIMARY}
    assert alvos["recall_at_20"] == 0.9942857142857142
    assert alvos["mrr"] == 0.7203327228327229
    assert alvos["hit_rate_at_20"] == 1.0

    # o valor medido cumpre o contrato; um valor abaixo do medido nao
    medido = _scores(recall=0.9942857142857142,
                     mrr_v=0.7203327228327229, hit=1.0)
    assert medido.meets_targets()
    assert medido.missing_targets() == []

    # o piso antigo do REQ-AT-EVAL-02 ja NAO cumpre o portao
    piso = _scores(recall=0.80, mrr_v=0.65, hit=0.95)
    assert not piso.meets_targets()


def test_delta_entre_vetores():
    a = _scores(recall=0.9)
    b = _scores(recall=0.5)
    d = a.delta(b)
    assert d["recall_at_20"] == 0.4
    assert d["mrr"] == 0.0


def test_os_papeis_sao_explicitos_e_trocaveis():
    """O papel das metricas e uma DECISAO — e por isso e explicito.

    Hoje (sem juiz) a recuperacao e o objetivo; quando o verificador
    chegar (ADR-0005), a geracao vira objetivo e a recuperacao vira
    guarda — o papel do ADR-0008 D4.
    """
    from athena.eval.metrics import GENERATION_OBJECTIVE_ROLES

    base = ScoreVector(recall_at_20=0.5, faithfulness=0.5)

    # papel padrao: a recuperacao e o objetivo
    assert ScoreVector(recall_at_20=0.9, faithfulness=0.0).dominates(base)

    # papel do ADR-0008 D4: a geracao e o objetivo, a recuperacao e a guarda
    sobe = ScoreVector(recall_at_20=0.5, faithfulness=0.9)
    cai = ScoreVector(recall_at_20=0.1, faithfulness=0.9)
    assert sobe.dominates(base, roles=GENERATION_OBJECTIVE_ROLES)
    assert not cai.dominates(base, roles=GENERATION_OBJECTIVE_ROLES)
