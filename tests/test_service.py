"""A superficie HTTP da Athena responde, exige bearer e degrada honesto."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from athena.service import create_app, load_token  # noqa: E402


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


def test_ask_sem_question_400(client):
    r = client.post("/v1/ask", json={}, headers={"Authorization": f"Bearer {load_token()}"})
    assert r.status_code == 400
