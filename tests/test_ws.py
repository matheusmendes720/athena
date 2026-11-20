"""A rota `/v1/ws` da Athena: o handshake, **1 frame** e o portão do token.

O espelho do `hefesto/tests/test_ws.py` — e o espelho **tem** de ser: a D-1
da ADR-0044 diz que cada produto serve **o seu** `/v1/ws` no **mesmo** app
FastAPI/uvicorn, e o `protocol` (`ws.v2`) e **comum** ⇒ ⇒ se um dos dois
divergir do outro, o protocoloWS **divergiu** ⇒ ⇒ ⇒ por isso os dois testes
medem as **mesmas** coisas.

Por que um **servidor real** e nao o `TestClient`: a recusa do handshake so
tem **status HTTP** (401 / 409) num servidor real — o `TestClient` do
Starlette levanta `WebSocketDenialResponse` e o `websockets` ve
`InvalidStatus: HTTP 401`.

O que fica provado aqui:

- com o bearer, o handshake abre e o servidor manda **1 frame** `hello` (e
  **fecha limpo**, codigo 1000, quando o cliente fala);
- **sem** bearer ⇒ **401**, e **nao** abre sessao;
- com um bearer **errado** ⇒ **401**;
- o token **na query string** ⇒ **401** (D-4: o bearer vai no *header*, nunca
  na URL);
- um **2.º cliente com o mesmo token** ⇒ **409** (um token, uma sessao);
- depois de a sessao fechar, o **mesmo token** volta a ligar ⇒ o registo de
  sessoes nao vaza;
- o `/v1/events` (SSE) **continua vivo** (sai de circulacao, nao desaparece).

**Spec:** `docs/adr/ADR-0044-o-ws-substitui-o-sse-e-o-tui-em-go.md` (D-1, D-4) ·
`docs/app-foundation/CONTRACT.md` §3 (o envelope e o frame).
"""

from __future__ import annotations

import asyncio
import json
import socket
import sys
import threading
import time
from pathlib import Path
from typing import ClassVar

import pytest
import uvicorn
import websockets
from websockets.exceptions import ConnectionClosedOK, InvalidStatus

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from athena.service import create_app  # noqa: E402

