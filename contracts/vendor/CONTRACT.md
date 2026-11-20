---
title: "CONTRACT — o substrato que Athena e Hefesto implementam"
date: 2026-10-26
status: ATIVO
decision_owner: matheus
tags: [contrato, envelope, cross-app, substrate, transversal]
id: contract
kind: reference
vertical: cross
scope: transversal
verified: 2026-10-26
depends_on: []
supersedes: []
superseded_by: []
question_answers:
  - "Que contratos cross-app (C-1..C-6) os tres produtos implementam?"
  - "Qual e a forma do envelope comum e o que e que ele garante?"
  - "Que superficie assincrona substituiu o SSE e onde vai o bearer?"
excludes: [inference-stack, knowledge-vault]
---

# CONTRACT — o substrato que Athena e Hefesto implementam

<!-- medido: 2026-10-26 · topologia: 2026-11-04 (ver o aviso) · probe: `bridge/scripts/site-probe.py` -->

> ⚠️ **Superfície assíncrona (decisão do dono, 2026-11-08).** O **WebSocket substitui o
> SSE** na superfície do produto: cada produto serve **o seu** `/v1/ws` (no **mesmo** app
> FastAPI/uvicorn — **nenhum** serviço novo), o `SSE` de `/v1/events` **deixa de ser a via
> de progresso**, e o TUI passa a um **binário Go ARM64 estático** (`bubbletea`) que fala o
> **envelope §3**. O bearer vai no header `Authorization` do **handshake** (nunca na query
> string) e **um token ⇒ uma sessão WS activa** por produto.
> Decisão: [`../adr/ADR-0044-o-ws-substitui-o-sse-e-o-tui-em-go.md`](../adr/ADR-0044-o-ws-substitui-o-sse-e-o-tui-em-go.md)
> (✅ aceite 2026-11-08, D-1..D-6) · desenho: [`DESIGN-ws-tui-dual-branch.md`](./DESIGN-ws-tui-dual-branch.md)
> (12 secções).
> ⚠️ **Medido 2026-11-08:** o **código ainda não foi catching up** — o `/v1/ws` **não
> existe** em nenhum dos dois produtos, o `websockets` **não está declarado** nos manifests
> (`athena/pyproject.toml:15`, `hefesto/pyproject.toml:15` — só `fastapi` e `uvicorn`), e o
> TUI Go **não existe**. ⇒ **esta secção descreve o que o código DEVE fazer** — e a regra
> do repo vale: *quando o código e a spec discordam, a spec ganha*. ⇒ **o portão que
> fecha esta secção é o gate de drift** (D-5 do ADR-0040), que ⛔ **ainda não existia**
> (⚠️ medido 2026-11-08) ⇒ ✅ **medido 2026-11-09: já existe** —
> `bridge/scripts/contract-drift-check.py` (o **gate 1.1.0**) ⇒ ver o bloco de
> re-medição abaixo.
>
> ✅ **Re-medido 2026-11-09 — o catch-up começou, e é parcial:** o `/v1/ws` **existe nos DOIS
> produtos** (`hefesto/src/hefesto/service.py:310` · `athena/src/athena/service.py:224`) e o
> `websockets` **está declarado** (`hefesto/pyproject.toml:23`) ⇒ ⇒ medido ao vivo
> (`hefesto/ops/provar-ws.py` · `athena/ops/provar-ws.py`): sem bearer ⇒ **401** · com bearer ⇒
> **1 frame** `{"type":"hello","payload":{envelope}}` · 2.º cliente do mesmo token ⇒ **409** ·
> token na query string ⇒ **401**. ⇒ ⇒ ⚠️ **o que continua atrás:** o **protocolo WS versionado**
> (`ws-protocol.schema.json` + o gate de drift por hash, D-5) e o **TUI Go**.
>
> ✅ **Re-medido 2026-11-09 (2.ª vez) — o PROTOCOLO WS VERSIONADO EXISTE, e o gate de drift
> por hash também.** O canónico `ws-protocol.schema.json` está na **raiz do repo** (ao lado
> do `product.md`) e é um JSON Schema Draft 2020-12 **válido** · está **copiado nos dois
> produtos** (`athena/contracts/vendor/ws-protocol.schema.json` ·
> `hefesto/contracts/vendor/ws-protocol.schema.json`) com o **`sha256` declarado** no
> `contracts/MANIFEST.json` de cada um · ⇒ **medido ao vivo**
> (`bridge/scripts/provar-protocolo-ws.py`): o hash da cópia é **igual** ao do canónico nos
> **dois** (`2bb1adad102a…` — o `ws.v2`, re-vendido em 2026-11-11) · o portão de drift **passa** (rc=0, zero achados) contra o
> canónico no commit declarado · e o **`echo`** (a cópia adulterada) ⇒ **rc=1**, a **nomear**
> o ficheiro e os **dois hashes** ⇒ ⇒ **o gate de drift por hash EXISTE**
> (`bridge/scripts/contract-drift-check.py`, o **gate 1.1.0**) ⇒ ⇒ **e o TUI Go já fala o
> `ws.v2`** (medido 2026-11-11: `hefesto/ops/provar-tui.py` ⇒ **7/7**, com o `ask` a mostrar
> «a pensar» e «a responder» e os frames `progress` e `answer`).
> Decisão: [`../adr/ADR-0047-o-protocolo-ws-e-um-artefacto-versionado.md`](../adr/ADR-0047-o-protocolo-ws-e-um-artefacto-versionado.md)
> (✅ aceite 2026-11-09) · medição: [`REGISTRY.md`](./REGISTRY.md) **F-74**.
>
> ⚠️ **O `protocol` é `ws.v2` desde 2026-11-11** (decisão do dono em 2026-11-10):
> o vocabulário emitido são **três** frames (`hello`, `progress`, `answer`) e o
> **cliente passa a pedir** (`{"type":"ask","question":"..."}`). ⇒ ⇒ o `progress`
> sai **antes** da resposta — é o que prova que o WS transporta **evento** e não
> só resposta ⇒ ⇒ e o `ws.v1` (só o `hello`) fica como história.
> Decisão: [`../adr/ADR-0049-o-protocolo-sobe-para-ws-v2.md`](../adr/ADR-0049-o-protocolo-sobe-para-ws-v2.md)
> (✅ aceite 2026-11-10).
>
> ⚠️ **Topologia (decisão do dono, 2026-11-04).** Este PC **deixa de ser o host de produto**: passa a ser o **cockpit** — opera, transporta e guarda o substrato. Os produtos (`hefesto/` · `athena/` · `telegram/`) migram **inteiros** para repos cloud-native num servidor **Linux** dedicado (`docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md`, D-1..D-12). **Medido 2026-11-05:** a migração **ainda não aconteceu** — os três produtos continuam aqui, o VPS `167.233.192.242:22` não responde, e 9 das 10 rotas do tailnet dão **502**. Canónico: `docs/DESIGN-SYSTEM.html` §L10.
>
> **O sujeito do contrato muda; a forma, não.** Duas apps, **um** site. Este
> documento é o que as duas implementam igual, para que o celular tenha **um**
> jeito de falar com o **servidor** — e para que o repo tenha **um** jeito de
> provar que isso funciona. ⇒ o que se herda da topologia anterior é o
> **método** (C-1..C-6, o envelope, o portão), **não** a topologia: a forma
> viaja como dependência versionada
> (`docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md:218`, D-5)
> ⇒ ✅ **medido 2026-11-09: o gate de drift determinístico entre a cópia e o
> canónico EXISTE** — `bridge/scripts/contract-drift-check.py` (o **gate 1.1.0**):
> C1 integridade · C2 proveniência · C3 o canónico avançou · C4 as rotas contra
> os decoradores · C5 as citações contra os símbolos ⇒ sai **≠ 0** se divergir —
> o que fecha a lacuna que a D-5 declarava
> (`docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md:386`) ⇒ ⇒ e
> já guarda o **protocolo WS versionado**
> ([`../adr/ADR-0047-o-protocolo-ws-e-um-artefacto-versionado.md`](../adr/ADR-0047-o-protocolo-ws-e-um-artefacto-versionado.md)).
>
> Regra do repo que este contrato herda: *a spec descreve o que o código
> **deve** fazer; quando o código e a spec discordam, a spec ganha.*
>
> ⛔ **Três decisões que este contrato não toma** (não são do dono dele):
> 1. **o destino dos ~36 scripts de `bridge/scripts/`** que referenciam
>    `openclaw|18789|herdr` (medido 2026-11-05: `git ls-files bridge/scripts`
>    ⇒ **69** tracked; `Select-String -Pattern 'openclaw|18789|herdr'` ⇒ **36**
>    casa) — *sair da máquina não é sair do repo* (`docs/STATE.md:95`);
> 2. **o resíduo autorizado no PC** — a decisão diz «**apenas o gateway
>    hermes**» (`docs/STATE.md:78`), e a máquina tem **hermes + collie + web-ui
>    + roamgate**;
> 3. **o destino das rotas do tailnet** — quem republica `/athena` `/hefesto`
>    `/telegram`, e o que acontece a `/openclaw` e `:8443`.

