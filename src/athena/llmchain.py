"""A cadeia de modelos: MiniMax como padrao, DeepSeek como recuperacao.

**Porque existe.** O `llm.py` fala **um** fornecedor, no dialecto Anthropic.
Quando o fornecedor devolve 429 (teto de ritmo) ou 5xx, a Athena degradava a
resposta inteira — e um soluco de 30 s virava "sem sintese". Esta cadeia tenta
o proximo fornecedor antes de desistir.

**O discriminante que importa** (e que a maioria das cadeias erra):

| resposta | acao | porque |
|---|---|---|
| 200 | responde | — |
| 429, 500, 502, 503, 504 | **passa ao seguinte** | indisponibilidade: o outro fornecedor pode servir |
| timeout / erro de rede | **passa ao seguinte** | idem |
| 401, 403 | **falha, sem fallback** | credencial invalida nao e indisponibilidade |
| 400, 404, 422 | **falha, sem fallback** | pedido invalido; o segundo fornecedor falharia igual |

O 401 e o caso que nao pode fazer fallback: mascara-lo transformaria "a chave
morreu" em "o sistema esta lento", e foi exactamente o que aconteceu em
2026-11-09 — o `--check` dizia "disponivel" e a chamada devolvia
`invalid api key`.

**Dialectos.** A MiniMax expoe um endpoint Anthropic-compatible
(`/v1/messages`, `x-api-key`); a DeepSeek e OpenAI-compatible
(`/chat/completions`, `Authorization: Bearer`). O corpo e a resposta diferem, e
por isso ha dois adaptadores — nao um so com `if`.

**Credenciais.** Lidas do ambiente e, se ausentes, de
`code_space/_secrets/model-credentials.env` e depois `minimax.env`. O primeiro
ficheiro que declara uma chave ganha.
"""

from __future__ import annotations

import dataclasses
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import httpx

from .llm import LLMError, LLMResult, _clean, _plausible

#: ficheiros de segredos, por ordem de precedencia
SECRETS_FILENAMES: tuple[str, ...] = ("model-credentials.env", "minimax.env")

#: codigos que pedem o fornecedor seguinte
RETRY_STATUS = frozenset({408, 425, 429, 500, 502, 503, 504})

#: codigos que dizem **a CHAVE esta errada** (e nao o fornecedor) ⇒ a outra
#: fonte da MESMA credencial ainda pode servir.
CREDENTIAL_STATUS = frozenset({401, 403})

Style = Literal["anthropic", "openai"]

DEFAULT_FALLBACK_MODEL = "deepseek-v4.1-flash"


