"""Testes da cadeia de modelos: o fallback e a discriminacao por codigo HTTP.

Nenhum teste toca a rede real: o transporte e' injectado (`httpx.MockTransport`).
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from athena import llmchain
from athena.llm import LLMError
from athena.llmchain import Provider


def anthropic_ok(text: str = "resposta primaria", model: str = "MiniMax-M3.1-Flash") -> dict:
    return {
        "model": model,
        "content": [{"type": "text", "text": text}],
        "usage": {"input_tokens": 11, "output_tokens": 7},
    }


def openai_ok(text: str = "resposta fallback", model: str = "deepseek-v4.1-flash") -> dict:
    return {
        "model": model,
        "choices": [{"message": {"role": "assistant", "content": text}}],
        "usage": {"prompt_tokens": 13, "completion_tokens": 9},
    }


def make_chain() -> list[Provider]:
    return [
        Provider("minimax", "k-mini", "https://api.minimax.io/anthropic",
                 "MiniMax-M3.1-Flash", "anthropic"),
        Provider("deepseek", "k-deep", "https://api.deepseek.com",
                 "deepseek-v4.1-flash", "openai"),
    ]


def client_returning(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_primary_success_does_not_fall_back() -> None:
    called: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called.append(str(request.url))
        return httpx.Response(200, json=anthropic_ok())

    result = llmchain.chat("oi", chain=make_chain(), client=client_returning(handler))
    assert result.text == "resposta primaria"
    assert result.model == "MiniMax-M3.1-Flash"
    assert result.input_tokens == 11 and result.output_tokens == 7
    assert len(called) == 1


def test_429_falls_back_to_secondary_with_openai_dialect() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if "minimax" in str(request.url):
            return httpx.Response(429, json={"error": {"message": "rate limit"}})
        return httpx.Response(200, json=openai_ok())

    result = llmchain.chat("oi", chain=make_chain(), client=client_returning(handler))
    assert result.text == "resposta fallback"
    assert result.model == "deepseek-v4.1-flash"

    assert len(seen) == 2
    fallback = seen[1]
    # dialecto OpenAI: Bearer + /chat/completions, e o corpo tem `messages`
    assert fallback.url.path.endswith("/chat/completions")
    assert fallback.headers["authorization"] == "Bearer k-deep"
    body = json.loads(fallback.content)
    assert body["model"] == "deepseek-v4.1-flash"
    assert body["messages"][-1] == {"role": "user", "content": "oi"}


def test_401_does_not_fall_back() -> None:
    """Credencial invalida nao e indisponibilidade: mascarar seria mentir."""
    called: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called.append(str(request.url))
        return httpx.Response(401, json={"error": {"message": "invalid api key"}})

    with pytest.raises(LLMError) as excinfo:
        llmchain.chat("oi", chain=make_chain(), client=client_returning(handler))

    assert len(called) == 1, "o 401 nao pode ter tentado o segundo fornecedor"
    assert "401" in str(excinfo.value)
    assert "invalid api key" in str(excinfo.value)


def test_400_does_not_fall_back() -> None:
    called: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called.append(str(request.url))
        return httpx.Response(400, json={"error": {"message": "bad request"}})

    with pytest.raises(LLMError):
        llmchain.chat("oi", chain=make_chain(), client=client_returning(handler))
    assert len(called) == 1


def test_all_providers_fail_reports_every_reason() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="indisponivel")

    with pytest.raises(LLMError) as excinfo:
        llmchain.chat("oi", chain=make_chain(), client=client_returning(handler))
    message = str(excinfo.value)
    assert "minimax" in message and "deepseek" in message
    assert "503" in message


def test_timeout_falls_back() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "minimax" in str(request.url):
            raise httpx.ReadTimeout("demorou")
        return httpx.Response(200, json=openai_ok())

    result = llmchain.chat("oi", chain=make_chain(), client=client_returning(handler))
    assert result.model == "deepseek-v4.1-flash"


def test_empty_text_is_an_error_not_a_silent_empty_answer() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"model": "x", "content": []})

    with pytest.raises(LLMError) as excinfo:
        llmchain.chat("oi", chain=make_chain()[:1], client=client_returning(handler))
    assert "sem texto" in str(excinfo.value)


def test_status_retryable_classification() -> None:
    for code in (429, 500, 502, 503, 504, 408, 425):
        assert llmchain._Status("p", code, "x").retryable, code
    for code in (400, 401, 403, 404, 422):
        assert not llmchain._Status("p", code, "x").retryable, code


def test_providers_reads_secrets_file_in_order(tmp_path: Path) -> None:
    (tmp_path / "model-credentials.env").write_text(
        "export MINIMAX_API_KEY = sk-mini-1234567890abcdefghij\n"
        "export MINIMAX_MODEL = MiniMax-M3.1-Flash\n"
        "export DEEPSEEK_API_KEY = sk-deep-1234567890abcdefghij\n"
        "export DEEPSEEK_MODEL = deepseek-v4.1-flash\n",
        encoding="utf-8",
    )
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("ATHENA_SECRETS_DIR", str(tmp_path))
    for name in ("MINIMAX_API_KEY", "DEEPSEEK_API_KEY", "MINIMAX_MODEL", "DEEPSEEK_MODEL"):
        monkeypatch.delenv(name, raising=False)
    try:
        chain = llmchain.providers()
        assert [p.name for p in chain] == ["minimax", "deepseek"]
        assert chain[0].style == "anthropic"
        assert chain[1].style == "openai"
        assert chain[0].model == "MiniMax-M3.1-Flash"
        assert chain[1].model == "deepseek-v4.1-flash"
        # o espaco em volta do `=` tem de desaparecer
        assert chain[0].api_key == "sk-mini-1234567890abcdefghij"
    finally:
        monkeypatch.undo()


def test_embed_parses_vectors_and_dimension() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/v1/embeddings")
        assert request.headers["authorization"] == "Bearer k-mini-1234567890abcdefghij"
        # a forma da MiniMax: `texts` + `type`, e a resposta traz `vectors`
        body = json.loads(request.content)
        assert body["texts"] == ["a", "b"]
        assert body["type"] == "db"
        return httpx.Response(200, json={
            "model": "embo-01",
            "vectors": [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]],
            "base_resp": {"status_code": 0},
        })

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("MINIMAX_API_KEY", "k-mini-1234567890abcdefghij")
    try:
        result = llmchain.embed(["a", "b"], client=client_returning(handler))
        assert result.dim == 3
        assert len(result.vectors) == 2
        assert result.model == "embo-01"
    finally:
        monkeypatch.undo()


def test_embed_rejects_mixed_dimensions() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "vectors": [[0.1, 0.2], [0.1, 0.2, 0.3]],
            "base_resp": {"status_code": 0},
        })

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("MINIMAX_API_KEY", "k-mini-1234567890abcdefghij")
    try:
        with pytest.raises(LLMError) as excinfo:
            llmchain.embed(["a", "b"], client=client_returning(handler))
        assert "dimensoes diferentes" in str(excinfo.value)
    finally:
        monkeypatch.undo()

def test_embed_http_200_with_base_resp_error_is_a_failure() -> None:
    """A armadilha medida: a MiniMax devolve HTTP 200 com o erro em `base_resp`.

    Sem esta checagem o chamador recebia "sem vectores" e perdia o motivo real
    (foi exactamente o primeiro sintoma, a 2026-11-09).
    """

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={
            "vectors": None,
            "base_resp": {"status_code": 1002, "status_msg": "rate limit exceeded(RPM)"},
        })

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("MINIMAX_API_KEY", "k-mini-1234567890abcdefghij")
    try:
        with pytest.raises(LLMError) as excinfo:
            llmchain.embed(["a"], client=client_returning(handler))
        message = str(excinfo.value)
        assert "1002" in message
        assert "rate limit" in message
    finally:
        monkeypatch.undo()


def test_embed_sends_the_type_the_caller_asked_for() -> None:
    """Indexar usa `db`; consultar usa `query` — trocar os dois piora o recall."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["type"] == "query"
        return httpx.Response(200, json={
            "vectors": [[0.1, 0.2]], "base_resp": {"status_code": 0},
        })

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("MINIMAX_API_KEY", "k-mini-1234567890abcdefghij")
    try:
        result = llmchain.embed(["consulta"], client=client_returning(handler), kind="query")
        assert result.dim == 2
    finally:
        monkeypatch.undo()