## 0. O porquê (medido, não escolhido)

| Fato medido | Consequência de projeto |
|---|---|
| **Não existe um "único canal vivo"** — medido 2026-11-05 (`tailscale serve status` · `bridge/scripts/site-probe.py`): das **10** rotas do tailnet, **9** dão **502** e **1** responde **200** (`:8444` → `8787`, 16 124 B); `/knowledge` dá **404** no root e **401** em `/mcp` — o MCP do vault **está vivo** (401 = token recusado, §4), mas a rota **não expõe a raiz**. O número de 2026-10-26 («`/knowledge`: 200 em 92 ms do celular») **envelheceu** | **o canal padrão é HTTPS + bearer**, não SSH e não WebSocket — mas a prova tem de ser **por rota**, e o estado de 2026-11-05 é **502 em 9 das 10** |
| `ssh` do **PC → celular** falha com `socket: No buffer space available` — mas o **TCP 8022 responde em 264 ms** | o **cliente** quebra, não a rede ⇒ a rede não é o canal, e o cliente não é o contrato |
| `ssh` do **celular → PC** conecta (`:22` aberto) mas é recusado (`publickey`) | sem chave registrada ⇒ o TUI **não** pode depender de SSH |
| O gateway OpenClaw está **sem processo** e o WS fecha com **1006 por design** (sem auth) — ⚠️ **medido 2026-11-05: desinstalado** (`Get-ScheduledTask` ⇒ `OpenClaw Gateway`, `OpenClaw Gateway Watchdog`, `OpenClaw Boot Guardian` **ABSENT** · `C:\Users\mathe\openclaw` **ausente** · **0** processos) | **não** construir sobre ele — e agora por **decisão** (`docs/STATE.md:76`), não por doença |
| `api.telegram.org` responde **só por IPv4** (o `curl` padrão tenta IPv6 e leva 000) | qualquer cliente de Telegram neste site **precisa forçar IPv4** |

