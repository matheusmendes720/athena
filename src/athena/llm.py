"""O cerebro por tras da sintese: MiniMax cloud (endpoint Anthropic-compatible).

⚠️ **Esta e uma COPIA** do cliente que vivia no escopo do canal
(`telegram/src/telegram_channel/llm.py`). **Porquê** (medido 2026-11-04):
o nucleo da Athena importava o **transporte** — `answer.py` fazia
`from telegram_channel.llm import chat` ⇒ uma seta que aponta para **cima**
(uma camada de aplicacao depende do canal) e uma dependencia que o
`wheel` **nao leva** ⇒ no artefacto, a resposta saia **vazia** com
`degraded: ["llm"]` (o `ModuleNotFoundError` era engolido pelo `except`).

⇒ A seta fica para baixo: o **produto** traz o seu cliente, e o canal
(que so o usa para o health) continua com o dele.

⚠️ **A consequencia: duas copias.** E a [ADR-0040](../../docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md)
D-5 ja tinha decidido isso — *"o que se herda e o **metodo**, nao o codigo … sao
**copiados como dependencia versionada**, com a versao declarada, e um **gate
prova que a copia nao divergiu"*. ⇒ ⚠️ **o gate de divergencia ainda NAO existe**
(e a D-5 diz que e um script no `mobile-harness`) ⇒ esta copia pode divergir
da do canal sem ninguem dar por isso. **E uma pendencia, nao um esquecimento.**

A credencial vive **fora do repo** (`code_space/_secrets/minimax.env`) e nunca e
impressa — os logs dizem "chamou o modelo" e "voltou em N ms", nunca o texto
da chave.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

#: onde o segredo vive (fora do repo)
SECRETS_FILENAME = "minimax.env"

#: chaves equivalentes no arquivo
KEY_NAMES = ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY", "MINIMAX_API_KEY")
BASE_NAMES = ("ANTHROPIC_BASE_URL", "MINIMAX_API_HOST")

DEFAULT_MODEL = "MiniMax-M2.7-highspeed"
DEFAULT_BASE = "https://api.minimax.io/anthropic"

#: O **provider de embeddings** (decisao do dono, 2026-11-10): a nuvem da
#: MiniMax, `embo-01`, 1536 dimensoes — o mesmo que o `EMBED_MODEL`/`EMBED_DIM`
#: declarados no ficheiro de credenciais. ⚠️ **O endpoint NAO e' o do chat** e
#: **NAO e' OpenAI-compatible**: o corpo e' `{"model", "texts", "type"}` e a
#: resposta traz `vectors` (nao `data`).
EMBED_MODEL = "embo-01"
EMBED_DIM = 1536
DEFAULT_EMBED_BASE = "https://api.minimax.io/v1/embeddings"


class LLMError(RuntimeError):
    """O modelo nao respondeu (ou nao havia credencial)."""


class EmbedError(LLMError):
    """O fornecedor de embeddings nao respondeu — com a **causa** nomeada.

    ⚠️ **Porque isto e' uma classe e nao uma string.** A MiniMax responde
    **HTTP 200 mesmo quando falha**: o erro vem no `base_resp.status_code`.
    ⇒ ⇒ sem um erro estruturado, *"a cota esta a zero"*, *"a chave esta errada"*
    e *"o saldo acabou"* chegam ao leitor como o mesmo HTTP 200 e cada um
    adivinha o resto. ⇒ o `causa` e' o **vocabulario do produto** e o `code` e'
    o numero que o fornecedor devolveu.
    """

    def __init__(self, message: str, *, code: int | None = None, cause: str = "desconhecido") -> None:
        super().__init__(message)
        self.code = code
        self.cause = cause


#: O `status_code` do `base_resp` => a **causa**. ⚠️ **Documentado pela MiniMax**
#: (`1002` = rate limit) e medido nesta conta (2026-11-10: `1002` com a chave
#: valida e a LLM a funcionar ⇒ e' a cota, nao a chave).
CAUSAS_EMBED: dict[int, str] = {
    1002: "cota",  # rate limit (RPM) — a cota esta a zero ou esgotada
    1004: "credencial",  # login falhado
    1008: "saldo",  # saldo insuficiente
    2013: "parametros",  # parametros invalidos
    2049: "credencial",  # API key invalida
    2056: "uso",  # limite de uso esgotado
}


@dataclass(frozen=True)
class LLMResult:
    text: str
    model: str
    ms: float
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass(frozen=True)
class EmbedResult:
    """Os vectores de um lote de textos."""

    vectors: list[list[float]]
    model: str
    dim: int
    ms: float


def _secrets_file() -> Path:
    raw = os.environ.get("TELEGRAM_SECRETS_DIR") or os.environ.get("ATHENA_SECRETS_DIR")
    if raw:
        return Path(raw) / SECRETS_FILENAME
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "code_space":
            return parent / "_secrets" / SECRETS_FILENAME
    return here.parents[3] / "_secrets" / SECRETS_FILENAME


def _read_secrets() -> dict[str, str]:
    out: dict[str, str] = {}
    path = _secrets_file()
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("export "):
            line = line[7:]
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        out[key.strip()] = _clean(value)
    return out


def _clean(value: str) -> str:
    """Tira aspas e o comentario de fim de linha (`valor  # nota`)."""
    value = value.strip()
    # o comentario so conta depois de um espaco (uma chave pode ter '#' dentro)
    for sep in ("  #", " #"):
        idx = value.find(sep)
        if idx > 0:
            value = value[:idx]
    return value.strip().strip('"').strip("'")


def _plausible(value: str) -> bool:
    """Uma credencial plausivel: longa o bastante para ser uma chave.

    O ambiente da maquina tem `ANTHROPIC_AUTH_TOKEN` preenchido com o resto
    de um comentario de shell (`VAR=  # nota` -> a variavel fica com "ascii").
    Um valor curto e lixo: melhor pegar o arquivo do que enviar lixo.
    """
    return len(value.strip()) >= 20


def load_credentials() -> tuple[str, str]:
    """(api_key, base_url). Erro explicito se nao houver — sem valor default."""
    file_secrets = _read_secrets()
    key = ""
    for name in KEY_NAMES:
        value = _clean(os.environ.get(name) or "")
        if not _plausible(value):
            value = _clean(file_secrets.get(name) or "")
        if value:
            key = value
            break
    if not key:
        raise LLMError(
            f"faltou a credencial MiniMax (env {KEY_NAMES[0]} ou "
            f"{_secrets_file()}) — a Athena responde sem sintese"
        )
    base = ""
    for name in BASE_NAMES:
        value = _clean(os.environ.get(name) or "")
        if not value.startswith("http"):
            value = _clean(file_secrets.get(name) or "")
        if value:
            base = value.rstrip("/")
            break
    if not base:
        base = DEFAULT_BASE
    if not base.endswith("/anthropic") and "api.minimax" in base:
        base = base + "/anthropic"
    return key, base


def available() -> bool:
    try:
        load_credentials()
        return True
    except LLMError:
        return False


def chat(prompt: str, system: str | None = None, model: str = DEFAULT_MODEL,
         max_tokens: int = 1200, timeout: float = 120.0) -> LLMResult:
    """Uma chamada ao chat. Levanta `LLMError` se der errado."""
    key, base = load_credentials()
    headers = {
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    if system:
        body["system"] = system

    started = time.perf_counter()
    try:
        response = httpx.post(f"{base}/v1/messages", headers=headers, json=body, timeout=timeout)
    except httpx.HTTPError as exc:
        raise LLMError(f"chamada ao modelo falhou: {type(exc).__name__}") from exc
    ms = (time.perf_counter() - started) * 1000

    if response.status_code != 200:
        raise LLMError(f"o modelo respondeu HTTP {response.status_code}")
    try:
        data = response.json()
    except ValueError as exc:
        raise LLMError("resposta do modelo nao era JSON") from exc

    text = "\n".join(
        block.get("text", "")
        for block in data.get("content", [])
        if block.get("type") == "text" and block.get("text")
    ).strip()
    if not text:
        raise LLMError("o modelo devolveu resposta sem texto")
    usage = data.get("usage", {}) or {}
    return LLMResult(
        text=text,
        model=data.get("model", model),
        ms=ms,
        input_tokens=int(usage.get("input_tokens", 0) or 0),
        output_tokens=int(usage.get("output_tokens", 0) or 0),
    )


def load_embed_credentials() -> tuple[str, str]:
    """(api_key, url de embeddings). O endpoint e' **outro** que o do chat."""
    key, _ = load_credentials()
    file_secrets = _read_secrets()
    base = ""
    value = _clean(os.environ.get("EMBED_BASE_URL") or "")
    if not value.startswith("http"):
        value = _clean(file_secrets.get("EMBED_BASE_URL") or "")
    if value:
        base = value
    return key, base or DEFAULT_EMBED_BASE


