"""A evidencia citada: ancora + a VERSAO do chunk lido.

O que este teste prova:
- a citacao carrega a ancora no formato do contrato (`caminho#secao`) e o
  hash que o indice calculou para o chunk;
- o hash guardado no indice e o sha256 do texto do chunk (recomputado
  aqui, sem reusar a funcao do motor) — ou seja, ele identifica a versao
  lida: se o texto mudar, o hash muda;
- a recuperacao propaga ancora e hash do motor ate o candidato e ate a
  resposta HTTP.
"""

from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from athena.cite import Citation, citation_from_candidate, evidence_of  # noqa: E402


class _Candidate:
    """O minimo que a citacao le."""

    def __init__(self, note: str, heading: str = "", evidence_hash: str = "") -> None:
        self.note = note
        self.heading = heading
        self.evidence_hash = evidence_hash


def test_citacao_tem_ancora_e_hash():
    c = citation_from_candidate(_Candidate("notas/a.md", "Decisao", "0123456789abcdef"))
    assert c.anchor == "notas/a.md#Decisao"
    assert c.render() == "notas/a.md#Decisao"
    assert c.evidence_hash == "0123456789abcdef"


def test_citacao_sem_secao_nao_inventa_ancora():
    c = citation_from_candidate(_Candidate("notas/a.md"))
    assert c.anchor == "notas/a.md"
    assert c.evidence_hash == ""


def test_a_citacao_prefere_a_secao_resolvida():
    """O `heading` cru e vazio no chunk de frontmatter e no preambulo ⇒ a
    `section` resolvida (`retrieve._resolve_sections`) e a que vai para a
    ancora. Sem isto, a ancora degrada para o caminho cru e viola o formato
    que o `turn.schema.json` declara."""
    class _Resolvido:
        note = "notas/a.md"
        heading = ""
        section = "frontmatter"
        evidence_hash = "0123456789abcdef"

    c = citation_from_candidate(_Resolvido())
    assert c.section == "frontmatter"
    assert c.anchor == "notas/a.md#frontmatter"


def test_a_secao_resolvida_tem_precedencia_sobre_o_heading_cru():
    class _Ambos:
        note = "notas/a.md"
        heading = "Secao Crua"
        section = "Secao Resolvida"
        evidence_hash = "0123456789abcdef"

    c = citation_from_candidate(_Ambos())
    assert c.section == "Secao Resolvida"
    assert c.anchor == "notas/a.md#Secao Resolvida"


def test_evidence_of_um_por_chunk():
    ev = evidence_of([_Candidate("a.md", "S1", "hash1"), _Candidate("b.md", "S2", "hash2")])
    assert [e["anchor"] for e in ev] == ["a.md#S1", "b.md#S2"]
    assert [e["evidence_hash"] for e in ev] == ["hash1", "hash2"]
    assert ev[0]["path"] == "a.md"


def test_citacao_avulsa_mantem_o_formato_do_contrato():
    assert Citation(path="notas/a.md", section="Secao").render() == "notas/a.md#Secao"
    assert Citation(path="notas/a.md").render() == "notas/a.md"


def test_hash_do_indice_e_o_sha256_do_texto_do_chunk():
    """O hash guardado tem que ser a versao do texto lido."""
    import pytest

    from athena.core import paths

    if not paths.index_path().exists():
        pytest.skip("indice ausente (derivado, fora do git)")

    con = sqlite3.connect(f"file:{paths.index_path().as_posix()}?mode=ro", uri=True)
    try:
        rows = con.execute(
            "select text, content_hash from chunks where content_hash is not null limit 5"
        ).fetchall()
    finally:
        con.close()
    assert rows, "nenhum chunk com hash"
    for text, stored in rows:
        recomputed = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        assert recomputed == stored


def test_recuperacao_propaga_ancora_e_hash():
    import pytest

    from athena.core import paths
    from athena.planner import Plan
    from athena.retrieve import retrieve

    if not paths.index_path().exists():
        pytest.skip("indice ausente (derivado, fora do git)")

    r = retrieve("embedding vector dimensions", Plan())
    assert r.candidates, "a recuperacao devolveu vazio com o indice presente"
    for c in r.candidates:
        assert c.evidence_hash, "candidato sem hash de evidencia"
        assert len(c.evidence_hash) == 16


def test_resposta_http_traz_a_evidencia(monkeypatch):
    import pytest
    from fastapi.testclient import TestClient

    from athena.service import create_app, load_token

    monkeypatch.setenv("ATHENA_SERVICE_TOKEN", "token-de-teste")
    with TestClient(create_app()) as c:
        r = c.post("/v1/ask", json={"question": "embedding vector dimensions"},
                   headers={"Authorization": f"Bearer {load_token()}"})
    assert r.status_code == 200
    body = r.json()
    if not body["ok"]:
        pytest.skip("indice ausente — o envelope degradou")
    data = body["data"]
    assert data["evidence"], "resposta sem evidencia"
    ev = data["evidence"][0]
    assert ev["anchor"].startswith(ev["path"])
    assert len(ev["evidence_hash"]) == 16
    assert data["candidates"][0]["evidence_hash"] == ev["evidence_hash"]
