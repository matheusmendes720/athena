"""O protocolo WS **versionado**, visto do lado da Athena.

O que este teste prova (e o que nao prova):

- a **copia vendorizada** existe em `contracts/vendor/ws-protocol.schema.json` e
  e um JSON Schema Draft 2020-12 valido;
- o `sha256` da copia e **o que o `contracts/MANIFEST.json` declara** — a copia
  e a declarada (o gate de drift e que mede o resto);
- o frame `hello` que o **servico real** produz **valida** contra esse schema
  ⇒ o schema e a verdade medida, nao uma transcricao;
- o schema **rejeita** um `service` que nao seja o deste produto (o `service` e
  o que difere entre os dois; o `protocol` e o mesmo);
- o contentor do **cliente** aceita um `type` desconhecido ⇒ a regra: um tipo
  novo e **ignorado**, nunca derruba a sessao.

⚠️ **O que este teste nao prova:** que a copia esta igual ao **canonico** (o
que vive noutro repo). Isso e o gate de drift
(`bridge/scripts/contract-drift-check.py`), que mede o hash do canonico no
commit que o manifesto declara. Aqui mede-se o que e local: a copia, o
manifesto e o frame real.

**Spec:** `docs/app-foundation/DESIGN-ws-tui-dual-branch.md` §8 (passo 2) ·
`docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md` D-5.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from athena.service import create_app  # noqa: E402

LOCAL_RELPATH = "contracts/vendor/ws-protocol.schema.json"
TOKEN = "token-de-teste"


def _schema() -> dict:
    return json.loads((REPO / LOCAL_RELPATH).read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    """O hash do portao: CRLF -> LF (a plataforma nao e divergencia)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ATHENA_SERVICE_TOKEN", TOKEN)
    monkeypatch.setenv("ATHENA_SERVICE_TOKEN_FILE", str(tmp_path / "token"))


@pytest.fixture()
def client(env) -> TestClient:
    return TestClient(create_app())


def test_a_copia_vendorizada_e_um_schema_valido() -> None:
    import jsonschema

    caminho = REPO / LOCAL_RELPATH
    assert caminho.exists(), f"a copia vendorizada nao existe: {LOCAL_RELPATH}"
    jsonschema.Draft202012Validator.check_schema(_schema())


def test_a_copia_e_a_que_o_manifesto_declara() -> None:
    manifesto = json.loads((REPO / "contracts" / "MANIFEST.json").read_text(encoding="utf-8"))
    entrada = next((e for e in manifesto["files"] if e["local"] == LOCAL_RELPATH), None)
    assert entrada is not None, f"o manifesto nao declara {LOCAL_RELPATH}"
    assert entrada["sha256"] == _sha256(REPO / LOCAL_RELPATH)


def test_o_frame_real_do_servico_valida_contra_o_schema(client) -> None:
    import jsonschema

    with client.websocket_connect(
        "/v1/ws", headers={"Authorization": f"Bearer {TOKEN}"}
    ) as ws:
        frame = ws.receive_json()

    jsonschema.Draft202012Validator(_schema()).validate(frame)
    assert frame["type"] == "hello", frame
    assert frame["payload"]["data"]["service"] == "athena", frame
    assert frame["payload"]["data"]["protocol"] == "ws.v1", frame


def test_o_schema_rejeita_um_service_alheio() -> None:
    import jsonschema

    frame = {
        "type": "hello",
        "payload": {
            "ok": True,
            "data": {"service": "outro", "protocol": "ws.v1", "uptime_s": 1.0},
            "error": None,
            "ms": None,
            "degraded": [],
        },
    }
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(_schema()).validate(frame)


def test_o_contentor_aceita_um_type_desconhecido() -> None:
    """A regra do cliente: um tipo novo e **ignorado**, nunca derruba a sessao."""
    import jsonschema

    contentor = {**_schema(), "$ref": "#/$defs/frame"}
    frame = {
        "type": "progresso",
        "payload": {"ok": True, "data": {"x": 1}, "error": None, "ms": 3, "degraded": []},
    }
    jsonschema.Draft202012Validator(contentor).validate(frame)
