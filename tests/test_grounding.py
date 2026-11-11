"""O gate de grounding (SPEC-04) — frase a frase, sem provider externo.

A pergunta de cada teste e sempre a mesma: **o gate deixa passar o que nao devia,
ou mata o que devia passar?** Os dois modos de falha custam coisas diferentes:
deixar passar destroi o produto; matar demais enche o bot de "nao achei".

⚠️ **2026-11-09 — o teste `test_unimplemented_grounding_never_passes` mudou de
forma, nao de intencao.** Ele afirmava `judge([], "uma resposta")` ⇒
`UNGROUNDED`, porque o `judge()` era um stub que devolvia sempre UNGROUNDED e a
unica coisa a provar era que ele nao aprovava. Com o juiz implementado, "sem
chunks nenhum" passou a ser o caso que a **AD-1** manda re-consultar
(`needs_more_context`) antes de desistir. A intencao — *nunca aprovar o que nao
foi verificado* — e a mesma, e esta provada nas duas pontas: com re-consulta
disponivel (`NEEDS_MORE`) e com o orcamento gasto (`UNGROUNDED`).
"""

from __future__ import annotations

import pytest

from athena.answer import Passage
from athena.grounding import (
    LEVEL,
    THRESHOLD_ANSWER,
    Verdict,
    content,
    judge,
    numbers,
    sentences,
)


def _p(i: int, snippet: str, note: str | None = None) -> Passage:
    return Passage(id=f"S{i}", note=note or f"nota-{i}.md", snippet=snippet)


CHUNKS = [
    _p(1, "A tecnica de blocagem divide o dia em blocos de tempo fixos de 50 "
           "minutos, com pausas de 10 minutos entre eles."),
    _p(2, "O hiperfoco e um estado de atencao sustentada que pode durar horas, "
           "comum em pessoas com TDAH."),
]


# ------------------------------------------------------------------ o contrato
def test_o_level_tem_nome_proprio_e_nao_e_semantic():
    """O contrato so conhecia `mechanical` e `semantic`: este juiz e lexical."""
    assert LEVEL == "lexical"


def test_sem_texto_fica_stuck_e_nao_aprova():
    r = judge(CHUNKS, "")
    assert r.verdict is Verdict.STUCK
    assert r.may_answer() is False


def test_um_juiz_que_nao_correu_nunca_aprova():
    """Fail-closed: o que nao foi verificado nao passa — nem com re-consulta."""
    r = judge([], "A tecnica de blocagem divide o dia em blocos fixos.")
    assert r.may_answer() is False
    assert r.coverage == 0.0
    assert r.kept_text == ""
    assert r.verdict is Verdict.NEEDS_MORE
    gasto = judge([], "A tecnica de blocagem divide o dia em blocos fixos.", replan_count=1)
    assert gasto.verdict is Verdict.UNGROUNDED
    assert gasto.may_answer() is False


def test_may_answer_so_para_grounded_e_partially():
    assert judge(CHUNKS, "A blocagem divide o dia em blocos de tempo fixos [S1].").may_answer()
    assert Verdict.GROUNDED.value in {v.value for v in Verdict}
    assert not judge(CHUNKS, "").may_answer()


# ------------------------------------------------------------------- o caminho bom
def test_frase_citada_e_sustentada_pelo_chunk_e_a_resposta_sai():
    texto = "A blocagem divide o dia em blocos de tempo fixos [S1]."
    r = judge(CHUNKS, texto)
    assert r.verdict is Verdict.GROUNDED
    assert r.may_answer() is True
    assert r.coverage == 1.0
    assert r.kept_text == texto


def test_duas_frases_sustentadas_por_chunks_diferentes():
    texto = ("A blocagem divide o dia em blocos de tempo fixos [S1].\n"
             "O hiperfoco e um estado de atencao sustentada [S2].")
    r = judge(CHUNKS, texto)
    assert r.verdict is Verdict.GROUNDED
    assert r.claims == 2
    assert [j.verdict for j in r.judgements] == [Verdict.GROUNDED, Verdict.GROUNDED]


# ------------------------------------------------------- a frase sem suporte sai
def test_frase_sem_citacao_e_removida_e_a_outra_fica():
    texto = ("A blocagem divide o dia em blocos de tempo fixos [S1].\n"
             "O dono da tecnica nasceu em Vitoria em 1934.")
    r = judge(CHUNKS, texto)
    assert r.verdict is Verdict.PARTIALLY
    assert r.may_answer() is True
    assert r.claims == 2
    assert r.coverage == 0.5
    assert len(r.unsupported) == 1
    assert "Vitoria" in r.unsupported[0]
    assert "Vitoria" not in r.kept_text
    assert "blocagem" in r.kept_text