def embed(texts: list[str], kind: str = "db", model: str = EMBED_MODEL,
          timeout: float = 120.0) -> EmbedResult:
    """Os vectores de um lote de textos — o `embo-01` da MiniMax (1536 dims).

    ⚠️ **O endpoint NAO e' OpenAI-compatible**: o corpo e'
    `{"model", "texts", "type"}` e a resposta traz `vectors` (nao `data`).
    ⚠️ **A MiniMax responde HTTP 200 mesmo quando falha** — o erro vem em
    `base_resp.status_code` (`1002` = rate limit, `1004` = login, `2013` =
    parametros invalidos) ⇒ ⇒ um cliente que so olhe para o HTTP trata o erro
    como sucesso e depois falha em "sem vectores".
    ⚠️ **`kind` distingue indexacao (`db`) de consulta (`query`)**: a MiniMax
    usa espacos vectoriais **diferentes** para os dois ⇒ ⇒ trocar os dois
    piora o recall em vez de o melhorar.

    Levanta `LLMError` se der errado — quem chama degrada, nunca quebra.
    """
    if not texts:
        return EmbedResult(vectors=[], model=model, dim=EMBED_DIM, ms=0.0)
    key, base = load_embed_credentials()
    headers = {
        "Authorization": f"Bearer {key}",
        "content-type": "application/json",
    }
    body: dict[str, Any] = {"model": model, "texts": texts, "type": kind}

    started = time.perf_counter()
    try:
        response = httpx.post(base, headers=headers, json=body, timeout=timeout)
    except httpx.HTTPError as exc:
        raise EmbedError(
            f"embeddings: rede {type(exc).__name__}", cause="rede"
        ) from exc
    ms = (time.perf_counter() - started) * 1000

    if response.status_code != 200:
        raise EmbedError(
            f"embeddings: HTTP {response.status_code} ({response.text[:120]})",
            cause="http",
        )
    try:
        data = response.json()
    except ValueError as exc:
        raise EmbedError("embeddings: resposta do modelo nao era JSON", cause="resposta") from exc

    # ⚠️ O erro vem DENTRO de um 200 — sem esta checagem, o chamador recebe
    # "sem vectores" e perde o motivo real.
    base_resp = data.get("base_resp") or {}
    code = base_resp.get("status_code")
    if code not in (None, 0):
        message = str(base_resp.get("status_msg") or "")
        try:
            code_int = int(code)
        except (TypeError, ValueError):
            code_int = None
        causa = "desconhecido"
        if code_int is not None:
            causa = CAUSAS_EMBED.get(code_int, causa)
        raise EmbedError(
            f"embeddings: base_resp {code} ({causa}) {message[:120]}",
            code=code_int,
            cause=causa,
        )

    rows = data.get("vectors") or data.get("data") or []
    vectors: list[list[float]] = []
    for row in rows:
        raw = row.get("embedding") if isinstance(row, dict) else row
        if raw is None:
            continue
        vectors.append([float(x) for x in raw])
    if not vectors:
        raise EmbedError(
            f"embeddings: resposta sem vectores ({str(data)[:120]})", cause="vazio"
        )
    dim = len(vectors[0])
    if any(len(v) != dim for v in vectors):
        raise EmbedError("embeddings: vectores com dimensoes diferentes", cause="dimensao")
    if dim != EMBED_DIM:
        raise EmbedError(
            f"embeddings: dim {dim} (o indice espera {EMBED_DIM})", cause="dimensao"
        )
    return EmbedResult(
        vectors=vectors,
        model=str(data.get("model") or model),
        dim=dim,
        ms=ms,
    )
