"""O excerto **estruturado** do trecho — o que o Mini App mostra.

**Porque este ficheiro existe (medido 2026-11-09):** o `snippet` (achatado
numa linha) e o que o modelo le e o que o juiz julga — **nao se mexe**. O
artefacto do Mini App, esse, mostrava o mesmo texto achatado:

- as bullets coladas (`- **Nao** escrevi ... - **Nao** implementei ...`);
- duas cabececas do chunk uma na outra;
- o corte a 280 caia a meio da palavra (`nada disso aparece em nenhuma outr`).

O `snippet_md` e o **outro** excerto: o mesmo texto com a estrutura do chunk.
"""

from __future__ import annotations

from athena.answer import Passage, trecho
from athena.retrieve import _excerpt_md, _fecha_marcadores


def test_mantem_as_quebras_de_linha():
    texto = "## Titulo\n\nUm paragrafo.\n\n- uma\n- outra\n"
    out = _excerpt_md(texto)
    assert "## Titulo" in out
    assert "\n\n" in out
    assert "- uma\n- outra" in out


def test_corta_numa_palavra_inteira():
    texto = "palavra " * 200
    out = _excerpt_md(texto, limit=40)
    assert out.endswith("…")
    # o corte nao parte uma palavra ao meio: a ultima palavra esta inteira
    corpo = out[:-1].rstrip()
    assert corpo.split()[-1] == "palavra"
    assert len(corpo) <= 40


def test_a_estrutura_sobrevive_ao_corte():
    texto = "# Titulo\n\n" + ("linha de texto quite longa " * 40)
    out = _excerpt_md(texto, limit=120)
    assert out.startswith("# Titulo")


def test_marcadores_abertos_sao_fechados():
    """O corte a meio de uma linha nao pode deixar `**` aberto."""
    out = _excerpt_md("✅ **1.954 notas indexadas em 2,7 s com 66 MB de RAM", limit=30)
    assert out.count("**") % 2 == 0
    assert out.endswith("…")


def test_fecha_marcadores():
    assert _fecha_marcadores("**aberto").count("**") == 2
    assert _fecha_marcadores("`aberto").count("`") == 2
    assert _fecha_marcadores("**fechado**") == "**fechado**"


def test_texto_vazio():
    assert _excerpt_md("") == ""
    assert _excerpt_md("   \n\n  ") == ""


def test_trecho_prefere_o_estruturado():
    p = Passage(id="S1", note="a.md", snippet="achatado", snippet_md="com\nestrutura")
    assert trecho(p) == "com\nestrutura"


def test_trecho_cai_no_achatado_quando_nao_ha_estruturado():
    p = Passage(id="S1", note="a.md", snippet="achatado")
    assert trecho(p) == "achatado"


def test_trecho_desce_um_nivel_os_titulos():
    """O titulo do passage e `###`; o do chunk fica `####` — senao os dois
    pareciam irmaos e o dono nao via qual era o ficheiro e qual era a seccao."""
    p = Passage(id="S1", note="a.md", snippet="x", snippet_md="### Secao\n\ntexto")
    out = trecho(p)
    assert out.startswith("#### Secao")
    assert "\n\ntexto" in out


def test_o_snippet_achatado_nao_muda():
    """O `snippet` (prompt + juiz) e o achatado — **esta** correccao nao o
    toca. Um teste que o mede: se mudar, a medicao do gate de grounding
    passa a medir outra coisa."""
    from athena.retrieve import Candidate

    c = Candidate(note="a.md", snippet="linha 1 linha 2", snippet_md="linha 1\nlinha 2")
    assert c.snippet == "linha 1 linha 2"
    assert c.snippet_md == "linha 1\nlinha 2"


def test_o_passage_nao_muda_de_forma():
    """O `snippet_md` nao vai para o `as_dict()` — o envelope nao muda."""
    p = Passage(id="S1", note="a.md", snippet="s", snippet_md="s\nmd")
    d = p.as_dict()
    assert "snippet_md" not in d
    assert set(d) == {"id", "note", "snippet", "fused", "from_graph",
                      "heading", "evidence_hash"}