def test_frase_que_cita_um_id_que_nao_existe_nao_sobrevive():
    texto = "A blocagem divide o dia em blocos de tempo fixos [S1] e mais [S9]."
    r = judge(CHUNKS, texto)
    assert r.removed == 1
    assert r.may_answer() is False


# ------------------------------------------------------- o numero e regra dura
def test_numero_inventado_derruba_a_frase_com_palavras_todas_presentes():
    """A alucinacao que mais custa: a frase e o chunk quase iguais, o numero nao."""
    texto = "A blocagem divide o dia em blocos de tempo fixos de 90 minutos [S1]."
    r = judge(CHUNKS, texto)
    assert r.may_answer() is False
    assert "90" in r.unsupported[0]


def test_numero_com_separador_de_milhar_casa_com_o_chunk():
    chunk = _p(1, "O indice tem 1.027 notas e 13.249 arestas.")
    texto = "O indice tem 1027 notas e 13249 arestas [S1]."
    r = judge([chunk], texto)
    assert r.verdict is Verdict.GROUNDED, r.unsupported


# ------------------------------------------------------------------ a recusa
def test_a_recusa_nao_e_uma_afirmacao_e_nao_e_removida():
    """Punir a honestidade seria o pior desenho possivel deste gate."""
    texto = "Os trechos nao respondem a pergunta sobre hiperfoco."
    r = judge(CHUNKS, texto)
    assert r.verdict is Verdict.STUCK
    assert r.claims == 0
    assert r.kept_text == texto


def test_recusa_mais_uma_afirmacao_sem_fonte_sobrevive_a_recusa():
    texto = ("Os trechos nao respondem a pergunta [S1].\n"
             "Mas a tecnica foi inventada por um medico suico.")
    r = judge(CHUNKS, texto)
    assert "nao respondem" in r.kept_text
    assert "suico" not in r.kept_text


# ---------------------------------------- a fronteira recusa <-> afirmacao (real)
def test_a_recusa_com_adjectivo_no_meio_nao_e_apagada():
    """Medido 2026-11-09 num turno real: o gate **apagou** esta frase.

    «Os trechos **fornecidos** nao explicam…» — a versao anterior do regex exigia
    `os trechos nao` colados, e a honestidade do modelo era removida como se
    fosse uma afirmacao sem fonte.
    """
    texto = ("Os trechos fornecidos nao explicam como funciona o sistema de "
             "arquivos do Android.")
    r = judge(CHUNKS, texto)
    assert r.claims == 0, "uma recusa nao e' afirmacao"
    assert r.kept_text == texto, "e nao pode ser removida"


def test_nada_disso_descreve_tambem_e_recusa():
    texto = "Nada disso descreve a arquitetura, permissoes ou particoes do sistema."
    r = judge(CHUNKS, texto)
    assert r.claims == 0
    assert r.kept_text == texto


def test_a_ressalva_sobre_o_corpus_e_neutra_e_fica():
    """O aviso mais util da resposta nao pode ser o primeiro a cair."""
    texto = ("Observacao: os trechos trazem variacoes (numero de blocos, duracao e "
             "enfase), sem uma definicao unica consolidada.")
    r = judge(CHUNKS, texto)
    assert r.claims == 0, "falar SOBRE os trechos nao e' afirmar sobre o mundo"
    assert "trazem variacoes" in r.kept_text


def test_a_afirmacao_com_o_corpus_como_fonte_continua_a_ser_julgada():
    """O contra-exemplo: «os trechos dizem que X» afirma X — e tem de ser julgado.

    A distincao com a ressalva e' o **sujeito**: aqui o modelo usa os trechos como
    fonte de um facto do mundo, e o facto tem de estar no chunk citado.
    """
    texto = "Os trechos indicam que a blocagem usa blocos de 50 minutos [S1]."
    r = judge(CHUNKS, texto)
    assert r.claims == 1, "tem de contar como afirmacao"
    assert r.verdict is Verdict.GROUNDED

    # e a mesma forma com um numero que o chunk nao tem: cai
    errado = "Os trechos indicam que a blocagem usa blocos de 90 minutos [S1]."
    r2 = judge(CHUNKS, errado)
    assert r2.claims == 1
    assert r2.may_answer() is False


