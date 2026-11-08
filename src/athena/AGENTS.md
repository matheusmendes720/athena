# AGENTS.md: `athena/src/athena`

**Escopo:** a casca Python da Athena: **33** `.py` (**20** no topo, **6** em `core/`, **7** em `eval/`), **5.270** linhas. **Medido em:** 2026-11-08 (era 32 / 19 / 4.918 em 2026-11-03), por contagem de arquivo na working tree (`athena/src/athena/**/*.py`, sem `__pycache__`; `os.walk` + bytes em disco).
**Pai:** [`../../AGENTS.md`](../../AGENTS.md), a vertical Athena. Aqui mora so a casca (CLI, HTTP, Telegram) e o que ela faz de diferente.

## OVERVIEW

A casca expoe o motor promovido (`athena/retrieval/vaultsearch.py`, escopo de outro card) por tres portas: **CLI** (`__main__.py`), **HTTP** (`service.py`) e **Telegram** (`channel.py`). **Caminho vivo de um turno** (medido 2026-11-03 por AST): `pipeline.run` (`pipeline.py:151`) -> `intake.parse` (`:170`) -> `PolicyStore.load` (`:173`) -> `plan_for` (`:174`) -> `retrieve` (`:177`) -> `answer.passages` (`:180`) -> `answer.answer` (`:181`) -> `Turn` (`:196`) -> `validate_turn_instance` (`:235`) -> journal (`:248`); o HTTP entra em `service.py:126` e o Telegram em `channel.py:41`.

## WHERE TO LOOK

### A superficie que responde

`planner.plan_for` ([`planner.py:54`](./planner.py)) devolve `Plan(arms=("bm25","dense","graph"), k=20, hops=1)`; os **defaults** do dataclass tem `weights=(1.0,1.0,0.5)` (`planner.py:24`), mas com a policy vazia `plan_for` recalcula `weights=[1.0]*3` (`planner.py:70-72`). ❌ **"ignora `policy`" esta falsificado** (medido 2026-11-03 por leitura do codigo): `plan_for` **le** a policy (`planner.py:67-76`) e o `TODO(SPEC-02)` (`:61`) so marca o **ajuste** AD-1..AD-4, nao a leitura. `retrieve.retrieve` ([`retrieve.py:168`](./retrieve.py)) degrada e nunca levanta (`degraded=["motor"]`, `retrieve.py:106`) (constantes lidas no codigo, 2026-11-03).
`answer.passages` ([`answer.py:86`](./answer.py)) corta em `PASSAGES = 6` trechos (`answer.py:31`); `answer.grounded` (`answer.py:102`) e **mecanico** (regex `\[S(\d+)\]`, `answer.py:40`); `answer.answer` (`answer.py:115`) nunca levanta, erro do modelo vira `degraded=["llm"]` (`answer.py:132`) e o grounding vira `degraded=["grounding"]` (`answer.py:137`). `cite.evidence_of` ([`cite.py:75`](./cite.py)) da 1 entrada por chunk e `anchor_for` (`:82`) volta **sem ancora** (`TODO(SPEC-01)`, `cite.py:85`); `applicability.apply_policy` ([`applicability.py:186`](./applicability.py)) barra **depois** da hidratacao, logo encurta o top-k (leitura do codigo, 2026-11-03).

### Os modulos orfaos

`intake.py` (78 linhas), `grounding.py` (58), `health.py` (44), `resolve.py` (51): **231 linhas** e **1** importador de producao no total (medido 2026-11-03 por AST sobre os **235** `.py` do repo, fora de `archive/`, `logs/`, `.omo/` e `__pycache__/`): so `intake` e chamado, por `pipeline.py:27,170`; `grounding`, `health` e `resolve` tem **0**. O stub de cada um esta **neste** card (abaixo), nao no `core/AGENTS.md`.
O que cada um devolve: `intake.parse` -> `intent="explain_with_citations"` (`intake.py:42`, retorno em `:69`; a heuristica `classify` e `:60`) — ❌ **"intent=`unknown`" esta falsificado** (medido 2026-11-03); `grounding.judge` -> `UNGROUNDED` sempre (`grounding.py:58`); `health.detect` **levanta** `NotImplementedError` (`health.py:44`); `resolve.resolve` -> `method="unresolved"` (`resolve.py:51`). `normalize()` (`resolve.py:28`) e `trigram_similarity()` (`resolve.py:36`) **funcionam**: o stub e so a resolucao, e o trigram e Jaccard de trigramas (`resolve.py:42`).