## 1. Canal

| Item | Regra |
|---|---|
| Transporte | **No servidor**, o TLS é o **do próprio serviço** — o `tailscale serve` local **deixa de ser o plano de dados dos produtos** (`docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md:183`, D-2). **No cockpit**, o invariante continua: `tailscale serve` com bind `127.0.0.1` — **nunca** `0.0.0.0` |
| Rota | uma por app: `/athena`, `/hefesto` — **ao lado** das existentes, nunca no lugar |
| Auth | `Authorization: Bearer <token>`; o token **nunca** no código, nunca no git |
| Superfície assíncrona | `/v1/ws` **em cada produto**, no **mesmo** app FastAPI/uvicorn — **nenhum** serviço novo; o SSE de `/v1/events` **deixa de ser a via de progresso** ([`../adr/ADR-0044-o-ws-substitui-o-sse-e-o-tui-em-go.md`](../adr/ADR-0044-o-ws-substitui-o-sse-e-o-tui-em-go.md) D-1 · D-2). ⛔ **não implementada** — medido 2026-11-08: **nenhum** dos dois produtos tem rota de WS ⇒ ✅ **medido 2026-11-09: implementada nos DOIS** (`hefesto/src/hefesto/service.py:310` · `athena/src/athena/service.py:224`) |
| Auth no WS | o **mesmo** bearer, no header `Authorization` do **handshake** — **nunca** na query string; **um token ⇒ uma sessão WS activa** por produto (o 2.º cliente do mesmo token ⇒ **409**) (D-4). ⚠️ o **portão de 30/h do push do bot** é **pré-requisito** do WS, não uma melhoria posterior (D-6) |
| Prefixo | o servidor MCP do `knowledge` usa `/knowledge/mcp`; a app usa `/athena/<rota>` e o proxy **não** faz strip do prefixo (medido: `--set-path` faz strip) ⇒ o app monta a URL já com o prefixo |
| Idempotência | instalar a rota é idempotente e **verificada por HTTP**, não por `tailscale serve status` — [`bridge/scripts/site-route.ps1`](../../bridge/scripts/site-route.ps1) (`-Path /athena -Port 27210`) |

