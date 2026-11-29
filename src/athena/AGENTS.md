# AGENTS.md: `src/athena`

**Escopo:** a casca Python da Athena: **35** `.py` (**22** no topo, **6** em `core/`, **7** em `eval/`), **8.164** linhas (`find src/athena -name '*.py'` + `cat | wc -l`, 2026-11-29; era 33/5.270 em 2026-11-08).
**Pai:** [`../../AGENTS.md`](../../AGENTS.md), a raiz do repo. Aqui só a casca (CLI, HTTP, Telegram) e o que ela faz de diferente.
**Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`, main) desde a migração ADR-0046 — não é mais subtree do cockpit.

## OVERVIEW

A casca expõe o motor (`retrieval/vaultsearch.py`, outro card) por três portas: **CLI** (`__main__.py`), **HTTP** (`service.py`), **Telegram** (`channel.py`). Caminho vivo de um turno: `pipeline.run` → `intake.parse` → `PolicyStore.load` → `plan_for` → `retrieve` → `answer.passages` → `answer.answer` → `Turn` → `validate_turn_instance` → journal → `cite.evidence_of`.

## WHERE TO LOOK

### A superfície que responde

`planner.plan_for` (`planner.py:54`) → `Plan(arms=("bm25","dense","graph"), k=20, hops=1)`; defaults `weights=(1.0,1.0,0.5)` (`:24`), policy vazia recalcula `[1.0]*3`. **Lê** a policy (`:67-76`); SPEC-02 (`:61`) marca só o ajuste AD-1..AD-4. `retrieve.retrieve` (`retrieve.py:303`) degrada, nunca levanta. `answer.passages` corta em `PASSAGES=6`; `answer.grounded` é mecânico (regex `\[S(\d+)\]`); `answer.answer` nunca levanta (modelo→`["llm"]`, grounding→`["grounding"]`, sanitizer→`["sanitizer"]` `:307`). `cite.evidence_of` dá 1 entrada/chunk; `anchor_for` sem âncora (SPEC-01). `applicability.apply_policy` barra depois da hidratação.

### Os módulos antes órfãos — agora ligados (grep + AST, 2026-11-29)

❌ A seção "órfãos" do card anterior está **falsificada**. `grounding.py` (**517** linhas) tem juiz **lexical** frase-a-frase (`THRESHOLD_ANSWER=0.5` `:60`, `LEVEL="lexical"` `:69`) e **3** importadores de produção (`answer.py:34`, `pipeline.py:27`, `health.py:365`→`rate`). `health.py` (**713**, o maior do pacote) tem detectores reais SH-1..4 (`detect_index/dense/transport/quality`) + `repair_*` + `heal`/`heal_all` + `quality_admission`, **3** importadores (`answer.py:356`, `painel.py:38`, `pipeline.py:27`). `intake.parse` → intent (heurística `classify`). `resolve.py` (51) **continua stub**: `resolve` → `method="unresolved"`, **0** importadores; `normalize`/`trigram_similarity` funcionam (Jaccard de trigramas). **Novo:** `llmchain.py` (**468**) — cadeia MiniMax + fallback, **0** importadores de produção (só `tests/test_llmchain.py`); módulo mantido só por teste.

### As rotas HTTP (FastAPI): [`service.py`](./service.py) — 6 (grep `@app`, 2026-11-29)

`GET /health` (`:131`, **sem** bearer, **200** mesmo degradado) · `POST /v1/ask` (`:151`, `_auth`) · `GET /v1/status` (`:177`) · `GET /v1/sources` (`:190`) · `GET /v1/events` (`:200`, SSE heartbeat 15 s) · **`WS /v1/ws` (`:224`, `ws.v2`, ADR-0044)**. As 5 HTTP devolvem `{ok,data,error,ms,degraded}`; o WS emite frames `hello/progress/answer` — protocolo **partilhado com o Hefesto** (`ws.v1`→`ws.v2` decidido 2026-11-10; o que difere é o `service`, não o protocolo).
`/v1/ask` é o caminho completo: `pipeline.run` → `intake.parse` → `PolicyStore.load` → `plan_for` → `retrieve` → `answer.passages` → `answer.answer` → `Turn` → `validate_turn_instance` → journal → `cite.evidence_of`. `create_app()` carrega o token **no boot**; `_auth` usa `secrets.compare_digest` → 401.
⚠️ O `degraded` do **envelope** (nível de serviço) ganha `contrato` (`pipeline.py:345`) e `journal` (`:368`) — distintos do `degraded` do **Turn** (nível de componente, 8 valores; ADR-0040 D9).

### Os subcomandos do CLI: [`__main__.py`](./__main__.py) — 9 (grep `add_parser`, 2026-11-29)

`validate-contracts` · `doctor [--json]` · `serve [--dry-run]` · `serve-http [--port 27210] [--host]` · `ask "<pergunta>"` · `paths` · **`alias {learn,forget,list}`** (M4, novo) · `gate` · `eval {cases,measure,climb}`. `serve` é o único que **levanta** (`bot.py:31` `NotImplementedError`, SPEC-07). `serve-http` fixa `127.0.0.1` por default (`:73`) e importa `uvicorn` por dentro; `--host 0.0.0.0` é a exceção do **contentor** (ADR-0043 D-6). `ask` **não** sintetiza: imprime `fused`, `note#heading` e `[evidence_hash]` e sai.

