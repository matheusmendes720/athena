# AGENTS.md — `tests/`

**Escopo:** a suíte do pacote `athena` — **33** ficheiros versionados (28 `test_*.py` + `conftest.py` + `.gitkeep` + `fixtures/turns.sample.jsonl` + este card), **5.066** linhas de `.py`, **317** funções `test_*` → **333 testes coletados** (`git ls-files` + `wc -l` + AST + `pytest --collect-only`, 2026-11-29; era 152/153 em 2026-11-08).
**Pai:** [`../AGENTS.md`](../AGENTS.md). **Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`); a suíte é a prova do produto, corre contra este repo.
> Marcas: `✅ verificado · ⚠️ crido · ❌ falsificado · ⛔ ausente`. Todo número leva data + comando.

## OVERVIEW

A suíte prova as **regras puras** — grounding, degradação em vez de queda, journal append-only, métricas do harness — e corre **offline**, sem rede nem índice obrigatório. O que ela **não** prova: o `doctor`, a superfície Telegram, o supervisor ([`../ops/`](../ops/AGENTS.md)) e os scripts ([`../scripts/`](../scripts/AGENTS.md)). Ver §GAPS.

## WHERE TO LOOK

| Pergunta | Onde |
|---|---|
| config do pytest (path, markers, plugin que quebra a coleta) | [`../pyproject.toml`](../pyproject.toml) §`[tool.pytest.ini_options]` |
| fixtures de isolamento | [`conftest.py`](./conftest.py) — **104** linhas, **6** fixtures |
| maior teste (auto-cura) | [`test_health.py`](./test_health.py) — **581** linhas |
| WS sobe uvicorn real (não TestClient) | [`test_ws.py`](./test_ws.py) — **288** linhas (espelho de hefesto, ADR-0044 D-1) |
| amostra do journal | [`fixtures/turns.sample.jsonl`](./fixtures/turns.sample.jsonl) — 3 turnos |
| gate de drift do contrato | [`test_packaging.py`](./test_packaging.py) (force-include = o que o runtime lê) |

## CONVENTIONS

- **Isolamento por env-var, autouse, session** (`conftest.py`): `_journal_isolado`→`ATHENA_TURN_JOURNAL`, `_alias_isolado`→`ATHENA_ENTITY_DB`, `_streak_isolado`→`ATHENA_QUALITY_STATE`, `_sem_embedder_na_suite`→`ATHENA_DENSE_QUERY=0` (não carrega o bge-m3 de 2,2 GB em teste de lógica) + `_streak_limpo` (function, apaga o streak SH-4). Motivo: 2026-11-09 a suite passou a depender do histórico real do dono.
- ❌ **O `conftest` já NÃO injeta `telegram/src` no `sys.path`** (comentário `:16`): o cliente de modelo migrou para `athena/llm.py`. A alegação antiga "2ª entrada load-bearing" está **falsificada**.
- **`-p no:langsmith_plugin`** é obrigatório: quebra a **coleta** no Python 3.14 (`pyproject.toml`).
- **Markers `integration`/`slow` declarados, 0 usos** — o único `pytest.mark.*` é `parametrize` (6 ocorrências em 4 ficheiros, 2026-11-29).
- **Teste dependente de índice derivado faz `skip`, nunca `fail`** — **9** guardas (grep `pytest.mark.skip|pytest.skip|skipif`, 2026-11-29). Num clone novo sem índice, a prova mais forte (`test_cite.py::test_hash...`) desaparece.
- **`test_ws.py` sobe uvicorn real** (recusa de handshake só tem 401/409 num servidor real); `test_graph.py` usa mini-índice em `tmp_path`; `test_eval_hillclimb.py` injeta medidor falso.

## GAPS (o que a suíte não guarda)

| # | Gap | Estado |
|---|---|---|
| G1 | `doctor` — a composição que decide `ok=true` não tem teste (só as partes: `test_contracts`/`test_mcp`) | ⚠️ varredura |
| G2 | `bot.py`/`channel.py` — a superfície Telegram não é exercitada | ⚠️ |
| G3 | `ops/` e `scripts/` — 0 testes (supervisor, `list_mcp_tools` que escreve em `contracts/`) | ⚠️ |
| G4 | `__main__.py` — smokes; `doctor --json`, `serve`, `ask`, `eval` não cobertos | ⚠️ |
| G5 | M3 (`memory.py:145`) e `bot.py:31` levantam `NotImplementedError`; **M4 já é real** (2026-11-09) | ✅ atualizado |
| G6 | ❌ **FALSIFICADO**: os 7 módulos "fora do git" + fixture ignorada **entraram todos no git** (33 rastreados, 0 não-rastreados, 2026-11-29) | ❌ |
| G7 | ❌ **DATADO**: `"dense" in r.degraded` era tripwire; o braço denso existe (qvec plumbed 2026-11-09), mas `embed_index.py` ausente ⇒ ainda degrada neste checkout | ⚠️ |
| G8 | `intake.py` já tem teste (`test_turns.py` fixa `intake.classify`) | ✅ |

## ANTI-PATTERNS

- **NEVER** escrever no journal/alias/streak reais do dono — as fixtures de isolamento são a regra.
- **NEVER** remover `-p no:langsmith_plugin` (quebra a coleta no 3.14).
- **ALWAYS** `skip` (nunca `fail`) nos testes que dependem do índice derivado (9 guardas).
- **NEVER** fixar degradação como contrato final — o braço denso é estado, não comportamento fixo.

## STATE

| Fact | Valor | Comando |
|---|---|---|
| Suíte | **333** coletados | `pytest tests -q --collect-only`, 2026-11-29 |
| Funções | **317** `def test_*` | grep, 2026-11-29 |
| Ficheiros | **33** versionados, **5.066** linhas `.py`, **0** não-rastreados | git ls-files + wc -l, 2026-11-29 |
| conftest | 104 linhas, 6 fixtures | wc -l, 2026-11-29 |
| skip guards | 9 | grep, 2026-11-29 |

⛔ Não medido: cobertura em % (sem `coverage`); a suite sem índice (os skips foram lidos, não observados); run de integração (o tier não existe). A dívida de lint/type vive em `ci/baseline.json` (ruff 34 / mypy 4), não num `ruff check` solto.
