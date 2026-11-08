"""Resolucao de caminhos — nunca dependente do cwd.

O vault vive num disco externo (`G:`) e o indice e derivado. Estes caminhos
sao configuraveis por env porque o vault muda de letra entre maquinas.

⚠️ **Dois modos, uma resolucao** (medido 2026-11-04):

| modo | onde corre | onde vivem os recursos |
|---|---|---|
| **fonte** | a arvore do repo | ao lado do codigo (`athena/contracts/`, `athena/retrieval/`) |
| **artefacto** | o **wheel** instalado | **dentro** do pacote (`athena/contracts/`, `athena/retrieval/`) |

⇒ `_asset()` resolve **a fonte primeiro, o pacote depois** — e sem isto o
wheel nao levava o contrato nem o motor ⇒ **nenhum turno era gravado** (o
`validate_turn_instance` devolvia *"arquivo ausente"*) ⇒ o artefacto era
incapaz de fazer o que a arvore faz.

⚠️ E o **estado** (o journal, a policy, o feedback, o indice) tem de ser
**gravavel** ⇒ em modo artefacto o `site-packages` nao serve ⇒ a env
`ATHENA_STATE_DIR` diz onde ele vive.

⚠️ **A resolucao nao pode depender da profundidade da arvore** (medido
2026-11-04): a arvore tem `src/athena/core/paths.py` e o wheel tem
`athena/core/paths.py` ⇒ o mesmo `parents[n]` aponta para coisas
diferentes nos dois ⇒ o artefacto resolvia o contrato para fora do
pacote ⇒ `validate_all()` devolvia `[False, False, False]`.
⇒ **o pacote e `parents[1]` nos dois** (o `athena`), e o **escopo** so
existe na arvore (detetado pelo `src/`).
"""

from __future__ import annotations

import os
from pathlib import Path

#: o pacote — o `athena` da arvore E o `athena` do wheel (mesmo nome, mesma forma)
_PKG = Path(__file__).resolve().parents[1]

#: a raiz do escopo (`<repo>/athena/`) — so existe no modo fonte.
#: O wheel nao tem escopo: e `site-packages/athena/`.
_SCOPE: Path | None = _PKG.parents[1] if _PKG.parent.name == "src" else None

#: a raiz do vault (configuravel: a letra muda entre maquinas)
VAULT_ENV = "ATHENA_VAULT_ROOT"
DEFAULT_VAULT_ROOT = Path(r"G:\Other computers\My Laptop\notas_estudo")

#: endpoint MCP local (loopback); a rota publica vai por tailscale serve
MCP_ENV = "ATHENA_MCP_URL"
DEFAULT_MCP_URL = "http://127.0.0.1:27201/mcp"

#: porta pinada do headless — o watchdog DEVE relancar nesta porta
MCP_PORT_ENV = "ATHENA_MCP_PORT"
DEFAULT_MCP_PORT = 27201

#: onde vive o **estado** gravavel (o journal, a policy, o feedback, o indice)
STATE_ENV = "ATHENA_STATE_DIR"

#: onde vive o **indice** derivado (o override wins; depois a fonte; depois o estado)
INDEX_ENV = "ATHENA_INDEX_PATH"


def _asset(rel: str) -> Path:
    """Um recurso **versionado**: a fonte primeiro, o pacote depois.

    Em modo fonte o recurso vive ao lado do codigo; em modo artefacto vive
    **dentro** do pacote (o `pyproject.toml` empacota-os com `force-include`).
    ⇒ o wheel e a arvore passam a ter a **mesma forma**.
    """
    if _SCOPE is not None:
        fonte = _SCOPE / rel
        if fonte.exists():
            return fonte
    empacotado = _PKG / rel
    if empacotado.exists():
        return empacotado
    return (_SCOPE / rel) if _SCOPE is not None else (_PKG / rel)


def state_dir() -> Path:
    """O estado gravavel.

    A env `ATHENA_STATE_DIR` manda. Sem ela: o escopo (arvore) ou a pasta
    do utilizador (artefacto) — **nunca** o `site-packages`, que nao e
    gravavel.
    """
    raw = os.environ.get(STATE_ENV)
    if raw:
        return Path(raw)
    if _SCOPE is not None:
        return _SCOPE / "memory"
    return Path.home() / ".athena"


def repo_root() -> Path:
    """A raiz do escopo — no modo artefacto, a raiz do pacote."""
    return _SCOPE if _SCOPE is not None else _PKG


def contracts_dir() -> Path:
    return _asset("contracts")


def config_dir() -> Path:
    """A configuracao **gravavel** (o feedback derivado, os logs dos experimentos)."""
    raw = os.environ.get(STATE_ENV)
    if raw:
        return Path(raw) / "config"
    if _SCOPE is not None:
        return _SCOPE / "config"
    return state_dir() / "config"


def motor_path() -> Path:
    """O motor de retrieval promovido do upstream (W2) — **um ficheiro**.

    ⚠️ **Nao e um directorio** (medido 2026-11-04): `athena/retrieval/` tem
    **5** ficheiros e o `index.sqlite` (112 MB) na arvore, e **1** no wheel
    ⇒ um resolver de directorio daria ao artefacto uma forma diferente da
    arvore (o mesmo desalinhamento, outra vez). O runtime le **so** o motor.
    """
    return _asset("retrieval/vaultsearch.py")


def memory_dir() -> Path:
    """Camadas de memoria M1..M4 (fora do git)."""
    return state_dir()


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
    raw = os.environ.get(INDEX_ENV)
    if raw:
        return Path(raw)
    if _SCOPE is not None:
        fonte = _SCOPE / "retrieval" / "index.sqlite"
        if fonte.exists():
            return fonte
    return state_dir() / "index.sqlite"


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


def eval_cases_path() -> Path:
    """O conjunto dourado (FASE 2) — versionado no git."""
    return _asset("eval/cases.jsonl")


def experiments_path() -> Path:
    """O ledger de experimentos (FASE 2) — fora do git."""
    return config_dir() / "logs" / "experiments.jsonl"