### Os algoritmos com número próprio

`bm25_weights=(5.0,1.0)`, `top_k=20`; **`rrf_k=15`** desbloqueado 2026-11-09 (`rrf(k=None)` lê o global em tempo de chamada); `candidate_k` idem. `search(con,q,qvec=None,...)` — o braço denso só roda com vetor. Aplicabilidade: `STATUS_KEYS=("status","state","draft")`, 4 POLICIES, blocos de 400 (`applicability.py:146`). Feedback: `MAX_PENALTY=0.6`, `PENALTY_PER_SIGNAL=0.3`, `HALF_LIFE_DAYS=14.0` (`feedback.py:36-42`). Hash de evidência lido, nunca recalculado.

### Os clientes externos

**MCP sobre HTTP** (JSON-RPC initialize): `core/mcp.py:62`, porta 27201 (pino); na VPS aponta ao cockpit pelo tailnet. **MiniMax cloud (endpoint Anthropic)**: `answer.py:312` importa `athena.llm` (tardio); falha→`["llm"]`. O cliente vive **dentro** do pacote (desde 2026-11-04; antes importava `telegram_channel.llm`, seta para cima que o wheel não levava)⇒o wheel leva-o. **Telegram Bot API**: a Athena nunca fala com ela — `bot.py` é stub; `channel.py` é invocado pelo `telegram_channel` (aiogram) por `importlib`. **Vault read-only** (F-035: feedback nunca escreve). **Índice derivado** `mode=ro`.
⚠️ `retrieval/index.sqlite` **ausente** neste checkout (2026-11-29). O qvec carrega `retrieval/embed_index.py` por caminho (`retrieve.py:186`) — ficheiro **ausente** da árvore e do wheel ⇒ o braço denso **degrada** aqui (`ATHENA_DENSE_QUERY=0` desliga-o de propósito na suite).

### Os contratos

**6** JSON + `MANIFEST.json` + `vendor/` em [`contracts/`](../../contracts/): turn · policy · tool-allowlist · graph-export.v1 · mcp-tools.snapshot · **ws-protocol.schema** (vendor). `validate-contracts` valida **3** (turn, policy, tool-allowlist); a **instância** do Turn é validada por `validate_turn_instance` (`core/contracts.py:83`, chamada em `pipeline.py:235`+`gate.py:236`). Detalhe no card [`contracts/AGENTS.md`](../../contracts/AGENTS.md).

## CONVENTIONS

