"""Enumera as tools reais do MCP do vault via JSON-RPC `tools/list`.

2026-10-26 — a lista de F-037 (28 read + 23 write = 51) tem uma tool que
sobra quando `tool_catalog` aparece nas duas. A fonte autoritativa e o
servidor, nao a tabela.

Uso: python scripts/list_mcp_tools.py
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from athena.core import doctor, mcp, paths  # noqa: E402

TOKEN_ENV_NAMES = ("ATHENA_MCP_TOKEN", "KNOWLEDGE_MCP_TOKEN", "MCP_BEARER_TOKEN")


def token() -> str | None:
    """Usa o loader canonico do doctor (env -> arquivo -> state.json do silo)."""
    return doctor.load_mcp_token()


def rpc(method: str, params: dict, url: str, tok: str | None, timeout: int = 20) -> dict:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    # MCP pode responder em JSON puro ou em SSE (data: {...})
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("data:"):
            line = line[5:].strip()
        if line.startswith("{"):
            return json.loads(line)
    return {"_raw": raw[:400]}


def main() -> int:
    url = paths.mcp_url()
    tok = token()
    print(f"endpoint: {url}")
    print(f"token:    {'presente' if tok else 'AUSENTE'}")

    probe = mcp.probe_mcp(url, token=tok, timeout=10)
    print(f"plano de dados: {probe.verdict} :: {probe.detail}")
    if not probe.ok:
        print("\nO canal MCP nao responde — a lista de tools nao pode ser enumerada.")
        return 1

    try:
        resp = rpc("tools/list", {}, url, tok)
    except urllib.error.HTTPError as exc:
        print(f"tools/list -> HTTP {exc.code}")
        return 1
    except Exception as exc:  # noqa: BLE001
        print(f"tools/list -> {type(exc).__name__}: {exc}")
        return 1

    tools = resp.get("result", {}).get("tools", [])
    print(f"\ntools: {len(tools)}\n")
    for t in sorted(tools, key=lambda x: x.get("name", "")):
        name = t.get("name", "?")
        desc = (t.get("description") or "").replace("\n", " ")[:80]
        print(f"  {name:34} {desc}")

    names = sorted(t.get("name", "") for t in tools)
    out = Path(__file__).resolve().parents[1] / "contracts" / "mcp-tools.snapshot.json"
    out.write_text(
        json.dumps(
            {
                "_date": "2026-10-26",
                "_source": f"tools/list ao vivo em {url}",
                "_count": len(names),
                "tools": names,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\nsnapshot gravado em {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
