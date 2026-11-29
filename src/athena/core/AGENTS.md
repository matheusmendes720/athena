# Card do núcleo: `src/athena/core/`

**Escopo:** os 6 módulos do núcleo Python da Athena, **1.107** linhas (`cat src/athena/core/*.py | wc -l`, 2026-11-29; era 955 em 2026-11-04).
**Pai:** [`../AGENTS.md`](../AGENTS.md), a casca do pacote. Aqui só o detalhe de `core/`.
**Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`, main) desde a migração ADR-0046 — não é mais subtree do cockpit `mobile-harness`.

## OVERVIEW

Cinco servicos que a casca consome e nao pode duplicar: a porta de arquivo, o validador de contratos, o diagnostico, o probe do MCP e a memoria do turno. A unica dependencia de terceiros entra por dentro: `jsonschema`, carregado dentro de `contracts.schema_errors` (`contracts.py:59`) e de `contracts.check_schema_is_valid` (`contracts.py:96`). Nenhum modulo do nucleo puxa `aiogram`, `uvicorn` ou `fastapi`.

## WHERE TO LOOK

### `paths.py`: **237** linhas, **21** helpers de topo (wc -l + AST, 2026-11-29; era 199/20 — os `:NN` do corpo são de 2026-11-04). Na VPS o vault/índice vêm por env (`/vault`, `/state/index.sqlite`); o caminho fixo `G:\` construiria índice vazio em silêncio (PROVENANCE.md)

⚠️ **A resolucao nao pode depender da profundidade da arvore** (medido 2026-11-04): a arvore tem `src/athena/core/paths.py` e o wheel tem `athena/core/paths.py` ⇒ o mesmo `parents[n]` aponta para coisas diferentes nos dois ⇒ o artefacto resolvia o contrato **fora** do pacote ⇒ `validate_all()` devolvia `[False, False, False]` e **nenhum turno era gravado**. ⇒ **o pacote e `parents[1]` nos dois** (`paths.py:37`) e o **escopo** so existe na arvore, detetado pelo `src/` (`paths.py:41`): `repo_root()` (`paths.py:94-96`) devolve o escopo (ou o pacote, no artefacto). Os que dependem de ambiente: `vault_root()` (`paths.py:141`), `mcp_url()` (`paths.py:147`) e `mcp_port()` (`paths.py:152`), cada um com um default fixo no modulo (`paths.py:45`, `paths.py:49`, `paths.py:53`). O **estado** gravavel e a env `ATHENA_STATE_DIR` (`paths.py:56`); sem ela, o escopo (`paths.py:90`) ou `~/.athena` (`paths.py:91`) — **nunca** o `site-packages`. O **motor** e um resolver de **ficheiro** (`motor_path()`, `paths.py:113-121`), nao de directorio: `athena/retrieval/` tem **5** ficheiros e o `index.sqlite` (112 MB) na arvore, e **1** no wheel ⇒ um resolver de directorio daria ao artefacto uma forma diferente da arvore. Desvio do pai: `../service.py:56` recupera a raiz do repo com `repo_root().parents[0]`, ou seja, o token depende de duas convencoes ao mesmo tempo e some se a pasta do escopo for renomeada. Re-medir: contagem de linhas de `athena/src/athena/core/paths.py` e a contagem de `def` de topo por AST.

### `contracts.py`: **185** linhas, **25** pontos de branch (contagem de bytes + AST, medido 2026-11-03)

Duas camadas de proposito: forma (JSON Schema 2020-12) e semantica (o que um schema nao expressa). `validate_all` (`contracts.py:179`) devolve um `ValidationResult` por contrato (turn, policy e tool-allowlist). `validate_against_schema` (`contracts.py:70`) confronta uma instancia com um schema, mas `validate_all` nao a chama: quem roda e `check_schema_is_valid` (`contracts.py:96`), que valida o schema e nao o dado. ⚠️ **"`validate_against_schema` e a unica que confronta uma instancia com um schema" esta falsificado** (medido 2026-11-03 por leitura do codigo): existe **`validate_turn_instance`** (`contracts.py:83`), que confronta um `Turn` real com `turn.schema.json`, e o produto chama-a em `../pipeline.py:235` e o portao em `../gate.py:225`. `validate_tool_allowlist` (`contracts.py:123`) tem **11** sitios de erro (11 chamadas de `erros.append`, contagem por AST dentro da funcao, medido 2026-11-03), e o total de mensagens em runtime e maior, porque **3** deles sao parametrizados: `contracts.py:143` e `contracts.py:145` estao dentro do laco de 3 tiers e `contracts.py:161` esta dentro do laco de patterns do tier `write`. Os 11 sitios: `tiers` ausente ou nao-objeto (`contracts.py:139`), tier `read`/`guarded`/`write` ausente (`contracts.py:143`), tier sem `patterns` em lista (`contracts.py:145`), `rules` ausente (`contracts.py:149`), `rules.default_action` e `rules.unknown_tool_action` iguais a `deny` (`contracts.py:153`, `contracts.py:155`), `wildcard_in_write_is_forbidden` verdadeiro (`contracts.py:157`), `"*"` no tier `write` (`contracts.py:161`), `scope` ausente (`contracts.py:167`), `scope.mode` igual a `runtime` (`contracts.py:170`) e `content_is_data.enabled` verdadeiro (`contracts.py:174`). Desvio do pai: ❌ **falsificado em 2026-11-03** — `athena/contracts/turn.schema.json:5` **ja nao** declara que nao valida contra um runtime real; a `description` afirma que o runtime produz um `Turn` que satisfaz o schema, e o codigo confirma: `validate_turn_instance` (`contracts.py:83`) confronta o turno real com o schema. Re-medir: contagem de bytes de `athena/src/athena/core/contracts.py` e os pontos de branch por AST (`ast.If`, `ast.For`, `ast.Try`).

### `doctor.py`: **301** linhas, **34** pontos de branch (contagem de bytes + AST, medido 2026-11-03)

`run_doctor` (`doctor.py:287`) monta os checks de 1 interpretador, 5 dependencias (`doctor.py:102`), 3 contratos (`doctor.py:121`) e 6 de superficie, um por alvo (composicao contada em `run_doctor`, medido 2026-11-03 por leitura do codigo). O token do MCP vem nesta ordem: as tres variaveis de ambiente (`doctor.py:38`), o arquivo apontado por `ATHENA_MCP_TOKEN_FILE` e o `mcpTransport.bearerToken` de `knowledge/logs/state.json` (`doctor.py:222`). O valor nunca e impresso. Dois efeitos colaterais que so existem aqui: `check_memory_dir` (`doctor.py:182`) escreve e apaga um arquivo de prova dentro de `athena/memory/` (`doctor.py:186`), e `check_secret_leak` (`doctor.py:254`) varre o repo pulando `SKIP_DIRS` (`doctor.py:32`) e `BINARY_SUFFIXES` (`doctor.py:33`), lista que nao inclui o sufixo `.sqlite-wal`, ⚠️ entao um WAL grande seria lido como texto. Desvio do pai: `Report.ok` (`doctor.py:77`) significa "sem check bloqueante", e nao "todos os checks ok": um check em WARN continua invisivel no veredito. Re-medir: contagem de bytes de `athena/src/athena/core/doctor.py` e os pontos de branch por AST.

### `mcp.py`: **98** linhas, **6** vereditos (contagem de bytes + AST, medido 2026-11-03)

`probe_mcp` (`mcp.py:62`) classifica a resposta em: `ALIVE` (`mcp.py:35`), `TOKEN` (`mcp.py:36`), `STALE_ROUTE` (`mcp.py:37`), `DOWN` (`mcp.py:38`), `WRONG_METHOD` (`mcp.py:39`) e `UNKNOWN` (`mcp.py:40`). `McpProbe.ok` (`mcp.py:52`, retorno em `:54`) aceita `ALIVE`, `TOKEN` e `WRONG_METHOD`, ou seja, o canal responde; `McpProbe.usable` (`mcp.py:57`, retorno em `:59`) aceita so `ALIVE`, o canal responde e esta autenticado. Desvio do pai: a ordem dos `except` nao e um detalhe, e a classificacao: `HTTPError` (`mcp.py:77`) vem antes de `URLError` (`mcp.py:92`) e `TimeoutError` (`mcp.py:95`) antes de `OSError` (`mcp.py:97`). Re-medir: contagem de bytes de `athena/src/athena/core/mcp.py` e a contagem das constantes de veredito por AST.

### `memory.py`: **276** linhas, **5** classes (wc -l + AST, 2026-11-29; era 162 — M4 real cresceu). `NotImplementedError` de M3 em `:145`

M1 e M2 sao reais: `Turn` (`memory.py:29`) serializa **16** campos (contagem por AST, medido 2026-11-03), `TurnsJournal.append` (`memory.py:72`) faz `fsync` (`memory.py:79`) e `read_all` (`memory.py:101`) tolera linha quebrada; `PolicyStore.load` (`memory.py:124`) e `save` (`memory.py:129`) tratam a politica por classe. **M3 continua stub honesto** (`NoteMemory.bump` levanta `NotImplementedError`; `prior` devolve `0.0`). **M4 deixou de o ser em 2026-11-09**: `EntityMemory` e' sqlite **append-only** (`learn` / `lookup` / `forget` por *tombstone* / `entries` / `mentioned`), tem **CLI** (`athena alias learn|forget|list`) e tem **consumidor de producao** (`../pipeline.py::_apply_aliases`, chamado no `run()` e na re-consulta). Desvio do pai: ❌ **"M1 nunca e escrita pelo produto e M2 nunca e lida" esta falsificado** (medido 2026-11-03 por AST): o produto escreve M1 (`../pipeline.py:184,248`, `../gate.py:237`, `../__main__.py:113`) e le M2 (`../pipeline.py:173`); so o CLI `ask` passa um dicionario vazio ao `plan_for` (`../__main__.py:85`). Re-medir: contagem de bytes de `athena/src/athena/core/memory.py` e as classes por AST.

## CONVENTIONS

- O `__init__.py` publica so `contracts`, `doctor` e `paths` (`__init__.py:10`); `mcp` e `memory` ficam fora do `__all__` e mesmo assim sao importados pelo repo inteiro (`core.mcp` em **3** arquivos, `core.memory` em **5** — medido 2026-11-03 por AST).
- O diagnostico roda onde o pacote roda: `doctor` e `validate-contracts` nao pedem rede nem servico externo; a unica chamada remota, o probe do MCP, degrada em veredito e nunca levanta.
- O estado da memoria e o journal do turno, `athena/memory/turns.jsonl` (`paths.py:172-174`), arquivo criado em runtime dentro de `athena/memory/` e ignorado pelo git (`athena/.gitignore:20`) — **existe** em disco desde 2026-11-03 (medido por listagem do diretorio); o log de experimentos (`athena/config/logs/experiments.jsonl`) e o conjunto dourado (`athena/eval/cases.jsonl`) nao sao o estado da memoria.
- Os numeros deste card vem de contagem de bytes em disco ou de AST sobre a working tree, e cada um traz o instrumento e a data na propria linha.

## ANTI-PATTERNS

- **Nunca** prometer **M3**: levanta `NotImplementedError`. ✅ **M4 nao esta' nesta regra desde 2026-11-09** — esta' implementado e ligado; o que se promete dele e' o que os testes medem (`athena/tests/test_entity_memory.py`, 15 casos), nao mais.
- **Nunca** dizer que um turno real **nao** foi validado: `validate_against_schema` (`contracts.py:70`) nao e chamada por `validate_all` (que so exercita o schema), mas **`validate_turn_instance`** (`contracts.py:83`) confronta o `Turn` real com o schema — chamada pelo produto em `../pipeline.py:235` e pelo portao em `../gate.py:225` (medido 2026-11-03 por AST).
- **Nunca** reordenar os `except` de `mcp.py:77` a `mcp.py:97`; `HTTPError` e subclasse de `URLError` e `TimeoutError` e subclasse de `OSError`.
- **Nunca** imprimir o valor do token: `load_mcp_token` (`doctor.py:194`) devolve o segredo e o leak report so cita caminhos (`doctor.py:276`).
- Regras herdadas nao se repetem aqui: ver [`../AGENTS.md`](../AGENTS.md).

## STATE

| Fato | Valor | Medido em |
|---|---|---|
| modulo | 6 arquivos, **1.107** linhas (wc -l) · paths **237**/21 helpers · memory **276** | 2026-11-29 |
| branch points | `contracts.py` **25** (12 `ast.If`, 3 `ast.For`, 10 `ast.Try`) · `doctor.py` **34** (22/7/5) · `paths.py` **11** (10 `ast.If`, 1 `ast.Try`) · `mcp.py` **5** (4 `ast.If`, 1 `ast.Try`) · `memory.py` **9** (6 `ast.If`, 2 `ast.For`, 1 `ast.Try`) (AST) | 2026-11-04 |
| importadores | `core.paths` em **18** arquivos, **12** fora de `athena/tests/`; `core.memory` em **5** — **3** de producao (`pipeline.py`, `gate.py`, `__main__.py`) e **2** de teste (AST sobre a working tree, com o modulo resolvido — inclusive imports relativos; fora de `archive/`, `logs/`, `.omo/` e `__pycache__/`) | 2026-11-04 |

## THE GATE

O que destrava o proximo wave deste nucleo: os servicos que a casca consome tem de entrar no caminho de producao, e nao so no de teste.
1. M1 e M2 tem de ser importados por fora do teste: ✅ **feito** (medido 2026-11-03 por AST) — `core.memory` e importado por **3** arquivos de producao (`pipeline.py`, `gate.py`, `__main__.py`); so o CLI `ask` passa um dicionario vazio ao `plan_for` (`../__main__.py:85`).
2. `validate_against_schema` (`contracts.py:70`) tem de rodar contra um `Turn` real, e nao so contra o schema — ✅ **feito** por `validate_turn_instance` (`contracts.py:83`), chamada em `../pipeline.py:235` e `../gate.py:225` (medido 2026-11-03 por AST).
3. O `__all__` do `__init__.py` (`__init__.py:10`) tem de parar de esconder `mcp` e `memory` de quem importa o nucleo.
