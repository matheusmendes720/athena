# AGENTS.md — `athena/tests/`

**Escopo:** a suite do pacote `athena`. **24 ficheiros** (**23** de teste + este card): 21 `.py` — 20 `test_*.py` + [`conftest.py`](./conftest.py) — + `.gitkeep` + [`fixtures/turns.sample.jsonl`](./fixtures/turns.sample.jsonl)), **1.931 linhas** de `.py`, **152** funcoes `test_*` → **153 testes coletados** (medido 2026-11-08 por `splitlines()`, AST e `python -m pytest athena/tests -q`; em 2026-11-03 eram 23 ficheiros / 1.649 linhas / 136 funcoes / 137 testes).
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do escopo; este card nao as repete.
## TOPOLOGIA (local)
A suite e a **prova** da aplicacao de nuvem **Athena** — o bloco canonico da decisao do dono (**2026-11-02**) esta no [card raiz](../../AGENTS.md) e na [`ADR-0040`](../../docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md) (🟡 **proposto**); localmente, a prova e **dela**.

❌ *"escopos deste repo"* — **falsificado em 2026-11-02**; a suite corre hoje contra este unico repo (ver o bloco canonico no card raiz).

> **Marcas de evidencia:** `✅ verificado` · `⚠️ crido, nao provado` · `❌ ausente/falsificado` · `⛔ escopo/pendencia`. **Todo numero leva data e o comando que o reproduz.**

## OVERVIEW

A suite prova as **regras puras** do pacote — grounding mecanico, degradacao em vez de queda, journal append-only, metricas do harness — e corre **offline**, sem rede e sem indice obrigatorio. O que ela **nao** prova e o que decide a operacao 24/7: o `doctor` (o portao de 15 checks), a superficie do Telegram, o supervisor ([`../ops/`](../ops/AGENTS.md)) e os scripts ([`../scripts/`](../scripts/AGENTS.md)). Ver §GAPS.

## WHERE TO LOOK

| Pergunta | Onde |
|---|---|
| a config do pytest (path, markers, o plugin que quebra a coleccao) | [`../pyproject.toml`](../pyproject.toml) §`[tool.pytest.ini_options]` (**38-48**) |
| as fixtures do escopo | [`conftest.py`](./conftest.py) — **38** linhas, **2** fixtures |
| a prova mais forte (o hash e a versao lida) | [`test_cite.py`](./test_cite.py) — **147** linhas, **9** testes |
| a amostra do journal | [`fixtures/turns.sample.jsonl`](./fixtures/turns.sample.jsonl) — **3** turnos, **2.771** bytes |
| o padrao "stub honesto" (levanta, nao devolve "saudavel") | [`test_health.py`](./test_health.py) — **18** linhas, **2** testes |
| o portao de aplicabilidade | [`test_applicability.py`](./test_applicability.py) — **143** linhas, **12** testes |

## CONVENTIONS

- **A suite nao escreve no journal real** — a fixture `_journal_isolado` (`conftest.py:23-33`, `autouse`, `scope="session"`) aponta `ATHENA_TURN_JOURNAL` para um `tmp_path`; sem ela um turno de teste entraria em `athena/memory/turns.jsonl` como ruido indistinguivel de um turno de verdade.
- **`sys.path` e montado a mao** (`conftest.py:11-18`): `athena/src` **e** `<repo>/telegram/src`. A 2a entrada e load-bearing — `athena.answer` importa `telegram_channel.llm` de forma lazy (`athena/src/athena/answer.py:296`).
- **`-p no:langsmith_plugin`** (`pyproject.toml:44`) e obrigatorio: o plugin de tracing do LangSmith **quebra a coleccao** no Python 3.14 e nao tem relacao com estes testes (medido 2026-10-26; verificado ainda em 3.14.7).
- **Os 2 markers nao sao usados por ninguem** — `integration` e `slow` estao declarados (`pyproject.toml:45-48`) e **0** testes os marcam: a varredura por `pytest.mark.*` encontra **1** uso so, o `parametrize` (`athena/tests/test_answer.py:116`), que nao e um marker declarado ⇒ nao ha tier de integracao (varredura, 2026-11-03).
- **Testes que dependem do indice derivado fazem `skip`, nao `fail`** — **7** guardas: `test_cite.py` (**:68**, **:91**, **:113**) · `test_feedback.py` (**:99**) · `test_retrieve.py` (**:29**) · `test_turns.py` (**:162**, **:188**). O indice e derivado e descartavel ⇒ num clone novo a prova mais forte da suite (`test_cite.py::test_hash_do_indice_e_o_sha256_do_texto_do_chunk`, **:61**) e a primeira a desaparecer.
- **`test_cli.py` arranca a CLI em sub-processo** com `PATH` POSIX (`"/usr/bin:/bin:/usr/local/bin"`, `test_cli.py:17`) — vestigio de um host Linux; funciona porque `sys.executable` e absoluto, mas um caminho de CLI que chame `sh` nao funcionaria.
- **`test_graph.py` usa um mini-indice** em `tmp_path`, nunca o indice real; **`test_eval_hillclimb.py` injeta um medidor falso** para correr offline.

## GAPS (o que a suite nao guarda)

