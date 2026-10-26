"""A superficie HTTP da Athena — o canal que o celular mediu como vivo.

Por que HTTP e nao SSH nem WebSocket (medido 2026-10-26, ver
`docs/app-foundation/CONTRACT.md`):

- o `ssh` celular -> PC e recusado (`publickey`): o TUI nao teria canal;
- o gateway OpenClaw esta doente (event loop com p99 de 134 s) e o WS fecha
  com 1006 por design (sem auth);
- o HTTPS no tailnet ja funciona: `/knowledge` respondeu **200 em 92 ms** do
  aparelho.

O envelope e unico (o do CONTRACT §3), o token e **bearer**, lido de arquivo
(nunca do codigo, nunca do git), e **tudo degrada em vez de quebrar**: se o
indice sumir, a resposta sai `ok:false` com `degraded:["indice"]` — nunca
resultado inventado.

**Spec:** docs/specs/SPEC-03-retrieve.md (o motor) · `docs/app-foundation/CONTRACT.md`
"""

from __future__ import annotations

import json
import os
import secrets
import sys
import threading
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse

from .answer import answer as synthesize
from .answer import passages as to_passages
from .core import paths
from .planner import plan_for
from .retrieve import retrieve

#: o cliente do modelo mora no escopo do canal (mesma credencial, mesmo cliente)
_TELEGRAM_SRC = Path(__file__).resolve().parents[3] / "telegram" / "src"
if str(_TELEGRAM_SRC) not in sys.path:
    sys.path.insert(0, str(_TELEGRAM_SRC))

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


def create_app() -> FastAPI:
    app = FastAPI(title="athena", version="0.1.0", docs_url=None, redoc_url=None)
    token = load_token()

    def _auth(authorization: str | None) -> None:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail="bearer ausente")
        if not secrets.compare_digest(authorization[7:].strip(), token):
            raise HTTPException(status_code=401, detail="bearer invalido")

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

        plan = plan_for(question, {})
        res = retrieve(question, plan)
        sources = [{"note": c.note, "fused": c.fused, "snippet": c.snippet} for c in res.candidates]
        # a MESMA sintese (e o MESMO grounding) do Telegram — `athena.answer`
        psg = to_passages(res.candidates)
        synth = synthesize(question, psg, degraded=res.degraded)
        with _LOCK:
            _LAST.update(question=question, asked_at=time.time(), sources=sources,
                         degraded=synth.degraded)
        body = _envelope(
            ok=bool(res.candidates),
            data={
                "question": question,
                "answer": synth.text,
                "grounded": synth.grounded,
                "cited": synth.cited,
                "passages": [p.as_dict() for p in psg],
                "candidates": sources,
                "arms_used": list(res.arms_used),
                "notes_reached": res.notes_reached,
            },
            degraded=synth.degraded,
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

    return app