@dataclass(frozen=True)
class Provider:
    """Um fornecedor, com o dialecto que ele fala."""

    name: str
    api_key: str
    base_url: str
    model: str
    style: Style = "anthropic"
    extra: dict[str, Any] = field(default_factory=dict)
    #: ⚠️ **As OUTRAS fontes da MESMA credencial** (medido 2026-11-10): o
    #: ambiente e o ficheiro podem ter chaves diferentes, e uma delas pode estar
    #: morta. Um 401 e um problema da CHAVE, nao do fornecedor ⇒ ⇒ a outra fonte
    #: ainda pode servir ⇒ ⇒ e so depois de as esgotar e que a falha sai.
    extra_keys: tuple[str, ...] = ()

    def endpoint(self) -> str:
        base = self.base_url.rstrip("/")
        return f"{base}/v1/messages" if self.style == "anthropic" else f"{base}/chat/completions"

    def headers(self) -> dict[str, str]:
        if self.style == "anthropic":
            return {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
        return {
            "Authorization": f"Bearer {self.api_key}",
            "content-type": "application/json",
        }

    def body(self, prompt: str, system: str | None, max_tokens: int) -> dict[str, Any]:
        if self.style == "anthropic":
            out: dict[str, Any] = {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system:
                out["system"] = system
            return out
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return {"model": self.model, "max_tokens": max_tokens, "messages": messages}

    def parse(self, data: dict[str, Any]) -> tuple[str, int, int, str]:
        """(texto, tokens_in, tokens_out, modelo_devolvido)."""
        if self.style == "anthropic":
            text = "\n".join(
                b.get("text", "")
                for b in data.get("content", []) or []
                if b.get("type") == "text" and b.get("text")
            ).strip()
            usage = data.get("usage", {}) or {}
            return (
                text,
                int(usage.get("input_tokens", 0) or 0),
                int(usage.get("output_tokens", 0) or 0),
                str(data.get("model") or self.model),
            )
        choices = data.get("choices") or []
        first = choices[0] if choices else {}
        message = first.get("message") or {}
        text = str(message.get("content") or "").strip()
        usage = data.get("usage", {}) or {}
        return (
            text,
            int(usage.get("prompt_tokens", 0) or 0),
            int(usage.get("completion_tokens", 0) or 0),
            str(data.get("model") or self.model),
        )


# --------------------------------------------------------------------- segredos


def _secrets_dir() -> Path | None:
    raw = os.environ.get("ATHENA_SECRETS_DIR") or os.environ.get("TELEGRAM_SECRETS_DIR")
    if raw:
        return Path(raw)
    here = Path(__file__).resolve()
    for parent in here.parents:
        if parent.name == "code_space":
            return parent / "_secrets"
    return None


def read_secrets() -> dict[str, str]:
    """As chaves dos ficheiros, com o primeiro ficheiro a ganhar."""
    out: dict[str, str] = {}
    directory = _secrets_dir()
    if directory is None:
        return out
    for name in SECRETS_FILENAMES:
        path = directory / name
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("export "):
                line = line[7:]
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            if key and key not in out:  # precedencia: o primeiro ganha
                out[key] = _clean(value)
    return out


def _pick(secrets: dict[str, str], *names: str) -> str:
    """O primeiro valor plausivel: ambiente primeiro, depois o ficheiro."""
    for name in names:
        for candidate in (os.environ.get(name) or "", secrets.get(name) or ""):
            value = _clean(candidate)
            if _plausible(value):
                return value
    return ""


def _pick_raw(secrets: dict[str, str], *names: str) -> str:
    """Como `_pick`, mas sem o corte de plausibilidade (serve para URLs)."""
    for name in names:
        for candidate in (os.environ.get(name) or "", secrets.get(name) or ""):
            value = _clean(candidate)
            if value:
                return value
    return ""


def _fontes_credencial(nomes: tuple[str, ...], secrets: dict[str, str]) -> list[str]:
    """As fontes da **mesma** credencial, por ordem: o ambiente, depois o ficheiro.

    ⚠️ **Medido 2026-11-10:** o ambiente do utilizador deste PC tinha uma MiniMax
    **morta** (HTTP 401) que sombreava a chave **valida** do ficheiro
    deliberado (`code_space/_secrets/model-credentials.env`, 200 "pong") ⇒ ⇒ e
    um 401 **nao** faz fallback de fornecedor (a regra da cadeia) ⇒ ⇒ o LLM no
    loop morria todo — *o canal respondia sem sintese*.

    ⇒ As duas sao **fontes da mesma credencial**, nao fornecedores diferentes:
    ⇒ ⇒ por isso um 401 tenta a **outra fonte** antes de desistir ⇒ ⇒ e se
    nenhuma servir, a falha sai (o 401 continua nomeado — nada e mascarado).
    """
    saida: list[str] = []
    for nome in nomes:
        for candidato in (os.environ.get(nome) or "", secrets.get(nome) or ""):
            valor = _clean(candidato)
            if _plausible(valor) and valor not in saida:
                saida.append(valor)
    return saida


def providers() -> list[Provider]:
    """A cadeia, por ordem: MiniMax (padrao) e DeepSeek (recuperacao)."""
    secrets = read_secrets()
    chain: list[Provider] = []

    mfontes = _fontes_credencial(
        ("MINIMAX_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY"), secrets
    )
    if mfontes:
        mbase = _pick_raw(secrets, "MINIMAX_BASE_URL", "ANTHROPIC_BASE_URL", "MINIMAX_API_HOST")
        mbase = mbase or "https://api.minimax.io/anthropic"
        if "api.minimax" in mbase and not mbase.rstrip("/").endswith("/anthropic"):
            mbase = mbase.rstrip("/") + "/anthropic"
        chain.append(
            Provider(
                name="minimax",
                api_key=mfontes[0],
                base_url=mbase,
                model=_pick_raw(secrets, "MINIMAX_MODEL") or "MiniMax-M3.1-Flash",
                style="anthropic",
                extra_keys=tuple(mfontes[1:]),
            )
        )

    dfontes = _fontes_credencial(("DEEPSEEK_API_KEY",), secrets)
    if dfontes:
        chain.append(
            Provider(
                name="deepseek",
                api_key=dfontes[0],
                base_url=_pick_raw(secrets, "DEEPSEEK_BASE_URL") or "https://api.deepseek.com",
                model=_pick_raw(secrets, "DEEPSEEK_MODEL") or DEFAULT_FALLBACK_MODEL,
                style="openai",
                extra_keys=tuple(dfontes[1:]),
            )
        )
    return chain


def available() -> bool:
    return bool(providers())


# ------------------------------------------------------------------- chamadas


def _call(provider: Provider, prompt: str, system: str | None, max_tokens: int,
          timeout: float, client: httpx.Client | None = None) -> LLMResult:
    body = provider.body(prompt, system, max_tokens)
    started = time.perf_counter()
    owned = client is None
    http = client or httpx.Client(timeout=timeout)
    try:
        response = http.post(provider.endpoint(), headers=provider.headers(), json=body)
    except httpx.TimeoutException as exc:
        raise LLMError(f"{provider.name}: timeout apos {timeout:.0f}s") from exc
    except httpx.HTTPError as exc:
        raise LLMError(f"{provider.name}: rede {type(exc).__name__}") from exc
    finally:
        if owned:
            http.close()
    ms = (time.perf_counter() - started) * 1000

    if response.status_code != 200:
        detail = ""
        try:
            payload = response.json()
            detail = str(
                (payload.get("error") or {}).get("message")
                if isinstance(payload.get("error"), dict)
                else payload.get("error") or payload.get("message") or ""
            )[:120]
        except Exception:  # o corpo pode nao ser JSON
            detail = response.text[:120]
        raise _Status(
            provider.name,
            response.status_code,
            f"{provider.name}: HTTP {response.status_code}"
            + (f" ({detail})" if detail else ""),
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise LLMError(f"{provider.name}: resposta nao era JSON") from exc

    text, tin, tout, used = provider.parse(data)
    if not text:
        # Um 200 com texto vazio tem duas causas muito diferentes, e a mensagem
        # tem de as distinguir: (a) o modelo gastou o orcamento a raciocinar —
        # medido a 2026-11-09 com `deepseek-flash` e max_tokens=24, onde
        # `reasoning_tokens == completion_tokens` e o conteudo veio vazio; ou
        # (b) o fornecedor devolveu uma resposta vazia sem motivo.
        usage = data.get("usage") or {}
        reasoning = (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
        finish = ""
        choices = data.get("choices") or []
        if choices:
            finish = str(choices[0].get("finish_reason") or "")
        hint = ""
        if reasoning and reasoning >= tout:
            hint = (
                f" — gastou os {max_tokens} tokens a raciocinar "
                f"(reasoning_tokens={reasoning}); subir max_tokens"
            )
        elif finish:
            hint = f" — finish_reason={finish}"
        raise LLMError(f"{provider.name}: resposta sem texto{hint}")
    return LLMResult(text=text, model=used, ms=ms, input_tokens=tin, output_tokens=tout)


class _Status(LLMError):
    """Um erro que carrega o codigo HTTP, para decidir o fallback."""

    def __init__(self, provider: str, status: int, message: str) -> None:
        super().__init__(message)
        self.provider = provider
        self.status = status

    @property
    def retryable(self) -> bool:
        return self.status in RETRY_STATUS


def chat(prompt: str, system: str | None = None, max_tokens: int = 1200,
         timeout: float = 120.0, chain: list[Provider] | None = None,
         client: httpx.Client | None = None, model: str | None = None) -> LLMResult:
    """Tenta cada fornecedor por ordem. So cai para o seguinte se valer a pena.

    `model` sobrepoe o modelo do **primeiro** fornecedor (o pedido explicito do
    chamador ganha sobre o default do ficheiro de segredos).

    Levanta `LLMError` com o motivo **de todos** os fornecedores tentados — um
    erro que diga so "o modelo falhou" esconde qual deles recusou e porquê.
    """
    ordered = chain if chain is not None else providers()
    if model and ordered:
        ordered = [dataclasses.replace(ordered[0], model=model), *ordered[1:]]
    if not ordered:
        raise LLMError(
            "sem credencial de modelo: nenhuma de "
            + ", ".join(("MINIMAX_API_KEY", "DEEPSEEK_API_KEY"))
            + f" (ou {SECRETS_FILENAMES[0]})"
        )

    reasons: list[str] = []
    for provider in ordered:
        #: As fontes da MESMA credencial: a principal e as alternativas.
        chaves = (provider.api_key, *provider.extra_keys)
        for indice, chave in enumerate(chaves):
            if not chave:
                continue
            alvo = provider if indice == 0 else dataclasses.replace(provider, api_key=chave)
            try:
                return _call(alvo, prompt, system, max_tokens, timeout, client)
            except _Status as exc:
                reasons.append(str(exc))
                if exc.status in CREDENTIAL_STATUS and indice + 1 < len(chaves):
                    #: A CHAVE foi recusada, nao o fornecedor ⇒ ⇒ a outra fonte
                    #: da mesma credencial ainda pode servir (medido 2026-11-10).
                    continue
                if not exc.retryable:
                    # credencial/pedido invalido: o proximo falharia igual
                    raise LLMError("; ".join(reasons)) from exc
                break  # 429/5xx: e o fornecedor que esta indisponivel
            except LLMError as exc:
                reasons.append(str(exc))
                break
    raise LLMError("todos os fornecedores falharam: " + "; ".join(reasons))


# ------------------------------------------------------------------ embeddings


@dataclass(frozen=True)
class EmbedResult:
    vectors: list[list[float]]
    model: str
    dim: int
    ms: float


def embed(texts: list[str], timeout: float = 120.0,
          client: httpx.Client | None = None,
          kind: Literal["db", "query"] = "db") -> EmbedResult:
    """Vectores para os chunks (o braco denso que o indice nunca teve).

    ⚠️ **O endpoint da MiniMax NAO e' OpenAI-compatible.** A forma e'
    `{"model", "texts", "type"}` e a resposta traz `vectors`, nao `data`.
    Descoberto a 2026-11-09 com a chave real: `input` responde
    *"expr_path=texts, cause=missing required parameter"*, `texts` sozinho
    responde *"expr_path=type"*, e `texts`+`type` funciona.

    ⚠️ **A MiniMax responde HTTP 200 mesmo quando falha** — o erro vem em
    `base_resp.status_code` (ex.: `1002` = rate limit, `2013` = params
    invalidos). Um cliente que so olhe para o HTTP trata o erro como sucesso e
    depois falha em "sem vectores", que foi o primeiro sintoma que vi.

    `kind` distingue indexacao (`db`) de consulta (`query`) — a MiniMax usa
    espacos vectoriais diferentes para os dois, e trocar os dois piora o
    recall em vez de o melhorar.

    A DeepSeek **nao** entra aqui: nao publica endpoint de embeddings.
    """
    secrets = read_secrets()
    key = _pick(secrets, "MINIMAX_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")
    if not key:
        raise LLMError("sem chave MiniMax para embeddings")
    base = _pick_raw(secrets, "EMBED_BASE_URL") or "https://api.minimax.io/v1/embeddings"
    model = _pick_raw(secrets, "EMBED_MODEL") or "embo-01"

    started = time.perf_counter()
    owned = client is None
    http = client or httpx.Client(timeout=timeout)
    try:
        response = http.post(
            base,
            headers={"Authorization": f"Bearer {key}", "content-type": "application/json"},
            json={"model": model, "texts": texts, "type": kind},
        )
    except httpx.HTTPError as exc:
        raise LLMError(f"embeddings: rede {type(exc).__name__}") from exc
    finally:
        if owned:
            http.close()
    ms = (time.perf_counter() - started) * 1000

    if response.status_code != 200:
        raise LLMError(f"embeddings: HTTP {response.status_code} ({response.text[:120]})")
    data = response.json()

    # O erro vem dentro de um 200 — sem esta checagem, o chamador recebe
    # "sem vectores" e perde o motivo real.
    base_resp = data.get("base_resp") or {}
    code = base_resp.get("status_code")
    if code not in (None, 0):
        message = str(base_resp.get("status_msg") or "")
        hint = " (rate limit: tentar mais tarde)" if code == 1002 else ""
        raise LLMError(f"embeddings: base_resp {code}{hint} {message[:120]}")

    rows = data.get("vectors") or data.get("data") or []
    vectors: list[list[float]] = []
    for row in rows:
        raw_vec = row.get("embedding") if isinstance(row, dict) else row
        if raw_vec is None:
            continue
        vectors.append([float(x) for x in raw_vec])
    if not vectors:
        raise LLMError(f"embeddings: resposta sem vectores ({str(data)[:120]})")
    dim = len(vectors[0])
    if any(len(v) != dim for v in vectors):
        raise LLMError("embeddings: vectores com dimensoes diferentes")
    return EmbedResult(vectors=vectors, model=str(data.get("model") or model), dim=dim, ms=ms)
