"""A superficie HTTP da Athena — o canal que o celular mediu como vivo.

Por que HTTP e nao SSH nem WebSocket (medido 2026-10-26, ver
`docs/app-foundation/CONTRACT.md`):

- o `ssh` celular -> PC e recusado (`publickey`): o TUI nao teria canal;
- o gateway OpenClaw (hoje **apagado** do repo e do PC, 2026-11-04/09) estava
  doente entao (event loop com p99 de 134 s) e o WS fechava com 1006 por design;
- o HTTPS no tailnet ja funciona: `/knowledge` respondeu **200 em 92 ms** do
  aparelho.

O envelope e unico (o do CONTRACT §3), o token e **bearer**, lido de arquivo
(nunca do codigo, nunca do git), e **tudo degrada em vez de quebrar**: se o
indice sumir, a resposta sai `ok:false` com `degraded:["indice"]` — nunca
resultado inventado.

**Spec:** docs/specs/SPEC-03-retrieve.md (o motor) · `docs/app-foundation/CONTRACT.md`
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, StreamingResponse

from . import pipeline
from .core import paths

# ⚠️ **O remendo do `PYTHONPATH` saiu daqui** (medido 2026-11-04): o cliente
# do modelo passou para dentro do pacote (`athena.llm`) ⇒ a superficie HTTP
# nao importa **nada** do escopo do canal ⇒ o patch era **morto** e, no
# artefacto, apontava para `site-packages/telegram/src` (inexistente).
# A dependencia que resta (`athena.channel` -> `telegram_channel.*`) e a
# **superficie Telegram**, e resolve-se no lado do **canal** (que carrega as
# apps) — a direcao certa: o transporte chama o produto.

#: onde o token vive (fora do git)
TOKEN_FILE_ENV = "ATHENA_SERVICE_TOKEN_FILE"
TOKEN_ENV = "ATHENA_SERVICE_TOKEN"
DEFAULT_TOKEN_FILE = "athena/config/logs/service-token"

STARTED_AT = time.time()
_LOCK = threading.Lock()
_LAST: dict[str, Any] = {"question": None, "asked_at": None, "sources": [], "degraded": []}


def token_path() -> Path:
    raw = os.environ.get(TOKEN_FILE_ENV)
    if raw:
        return Path(raw)
    return paths.repo_root().parents[0] / DEFAULT_TOKEN_FILE


def load_token() -> str:
    """Le o bearer. Se o arquivo nao existe, **cria** um (o servico nao sobe
    com segredo embutido — e nunca imprime o valor)."""
    inline = os.environ.get(TOKEN_ENV)
    if inline:
        return inline.strip()
    path = token_path()
    if path.exists():
        value = path.read_text(encoding="utf-8").strip()
        if value:
            return value
    path.parent.mkdir(parents=True, exist_ok=True)
    value = secrets.token_urlsafe(32)
    path.write_text(value, encoding="utf-8")
    return value


def _envelope(ok: bool, data: Any = None, error: str | None = None,
              degraded: list[str] | None = None, started: float | None = None) -> dict[str, Any]:
    ms = round((time.perf_counter() - started) * 1000, 2) if started else None
    return {"ok": ok, "data": data, "error": error, "ms": ms, "degraded": degraded or []}


def _pedido(texto: str) -> str | None:
    """O pedido do cliente (`ws.v2`): `{"type":"ask","question":"..."}`.

    Devolve a **pergunta**, ou `None` quando a mensagem **nao** e um pedido
    (o dia zero: o cliente fala e o servidor fecha limpo).

    ⚠️ Um pedido **nao** e um frame: o frame e sempre servidor->cliente e o
    payload e sempre o envelope (`ws-protocol.schema.json`, `#/$defs/request`).
    """
    if not texto:
        return None
    try:
        bruto = json.loads(texto)
    except (TypeError, ValueError):
        return None
    if not isinstance(bruto, dict) or bruto.get("type") != "ask":
        return None
    pergunta = str(bruto.get("question") or "").strip()
    return pergunta or None


def create_app() -> FastAPI:
    app = FastAPI(title="athena", version="0.1.0", docs_url=None, redoc_url=None)
    token = load_token()

    def _auth(authorization: str | None) -> None:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="bearer ausente")
        if not secrets.compare_digest(authorization[7:].strip(), token):
            raise HTTPException(status_code=401, detail="bearer invalido")

    #: as sessoes WS activas: token -> sessao (D-4: **um token, uma sessao**).
    #: Vive no `create_app()` (nao no modulo) ⇒ cada app comeca limpo.
    sessoes: dict[str, int] = {}

    async def _nega(websocket: WebSocket, status: int, erro: str) -> None:
        """Recusa o **handshake** com o status HTTP verdadeiro (401 / 409).

        A via do Starlette 1.6 e a `send_denial_response`: responde **antes**
        do upgrade ⇒ o cliente ve `HTTP 401` (e o `websocat` ve "HTTP 401").
        Um `close()` daria 403 e perderia o sentido do codigo.
        """
        await websocket.send_denial_response(
            JSONResponse(_envelope(False, error=erro), status_code=status)
        )

    @app.get("/health")
    def health() -> JSONResponse:
        """Vivo? E o que esta degradado. **200 mesmo degradado** — quem decide
        e o corpo (o probe do site le `degraded`)."""
        index = paths.index_path()
        degraded: list[str] = []
        if not index.exists():
            degraded.append("indice")
        body = _envelope(
            ok=not degraded,
            data={
                "service": "athena",
                "uptime_s": round(time.time() - STARTED_AT, 1),
                "index": str(index) if index.exists() else None,
                "mcp": paths.mcp_url(),
            },
            degraded=degraded,
        )
        return JSONResponse(body, status_code=200)

    @app.post("/v1/ask")
    async def ask(request: Request, authorization: str | None = Header(default=None)) -> JSONResponse:
        _auth(authorization)
        started = time.perf_counter()
        try:
            payload = await request.json()
        except Exception:
            return JSONResponse(_envelope(False, error="corpo nao e JSON"), status_code=400)
        question = (payload or {}).get("question") or ""
        if not question.strip():
            return JSONResponse(_envelope(False, error="falta 'question'"), status_code=400)

        # A MESMA pipeline das duas superficies (ADR-0039 D1). O HTTP
        # **adapta o formato**: o `data` do envelope e uma projecao do turno.
        out = pipeline.run(question)
        with _LOCK:
            _LAST.update(question=question, asked_at=time.time(), sources=out.sources,
                         degraded=out.turn.degraded)
        body = _envelope(
            ok=bool(out.answer.passages),
            data=out.as_envelope_data(),
            degraded=out.turn.degraded,
            started=started,
        )
        return JSONResponse(body, status_code=200)

    @app.get("/v1/status")
    def status(authorization: str | None = Header(default=None)) -> JSONResponse:
        _auth(authorization)
        with _LOCK:
            last = dict(_LAST)
        return JSONResponse(_envelope(True, data={
            "state": "idle",
            "uptime_s": round(time.time() - STARTED_AT, 1),
            "last_question": last["question"],
            "last_asked_at": last["asked_at"],
            "degraded": last["degraded"],
        }))

    @app.get("/v1/sources")
    def sources(authorization: str | None = Header(default=None)) -> JSONResponse:
        _auth(authorization)
        with _LOCK:
            last = dict(_LAST)
        return JSONResponse(_envelope(True, data={
            "question": last["question"],
            "sources": last["sources"],
        }))

    @app.get("/v1/events")
    def events(authorization: str | None = Header(default=None)) -> StreamingResponse:
        """SSE minimo: heartbeat + o estado do ultimo turno.

        A Athena nao emite progresso por chunk (a busca e de ~1 ms); o que o
        TUI precisa e saber que o servico esta vivo e o que foi servido por
        ultimo. Por isso isso e um heartbeat, nao um event bus.
        """
        _auth(authorization)

        def _gen():
            while True:
                with _LOCK:
                    last = dict(_LAST)
                payload = {
                    "state": "idle",
                    "last_question": last["question"],
                    "degraded": last["degraded"],
                }
                yield f"event: status\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
                time.sleep(15)

        return StreamingResponse(_gen(), media_type="text/event-stream")

    @app.websocket("/v1/ws")
    async def ws(websocket: WebSocket) -> None:
        """A sessao WS da Athena — o handshake, o **pedido** e a resposta em
        frames (ADR-0044 D-1 · D-4 · `ws.v2`).

        O frame e `{type, payload}` (o `CONTRACT.md` C2) e o payload e o
        **envelope** canonico ⇒ o WS **transporta** o envelope, nunca o
        redefine. E o `protocol` e **o mesmo** que o do Hefesto (`ws.v2`): o
        que difere entre os dois produtos e o `service`, nao o protocolo.

        ⚠️ **2026-11-10 (decisao do dono):** o `protocol` sobe de `ws.v1` para
        `ws.v2` e o vocabulario emitido ganha `progress` e `answer` — o
        cliente passa a **pedir** (`{"type":"ask","question":"..."}`) e o
        produto responde: `progress` (esta a recuperar/sintetizar) e depois
        `answer` (a mesma projecao que o `/v1/ask` entrega). O `ws.v1` so
        tinha o `hello` ⇒ ⇒ um frame de progresso era uma alteracao do schema
        ⇒ ⇒ o gate de drift reprovava ⇒ ⇒ o passo 7 do desenho ficava
        bloqueado.

        ⚠️ O `/v1/events` (SSE) **fica**: sai de circulacao (ADR-0044 D-1),
        mas o endpoint vive (compatibilidade).
        """
        started = time.perf_counter()
        auth = websocket.headers.get("authorization")
        if not auth or not auth.startswith("Bearer "):
            await _nega(websocket, 401, "bearer ausente")
            return
        if not secrets.compare_digest(auth[7:].strip(), token):
            await _nega(websocket, 401, "bearer invalido")
            return
        # D-4: um token => uma sessao WS activa. O 2.º cliente do mesmo token
        # e recusado (409) em vez de esperar: o canal e de um so.
        if token in sessoes:
            await _nega(websocket, 409, "ja existe uma sessao WS para este token")
            return
        sessoes[token] = id(websocket)
        try:
            await websocket.accept()
            await websocket.send_json({
                "type": "hello",
                "payload": _envelope(True, data={
                    "service": "athena",
                    "protocol": "ws.v2",
                    "uptime_s": round(time.time() - STARTED_AT, 1),
                }),
            })
            # O `ws.v2` (decisao do dono, 2026-11-10): o cliente **PEDE** e o
            # produto responde em frames — `progress` ANTES da resposta e
            # `answer` no fim. O fecho limpo (1000) mantem-se: um pedido, uma
            # resposta, uma sessao.
            #
            # ⚠️ Aqui o `progress` **vale**: o LLM demora 12-25 s (medido
            # 2026-11-10) ⇒ ⇒ sem o frame de progresso o cliente ficava 25 s
            # a olhar para um socket mudo ⇒ ⇒ e a mutacao que prova o
            # transporte: o `progress` sai **antes** da resposta.
            while True:
                msg = await websocket.receive()
                if msg["type"] == "websocket.disconnect":
                    break
                texto = msg.get("text")
                if texto is None and msg.get("bytes") is not None:
                    texto = msg["bytes"].decode("utf-8", "replace")
                pergunta = _pedido(texto or "")
                if pergunta is None:
                    # Uma fala que NAO e pedido: o dia zero — fecha limpo.
                    await websocket.close(code=1000)
                    break
                await websocket.send_json({
                    "type": "progress",
                    "payload": _envelope(True, data={
                        "stage": "a recuperar e a sintetizar",
                        "question": pergunta,
                    }),
                })
                # ⚠️ A MESMA pipeline do `/v1/ask` (ADR-0039 D1) — mas numa
                # **thread**: a pipeline e bloqueante (o LLM), e bloquear o
                # event loop mataria a sessao WS (e com ela o frame de
                # progresso que acabamos de mandar).
                out = await asyncio.to_thread(pipeline.run, pergunta)
                with _LOCK:
                    _LAST.update(question=pergunta, asked_at=time.time(), sources=out.sources,
                                 degraded=out.turn.degraded)
                await websocket.send_json({
                    "type": "answer",
                    "payload": _envelope(
                        bool(out.answer.passages),
                        data=out.as_envelope_data(),
                        degraded=out.turn.degraded,
                        started=started,
                    ),
                })
                await websocket.close(code=1000)
                break
        except WebSocketDisconnect:
            pass
        finally:
            sessoes.pop(token, None)

    return app
