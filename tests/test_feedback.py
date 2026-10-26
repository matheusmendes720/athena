"""A memoria de feedback (S6): o sinal pesa, e o indice continua intacto.

O log e a fonte (append-only, fora do git); o arquivo de features e cache.
Os testes usam um `tmp_path` como diretorio de memoria e de config — o
`feedback.jsonl` e o `feedback-features.json` de **producao** nao sao tocados.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from athena import feedback
from athena.retrieve import Candidate


@pytest.fixture(autouse=True)
def _isola(monkeypatch, tmp_path):
    """A memoria e o config de teste nao sao os de producao."""
    monkeypatch.setattr(feedback.paths, "memory_dir", lambda: tmp_path / "memory")
    monkeypatch.setattr(feedback.paths, "config_dir", lambda: tmp_path / "config")


def test_o_sinal_entra_no_log_append_only():
    feedback.record("wrong", ["notas/a.md"], query="q1")
    feedback.record("incomplete", ["notas/b.md"], query="q1")
    linhas = feedback.entries()
    assert len(linhas) == 2
    assert linhas[0]["verdict"] == "wrong"
    assert linhas[0]["notes"] == ["notas/a.md"]
    # o log e append-only: a 1a linha nao mudou quando a 2a chegou
    assert json.loads(feedback.ledger_path().read_text(encoding="utf-8").splitlines()[0])["verdict"] == "wrong"


def test_veredito_invalido_e_recusado():
    with pytest.raises(ValueError):
        feedback.record("talvez", ["notas/a.md"])


def test_a_penalidade_cresce_com_o_numero_de_sinais():
    feedback.record("wrong", ["notas/a.md"])
    p1 = feedback.penalty_for("notas/a.md")
    feedback.record("wrong", ["notas/a.md"])
    p2 = feedback.penalty_for("notas/a.md")
    assert p2 > p1 > 0
    assert p2 <= feedback.MAX_PENALTY


def test_a_penalidade_decai_com_o_tempo():
    agora = time.time()
    # a meia-vida e 14 dias: 14 dias -> 0.5
    meia = feedback.decay(agora - 14 * 86400, agora)
    assert 0.49 < meia < 0.51
    # 7 dias -> raiz de 0.5
    assert 0.70 < feedback.decay(agora - 7 * 86400, agora) < 0.71
    # um sinal de hoje vale 1.0; um de 30 dias vale ~0.23
    assert feedback.decay(agora, agora) == 1.0
    assert 0.2 < feedback.decay(agora - 30 * 86400, agora) < 0.26


def test_a_penalidade_reordena_a_lista():
    """O ponto do S6: sem reordenar, o sinal existe e **nao muda nada**."""
    feedback.record("wrong", ["notas/a.md"])
    cands = [
        Candidate(note="notas/a.md", fused=0.01639),
        Candidate(note="notas/b.md", fused=0.01613),
    ]
    antes = [c.note for c in cands]
    depois = [c.note for c in feedback.apply_penalty(cands)]
    assert antes == ["notas/a.md", "notas/b.md"]
    assert depois == ["notas/b.md", "notas/a.md"], "a penalidade nao reordenou"


def test_o_arquivo_de_features_e_cache_do_log():
    feedback.record("wrong", ["notas/a.md"])
    feats = feedback.write_features()
    assert feats["notes"]["notas/a.md"]["count"] == 1
    assert feedback.features_path().exists()
    # o log nao foi reescrito pelo derivado
    assert len(feedback.entries()) == 1


def test_a_expansao_so_tem_o_incompleto():
    feedback.record("wrong", ["notas/a.md"])
    feedback.record("incomplete", ["notas/b.md"])
    feats = feedback.features()
    assert feats["expand"] == ["notas/b.md"]
    assert "b" in feedback.expansion_terms(feats)
    assert "a" not in feedback.expansion_terms(feats)


def test_o_indice_derivado_e_o_vault_nao_sao_tocados():
    """O feedback nao escreve no indice: o indice se reconstroi."""
    idx = Path(__file__).resolve().parents[1] / "retrieval" / "index.sqlite"
    if not idx.exists():
        pytest.skip("sem o indice derivado")
    antes = idx.stat().st_mtime_ns
    feedback.record("wrong", ["notas/a.md"])
    feedback.write_features()
    assert idx.stat().st_mtime_ns == antes