- **Imports de terceiros tardios, por porta; caminhos via `core/paths.py`, nunca do cwd.** `__init__.py` importa só `.version`; `aiogram` em `bot.run()`; `uvicorn` em `_cmd_serve_http`; `jsonschema` em `contracts.schema_errors`. ⚠️ `fastapi` é a exceção (topo de `service.py`). Env: `ATHENA_VAULT_ROOT`, `ATHENA_MCP_URL`, `ATHENA_MCP_PORT` (27201), `ATHENA_ENGINE_PATH`, `ATHENA_SERVICE_TOKEN(_FILE)`, `ATHENA_TURN_JOURNAL`, `ATHENA_DENSE_QUERY`.
- **Spec-driven, docstrings pt-BR, código EN.** Cada módulo nomeia a sua spec (SPEC-01..08); pendência vira `TODO(SPEC-0N)`. O idioma acompanha o arquivo (o motor `retrieval/` ficou em EN).
- **Falha = campo `degraded`, nunca raise no hot path.** Turn: 8 valores `motor,indice,bm25,dense,graph,llm,grounding,sanitizer` (enum `contracts/turn.schema.json:146`). Envelope: +`contrato`/`journal`. O `doctor` rebaixa para `WARN`.
- **Testes:** `tests/` (**33** ficheiros, **333** coletados, 2026-11-29); config em `pyproject.toml` (`pythonpath=["src"]`, `-p no:langsmith_plugin` quebra a coleta no 3.14, `--strict-markers`, markers `integration`/`slow`). Python = `C:/Python314/python.exe`, nunca `python3`.

## ANTI-PATTERNS

- **Regras do pai não se repetem aqui:** grounding da resposta, segredo e data ficam na raiz ([`../../AGENTS.md`](../../AGENTS.md)); a política de imports é **deste** card.
- **Nunca** prometer estágio que o código não chama: `resolve.resolve` (0 importadores), `bot.run` (levanta). Mas **não** dizer que grounding/health são stub — são reais (2026-11-29); `pipeline._grounding` é a projeção de `grounding.judge`. `llmchain`: 0 importadores de produção.
- **Nunca** mutar global do motor por requisição: `retrieve.py` guarda `engine.GRAPH_HOPS` (mutação latente; hoje não dispara, `plan_for` devolve hops=1). **Nunca** publicar campo que o motor não mede: `hub_capped` vem sempre `false` (o motor não o entrega no `stats`); `rank_bm25/dense/graph` existem mas são **opcionais/anuláveis** no schema.
- **Nunca** ligar `0.0.0.0` no PC (default `127.0.0.1`; exceção é o contentor). **Nunca** importar `athena.channel` estaticamente — resolve por `importlib` no `telegram_channel` (0 importadores estáticos é esperado).
- **Nunca** tratar `athena eval` como não-reproduzível: `eval/cases.jsonl` está **versionado** (35 casos, 6 pastas; ❌ o "no índice sem commit" de 2026-11-01 foi falsificado — o repo standalone commitou a espinha, PROVENANCE.md). O held-out **disjunto** que `promotion_note` pede ainda não existe.
- **Nunca** rodar `athena doctor` esperando que ele prove o canal: ele mede o **plano de dados** do MCP (POST `initialize`), e `check_motor` / `check_index` devolvem `ok=True` mesmo **ausentes** (severity `WARN`), logo eles nunca bloqueiam.

## STATE

| Superfície | Estado | Medido |
|---|---|---|
| pacote | 35 `.py` / 8.164 linhas (22 topo + 6 core + 7 eval) | wc -l, 2026-11-29 |
| HTTP / CLI | 6 rotas (5 + WS ws.v2) / 9 subcomandos (+alias) | grep, 2026-11-29 |
| hotspots | health 713 · grounding 517 · llmchain 468 · retrieve 438 | wc -l, 2026-11-29 |
| suíte | 333 testes coletados | pytest --collect-only, 2026-11-29 |
| índice | ausente neste checkout; embed_index.py ausente ⇒ denso degrada | find, 2026-11-29 |
| eval | recall@20 0,9943 · MRR 0,7203 · hit 1,0 · rc=0 (card eval/) | 2026-11-10 |

## THE GATE

Um turno **completo e reproduzível**. ✅ As 4 etapas estão no caminho (intake, grounding.judge, TurnsJournal, PolicyStore; grounding entrou 2026-11-09). ✅ O conjunto dourado está versionado (35 casos, 6 pastas). ⛔ **`athena serve` ainda levanta** (`bot.py:31`, SPEC-07) — o bot do Telegram é o que falta; na VPS o canal corre pelo **transporte** (`telegram_channel bot`), não pelo stub. O held-out disjunto e a auditoria dos 35 rótulos continuam abertos (card `eval/`).