## 2. Porta e processo

| Item | Regra |
|---|---|
| Porta | loopback, uma por app, **fixa** (a rota do tailnet aponta para ela — se a porta mudar, a rota fica stale e o sintoma é 502 com o servidor vivo). ⚠️ **no servidor** a porta e o bind passam a ser do **serviço** (`docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md:253`, D-8) ⇒ a regra do loopback é a do **cockpit** |
| Bind | `127.0.0.1` sempre **no cockpit** (**nunca** `0.0.0.0`) — ⚠️ **medido 2026-11-05:** o `hermes` escuta em `0.0.0.0` (`8642`); ele **fica** por decisão (`docs/STATE.md:78`), mas ⛔ o resíduo **restante** (collie · web-ui · roamgate) **não** está decidido |
| Processo | um serviço por app, com supervisor (§7) |
| Portas ocupadas | `7317` `8787` `8788` `8642` `18789` `27201` → **não colidir** (medido 2026-10-26) · **re-medido 2026-11-05**: a escutar `27201` · `8787` · `8642`; fechadas `27210` `27211` `27212` `27213` `18789` `7317` `8788` |

## 3. Superfície HTTP (o que o celular chama)

Envelope único, para as duas apps:

```json
{"ok": true, "data": {...}, "error": null, "ms": 42, "degraded": []}
```

| Rota | Método | Athena | Hefesto | Para que serve |
|---|---|---|---|---|
| `/health` | GET | ✅ | ✅ | vivo? **e** o que está degradado. Responde 200 **mesmo** degradado — quem decide é o corpo |
| `/v1/ask` | POST | ✅ | ❌ | a pergunta (Athena: retrieval citado). ⛔ **o Hefesto não tem** — ele é **só leitura**; o disparo é o G0 no Telegram |
| `/v1/status` | GET | ✅ | ✅ | o que o serviço está fazendo agora (job em curso, turno em curso) |
| `/v1/sources` | GET | ✅ | ❌ | de onde veio a última resposta (notas, arquivos, comandos) |
| `/v1/ledger` | GET | ❌ | ✅ | o ledger append-only do Hefesto |
| `/v1/artifacts` | GET | ❌ | ✅ | os artefactos publicados pelo bot |
| `/v1/artifacts/{artifact_id}` | GET | ❌ | ✅ | um artefacto |
| `/v1/diff/{artifact_id}` | GET | ❌ | ✅ | o diff de um artefacto |
| `/v1/events` | GET (SSE) | ✅ | ❌ | ⚠️ **sai de circulação** — o progresso passa ao `/v1/ws` (ADR-0044 D-1). ⚠️ medido 2026-11-08: **ninguém** consumia esta rota |
| `/v1/ws` | WS (upgrade) | ✅ | ✅ | **a** superfície assíncrona: progresso e comando assíncrono (ADR-0044 D-1 · D-2). ✅ **existe nos dois desde 2026-11-09** — o handshake recusa **401** (bearer ausente/errado, e **nunca** na query string) e **409** (um token ⇒ uma sessão); com bearer ⇒ **1 frame** `{"type":"hello","payload":{envelope}}`, e o `protocol` é **comum** ⇒ ⇒ o `service` é o que difere ⇒ ✅ **medido 2026-11-09: o frame é validado contra um schema versionado** — o canónico `ws-protocol.schema.json` (JSON Schema Draft 2020-12) vive na **raiz do repo**, está copiado em `athena/contracts/vendor/` e `hefesto/contracts/vendor/`, e o **`sha256`** está declarado no `contracts/MANIFEST.json` de cada produto ⇒ ⇒ **um `type` novo é uma alteração do schema** ⇒ o gate de drift por hash **reprova** até o canónico e a cópia coincidirem (ADR-0047) ⇒ ⇒ ✅ **medido 2026-11-11: o `protocol` é `ws.v2` e o vocabulário emitido são TRÊS frames** (`hello`, `progress`, `answer`) — **decisão do dono em 2026-11-10** ([ADR-0048](../adr/ADR-0049-o-protocolo-sobe-para-ws-v2.md)) ⇒ ⇒ o **cliente pede** (`{"type":"ask","question":"..."}` — o `#/$defs/request`, que **não** é um frame: ainda não há resposta) e o produto responde `progress` (está a trabalhar) e `answer` (a projecção do turno) ⇒ ⇒ um pedido, uma resposta, uma sessão (o `answer` chega e o servidor fecha limpo, 1000) ⇒ ⇒ ⚠️ o **Hefesto** é **só leitura**: o `ask` responde o estado do loop e **nunca** dispara execução (o disparo fica no Telegram, com o humano) |