### As rotas HTTP (FastAPI): [`service.py`](./service.py)

**5** rotas: `GET /health` (`:92`, **sem** bearer, responde **200** mesmo degradado), `POST /v1/ask` (`:112`, `_auth` `:86`), `GET /v1/status` (`:138`), `GET /v1/sources` (`:151`), `GET /v1/events` (`:161`, heartbeat SSE de 15 s, `:181`). As **5** devolvem `{ok, data, error, ms, degraded}` (rotas contadas em `service.py`, 2026-11-03).
`/v1/ask` e o caminho completo: `pipeline.run` (`service.py:126`) -> `intake.parse` (`pipeline.py:170`) -> `PolicyStore.load` (`:173`) -> `plan_for` (`:174`) -> `retrieve` (`:177`) -> `answer.passages` (`:180`) -> `answer.answer` (`:181`) -> `Turn` (`:196`) -> `validate_turn_instance` (`:235`) -> journal (`:248`) -> `cite.evidence_of` (`:217`).
`create_app()` (`service.py:82`) carrega o token **no boot** (`:84`, `load_token` `:59`); `_auth` (`:86`) compara com `secrets.compare_digest` (`:89`), logo 401 `"bearer ausente"` ou `"bearer invalido"` (leitura do codigo, 2026-11-03).

### Os subcomandos do CLI: [`__main__.py`](./__main__.py)

**8** subcomandos: `validate-contracts` (`:26`), `doctor [--json]` (`:33`), `serve [--dry-run]` (`:59`), `serve-http [--port 27210]` (`:69`), `ask "<pergunta>"` (`:81`), `paths` (`:129`), `gate` (`:103`), `eval cases|measure|climb` (`:139`) (contagem em `__main__.py:205-244`, 2026-11-03); `serve` e o unico que **levanta** (`bot.py:31` e `NotImplementedError`), `serve-http` fixa o host em `127.0.0.1` (`:73`) e importa `uvicorn` por dentro (`:71`). `ask` **nao** sintetiza: `_cmd_ask` (`:81`) imprime `fused`, `note#heading` e `[evidence_hash]` e sai (`:92-100`) (leitura do codigo, 2026-11-03).

### Os algoritmos deste pacote (os numeros, e onde vivem)

**5** algoritmos com numero proprio: `TuningProfile.bm25_weights = (5.0, 1.0)` (`eval/profile.py:71`) e `top_k = 20` (`:73`); `rrf_k` **bloqueado**, porque o default de `rrf(rank_lists, k)` liga em tempo de **definicao** (`../../retrieval/vaultsearch.py:546`, `eval/profile.py:221`); `search(con, q, qvec=None, ...)`, logo o braco denso so roda com vetor (`../../retrieval/vaultsearch.py:613`, `retrieve.py:193`) (leitura do codigo, 2026-11-03).
Gate de aplicabilidade: `STATUS_KEYS = ("status","state","draft")`, 4 `POLICIES`, `load_meta` em blocos de **400** ids ([`applicability.py:46`](./applicability.py), `applicability.py:146`); sinal do dono: `MAX_PENALTY = 0.6`, `PENALTY_PER_SIGNAL = 0.3`, `HALF_LIFE_DAYS = 14.0` ([`feedback.py:36`](./feedback.py), `feedback.py:42`). O hash de evidencia e **lido**, nunca recalculado (`retrieve.py:224`) (leitura do codigo, 2026-11-03).