# ------------------------------- as ressalvas REAIS (21 turnos, 2026-11-09)
# Estas cinco frases foram apanhadas na medicao e estavam a ser **removidas**
# como se fossem afirmacoes sem fonte. Sao o modelo a dizer o que o corpus nao
# cobre — o aviso mais util de uma resposta que nao responde.
@pytest.mark.parametrize("frase", [
    "Os trechos, porém, não detalham quais são as 8 famílias nem as decisões.",
    "Os trechos só permitem identificar uma das quatro invariantes.",
    "Os demais quatro riscos não estão nos trechos fornecidos.",
    "Nenhum dos demais trechos trata do tema.",
    "O único trecho que menciona o Karpathy Loop está truncado.",
])
def test_as_ressalvas_reais_nao_sao_afirmacoes(frase):
    r = judge(CHUNKS, frase)
    assert r.claims == 0, f"virou afirmacao: {frase!r}"
    assert frase in r.kept_text, f"foi removida: {frase!r}"


def test_a_localizacao_no_corpus_e_ressalva_mas_uma_afirmacao_do_mundo_nao():
    """«está nos trechos» fala do material; «a técnica foi inventada em 1934» não."""
    assert judge(CHUNKS, "A resposta está nos trechos fornecidos.").claims == 0
    r = judge(CHUNKS, "A técnica foi inventada por um médico suíço em 1934.")
    assert r.claims == 1
    assert r.may_answer() is False


# --------------------------------------------------------- a re-consulta (AD-1)
def test_coverage_baixo_pede_reconsulta_antes_de_desistir():
    texto = "O dono da tecnica nasceu em Vitoria em 1934."
    r = judge(CHUNKS, texto, replan_count=0)
    assert r.verdict is Verdict.NEEDS_MORE
    assert r.may_answer() is False


def test_esgotada_a_reconsulta_o_veredito_e_ungrounded():
    texto = "O dono da tecnica nasceu em Vitoria em 1934."
    r = judge(CHUNKS, texto, replan_count=1)
    assert r.verdict is Verdict.UNGROUNDED
    assert r.replan_count == 1


def test_o_limiar_decidido_e_o_que_o_registo_usa():
    # OQ-5 fechada pelo dono em 2026-11-09: 0,5. Medido em 21 turnos reais
    # (10/21 = 48% passam; a 0,60 passariam 5/21) — ver o relatório.
    assert THRESHOLD_ANSWER == 0.5
    assert 0.0 < THRESHOLD_ANSWER <= 1.0


# --------------------------------------------------------------- a reconstrucao
def test_a_lista_mantem_a_forma_e_o_bullet_nao_vira_paragrafo():
    texto = ("- A blocagem divide o dia em blocos de tempo fixos [S1]\n"
             "- O autor nasceu em Vitoria em 1934")
    r = judge(CHUNKS, texto)
    assert r.kept_text.startswith("- ")
    assert r.kept_text.count("\n") == 0
    assert "Vitoria" not in r.kept_text


def test_um_titulo_sem_conteudo_nao_e_afirmacao_e_fica():
    texto = ("## Resumo\n"
             "A blocagem divide o dia em blocos de tempo fixos [S1].")
    r = judge(CHUNKS, texto)
    assert r.claims == 1
    assert "## Resumo" in r.kept_text


def test_uma_frase_disfarcada_de_titulo_nao_escapa_ao_gate():
    """A brecha obvia: `#` a frente e a alucinacao passa sem ser julgada."""
    texto = ("## A tecnica foi inventada por um medico suico em Vitoria em 1934\n"
             "A blocagem divide o dia em blocos de tempo fixos [S1].")
    r = judge(CHUNKS, texto)
    assert r.claims == 2
    assert "Vitoria" not in r.kept_text
    assert r.verdict is Verdict.PARTIALLY


# ------------------------------------------------------------------- as pecas
def test_content_tira_acento_e_stopword_e_palavra_curta():
    assert content("A técnica de BLOCAGEM é boa") == {"tecnica", "blocagem"}


def test_numbers_ignora_a_unidade_e_junta_o_milhar():
    assert numbers("1.027 notas, 2,239 arestas, 3 itens") == {"1027", "2239"}


def test_sentences_parte_por_pontuacao_e_por_linha():
    assert sentences("Uma frase [S1]. Outra frase [S2].") == [
        "Uma frase [S1].", "Outra frase [S2].",
    ]
    assert len(sentences("uma\noutra")) == 2


def test_a_frase_que_parafraseia_sem_as_palavras_do_chunk_cai():
    """O limite declarado do `lexical`: suporte e lexical, nao sentido."""
    texto = "Ele segmenta o expediente em intervalos imutaveis [S1]."
    r = judge(CHUNKS, texto)
    assert r.may_answer() is False


@pytest.mark.parametrize("texto", ["", "   ", "\n\n"])
def test_texto_vazio_nunca_aprova(texto):
    assert judge(CHUNKS, texto).may_answer() is False