⚠️ **O envelope é o contrato comum; as rotas NÃO são.** Este documento **dizia** que as
duas apps implementavam a mesma lista — e a medição de **2026-11-08** mostra que a
**intersecção são 2 rotas** (`/health`, `/v1/status`): a Athena implementa **5** e o
Hefesto **6**, e **4** das do Hefesto **não estavam neste documento**. ⇒ ⇒ **regra:** *o
que é comum escreve-se **comum**; o que é específico de um produto escreve-se **na
coluna do produto** — porque uma lista que diz "as duas" e não é verdade é um **drift
comUNITADO**.*

Regras de comportamento:

- **Erro de backend não é 500 cru**: devolve 200 com `ok:false` e `degraded:["mcp"]` — o
  cliente decide o que fazer, o serviço não morre.
- **Tempo**: todo pedido tem prazo; vencido, devolve `degraded` e o motivo.
- **Escrita no vault**: as tools MCP que mutam são **proibidas** por allowlist
  (`athena/contracts/tool-allowlist.json`); o serviço só lê.
- ⚠️ **Onde vive uma degradação** (regra de **2026-11-08**, ADR-0044 C-2): o `degraded` do
  **envelope** é uma **lista livre** ⇒ é lá que vive a degradação de **transporte**
  (`backpressure` · `resume` · `auth`); o `degraded` do **`Turn`** é um **`enum` fechado**
  (`motor` · `indice` · `bm25` · `dense` · `graph` · `llm` · `grounding`) verificado em
  runtime ⇒ é lá que vive a degradação de **componente**. ⇒ **as duas listas existem e não
  se tocam** ⇒ nenhum estado novo do WS **quebra** o `Turn`.

## 4. Saúde (o que conta como "de pé")

> Um detector que mede a **superfície** em vez do **plano de dados** é pior do
> que não ter detector (C-2).

| Sinal | Veredito | Não é |
|---|---|---|
| `POST initialize` → 200 no MCP | vivo | `netstat LISTENING` |
| HTTP 401 | vivo (token recusado) | morto |
| HTTP 405 | vivo (o endpoint é POST) | erro |
| HTTP 502 | upstream não responde | "serviço parado" (pode ser porta trocada) |
| `GET` em serviço WS-only | 404/timeout **é** resposta do processo | morte |

**A fonte única de veredito é `bridge/scripts/site-probe.py`** (`--json` para
máquina). As duas apps **chamam** essa sonda; elas não reimplementam probes de
transporte.

## 5. Segredo

| Item | Regra |
|---|---|
| Onde | fora do repo: `code_space/_secrets/` no PC; `~/.config/mobile-harness/` no celular. ⚠️ com o produto no **servidor**, o segredo **viaja com ele** ⇒ ⛔ o caminho canónico do segredo **no servidor** não está escrito no repo |
| Resolução | env → arquivo → erro explícito (nunca valor default embutido) |
| No log | **jamais** o valor; só "presente" / "ausente" e o caminho |
| No git | nunca — nem em `.env`, nem em `state.json` versionado |
| Estado do MCP | `knowledge/logs/state.json` (gitignored) — **é o mesmo arquivo** do supervisor e do processo vivo, senão o token diverge (§ REGISTRY F-2) |

## 6. Superfície Telegram