TOKEN = "token-de-teste"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture()
def servidor(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """O servico **a correr**: um uvicorn real numa porta livre.

    O `log_level` fica em `critical` de proposito: cada recusa de handshake
    deixa um `ERROR` no log do uvicorn (medido 2026-11-09: o impl *sansio*
    nao marca o handshake como completo depois de uma `denial response`) ⇒ ⇒
    o ruido do servidor **nao** pode ser confundido com um sinal do teste.
    """
    monkeypatch.setenv("ATHENA_SERVICE_TOKEN", TOKEN)
    monkeypatch.setenv("ATHENA_SERVICE_TOKEN_FILE", str(tmp_path / "token"))

    port = _free_port()
    server = uvicorn.Server(
        uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="critical")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 10
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    assert server.started, "o servidor nao subiu"
    yield f"ws://127.0.0.1:{port}/v1/ws", f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


async def _status_async(url: str, headers=None, timeout: float = 5.0) -> int:
    """O **status HTTP** da recusa do handshake (401, 409, ...)."""
    try:
        async with websockets.connect(url, additional_headers=headers,
                                      open_timeout=timeout):
            return 101
    except InvalidStatus as exc:
        return exc.response.status_code


def _status(url: str, headers=None, timeout: float = 5.0) -> int:
    """A MESMA coisa, fora de um loop (a variante async e a que se usa dentro)."""
    return asyncio.run(_status_async(url, headers, timeout))


def _liga(url: str, headers=None, timeout: float = 5.0) -> dict:
    """Abre uma sessao WS e devolve o primeiro frame (ja em JSON)."""
    async def cenario():
        async with websockets.connect(url, additional_headers=headers,
                                      open_timeout=timeout) as ws:
            bruto = await asyncio.wait_for(ws.recv(), timeout=timeout)
            # ⚠️ o `websockets` 16 devolve a frame de texto como `str` (nao
            # `bytes`, nem dict) ⇒ o JSON e do **servidor** e parseado aqui.
            return json.loads(bruto)

    return asyncio.run(cenario())


def test_com_bearer_recebe_1_frame_hello(servidor):
    """O `PASS`: 1 frame `{"type":"hello",...}` e o payload e o envelope."""
    url, _ = servidor

    frame = _liga(url, {"Authorization": f"Bearer {TOKEN}"})

    assert frame["type"] == "hello", frame
    payload = frame["payload"]
    assert payload["ok"] is True, payload
    assert payload["data"]["service"] == "athena", payload
    assert payload["data"]["protocol"] == "ws.v2", payload
    assert payload["degraded"] == [], payload
    assert set(payload) == {"ok", "data", "error", "ms", "degraded"}, payload


def test_a_sessao_fecha_limpo_quando_o_cliente_fala(servidor):
    """O fecho e **limpo** (codigo 1000) — o cliente ve, nao o servidor."""
    url, _ = servidor

    async def cenario():
        async with websockets.connect(url, additional_headers={
            "Authorization": f"Bearer {TOKEN}"}, open_timeout=5) as ws:
            await asyncio.wait_for(ws.recv(), timeout=5)   # o hello
            await ws.send("ja chega")                       # o cliente fala
            with pytest.raises(ConnectionClosedOK):
                await asyncio.wait_for(ws.recv(), timeout=5)

    asyncio.run(cenario())


def test_o_pedido_responde_com_progress_e_answer(servidor, monkeypatch):
    """O `ws.v2`: o cliente **PEDE** e o produto responde em frames.

    O `progress` sai **antes** da resposta ⇒ ⇒ e o que prova que o WS
    transporta **evento** e nao so resposta (desenho §8, passo 7).

    ⚠️ A pipeline e **falsificada** aqui: o turno real chama o LLM (12-25 s
    medidos, e a rede) ⇒ ⇒ o teste mede o **protocolo**, nao o motor. O LLM
    no loop e medido ao vivo, a parte (`bridge/scripts/provar-protocolo-ws.py`
    e a prova `POST /v1/ask`).
    """
    url, _ = servidor

    class _TurnFalso:
        # ClassVar: um default mutavel num atributo de classe e partilhado
        # (ruff RUF012). Estas classes sao **falsas** (a pipeline esta
        # falsificada), mas a regra nao sabe disso.
        degraded: ClassVar[list[str]] = []

    class _AnswerFalso:
        passages: ClassVar[list[str]] = ["S1"]
        text: ClassVar[str] = "resposta"

    class _OutcomeFalso:
        turn: ClassVar[_TurnFalso] = _TurnFalso()
        answer: ClassVar[_AnswerFalso] = _AnswerFalso()
        sources: ClassVar[list[str]] = []

        def as_envelope_data(self):
            return {"question": "o que e o ws?", "answer": "resposta"}

    monkeypatch.setattr("athena.service.pipeline.run", lambda pergunta: _OutcomeFalso())

    async def cenario():
        async with websockets.connect(url, additional_headers={
            "Authorization": f"Bearer {TOKEN}"}, open_timeout=5) as ws:
            hello = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
            assert hello["type"] == "hello", hello
            assert hello["payload"]["data"]["protocol"] == "ws.v2", hello
            await ws.send(json.dumps({"type": "ask", "question": "o que e o ws?"}))
            frames = []
            while True:
                bruto = await asyncio.wait_for(ws.recv(), timeout=5)
                f = json.loads(bruto)
                frames.append(f)
                if f["type"] == "answer":
                    break
            return frames

    frames = asyncio.run(cenario())
    tipos = [f["type"] for f in frames]
    assert tipos == ["progress", "answer"], tipos
    assert frames[0]["payload"]["data"]["stage"], frames[0]
    assert frames[1]["payload"]["ok"] is True, frames[1]
    assert frames[1]["payload"]["data"]["answer"] == "resposta", frames[1]


def test_uma_fala_que_nao_e_pedido_fecha_limpo(servidor):
    """Uma mensagem que **nao** e pedido nao produz frames: fecha limpo."""
    url, _ = servidor

    async def cenario():
        async with websockets.connect(url, additional_headers={
            "Authorization": f"Bearer {TOKEN}"}, open_timeout=5) as ws:
            await asyncio.wait_for(ws.recv(), timeout=5)
            await ws.send("ja chega")
            with pytest.raises(ConnectionClosedOK):
                await asyncio.wait_for(ws.recv(), timeout=5)

    asyncio.run(cenario())


def test_sem_bearer_o_handshake_e_401(servidor):
    """Sem header: **401** e nenhuma sessao aberta."""
    url, _ = servidor
    assert _status(url) == 401


def test_bearer_errado_o_handshake_e_401(servidor):
    """Com header mas errado: **401**."""
    url, _ = servidor
    assert _status(url, {"Authorization": "Bearer errado"}) == 401


def test_o_token_na_query_string_nao_autentica(servidor):
    """D-4: o bearer vai no **header** — na query string nao autentica.

    A URL fica nos logs, no `Referer` e no historico do proxy ⇒ o token
    nunca pode viajar nela.
    """
    url, _ = servidor
    assert _status(f"{url}?token={TOKEN}") == 401
    assert _status(f"{url}?authorization=Bearer+{TOKEN}") == 401


def test_o_2_cliente_com_o_mesmo_token_e_409(servidor):
    """Um token, uma sessao: o 2.º cliente do mesmo token e **409**."""
    url, _ = servidor

    async def cenario():
        async with websockets.connect(url, additional_headers={
            "Authorization": f"Bearer {TOKEN}"}, open_timeout=5) as primeiro:
            await asyncio.wait_for(primeiro.recv(), timeout=5)  # o hello
            # o 1.º ainda esta aberto => o 2.º bate na porta
            return await _status_async(url, {"Authorization": f"Bearer {TOKEN}"})

    assert asyncio.run(cenario()) == 409


def test_depois_de_sair_o_mesmo_token_liga_de_novo(servidor):
    """A sessao e libertada: o mesmo token volta a entrar (o registo nao vaza)."""
    url, _ = servidor

    async def cenario():
        async with websockets.connect(url, additional_headers={
            "Authorization": f"Bearer {TOKEN}"}, open_timeout=5) as ws:
            await asyncio.wait_for(ws.recv(), timeout=5)
            await ws.send("ja chega")
            with pytest.raises(ConnectionClosedOK):
                await asyncio.wait_for(ws.recv(), timeout=5)
        # a sessao_closed: o registo tem de estar limpo
        return await _status_async(url, {"Authorization": f"Bearer {TOKEN}"})

    # 101 = o handshake passou (a funcao devolve 101 quando liga)
    assert asyncio.run(cenario()) == 101


def test_o_sse_continua_vivo(servidor):
    """O `/v1/events` (SSE) **sai de circulacao** (ADR-0044 D-1) — mas vive.

    ⇒ ⇒ o endpoint continua a responder: sair de circulacao e nao desaparecer.
    ⚠️ O corpo e **infinito** (o heartbeat) ⇒ le-se so os **headers** (com
    `stream`), senao o `httpx` espera pelo fim do corpo e estoura o timeout.
    """
    _, http = servidor

    import httpx

    with httpx.Client(timeout=5) as c, c.stream("GET", f"{http}/v1/events",
                  headers={"Authorization": f"Bearer {TOKEN}"}) as r:
        assert r.status_code == 200, r.status_code
        assert r.headers["content-type"].startswith("text/event-stream")