### Os clientes externos

**MCP sobre HTTP** (JSON-RPC `initialize`): [`core/mcp.py:62`](./core/mcp.py) fala com `http://127.0.0.1:27201/mcp` (porta pinada, `core/paths.py:52-53`) e le no maximo **4096** bytes (`core/mcp.py:75`) (leitura do codigo, 2026-10-31).
**MiniMax cloud, endpoint Anthropic**: [`answer.py:128`](./answer.py) importa **o cliente do proprio pacote** (`athena.llm`) por import tardio, e a Athena **nao** chama o endpoint (se o import falhar, vira `degraded: ["llm"]`). ⚠️ **2026-11-04:** antes importava `telegram_channel.llm.chat` ⇒ uma seta que aponta para **cima** (o nucleo depended do transporte), que o `wheel` nao levava ⇒ no artefacto a resposta saia **vazia**. Agora o cliente vive **dentro** do pacote ([`llm.py`](./llm.py)) ⇒ o `wheel` leva-o. **Telegram Bot API**: ⚠️ **a Athena nunca fala com ela**, `bot.py` e stub e a superficie viva e `channel.py`, invocado pelo `telegram_channel` (aiogram).
**Vault (read-only)**: `G:\Other computers\My Laptop\notas_estudo`, **2.200** `.md` (doctor, 2026-10-31); F-035: o feedback nunca escreve nele. **Indice derivado**: `athena/retrieval/index.sqlite`, **106,9 MiB** (doctor, 2026-10-31), aberto sempre `mode=ro` (`retrieve.py:191`).

### Os contratos (produzidos e consumidos)

**5** JSON (contagem em `athena/contracts/`, 2026-11-01) em [`athena/contracts/`](../../contracts/): `turn.schema.json` (a forma de `core.memory.Turn`), `policy.schema.json` (M2), `tool-allowlist.json` (as regras semanticas), `graph-export.v1.json` (de `graph.export`, `graph.py:121`), `mcp-tools.snapshot.json`. `validate-contracts` valida **3** (medido 2026-10-31, rc=0; turn, policy, tool-allowlist) ❌ **"valida o schema, nao um turno real" esta falsificado** (medido 2026-11-03): `turn.schema.json:5` ja diz que o runtime produz um `Turn` que satisfaz o schema, e existe **validacao de instancia** (`core/contracts.py:83`, `validate_turn_instance`), chamada pelo produto em `pipeline.py:235` e pelo portao em `gate.py:225`; o produtor, o consumidor e onde cada contrato valida estao no card [`../../contracts/AGENTS.md`](../../contracts/AGENTS.md), e o porque das regras semanticas e dele, nao deste.

## CONVENTIONS

