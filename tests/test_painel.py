"""O painel do job — o indice em numeros, e a staleness que fica visivel.

O `PASS` do desenho (`docs/app-foundation/DESIGN-prod-vps-3-servicos-2-volumes.md`
§1.6 e §6, passo 5): *"o bot responde 'o indice tem N notas · idade T' com N e T
**verdadeiros**"* ⇒ ⇒ *prova que a staleness e' visivel*.

⚠️ **O teste e' hermetico de proposito:** o indice real tem 142 MB e o vault real
vive no `G:` do Drive ⇒ um teste que os medisse seria um teste do *disco*, nao
do *painel*. Aqui o indice e o vault sao sinteticos ⇒ o que se prova e' a
**aritmetica** (N sai da contagem, T sai do `mtime`) e a **decisao** (o painel
diz *atras* quando o indice e' mais velho que a nota mais recente).

⚠️ **O veredito nao e' deste modulo:** vem do `health.detect_index()` — o SH-1 e'
a fonte unica (o `health.py` diz: *"a classificacao vive num sitio so, para nao
haver duas verdades"*). Este ficheiro so acrescenta a **contagem** que o SH-1
nao tem (N = as notas que o indice **serve**).
"""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path

import pytest

from athena.painel import duracao, medir


def _indice(tmp_path: Path, notas: int = 3, mtime: float | None = None) -> Path:
    """Um `index.sqlite` sintetico — o schema que o motor cria."""
    db = tmp_path / "index.sqlite"
    con = sqlite3.connect(db)
    try:
        con.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, path TEXT, title TEXT)")
        con.execute("CREATE TABLE chunks (id INTEGER PRIMARY KEY, note_id INTEGER, "
                    "seq INTEGER, content_hash TEXT)")
        con.executemany("INSERT INTO notes (id, path, title) VALUES (?, ?, ?)",
                        [(i, f"notas/n{i}.md", f"Nota {i}") for i in range(1, notas + 1)])
        con.executemany("INSERT INTO chunks (id, note_id, seq, content_hash) VALUES (?, ?, ?, ?)",
                        [(i, i, 0, f"{i:016x}") for i in range(1, notas + 1)])
        con.commit()
    finally:
        con.close()
    if mtime is not None:
        os.utime(db, (mtime, mtime))
    return db


def _vault(tmp_path: Path, notas: int = 1, mtime: float | None = None) -> Path:
    vault = tmp_path / "vault"
    vault.mkdir(exist_ok=True)
    for i in range(notas):
        nota = vault / f"n{i}.md"
        nota.write_text(f"# Nota {i}\n", encoding="utf-8")
        if mtime is not None:
            os.utime(nota, (mtime, mtime))
    return vault


def _ambiente(monkeypatch, tmp_path, *, notas_indice=3, notas_vault=1,
              idade_indice_s=7200.0, idade_nota_s=86400.0) -> None:
    """Aponta o produto para um indice e um vault sinteticos.

    `idade_indice_s` = ha quantos segundos o indice foi escrito.
    `idade_nota_s`   = ha quantos segundos a nota mais recente foi escrita.
    """
    agora = time.time()
    indice = _indice(tmp_path, notas=notas_indice, mtime=agora - idade_indice_s)
    vault = _vault(tmp_path, notas=notas_vault, mtime=agora - idade_nota_s)
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(indice))
    monkeypatch.setenv("ATHENA_VAULT_ROOT", str(vault))


def test_o_painel_conta_as_notas_que_o_indice_serve(monkeypatch, tmp_path):
    """N = as notas do `index.sqlite` — o que o bot encontra."""
    _ambiente(monkeypatch, tmp_path, notas_indice=3)

    painel = medir()

    assert painel.notas == 3, painel
    assert painel.chunks == 3, painel


def test_o_painel_diz_a_idade_do_indice(monkeypatch, tmp_path):
    """T = a idade do indice, do `mtime` do ficheiro."""
    _ambiente(monkeypatch, tmp_path, idade_indice_s=7200.0)

    painel = medir()

    assert painel.idade_s is not None
    assert abs(painel.idade_s - 7200) < 60, painel.idade_s


def test_o_painel_diz_que_o_indice_esta_velho_quando_a_nota_e_mais_nova(
    monkeypatch, tmp_path):
    """A staleness: o indice mais velho que a nota mais recente ⇒ *atras*."""
    _ambiente(monkeypatch, tmp_path, idade_indice_s=7200.0, idade_nota_s=60.0)

    painel = medir()

    assert painel.em_dia is False, painel.detalhe
    assert painel.lag_s is not None and painel.lag_s > 300, painel


def test_o_painel_diz_que_o_indice_esta_em_dia(monkeypatch, tmp_path):
    """O indice mais recente que a nota ⇒ em dia (o lag e' negativo)."""
    _ambiente(monkeypatch, tmp_path, idade_indice_s=60.0, idade_nota_s=7200.0)

    painel = medir()

    assert painel.em_dia is True, painel.detalhe
    assert painel.lag_s is not None and painel.lag_s < 0, painel


def test_o_painel_escreve_o_texto_do_desenho(monkeypatch, tmp_path):
    """A frase do desenho: *"o indice tem N notas · idade T"*."""
    _ambiente(monkeypatch, tmp_path, notas_indice=3, idade_indice_s=7200.0)

    texto = medir().texto()

    assert "o índice tem 3 notas" in texto, texto
    assert "idade 2 h 00 min" in texto, texto
    # o painel **nao** avisa: o indice e' mais recente que a nota mais recente
    assert "✅" in texto, texto
    assert "⚠️" not in texto, texto
    assert "atrás" not in texto, texto


def test_o_painel_sem_indice_nao_inventa_zero(monkeypatch, tmp_path):
    """⚠️ **O numero falso e' o pior defeito possivel aqui.**

    Sem indice, o painel **nao** diz "0 notas" — diz que nao existe. Um "0"
    seria lido como *"o vault esta vazio"*, que e' uma mentira diferente.
    """
    vault = _vault(tmp_path)
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(tmp_path / "nao-existe.sqlite"))
    monkeypatch.setenv("ATHENA_VAULT_ROOT", str(vault))

    painel = medir()

    assert painel.notas is None, painel
    assert painel.erro, painel
    assert "0 notas" not in painel.texto(), painel.texto()
    assert "não existe" in painel.texto(), painel.texto()


def test_a_duracao_fala_a_lingua_do_dono():
    """A idade em texto legivel: s · min · h."""
    assert duracao(45) == "45 s"
    assert duracao(90) == "1 min 30 s"
    assert duracao(7200) == "2 h 00 min"
    assert duracao(86400) == "24 h 00 min"


@pytest.mark.parametrize("notas", [0, 1, 17])
def test_o_painel_aguenta_um_indice_vazio(monkeypatch, tmp_path, notas):
    """Um indice sem notas **e' um indice** — nao um indice partido."""
    _ambiente(monkeypatch, tmp_path, notas_indice=notas, notas_vault=1)

    painel = medir()

    assert painel.notas == notas, painel
    assert painel.erro is None, painel