#: ── As DUAS fontes da MESMA credencial (medido 2026-11-10) ────────────────────
#:
#: O ambiente do utilizador deste PC tinha uma MiniMax **morta** (401) que
#: sombreava a chave **valida** do ficheiro deliberado ⇒ ⇒ e um 401 nao faz
#: fallback de fornecedor ⇒ ⇒ o LLM no loop morria. ⇒ As duas sao fontes da
#: MESMA credencial: um 401 tem de tentar a outra ANTES de desistir.


def test_401_tries_the_other_source_of_the_same_credential() -> None:
    """A chave do ambiente recusa (401) ⇒ a do ficheiro ainda serve."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        key = request.headers.get("x-api-key", "")
        seen.append(key)
        if key == "k-morta-1234567890abcdefghij":
            return httpx.Response(401, json={"error": {"message": "invalid api key"}})
        return httpx.Response(200, json=anthropic_ok("resposta pela outra fonte"))

    chain = [Provider("minimax", "k-morta-1234567890abcdefghij",
                      "https://api.minimax.io/anthropic", "MiniMax-M3.1-Flash",
                      "anthropic", extra_keys=("k-valida-1234567890abcdefgh",))]
    result = llmchain.chat("oi", chain=chain, client=client_returning(handler))
    assert result.text == "resposta pela outra fonte"
    assert seen == ["k-morta-1234567890abcdefghij", "k-valida-1234567890abcdefgh"]


def test_401_em_todas_as_fontes_nao_faz_fallback_de_fornecedor() -> None:
    """A regra que a correccao NAO pode quebrar: 401 e a CHAVE, nao o fornecedor."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(401, json={"error": {"message": "invalid api key"}})

    chain = [Provider("minimax", "k-morta-1234567890abcdefghij",
                      "https://api.minimax.io/anthropic", "MiniMax-M3.1-Flash",
                      "anthropic", extra_keys=("k-tambem-morta-1234567890",)),
             Provider("deepseek", "k-deep", "https://api.deepseek.com",
                      "deepseek-v4.1-flash", "openai")]
    with pytest.raises(LLMError) as excinfo:
        llmchain.chat("oi", chain=chain, client=client_returning(handler))
    message = str(excinfo.value)
    assert "401" in message
    #: o DeepSeek NAO foi chamado: um 401 nao e indisponibilidade
    assert not any("deepseek" in u for u in seen)


def test_as_fontes_da_credencial_vem_do_ambiente_e_do_ficheiro(monkeypatch) -> None:
    """A cadeia conhece as DUAS fontes: a do ambiente e a do ficheiro."""
    monkeypatch.setenv("MINIMAX_API_KEY", "k-do-ambiente-1234567890abcd")
    secrets = {"MINIMAX_API_KEY": "k-do-ficheiro-1234567890abcdef"}
    fontes = llmchain._fontes_credencial(("MINIMAX_API_KEY",), secrets)
    assert fontes == ["k-do-ambiente-1234567890abcd", "k-do-ficheiro-1234567890abcdef"]