- **Imports de terceiros sao tardios, por porta, e os caminhos vem de `core/paths.py`, nunca do cwd:** `athena/__init__.py` importa so `.version`; `aiogram` entra dentro de `bot.run()` (`bot.py:26`), `uvicorn` dentro de `_cmd_serve_http` (`__main__.py:71`), `jsonschema` dentro de `contracts.schema_errors` (`core/contracts.py:59`); `doctor` e `validate-contracts` rodam em **stdlib + jsonschema**, e ⚠️ `fastapi` e a excecao (`service.py:31` importa no topo do modulo, porque a superficie HTTP exige). Env: `ATHENA_VAULT_ROOT`, `ATHENA_MCP_URL`, `ATHENA_MCP_PORT` (pino **27201**) em `core/paths.py:43-53`, `ATHENA_ENGINE_PATH` em `retrieve.py:63`, `ATHENA_SERVICE_TOKEN_FILE` / `ATHENA_SERVICE_TOKEN` em `service.py:46-48` (leitura do codigo, 2026-11-04).
- **Spec-driven e docstrings em pt-BR:** o docstring de cada modulo nomeia a sua spec (`athena/docs/specs/SPEC-0N-*.md`) e o que falta e um `TODO(SPEC-0N)` explicito. ⚠️ medido 2026-11-03 por AST: so **15** dos **33** `.py` de `src/athena/**` citam `SPEC-NN`; o pacote `eval/` inteiro (7 arquivos) **nao** cita, e `core/contracts.py`, `core/doctor.py`, `core/mcp.py`, `core/paths.py` tambem nao. As specs da Athena sao **SPEC-01-intake … SPEC-08-ops**, numeracao que **nao** coincide com a do Hefesto. O texto e pt-BR (medido 2026-11-08: **388** caracteres nao-ASCII em **29** dos **33** `.py`; em 2026-11-03 eram 311 em 28 de 32), mas o motor promovido (`retrieval/`) ficou em EN: o idioma acompanha o arquivo, nao a secao.
- **O mecanismo de falha do pacote e o campo `degraded`:** `retrieve` ⇒ `degraded=["motor"]` / `["indice"]`; `answer.answer` ⇒ `["llm"]` / `["grounding"]`; `service._envelope` ⇒ `{ok:false, degraded:[...]}`; o `doctor` rebaixa a severidade para `WARN`.
- **Testes:** `athena/tests/` (contagem 2026-11-03: **20** `.py` = 19 arquivos de teste + `conftest.py`) poe `src/` no `sys.path`; a config do pytest esta em `athena/pyproject.toml` (`pythonpath = ["src"]`, `-p no:langsmith_plugin`, que quebra a **coleta** no Python 3.14, medido 2026-10-31 no doctor); marcadores `integration` e `slow`. Python = `C:\Python314\python.exe`, **nunca** `python3`.

## ANTI-PATTERNS

- **Regras do pai nao se repetem aqui:** o gate de grounding da resposta, a politica de segredo e a de data ficam no [`../../AGENTS.md`](../../AGENTS.md) e no card raiz ([`../../../AGENTS.md`](../../../AGENTS.md)); a **politica de imports do pacote** e **deste** card (CONVENTIONS), nao do pai.
- **Nunca** prometer um estagio que o codigo nao chama (medido 2026-11-03 por AST): `grounding.judge`, `health.detect` e `resolve.resolve` tem **0** importadores de producao; `intake.parse` ja tem **1** (`pipeline.py:170`) ⇒ ❌ **"as 4 etapas tem 0 importadores" esta falsificado em 2026-11-03**. E **nunca** tratar `/v1/ask` como o caminho completo: ele passa por `pipeline.run` -> `intake.parse` -> `PolicyStore.load` -> `plan_for` -> `retrieve` -> `answer.passages` -> `answer.answer` -> `Turn` -> `validate_turn_instance` -> journal -> `cite.evidence_of`, mas **nao** por `grounding.judge` (o gate por chunk, que e stub): o produto usa o grounding **mecanico** de `pipeline._grounding` (`pipeline.py:123`). O CLI `ask` e ainda mais curto, nao sintetiza e nao faz grounding.
- **Nunca** mutar global de modulo por requisicao: `retrieve.py:116` faz `engine.GRAPH_HOPS = 1`. ⚠️ medido 2026-11-03: a atribuicao e guarda por `if getattr(plan, "hops", 1) != 1` (`retrieve.py:115`) e `plan_for` sempre devolve `hops=1` (`planner.py:25`), logo **hoje a mutacao NAO dispara**; o vazamento e *latente* (basta um `Plan(hops=2)`). E **nunca** publicar campo que o motor nao mede: `rank_bm25`/`rank_dense`/`rank_graph` vem do motor (`retrieve.py:145-147`) e `edges_traversed` vem do `stats` (`retrieve.py:254`), mas `hub_capped` e lido de uma chave que o motor **nao entrega** (`retrieve.py:255` ⇒ sempre `false`); ❌ o card anterior dizia que o `turn.schema.json` **exige** os dois, **falsificado**: no schema eles sao **opcionais e anulaveis** (`athena/contracts/turn.schema.json:84-86`) e `subgraph` so exige `notes_reached` (`athena/contracts/turn.schema.json:66`).
- **Nunca** ligar em `0.0.0.0` (`__main__.py:73` fixa `127.0.0.1`, e a rota publica e a do tailnet) nem importar `athena.channel` estaticamente: o canal resolve por `importlib.import_module` (`telegram/src/telegram_channel/commands.py:141` e `telegram/src/telegram_channel/apps.py:63`), logo uma busca por importador estatico devolve **0** (medido 2026-10-31 por AST) e nao e bug.
- **Nunca** tratar `athena eval` como reprodutivel: o conjunto dourado esta **no indice do git mas sem commit** (medido 2026-11-01, `git status --short athena/eval` ⇒ `A  athena/eval/cases.jsonl`), logo o recall nao se reproduz de um clone; ⚠️ `core/paths.py:192-194` ainda diz "versionado no git", ou seja o texto do codigo esta adiantado em relacao ao commit.
- **Nunca** rodar `athena doctor` esperando que ele prove o canal: ele mede o **plano de dados** do MCP (POST `initialize`), e `check_motor` / `check_index` devolvem `ok=True` mesmo **ausentes** (severity `WARN`), logo eles nunca bloqueiam.