| Item | Regra |
|---|---|
| Quantos bots | **1 bot por subprojeto** (decisão de 2026-10-30) — o `@athenas8bot` é da Athena, o `@HefestoX540bot` é do Hefesto; **1 token, 1 processo, 1 supervisor por bot**. Antes (2026-10-26): 1 bot, 2 namespaces. Ver [ADR-0012](../../docs/adr/ADR-0012-um-bot-por-subprojeto.md) |
| Onde roda | **no servidor** (long polling) — o produto migra **inteiro** (`docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md:183`, D-2); o celular é o cliente do Telegram, não o host do bot. ⚠️ **medido 2026-11-05:** a migração **não aconteceu** ⇒ a superfície ainda é a do PC, e o token real **não existe** ⇒ o bot não corre em lado nenhum |
| Egress | **IPv4 forçado** (o v6 do PC não tem rota para o Telegram) |
| Credencial | **1 por bot**: `code_space/_secrets/telegram-bot-token.env` (Athena) · `code_space/_secrets/hefesto/telegram-bot-token.env` (Hefesto) — ⚠️ são os caminhos **do cockpit**; com o produto no servidor são **outros** ⇒ ⛔ não escritos no repo |
| Segredo por processo | o `TELEGRAM_SECRETS_DIR` é **por processo** — 2 bots, **2 diretórios**. Os **nomes dos arquivos são fixos** (`config.py:159`): o que muda é o **diretório**, não o arquivo. ⚠️ **o diretório carrega 3 arquivos, não 1**: `telegram-bot-token.env` · `telegram-owner-ids.env` · **`minimax.env`** — o mesmo `TELEGRAM_SECRETS_DIR` é lido por `telegram/src/telegram_channel/llm.py:49-58` ⇒ um diretório por bot **sem** o `minimax.env` copiado deixa o canal **responder sem síntese, em silêncio** (`llm.py:108-113`). Uma env global (usuário ou máquina) faria os dois bots trocarem de token no próximo restart. ✅ **medido em 2026-10-30: a env JÁ é definida por processo** — `hefesto/ops/hefesto.service.py:353` (⚠️ **a linha era `:117` na medição de 2026-10-30** — o ficheiro mudou depois, e a env vive agora em `:353`: a cura dos supervisores de **09/11** — `telegram_channel.supervisao` — deslocou o ficheiro; ⚠️ **reancorado outra vez no mesmo dia**, a cura ganhou **+1** linha depois da medição) e `telegram/ops/telegram_channel.service.py:91` (`TELEGRAM_NAMESPACES` → `athena`; ⚠️ era `:76` antes da mesma cura), com 5 testes verdes ⇒ os 2 bots **não** caem no mesmo token. ⇒ ⇒ ⇒ **a âncora é o símbolo** (`env["TELEGRAM_SECRETS_DIR"]` · `env["TELEGRAM_NAMESPACES"]` · `env["TELEGRAM_VAR_DIR"]`): o portão só vê «a linha existe e não está vazia» ⇒ ⇒ ⇒ **uma citação para a linha errada ao lado passa verde.** ✅ **medido em 2026-10-31: o `minimax.env` já foi copiado** para `_secrets/hefesto/` (prova: com `TELEGRAM_SECRETS_DIR` apontando para lá, `llm.load_credentials()` ⇒ `rc=0`) ⇒ o bot do Hefesto não fica sem síntese |
| Estado | o polling escreve num log local; reconexão é do supervisor, não do bot |
| Writes | `/write` cria **rascunho**; nada entra no vault sem aprovação do dono |

## 7. Supervisor

| Item | Regra |
|---|---|
| Como | **task agendada S4U do próprio usuário** (sem admin, sobrevive a logoff) — o padrão já está em `knowledge/scripts/install_task.ps1`. ⚠️ **medido 2026-11-05:** a task S4U do `knowledge` segue **ABSENT** — o supervisor real é o do **Startup** (VBS `knowledge-mcp-supervisor.vbs`) ⇒ o que falta é a task de **boot** (REGISTRY F-3) |
| Quando | no boot **e** a cada 5 min (a repetição é o watchdog) |
| Janela | só reinicia depois de `STABLE_SECONDS` vivo; antes disso, conta e desiste (crash loop não se mascara) |
| Log | arquivo próprio; o supervisor **é** o dono do log |
| Privilégio | supervisor >= serviço (C-3): senão, no reboot, o watchdog não existe — e não reporta falha |

## 8. Superfície TUI (o celular)

