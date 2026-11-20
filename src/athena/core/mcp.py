"""Probe do MCP do vault — medindo o PLANO DE DADOS, nao a superficie.

Por que este modulo existe (contrato C-2 do guarda-chuva):

- `netstat LISTENING` nao prova que o MCP responde.
- `tailscale ping` verde nao prova que a rota `/knowledge` existe.
- `GET /mcp` devolvendo **405** e sinal de VIDA (o endpoint e POST), nao de erro.
- `401` significa token errado — o servico esta de pe.
- `502` significa **rota stale**: o headless foi relancado noutra porta e a
  rota do `tailscale serve` nao acompanhou. O servidor esta vivo no PC.

O probe faz um POST JSON-RPC `initialize` e classifica a resposta.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

#: JSON-RPC `initialize` minimo, suficiente para provar o canal
INITIALIZE_BODY = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "athena-doctor", "version": "0.1.0"},
    },
}

#: vereditos possiveis
ALIVE = "alive"
TOKEN = "token-errado"
STALE_ROUTE = "rota-stale"
DOWN = "caido"
WRONG_METHOD = "metodo-errado"
UNKNOWN = "desconhecido"


@dataclass(frozen=True)
class McpProbe:
    """Veredito do probe MCP."""

    verdict: str
    detail: str
    http_status: int | None = None

    @property
    def ok(self) -> bool:
        """O canal responde? (o token errado ainda e' um canal vivo)"""
        return self.verdict in {ALIVE, TOKEN, WRONG_METHOD}

    @property
    def usable(self) -> bool:
        """O canal responde E esta autenticado?"""
        return self.verdict == ALIVE


def probe_mcp(url: str, token: str | None = None, timeout: int = 10) -> McpProbe:
    """POST `initialize` no MCP e classifica a resposta."""
    data = json.dumps(INITIALIZE_BODY).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(4096).decode("utf-8", errors="replace")
            return McpProbe(ALIVE, f"HTTP {resp.status} · {body[:120]}", resp.status)
    except urllib.error.HTTPError as exc:
        status = exc.code
        if status in (401, 403):
            return McpProbe(TOKEN, f"HTTP {status} — servico de pe, token recusado", status)
        if status == 405:
            return McpProbe(
                WRONG_METHOD, "HTTP 405 — sinal de vida (o endpoint e POST, nao GET)", status
            )
        if status == 502:
            return McpProbe(
                STALE_ROUTE,
                "HTTP 502 — rota stale: headless relancado noutra porta, tailscale serve nao acompanhou",
                status,
            )
        return McpProbe(UNKNOWN, f"HTTP {status}", status)
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        return McpProbe(DOWN, f"sem resposta: {reason}")
    except TimeoutError:
        return McpProbe(DOWN, f"timeout apos {timeout}s")
    except OSError as exc:
        return McpProbe(DOWN, f"erro de socket: {type(exc).__name__}: {exc}")
