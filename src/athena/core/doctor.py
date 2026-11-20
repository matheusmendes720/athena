"""Doctor da Athena — o que esta de pe, medindo o plano de dados.

O teach distinctivo aqui: o probe do MCP faz um **POST JSON-RPC `initialize`**
e classifica a resposta. Ele distingue quatro situacoes que um `netstat`
confunde:

- **alive**          -> HTTP 200
- **token-errado**   -> HTTP 401 (o servico esta de pe; o token nao vale)
- **metodo-errado**  -> HTTP 405 (sinal de vida: o endpoint e POST, nao GET)
- **rota-stale**     -> HTTP 502 (o headless foi relancado noutra porta e a
                         rota do `tailscale serve` nao acompanhou)
- **caido**          -> sem resposta

Uma so suporacao da casa (medida em 2026-10-24, 08:00): `tailscale ping`
verde com o tunel caido. Check de superficie nao mede nada.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from . import contracts, mcp, paths

ERROR = "error"
WARN = "warn"
INFO = "info"

SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv", "venv"})
BINARY_SUFFIXES = frozenset(
    {".sqlite", ".sqlite3", ".db", ".png", ".jpg", ".zip", ".gz", ".exe", ".dll", ".so", ".pdf"}
)

#: env vars onde o bearer do MCP pode estar
TOKEN_ENV_NAMES = ("ATHENA_MCP_TOKEN", "KNOWLEDGE_MCP_TOKEN", "MCP_BEARER_TOKEN")

#: onde o silo de conhecimento guarda o bearer (mcpTransport.bearerToken)
STATE_JSON_CANDIDATES = (
    Path(r"C:\Users\mathe\code_space\moblie_harness\knowledge\logs\state.json"),
    Path(r"C:\Users\mathe\code_space\moblie_harness\knowledge\state.json"),
)


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str
    severity: str = ERROR

    @property
    def blocking(self) -> bool:
        return not self.ok and self.severity == ERROR

    def render(self) -> str:
        marca = {"error": "ERRO", "warn": "AVISO", "info": "INFO"}.get(self.severity, "?")
        sinal = "ok " if self.ok else "FALHA"
        return f"  [{sinal:5}] {marca:5} {self.name:26} {self.detail}"


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)

    def add(self, check: Check) -> Check:
        self.checks.append(check)
        return check

    @property
    def blocking(self) -> list[Check]:
        return [c for c in self.checks if c.blocking]

    @property
    def ok(self) -> bool:
        return not self.blocking

    def render(self) -> str:
        linhas = [c.render() for c in self.checks]
        erros = len(self.blocking)
        avisos = sum(1 for c in self.checks if not self.ok and c.severity == WARN)
        if erros:
            linhas.append(f"  -> {erros} bloqueio(s), {avisos} aviso(s). O produto NAO sobe assim.")
        else:
            linhas.append(f"  -> sem bloqueios ({avisos} aviso(s)).")
        return "\n".join(linhas)


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def check_python() -> Check:
    v = sys.version_info
    ok = (v.major, v.minor) >= (3, 11)
    return Check("python", ok, f"{v.major}.{v.minor}.{v.micro} (exige >= 3.11)")


def check_deps() -> list[Check]:
    import importlib.util

    out: list[Check] = []
    for mod, sev in (
        ("jsonschema", ERROR),
        ("numpy", ERROR),
        ("httpx", WARN),
        ("rapidfuzz", WARN),
        ("aiogram", ERROR),
    ):
        try:
            found = importlib.util.find_spec(mod) is not None
        except (ImportError, ValueError):
            found = False
        out.append(Check(f"deps.{mod}", found, "instalado" if found else "AUSENTE", sev))
    return out


def check_contracts() -> list[Check]:
    out: list[Check] = []
    for res in contracts.validate_all():
        nome = res.target.stem.replace(".schema", "")
        out.append(
            Check(
                f"contract.{nome}",
                res.ok,
                "ok" if res.ok else "; ".join(res.errors[:3]),
                ERROR,
            )
        )
    return out


def check_vault() -> Check:
    """O vault existe e tem notas? (o indice e derivado; o vault e a fonte)"""
    root = paths.vault_root()
    if not root.exists():
        return Check(
            "vault.root",
            False,
            f"nao encontrado: {root} (ajuste {paths.VAULT_ENV})",
            ERROR,
        )
    if not root.is_dir():
        return Check("vault.root", False, f"nao e diretorio: {root}", ERROR)
    try:
        n = sum(1 for _ in root.rglob("*.md"))
    except OSError as exc:
        return Check("vault.root", False, f"erro ao listar: {exc}", ERROR)
    return Check("vault.root", True, f"{root} · {n} arquivos .md")


def check_motor() -> Check:
    """O motor de retrieval promovido (W2)."""
    motor = paths.retrieval_dir() / "vaultsearch.py"
    if not motor.exists():
        return Check(
            "retrieval.motor",
            True,
            f"ausente ({motor.name}) — a W2 promove vault-search-design/ aqui",
            WARN,
        )
    return Check("retrieval.motor", True, f"presente: {motor}")


def check_index() -> Check:
    """O indice e derivado: a ausencia e normal, nao e erro."""
    idx = paths.index_path()
    if not idx.exists():
        return Check(
            "retrieval.index",
            True,
            "ausente (derivado, fora do git) — reconstrua com retrieval/vaultsearch.py --build",
            WARN,
        )
    size_mb = idx.stat().st_size / (1024 * 1024)
    return Check("retrieval.index", True, f"presente · {size_mb:.1f} MiB")


def check_memory_dir() -> Check:
    d = paths.memory_dir()
    try:
        d.mkdir(parents=True, exist_ok=True)
        probe = d / ".write-probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        return Check("memory.writable", False, f"memory/ nao e gravavel: {exc}", ERROR)
    return Check("memory.writable", True, f"{d} gravavel")


def load_mcp_token() -> str | None:
    """O bearer do MCP: env primeiro, depois o `state.json` do silo.

    O valor NUNCA e impresso nem logado. A origem canonica e
    `knowledge/logs/state.json` -> `mcpTransport.bearerToken`; o
    `livePort` de la (27201) e a porta que a Athena pinou.
    """
    for name in TOKEN_ENV_NAMES:
        val = os.environ.get(name)
        if val:
            return val.strip()
    token_file = os.environ.get("ATHENA_MCP_TOKEN_FILE")
    if token_file:
        p = Path(token_file)
        if p.is_file():
            val = p.read_text(encoding="utf-8").strip()
            if val:
                return val
    # origem canonica do silo de conhecimento
    for state in STATE_JSON_CANDIDATES:
        if not state.is_file():
            continue
        try:
            data = json.loads(state.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        transport = data.get("mcpTransport")
        if isinstance(transport, dict):
            tok = transport.get("bearerToken")
            if isinstance(tok, str) and tok.strip():
                return tok.strip()
    return None


def check_mcp() -> Check:
    """O PLANO DE DADOS do MCP: POST initialize, com classificacao."""
    url = paths.mcp_url()
    token = load_mcp_token()
    res = mcp.probe_mcp(url, token=token, timeout=10)
    if res.verdict == mcp.ALIVE:
        return Check("mcp.plano_dados", True, f"{url} -> {res.detail}")
    if res.verdict == mcp.TOKEN:
        return Check(
            "mcp.plano_dados",
            True,
            f"{url} -> {res.detail} (canal VIVO; falta token: {TOKEN_ENV_NAMES[0]})",
            WARN,
        )
    if res.verdict == mcp.WRONG_METHOD:
        return Check("mcp.plano_dados", True, f"{url} -> {res.detail}", WARN)
    if res.verdict == mcp.STALE_ROUTE:
        return Check(
            "mcp.plano_dados",
            False,
            f"{url} -> {res.detail} — repin a porta e reaplica a rota do tailscale serve",
            ERROR,
        )
    return Check("mcp.plano_dados", False, f"{url} -> {res.detail}", ERROR)


def check_secret_leak(token: str | None) -> Check:
    """Executa o contrato C-5: o valor do token nao pode estar em arquivo do repo."""
    if not token:
        return Check("secret.leak", True, "sem token para varrer", INFO)
    root = paths.repo_root()
    hits: list[str] = []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix.lower() in BINARY_SUFFIXES:
            continue
        try:
            if token in p.read_text(encoding="utf-8", errors="ignore"):
                hits.append(p.relative_to(root).as_posix())
        except OSError:
            continue
    if hits:
        return Check(
            "secret.leak",
            False,
            f"TOKEN ENCONTRADO EM {len(hits)} arquivo(s): {', '.join(hits[:5])}",
            ERROR,
        )
    return Check("secret.leak", True, "token nao aparece em nenhum arquivo do repo", INFO)


# ---------------------------------------------------------------------------
# Orquestracao
# ---------------------------------------------------------------------------


def run_doctor() -> Report:
    """Executa todos os checks e devolve o relatorio."""
    rep = Report()
    rep.add(check_python())
    for c in check_deps():
        rep.add(c)
    for c in check_contracts():
        rep.add(c)
    rep.add(check_vault())
    rep.add(check_motor())
    rep.add(check_index())
    rep.add(check_memory_dir())
    rep.add(check_mcp())
    rep.add(check_secret_leak(load_mcp_token()))
    return rep
