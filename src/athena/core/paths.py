"""Resolucao de caminhos — nunca dependente do cwd.

O vault vive num disco externo (`G:`) e o indice e derivado. Estes caminhos
sao configuraveis por env porque o vault muda de letra entre maquinas.
"""

from __future__ import annotations

import os
from pathlib import Path

# src/athena/core/paths.py -> core -> athena -> src -> ROOT
_ROOT = Path(__file__).resolve().parents[3]

#: raiz do vault (configuravel: a letra muda entre maquinas)
VAULT_ENV = "ATHENA_VAULT_ROOT"
DEFAULT_VAULT_ROOT = Path(r"G:\Other computers\My Laptop\notas_estudo")

#: endpoint MCP local (loopback); a rota publica vai por tailscale serve
MCP_ENV = "ATHENA_MCP_URL"
DEFAULT_MCP_URL = "http://127.0.0.1:27201/mcp"

#: porta pinada do headless — o watchdog DEVE relancar nesta porta
MCP_PORT_ENV = "ATHENA_MCP_PORT"
DEFAULT_MCP_PORT = 27201


def repo_root() -> Path:
    return _ROOT


def src_dir() -> Path:
    return repo_root() / "src"


def contracts_dir() -> Path:
    return repo_root() / "contracts"


def config_dir() -> Path:
    return repo_root() / "config"


def docs_dir() -> Path:
    return repo_root() / "docs"


def specs_dir() -> Path:
    return docs_dir() / "specs"


def adr_dir() -> Path:
    return docs_dir() / "adr"


def ops_dir() -> Path:
    return repo_root() / "ops"


def retrieval_dir() -> Path:
    """Motor de retrieval promovido do upstream (W2)."""
    return repo_root() / "retrieval"


def memory_dir() -> Path:
    """Camadas de memoria M1..M4 (fora do git)."""
    return repo_root() / "memory"


def turn_schema_path() -> Path:
    return contracts_dir() / "turn.schema.json"


def policy_schema_path() -> Path:
    return contracts_dir() / "policy.schema.json"


def tool_allowlist_path() -> Path:
    return contracts_dir() / "tool-allowlist.json"


def vault_root() -> Path:
    """Raiz do vault, com fallback no padrao medido."""
    raw = os.environ.get(VAULT_ENV)
    return Path(raw) if raw else DEFAULT_VAULT_ROOT


def mcp_url() -> str:
    raw = os.environ.get(MCP_ENV)
    return raw if raw else DEFAULT_MCP_URL


def mcp_port() -> int:
    raw = os.environ.get(MCP_PORT_ENV)
    try:
        return int(raw) if raw else DEFAULT_MCP_PORT
    except ValueError:
        return DEFAULT_MCP_PORT


def index_path() -> Path:
    """Indice derivado (fora do git)."""
    return retrieval_dir() / "index.sqlite"


def turns_path() -> Path:
    """M1 — journal append-only."""
    return memory_dir() / "turns.jsonl"


def policy_path() -> Path:
    """M2 — politica de consulta adaptativa."""
    return memory_dir() / "policy.json"


def notes_db_path() -> Path:
    """M3 — memoria de nota."""
    return memory_dir() / "notes.sqlite"


def entities_db_path() -> Path:
    """M4 — memoria de entidade/alias."""
    return memory_dir() / "entities.sqlite"
