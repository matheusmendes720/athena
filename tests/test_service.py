"""A superficie HTTP da Athena responde, exige bearer e degrada honesto."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from athena.service import create_app, load_token  # noqa: E402


@pytest.fixture(autouse=True)
def _sem_rede(monkeypatch):
    """A suite nao toca a rede: o modelo e um duble.

    O caminho real (MiniMax de verdade) e medido no servico vivo, nao no
    teste — um teste que depende da rede falha porweather, nao por codigo.
    """
    import athena.llm as llm

    def fake_chat(prompt: str, system: str | None = None, **kwargs):
        return type("R", (), {"text": "resposta de teste [S1]", "ms": 1.0})()

    monkeypatch.setattr(llm, "chat", fake_chat)


@pytest.fixture(scope="module")
def client(tmp_path_factory, monkeypatch_module=None):
    import os

    tok = tmp_path_factory.mktemp("tok") / "service-token"
    os.environ["ATHENA_SERVICE_TOKEN_FILE"] = str(tok)
    with TestClient(create_app()) as c:
        yield c


def test_health_responde_200(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] in (True, False)
    assert "degraded" in body


def test_sem_bearer_401(client):
    assert client.get("/v1/status").status_code == 401
    assert client.post("/v1/ask", json={"question": "x"}).status_code == 401


def test_bearer_invalido_401(client):
    r = client.get("/v1/status", headers={"Authorization": "Bearer errado"})
    assert r.status_code == 401


def test_ask_devolve_envelope(client):
    r = client.post("/v1/ask", json={"question": "embedding vector dimensions"},
                    headers={"Authorization": f"Bearer {load_token()}"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) >= {"ok", "data", "error", "ms", "degraded"}
    if body["ok"]:
        assert body["data"]["candidates"], "ok=true sem candidatos"
        assert all(c["note"] for c in body["data"]["candidates"])
    else:
        assert body["degraded"], "falhou sem dizer o que degradou"


def test_ask_sintetiza_com_grounding(client, monkeypatch):
    """A mesma sintese do Telegram: resposta citada e fundamentada."""
    from athena.core import paths

    # ⚠️ O grounding é **mecânico**: confere que o id citado existe nos
    # trechos recuperados ⇒ ⇒ sem o índice **derivado** (a CI, um clone
    # novo) não há trechos ⇒ o grounding não tem o que sustentar ⇒ ⇒ o
    # teste **salta**, como os seus irmãos. ⇒ o índice é derivado e vive
    # no volume 2, não no git ⇒ um repo novo não o tem ⇒ e o teste
    # vermelho por falta de dado **não** é o teste a falhar (medido
    # 2026-11-08 na primeira CI do repo de produto).
    if not paths.index_path().exists():
        pytest.skip("indice ausente (derivado, fora do git) — o grounding nao tem trechos")

    import athena.llm as llm

    # ⚠️ 2026-11-09 — o duplo mudou porque o **produto** mudou: o gate da
    # SPEC-04 julga frase a frase e remove o que nenhum chunk citado sustenta
    # ⇒ uma resposta inventada (`"a resposta cita [S1]"`) deixou de sair, e o
    # teste vermelho era o produto a fazer o que devia. O duplo passa a
    # **copiar** as primeiras palavras do trecho S1 do proprio prompt: a
    # sintese que sai e sustentada de verdade, e a superficie HTTP e provada
    # no caminho real (sintese + gate), nao no caminho de excepcao.
    def fake_chat(prompt: str, system: str | None = None, **kwargs):
        assert "PERGUNTA" in prompt
        trechos = prompt.split("PERGUNTA", 1)[0]
        corpo = ""
        if "[S1]" in trechos:
            # o bloco inteiro do S1 (o caminho da nota + o snippet): copiar so
            # o snippet deixava a frase a comecar por `#`, e um titulo e
            # (correctamente) estrutural, nao uma afirmacao
            bloco = trechos.split("[S1]", 1)[1].split("\n\n", 1)[0]
            corpo = re.sub(r"[.!?]+", " ", " ".join(bloco.split()[:24])).strip()
        assert corpo, f"o prompt nao trouxe um S1 utilizavel: {trechos[:200]!r}"
        return type("R", (), {"text": f"{corpo} [S1]", "ms": 1.0})()

    monkeypatch.setattr(llm, "chat", fake_chat)

    r = client.post("/v1/ask", json={"question": "embedding vector dimensions"},
                    headers={"Authorization": f"Bearer {load_token()}"})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["answer"].strip(), "a sintese nao pode sair vazia"
    assert data["answer"].rstrip().endswith("[S1]")
    assert data["grounded"] is True
    assert data["cited"] == ["S1"]
    assert "grounding" not in r.json()["degraded"]



def test_ask_sem_modelo_degrada_sem_inventar(client, monkeypatch):
    import athena.llm as llm

    def fake_chat(prompt: str, system: str | None = None, **kwargs):
        raise RuntimeError("sem credencial")

    monkeypatch.setattr(llm, "chat", fake_chat)

    r = client.post("/v1/ask", json={"question": "embedding vector dimensions"},
                    headers={"Authorization": f"Bearer {load_token()}"})
    body = r.json()
    assert body["data"]["answer"] == ""
    assert "llm" in body["degraded"]


def test_ask_sem_question_400(client):
    r = client.post("/v1/ask", json={}, headers={"Authorization": f"Bearer {load_token()}"})
    assert r.status_code == 400