## STATE

| Superficie | Estado | Medido em |
|---|---|---|
| `athena doctor --json` | **15 checks**, `ok: true`, **0** bloqueio, **1 WARN** (`deps.rapidfuzz` AUSENTE), MCP `HTTP 200` (`protocolVersion 2024-11-05`), vault **2.200** `.md`, indice **106,9 MiB**, python 3.14.7 | 2026-10-31 |
| `athena validate-contracts` e `pytest athena/tests` | rc=0, **3 OK** (turn, policy, tool-allowlist); **120 passed**, 1 warning, **4,61 s** (19 arquivos de teste) | 2026-10-31 |
| `athena eval measure` / `climb` | ✅ medido em 2026-11-01, **rc=1** (o gate barra por omissao); os numeros ficam no card [`eval/AGENTS.md`](./eval/AGENTS.md) | 2026-11-01 |
| Conjunto dourado no git | `A  athena/eval/cases.jsonl`: **no indice, sem commit** (`git status --short`), logo o numero de recall nao se reproduz de um clone | 2026-11-01 |

## THE GATE

**O que destrava a proxima onda da vertical V2.2 (Athena):** um turno **completo** e **reproduzivel**. Tres condicoes (medidas em 2026-10-31):
1. **O caminho tem de atravessar as 4 etapas:** `intake.parse` (intent), `grounding.judge` (gate por chunk), `core.memory.TurnsJournal` (journal M1) e `core.memory.PolicyStore` (M2) tem de estar no caminho de `/v1/ask` e do `/ask` do Telegram. ❌ **"os 4 tem 0 importadores" esta falsificado** (medido 2026-11-03 por AST): **3** ja estao no caminho (`intake.parse` em `pipeline.py:170`, `PolicyStore.load` em `:173`, `TurnsJournal` em `:184,248`); falta `grounding.judge` — o produto usa o grounding mecanico de `pipeline._grounding` (`pipeline.py:123`).
2. **O conjunto dourado tem de estar versionado:** `athena/eval/cases.jsonl` esta no indice **sem commit** (medido 2026-11-01, `git status --short athena/eval`), logo sem clone nao ha `athena eval measure` e o `REQ-AT-EVAL-01` (**≥30** casos; hoje **21** casos em **5** caminhos distintos, todos na pasta `3_indice` — medido 2026-11-03 por leitura de `athena/eval/cases.jsonl`) fica sem parametro.
3. **`athena serve` tem de deixar de levantar:** `bot.py:31` e o unico `serve` e ele e `NotImplementedError`.

Sem 1 e 2 a wave 3 nao tem nem caminho completo nem numero reproduzivel, e um numero que nao se reproduz de um clone e o tipo de numero que este repo ja corrigiu vezes demais.