| # | Gap | Medido |
|---|---|---|
| **G1** | `doctor` — **0** mencoes nos 20 ficheiros: o portao de 15 checks (o que o runbook manda rodar primeiro, o que `--check` executa) nao tem teste; `test_contracts.py` e `test_mcp.py` testam as *partes*, nunca a composicao que decide `ok=true` | ✅ 2026-11-03, varredura de texto sobre `athena/tests/*.py` |
| **G2** | `bot.py` — **0** mencoes; `channel.py` — **0** mencoes de `athena/src/athena/channel.py` (as **5** ocorrencias de "channel" sao do `telegram_channel`, a outra vertical): nem a superficie do Telegram (`/ask`, `/why`, `/sources`, `/stats`, `/write`) nem o stub que o supervisor relanca 5 vezes | ✅ 2026-11-03, mesma varredura |
| **G3** | `ops/` e `scripts/` — **0** testes: nenhum ficheiro menciona `athena/ops/athena.service.py` (as 2 referencias a `athena.service` em `athena/tests/test_cite.py:104` e `athena/tests/test_service.py:15` sao do modulo HTTP `athena/src/athena/service.py`) ⇒ o supervisor nao tem a janela de estabilidade fixada, e o `list_mcp_tools.py` escreve em `athena/contracts/` sem nada que o apanhe | ✅ 2026-11-03, grep + AST sobre `athena/tests/*.py` |
| **G4** | `__main__.py` — 4 smokes (`--help`, `--version`, `validate-contracts`, `paths`); **nao** cobertos: `doctor` (e o envelope `--json`), `serve`, `serve-http`, `ask`, `eval cases|measure|climb` | ✅ 2026-11-02, leitura |
| **G5** | 3 stubs que ninguem fixa: `athena/src/athena/core/memory.py` M3 (**:144**) e M4 (**:159**) levantam `NotImplementedError`, e `athena/src/athena/bot.py:31` tambem — o padrao "stub honesto" so esta fixado em `test_health.py` e `test_grounding.py` | ✅ 2026-11-03, leitura |
| **G6** | **7 dos 21** modulos de teste **nao estao no git** (`test_applicability.py`, `test_cite.py`, `test_eval_cases.py`, `test_eval_hillclimb.py`, `test_eval_metrics.py`, `test_packaging.py`, `test_turns.py` = **82** das 152 funcoes `test_*`) e a amostra `fixtures/turns.sample.jsonl` e **git-ignored** (`.gitignore:46` `*.jsonl`) ⇒ um clone novo nao tem nem a amostra nem os testes que a leem — a "amostra versionada" do docstring de `test_turns.py` **nao existe no git** | ✅ 2026-11-08, `git status --porcelain -uall athena/tests` + `git ls-files athena/tests` |
| **G7** | `test_retrieve.py` fixa uma **degradacao** (`"dense" in r.degraded`), nao um comportamento: o provider do braco denso nao existe. E um tripwire honesto — vai falhar alto no dia em que o braco denso existir | ✅ 2026-11-02, leitura |
| **G8** | `intake.py` **ja tem teste** (⚠️ o card de 2026-10-31 dizia "0 testes"): `test_turns.py:20` importa `from athena import gate, intake, pipeline` e fixa `intake.classify` em 6 intents | ✅ 2026-11-02, leitura |

## ANTI-PATTERNS

- **NEVER** escrever no journal real: a fixture `_journal_isolado` (`conftest.py:23-33`, `autouse`, `scope="session"`) aponta `ATHENA_TURN_JOURNAL` para um `tmp_path`.
- **NEVER** remover `-p no:langsmith_plugin` (`pyproject.toml:44`): o plugin de tracing do LangSmith **quebra a coleccao** no Python 3.14 (3.14.7 incluido).
- **ALWAYS** manter `skip` (nunca `fail`) nos testes que dependem do indice derivado: sao **7** guardas e o indice e estado de maquina.
- **NEVER** fixar a degradacao como comportamento final: `"dense" in r.degraded` e tripwire honesto (G7), nao contrato.

## STATE (medido 2026-11-03)

| Fact | Valor | Comando |
|---|---|---|
| Suite | **153 passed**, **rc=0**, **1** warning (starlette/anyio), **0** skipped, **7,33 s** | `python -m pytest athena/tests -q`, 2026-11-08 |
| Funcoes vs coletados | **152** `def test_*` → **153** casos (a parametrizacao acrescenta **1**) | AST + pytest, 2026-11-08 |
| Ficheiros | **24** (**23** de teste + este card): 21 `.py` + `.gitkeep` + `fixtures/`, **1.931** linhas de `.py` | `splitlines()` sobre `athena/tests/*.py`, 2026-11-08 |
| Rastreados no git | **15** entradas (`.gitkeep`, `conftest.py`, **13** `test_*.py`) | `git ls-files athena/tests`, 2026-11-03 |
| Nao rastreados | **6** modulos + a amostra ignorada | `git status --porcelain -uall athena/tests`, 2026-11-03 |
| `ruff check athena/tests` | **1** erro (`PTH201`, `test_resolve.py:31`) | `python -m ruff check athena/tests`, 2026-11-03 |
| Markers usados | **0** de **2** (o unico `pytest.mark.*` e o `parametrize` de `athena/tests/test_answer.py:116`) | varredura de `pytest.mark.*`, 2026-11-03 |

### O que nao foi medido

- ⛔ A suite **nao** foi rodada sem o indice ⇒ a corrida de 2026-11-03 deu **137 passed, 0 skipped** e a de 2026-11-08 deu **153 passed, 0 skipped**, logo os **7** guardas de `skip` foram lidos, nao observados a saltar.
- ⛔ Nao ha **run de integracao** para comparar (o tier nao existe) ⇒ nao ha numero para "a suite com a rede".
- ⛔ A **cobertura** em % nao foi medida (nao ha `coverage` em `pyproject.toml`); os gaps vem de varredura de texto e leitura, que encontram *modulos sem teste*, nao *linhas nao executadas*.