| Item | Regra |
|---|---|
| Onde | Termux no celular |
| Canal | **HTTP** para o pedido/resposta e **WSS** para o fluxo assíncrono, com o **mesmo** bearer do serviço (§1) — **não** SSH. ⚠️ **corrigido em 2026-11-08:** esta linha dizia *«**não** SSH, **não** WebSocket»* — a **decisão do dono** (ADR-0044 D-1) **inverteu** a segunda metade. O tailnet continua a ser **via privada** cockpit ⟷ cloud (ADR-0040 D-2) |
| Cliente | um **binário Go ARM64 estático** (`bubbletea`), um por produto — `athena ask "..."` / `hefesto status` falam o **envelope §3** no WS (ADR-0044 D-3). ⚠️ o cliente `curl`+`jq` **actual** (`tui/`: 248 LOC em 4 ficheiros) **nunca correu no aparelho** (medido 2026-11-08: `~/bin` tem só `go`) ⇒ ✅ **medido 2026-11-09: o `tui/` saiu do repo** (`git ls-files tui` ⇒ **0** ficheiros) ⇒ ⇒ o `devbox/phone-tui/` (Python) fica — é o cliente **local do cockpit**, não o cliente do produto ⇒ ⇒ o cliente Go (D-3) continua ***greenfield***, **não** migração |
| Instalação | `adb push` + `cat \| run-as com.termux sh -c 'cat > …'` — **medido 2026-11-08: 2048/2048 bytes** entregues. ⛔ o base64 **inline** (o caminho actual) **não aguenta** um binário: o tecto do Windows está entre **32 000** (passa) e **32 700** (falha) caracteres ⇒ ⇒ o instalador tem de mudar |
| Host | **configurável**, nunca embebido — `BASE="${MOBILE_HARNESS_BASE:-…}"` (⚠️ **medido 2026-11-09: a linha `tui/bin/athena:17` que ancorava isto saiu com o `tui/`** — o `tui/` tem **0** ficheiros no repo ⇒ ⇒ a âncora passa a ser a **decisão** (ADR-0044 D-3), a confirmar no binário Go) ⇒ ⛔ **a porta no servidor segue por decidir** (ADR-0043 Q-5) |
| Por que não SSH | o `ssh` celular→PC é recusado por falta de chave; e depender de SSH traz um daemon de cada lado para um canal que o tailnet já resolve |
| Fallback | ADB (USB) para **operação**, nunca para consumo |

## 9. Falha (o que cada serviço faz quando algo cai)

| Falha | Comportamento exigido |
|---|---|
| MCP do vault cai | responder **degradado**, nomear o que caiu (`degraded:["mcp"]`), **não** inventar resposta |
| Rota do tailnet stale (502) | o serviço detecta (o probe vê 502), realinha a rota ou **diz** que realinhou. ⚠️ **medido 2026-11-05:** **9 das 10** rotas estão neste estado ⇒ o 502 deixou de ser a excepção e passou a ser o **sintoma dominante** |
| Bot do Telegram cai | o supervisor relança; o estado do bot não mora no processo (append-only em arquivo) |
| Segredo ausente | o serviço **não sobe** e diz qual segredo falta (nome, não valor) |

## 10. O que este contrato **não** é

- Não é um framework: é uma lista de regras que as duas apps cumprem igual.
- Não é um serviço novo: os serviços que já existem (knowledge, collie, herdr)
  **não** mudam de porta nem de rota por causa dele. ⚠️ **medido 2026-11-05:**
  `knowledge` (`27201`) e `collie` (`8787`) **escutam**, e o `herdr` **não foi
  desinstalado** (task `herdr.collie` **Running**) ⇒ ⛔ o resíduo autorizado
  no PC **não** está decidido (ver o aviso no topo).
- **Não é a topologia**: o **sujeito** do contrato passa a ser o **servidor**;
  o que se herda é o **método** (C-1..C-6, o envelope, o portão) — e ✅ **medido
  2026-11-09: o gate de drift que o garantiria JÁ EXISTE**
  (`bridge/scripts/contract-drift-check.py`, o **gate 1.1.0**), e **já guarda o
  protocolo WS versionado** (o `sha256` do `ws-protocol.schema.json` no
  `contracts/MANIFEST.json` de cada produto) ⇒ ⇒ a lacuna que a D-5 declarava
  está fechada (`docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md:386`).
- Não é o V2 (`inference/`): nenhum modelo roda no celular por causa disto.
