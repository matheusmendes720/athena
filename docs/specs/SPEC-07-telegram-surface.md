# SPEC-07-TELEGRAM-SURFACE — A superficie do Telegram da Athena

> **Status:** 🟡 em curso · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-1, A-7 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-30 · **Medido:** 2026-10-30
> **Complementa:** [`SPEC-12-interatividade.md`](../../telegram/docs/specs/SPEC-12-interatividade.md)
> (o motor e o molde de custo) · [`ADR-0012`](../../docs/adr/ADR-0012-um-bot-por-subprojeto.md)
> (1 bot por subprojeto) · [`SPEC-06-telegram-surface.md`](../../hefesto/docs/specs/SPEC-06-telegram-surface.md)
> (a outra superfície)

**Entra:** os comandos (`/ask`, `/why`, `/notes`, `/forget`, `/sources`, `/stats`, `/write`); a resposta citada; o `/why` (ransparency do ranking); o `/write` como **proposta**.

**Nao entra:** a recuperacao (e da SPEC-03); o grounding (e da SPEC-04).

| Artefato | Onde | Regra |
|---|---|---|
| `bot.py` | `src/athena/` | comandos |
| `contracts/tool-allowlist.json` | `contracts/` | o que a Athena pode chamar |

> A resposta **sempre** vem com a fonte. E `/write` **propoe** — a decisao
> O-14 ("o agente pode escrever?") continua **aberta**, e 22 das 51 tools
> mutam o vault.

---

## 1. Os 5 comandos vivos

| comando | registro | handler | o que faz |
|---|---|---|---|
| `/ask` | `commands.py:65` | `athena/channel.py:35` | retrieval (BM25+denso+grafo) → síntese MiniMax → citação |
| `/why` | `commands.py:66` | `athena/channel.py:122` | rank de cada braço da **última** recuperação (`session.last_ranks`) |
| `/sources` | `commands.py:67` | `athena/channel.py:135` | notas citadas da **última** resposta (`session.last_sources`) |
| `/stats` | `commands.py:68` | `athena/channel.py:144` | turnos, latência, degradado, nº de fontes |
| `/write` | `commands.py:69` | `athena/channel.py:168` | **propõe**; grava rascunho só no `approved` |

**Cadeia medida:** `bot.py:210` (`find(name)`) → `bot.py:221` (ctx) → `bot.py:223`
(`resolve_handler`, import tardio, `commands.py:129-133`) → `bot.py:229` (handler) →
`bot.py:235-236` (`Reply` → `send_reply`). Se a Athena não estiver instalada, **só o namespace
athena morre** — `bot.py:222-226` responde *"o escopo **athena** não está disponível"*.

---

## 2. Os 2 fantasmas — `/notes` e `/forget`

Declarados em **2 das 4 fontes**, inexistentes nas outras 2:

- **spec**: `SPEC-07-telegram-surface.md:7` (a linha "**Entra:**" — a única que o instrumento lê)
- **stub**: `athena/src/athena/bot.py:15` (`/notes` = *"o subgrafo de 1 hop em torno da
  entidade"*) e `:16` (`/forget` = *"remove o alias aprendido (correcao do dono)"*)
- **não** no registro: `commands.py:63-83` não tem nenhum dos dois
- **não** nos handlers: `athena/channel.py` tem 5 funções com assinatura de comando

### 2.1 `/notes` — **implementar**, mas como *entrada para o Mini App*

O stub já define a coisa certa ("o subgrafo de 1 hop em torno da entidade"), e é exatamente o
uso pesado do dono. Mas o **chat não aguenta o payload**: `athena/src/athena/graph.py:38-39`
permite 400 nós / 800 arestas, e o escopo `6_permanentes/` mediu **91 KB** de JSON.

⇒ `/notes <nota|pasta>` = 1 handler + 1 entrada no registro; a resposta é **texto curto +
botão `web_app`** (o botão "abrir" sai em `bot.py:181-182`, **0 byte** de `callback_data`).

### 2.2 `/forget` — a premissa "é um write destrutivo no vault" **não bate com o stub**

| fonte | o que `/forget` é | file:line |
|---|---|---|
| stub | *"remove o alias aprendido (correcao do dono)"* | `athena/src/athena/bot.py:16` |
| spec | não descreve `/forget`; a preocupação é o **O-14** e "22 das 51 tools mutam o vault" | `SPEC-07:16-18` |

Se `/forget` for o que o stub diz, ele escreve em **`athena/memory/entities.sqlite`**
(`athena/src/athena/core/paths.py:187-189`) — memória **derivada**, fora do vault e fora do
git — e o módulo que faria isso é **stub**: `learn()` levanta `NotImplementedError`
(`athena/src/athena/core/memory.py:114-116`), `lookup()` devolve `None` (`:118-119`).

**E o fato decisivo, medido:** *não existe cliente MCP na Athena*. `grep "tools/call|call_tool"`
em `athena/src/` = **0**; só existem o probe `initialize`
(`athena/src/athena/core/mcp.py:62-98`) e o `tools/list` de `athena/scripts/list_mcp_tools.py`.
O próprio repo registra isso (`athena/docs/DESIGN-drilldown.md:137`): *"a allowlist é verificada
e **não é obedecida por ninguém**"*.

⇒ `/forget` como **write no vault** é um **projeto** (cliente MCP + allowlist obedecida + O-14
fechado), não um comando.

⚠️ **mas ele não pode simplesmente desaparecer da spec**: a regra do repo é explícita
(`docs/app-foundation/CONTRACT.md:9-10`) — *"a spec descreve o que o código **deve** fazer;
quando o código e a spec discordam, a spec ganha"* ⇒ **apagar um requisito para a contagem de
divergências cair é o caminho errado** (é o mesmo erro de medir a superfície em vez do
caminho de dados). As saídas são **3**, e a escolha é do dono:

| # | saída | o que custa |
|---|---|---|
| (a) | **implementar** o `/forget` do stub (o alias aprendido — memória derivada, **fora do vault**, seguro **sem** gate de aprovação) | a M4: `memory.py:114-119` (`learn()` levanta `NotImplementedError`, `lookup()` devolve `None`) + 1 entrada no registro |
| (b) | **registrar** a divergência na `EXCECOES` do instrumento (`check_command_registry.py:65`), **com o porque** | 1 linha — e o porque é *"existe na spec; o módulo M4 é stub; o item de plano é a M4"* |
| (c) | **mudar a spec**: declarar que o `/forget` de write no vault **não entra no v0** | 1 linha na spec — e o porque é *"o cliente MCP não existe ⇒ a allowlist de 22 tools de escrita não tem quem a obedeça"* (`athena/docs/DESIGN-drilldown.md:137`) |

---

## 3. O "single-thread stateful" — o que existe e o que falta

### 3.1 O que existe

`SessionStore` — sessões por `chat_id`, **em memória**, por processo
(`telegram/src/telegram_channel/context.py:41-54`; criado uma vez por `Channel`,
`telegram/src/telegram_channel/bot.py:147`). `Session` (`context.py:25-38`): `last_question`,
`last_answer`, `last_sources`, `last_candidates`, `last_ranks`, `last_latency_ms`, `turns`,
`degraded`, `extra`.

### 3.2 O que "stateful" **não** significa hoje — 4 medições

1. **Não há memória conversacional.** `/ask` faz `plan_for(question, {})` e `retrieve(question, plan)`
   (`athena/channel.py:42-43`); `plan_for(query, policy)` **não recebe histórico**
   (`athena/src/athena/planner.py:54`). Logo *"e o grafo **dela**?"* não tem antecedente — o
   anaphora não resolve. **É o furo central do "single-thread stateful".**
2. **Não há histórico — só o último turno.** `last_question` é uma string (`context.py:30`),
   não uma lista. `session.extra` (`context.py:38`) é o dict livre onde caberia um `turns_log`.
3. **O re-rank (S6) é global, não da sessão.** O sinal vai para `athena/memory/feedback.jsonl`
   (`athena/src/athena/feedback.py:49-51,58-76`) e o derivado para
   `athena/config/feedback-features.json` (`:53-55,136-144`), **chaveado por caminho de nota**
   (`:119`), não por chat. ⇒ o S6 é um *prior global sobre o vault*, não estado do thread.
4. **A sessão é só memória.** Reiniciar o bot zera tudo — ADR-0002 D3: *"`/sources` depois de
   um restart devolve vazio"* (`docs/adr/ADR-0002-canal-estado-stack.md:120-123`).

### 3.3 O mínimo que "stateful" exige

- **histórico de turnos**: `Session.turns_log` limitado (~20), com pergunta, resposta, ids
  citados, ts. O custo é 1 campo; o custo **real** é o **tamanho do prompt** (a chamada ao
  MiniMax é por turno, `athena/src/athena/answer.py:127-131`).
- **anaphora resolvido deterministicamente**: quando a pergunta contém deítico ("dela", "dele",
  "isso", "a nota") e há `last_answer`, reescrever a query com o(s) caminho(s) citado(s) do turno
  anterior. Sem LLM: é expansão de termo, como o motor já faz (`vaultsearch.py:599+`).
- **re-rank**: manter a penalização **global** (é propriedade do vault) e decidir se a
  **expansão** é global ou por thread (hoje é global).
- **persistência**: o `SessionStore` em memória sobrevive a restart? Hoje não. Com 1 dono e
  1 bot isso é opcional; se a sessão virar o contexto do grafo, vale um JSONL em disco
  append-only, como o ledger (`hil.py:166-169`).

---

## 4. A degradação — e o MCP que **não está no caminho**

### 4.1 O que o contrato exige

| regra | file:line |
|---|---|
| envelope único `{"ok","data","error","ms","degraded"}` | `docs/app-foundation/CONTRACT.md:45` |
| `/health` responde **200 mesmo degradado** — quem decide é o corpo | `CONTRACT.md:51` |
| "Erro de backend não é 500 cru: devolve 200 com `ok:false` e `degraded:["mcp"]`" | `CONTRACT.md:58-59` |
| "MCP do vault cai ⇒ responder **degradado**, nomear o que caiu, **não** inventar resposta" | `CONTRACT.md:127` |
| tempo: todo pedido tem prazo; vencido ⇒ `degraded` + motivo | `CONTRACT.md:61` |

### 4.2 O que o código faz — e a má notícia

**a) `degraded:["mcp"]` nunca é produzido.** `athena/src/athena/service.py:76-79` (`_envelope`)
e `/health` em `:96-114` devolvem 200 com o corpo — mas a lista degradada só recebe `"indice"`
quando o arquivo do índice falta (`:100-103`). O MCP aparece **só como string de URL** (`:110`
`"mcp": paths.mcp_url()`), **nunca é sondado**.

**b) O instrumento que sabe dizer o que houve existe e não está no caminho do serviço.**
`athena/src/athena/core/mcp.py:62-98` classifica em 5 vereditos — `alive` / `token-errado` /
`rota-stale` (502 = headless relançado noutra porta, `:86-90`) / `caido` / `metodo-errado`
(`:35-40`). `athena/src/athena/core/doctor.py:228-251` usa-o no check `mcp.plano_dados` — mas o
doctor é **CLI**, não serviço.

**c) O MCP não está no caminho do `/ask`.** `retrieve()` lê `athena/retrieval/index.sqlite` em
read-only (`athena/src/athena/retrieve.py:191`) — um **snapshot de 2026-10-26 09:04**
(`telegram/docs/specs/SPEC-10-anexo-viabilidade.md:33`). ⇒ **hoje, se o MCP cai, `/ask` não
degrada nada: ele serve índice velho com cara saudável.** É o modo de falha que o CONTRACT §9
e o ADR-0002 D3 (`:118`) proíbem.

**d) O Telegram não usa envelope.** `athena/channel.py` devolve `Reply` com prosa: a degradação
é a linha `_degradado: …_` (`:50-53`) e o aviso `⚠️ sem síntese ({res.error})` (`:75`). A lista
vive em `session.degraded` (`:47,:64`) e sai no `/stats` (`:150`).

**e) O Mini App também não usa envelope.** `/api/graph` devolve o payload cru
(`telegram/src/telegram_channel/miniapp.py:144`), `/api/artifacts` devolve `{"artifacts":[…]}`
(`:106-110`), os erros são `HTTPException` (401 `:93`, 403 `:95`, 400 `:133`, 503 `:137`, 404
`:143`), e o `/health` do app (`:81-84`) devolve `{"ok":true,"service":"telegram-miniapp",…}` —
**sem envelope e nunca degradado**.

**Vocabulário de degradação medido hoje (7 valores, 3 produtores):** `motor`
(`athena/src/athena/retrieve.py:176`), `indice` (`athena/src/athena/retrieve.py:180`), `bm25`/`dense`/`graph` (`athena/src/athena/retrieve.py:209`),
`llm` (`answer.py:137`), `grounding` (`answer.py:142`).

### 4.3 O que o bot deve responder quando a porta externa cai

**Regra:** o bot nomeia **o que** caiu e **o veredito**, e **não serve conteúdo velho como se
fosse atual**.

1. **Hoje** (o MCP está fora do caminho do `/ask`): a degradação honesta é *"índice de
   2026-10-26, o vault pode ter mudado"* — **não** `mcp`. O `index.mtime` já existe no payload
   do grafo (`graph.py:125-131`).
2. **Quando o `/notes` passar a ler o vault ao vivo** (que é o que "ver as notas" exige), o MCP
   vira load-bearing. Aí: `degraded: ["mcp"]` **+ o veredito** (`rota-stale` ≠ `caido` ≠
   `token-errado` — o conserto é diferente) e **não** entrega o conteúdo da nota.
3. **No chat** (sem envelope, por natureza): usar a **mesma lista** que o `session.degraded` já
   carrega, no formato que o repo já usa (`athena/channel.py:50-53`), mais o veredito do probe.
   Ex.: `⚠️ vault indisponível (mcp: rota-stale) — o índice é de 2026-10-26, posso mostrar o snapshot`.
4. **No Mini App:** **adotar o envelope** (`CONTRACT.md:45`) nas rotas do app — ⚠️ **mas não
   na rota do grafo**: o `graph-export.v1` é um **contrato versionado** cujo schema **proíbe
   chave extra na raiz** (`athena/contracts/graph-export.v1.json:7-8`), e o front lê
   `data.nodes` / `data.scope.prefix` / `data.index.truncated` **direto**
   (`telegram/web/index.html:170-190`) ⇒ embrulhar em `data.payload` **quebra** o front, o
   teste (`telegram/tests/test_channel.py:646-650`) e o contrato. ⇒ **1 contrato por rota**: o
   export do grafo mantém o seu (`graph-export.vN`, **sem** envelope); o envelope do
   CONTRACT §3 vale para as **outras** rotas do app.
5. **Produção única:** um `athena/src/athena/degrade.py` com o vocabulário e a ponte
   `probe_mcp`, consumido por `retrieve`, `answer`, `service` e `miniapp`. Hoje são 3 produtores
   e 3 formatos.

---

## 5. As rotas do Mini App

### 5.1 O que já existe

| rota | file:line | contrato |
|---|---|---|
| `GET /app` | `miniapp.py:74-79` | o HTML de `telegram/web/index.html` |
| `POST /api/session` | `miniapp.py:86-100` | `initData` → token de sessão; 401 (`:93`), 403 não-dono (`:95`) |
| `GET /api/artifacts` | `miniapp.py:102-110` | lista **sem filtro de namespace** ⇒ 2 bots listam os artefatos um do outro |
| `GET /api/artifact/{id}` | `miniapp.py:112-119` | 404 expirado (`:117`) |
| `GET /api/graph?scope=<prefix>&depth=1` | `miniapp.py:121-144` | 401 (`:131`), 400 scope vazio (`:133`), 503 athena ausente (`:137`), 400 depth≠1 (`:141`), 404 prefixo sem notas (`:143`), 200 payload (`:144`) |
| `GET /api/config` | `miniapp.py:146-150` | nome + TTL |

Front-end: `telegram/web/index.html:170-192` `showGraph(prefix)` → `'/api/graph?scope='+prefix+'&depth=1'`
(`:171`); `main()` (`:194-208`) lê `ns`, `act`, `art` e **`scope`** da query (`:201`).

**Medido em 2026-10-30 contra o índice real** (`athena/retrieval/index.sqlite`; o **arquivo** do
índice tem mtime `2026-10-26T09:04:00Z`, e o `index.mtime` do payload é o **mtime da nota mais
recente do escopo** = `2026-10-18T01:06:58Z`): `scope=3_indice` → **200, 180 notas, 549 arestas,
`truncated:false`**; prefixo inexistente → 404; `depth=2` → 400; sem token → 401.
⚠️ o **teste** do canal stuba o export (`telegram/tests/test_channel.py:630-644`) ⇒ o número
**não** vem do teste, e sim de `athena.graph.export()` direto.

### 5.2 O que falta para "ver o grafo de uma NOTA" — 3 restrições medidas

**(a) As arestas saem dos ids do escopo, e as duas pontas têm de estar dentro do prefixo.**
`graph.py:114` chama `_edges(con, ids)` e a query é `src_id IN (ids) AND dst_id IN (ids)`
(`:150-153`) ⇒ o vizinho de uma nota que vive **fora** da pasta dela é **invisível**. Para um
ego-graph isso é o caso normal, não a exceção.

**(b) `scope.kind` é `const`.** `athena/contracts/graph-export.v1.json:17` →
`"kind": { "const": "path-prefix" }`, com `additionalProperties:false` no scope (`:15`) e na
raiz (`:8`), e `scope.required = ["kind","prefix"]` (`:14`). ⇒ **o escopo de nota não cabe no
v1**, e mutar o v1 invalida um contrato já em uso — o v1 é validado por teste
(`athena/tests/test_graph.py:101-109`).

**(c) O payload é versionado.** `graph.py:32` `VERSION = "graph-export.v1"`, o payload carrega
`"version"` (`graph.py:122`) e o schema fixa `"const": "graph-export.v1"`
(`graph-export.v1.json:10`). Cliente novo ⇒ contrato novo.

**Um quarto furo que ninguém mediu:** o front-end já aceita `?scope=` (`index.html:201`), mas
**nenhum código produz esse parâmetro** — `miniapp_url()`
(`telegram/src/telegram_channel/apps.py:18-31`) só monta `ns`, `art`, `act` (`:26,:28,:30`) e
**não tem argumento `scope`**. As únicas ocorrências de `scope=` no repo são o próprio fetch
do front (`:171`) e os testes. ⇒ **o botão de grafo não existe.**

### 5.3 A proposta — caminho, versão, payload

```
GET /api/graph?scope=<prefixo>&depth=1   → continua devolvendo v1  (nenhum cliente quebra)
GET /api/graph?note=<notes.id>&depth=1   → devolve v2
```

⚠️ **duas correções de forma, medidas em 30/10:**

1. **A rota nasce no app da ATHENA, não no app partilhado** — o ADR-0012 D3 decidiu *"rota
   nova (não a `/telegram` → 27212) e chave própria"*. ⇒ a v2 do grafo é do **bot da Athena**,
   com a **rota e a chave dele**; o `?ns=` do app partilhado é o que a decisão **mata**.
2. **`?note=` cai na guarda existente** `if not scope.strip(): 400`
   (`telegram/src/telegram_channel/miniapp.py:132-133`) — e o teste a asserta
   (`telegram/tests/test_channel.py:625-626`) ⇒ a rota nova precisa do **seu** parse, ou a
   guarda passa a olhar para os dois parâmetros.

`<notes.id>` é o id do índice (inteiro), não o path — o id é a identidade e o path é o rótulo
(`nodes[].id = notes.id`, `graph.py:110`).

**Versão — `graph-export.v2`, arquivo novo `athena/contracts/graph-export.v2.json`** (não
editar o v1: `kind` é `const` e `additionalProperties:false` em dois níveis; o v1 fica, e o v1
continua testado).

```json
{
  "version": "graph-export.v2",
  "scope": { "kind": "note", "id": 1104, "path": "3_indice/Cluster-Connectome-MOC.md" },
  "depth": 1,
  "center": { "id": 1104, "path": "…", "title": "…", "type": null },
  "index": { "notes": 1321, "mtime": "2026-10-26T09:04:00Z", "truncated": false },
  "nodes": [ { "id": 1104, "path": "…", "title": "…", "type": null, "hops": 0 } ],
  "edges": [ { "source": 1104, "target": 194, "direction": "out" },
             { "source": 66,   "target": 1104, "direction": "in"  } ]
}
```

**As regras que o payload impõe:**
- `scope.kind` ∈ {`path-prefix`, `note`} — no v2, `note` traz `id` (int) **e** `path` (rótulo);
  `path-prefix` continua trazendo `prefix`.
- **`edges` são *incidentes* à nota, nas duas direções**, e a outra ponta **pode** estar fora
  da pasta — é a correção de (a).
- `nodes[].hops` (0 = centro, 1 = vizinho) substitui a regra implícita "as duas pontas
  dentro"; o centro entra sempre, mesmo sem aresta resolvida.
- `depth` continua `const: 1` (`graph.py:34-35`; `InvalidDepth` em `:46-47`).
- **`index.truncated` é obrigatório e honesto** — o v2 traz **teto próprio** e **tem de
  declarar o corte**, nunca esconder.
- `dst_id IS NULL` continua fora (`graph.py:151`).
- `nodes[].type` **anulável** (só 42% das notas têm `type` — `graph.py:61-68`).

**De onde sai o `note_id` no chat:** o `retrieve` devolve o **path** (`Candidate.note`,
`athena/src/athena/retrieve.py:216`) e o `chunk_id`, **não** o `notes.id`. ⇒ 1 lookup indexado
`SELECT id FROM notes WHERE path = ?` (`notes.path` é UNIQUE). Dentro do Mini App **não há
lookup**: os ids já estão no payload, e a navegação nó→nó é `?note=<id>` na URL — **0 byte de
`callback_data`**.

---

## 6. A relação com o Hefesto — a aprovação **já é uma ação HIL**

**A substância já funciona — só a frase da spec está errada.** Medido, ponta a ponta:

1. `/write` cria a ação `kind="athena.write"` no **mesmo** `ApprovalRegistry`
   (`athena/channel.py:173-180`) e emite `hil:{id}:yes` / `hil:{id}:no` (`:186-187`);
2. o clique vai para `bot.py:262` → `_handle_hil` (`:387-397`) → `_decide` (`:421-440`) →
   `ApprovalRegistry.decide` (`hil.py:113-136`);
3. `decide()` grava a linha de auditoria (`hil.py:148-169`) e o canal despacha o efeito
   (`bot.py:437-439` → `apps.py:34-52`);
4. `apps.py:40` tira o namespace do `kind` (`"athena.write"` → `athena`) e resolve
   `athena.channel:approved` (`apps.py:55-57`) → `athena/channel.py:217-229` grava o rascunho
   em `_athena/inbox/`;
5. o Mini App faz o **mesmo** caminho: `sendData` → `bot.py:399-419` → o **mesmo** `decide()`.

⇒ **A aprovação de escrita da Athena já é uma ação HIL no chat da Athena.** O que falta são
**3 correções mecânicas**:

| defeito | file:line | correção |
|---|---|---|
| ~~a spec nomeia um **comando** (`/approve`) que é do Hefesto~~ | **RESOLVIDO em 30/10**: o requisito vive em `SPEC-07-telegram-surface.md:433` e **já não** cita `/approve` (a linha citada antes, `:22`, era do texto de 26/10) | ✅ **fechado** — sobram só o rótulo do ledger (gap #11) e a recusa (gap #12). ⚠️ o check ainda dispara porque **varre o texto inteiro** da spec ⇒ foi para as `EXCECOES` do instrumento **com o porque** |
| o ledger rotula a **aprovação** como `hefesto.decision` | `telegram/src/telegram_channel/hil.py:157` — é um **ternário**: `"hefesto.decision"` **só** quando o evento é `approved`/`rejected`; o resto usa `action.kind` | derivar: `athena.write` → `athena.decision` (não é *replace* — é um mapa por namespace). ⚠️ o `action_kind` ao lado (`hil.py:158`) **já** carrega o certo ⇒ o dado não se perde, só o rótulo mente |
| a recusa diz *"`/approve` recusado"* em qualquer namespace | `telegram/src/telegram_channel/bot.py:430` | nomear a **ação**, não o comando |

⚠️ **Se** a env por processo **não** existisse, `/approve` no registry **compartilhado** seria
um bug: o `find()` itera `visible_commands()` (`commands.py:113-126`) e, **sem**
`TELEGRAM_NAMESPACES` definida por processo (`commands.py:96-102`), o `visible_commands()`
devolve o registro inteiro ⇒ o `find()` de `bot.py:210` (`find(name)`, **sem** namespace)
devolveria a primeira correspondência e o do Hefesto ganharia. ✅ **medido 30/10: a env É
definida por processo** (`telegram/ops/telegram_channel.service.py:76` → `athena` ·
`hefesto/ops/hefesto.service.py:118` → `hefesto`) ⇒ o risco **não** é o `find()` ser plano por
natureza: era o **deploy** — ✅ **e o deploy está feito (31/10)**: os 2 bots estão no ar com o seu
token, e o **menu real** de cada um prova a separação (`getMyCommands`: `@athenas8bot` ⇒ **7**,
`@HefestoX540bot` ⇒ **12**).

---

## 7. Os botões

### 7.1 O fato que decide o desenho

**Um botão `web_app` não consome byte de `callback_data`.** `bot.py:124-126` monta
`InlineKeyboardButton(text=…, web_app=WebAppInfo(url=…))` — **sem** `callback_data`.

⇒ **O caso pesado do dono (ver notas, uma subpasta, o grafo de uma nota) é 100% Mini App e
custa 0 byte.** O botão "abrir" já sai automático quando há artefato (`bot.py:178-183`).

### 7.2 Bytes medidos dos botões que existem

| botão | `callback_data` | bytes | file:line |
|---|---|---|---|
| Aprovar / Rejeitar | `hil:a_1a2b3c4d:yes` | **18** | `athena/channel.py:186-187`; id = `a_` + 8 hex (`hil.py:65-68`) |
| errado | `fb:a_1a2b3c4d:wrong` | **19** | `athena/channel.py:113` |
| incompleto | `fb:a_1a2b3c4d:incomplete` | **24** | `athena/src/athena/channel.py:124` |
| sugestão de texto livre | `route:a_1a2b3c4d` | **16** | `bot.py:265-267,330-347` |
| ver artefato | `view:art_0123456789` | **19** | `bot.py:272-273`; id = `art_` + **10 hex** = 14 chars (`telegram/src/telegram_channel/artifacts.py:45-48`) |

### 7.3 O conjunto proposto

| # | botão | primitiva | `callback_data` | bytes | quando |
|---|---|---|---|---|---|
| 1 | 🗂 **abrir a nota** | `web_app` | — | **0** | resposta do `/ask`, por fonte citada |
| 2 | 🗺 **ver o grafo da nota** | `web_app` | — | **0** | idem → `?note=<id>` (rota v2) |
| 3 | 🗺 **ver o grafo da pasta** | `web_app` | — | **0** | `/notes <pasta>` → `?scope=<prefixo>` (rota v1, já existe) |
| 4 | ⤴️ **abrir o grafo no chat** | inline + callback | `nav:g:<notes.id>` | **10** | ponte do `/ask` para a tela (único botão novo de callback) |
| 5 | ↩️ **ver a última resposta** | inline + callback | `nav:b` | **5** | quem quer voltar ao último turno |
| 6 | 👎/🧩 | inline + callback | `fb:<id>:<verdict>` | 19 / 24 | **já existe** (`athena/channel.py:112-115`) |
| 7 | ✅/❌ | inline + callback | `hil:<id>:<verdict>` | 18 | **já existe** (`athena/channel.py:186-187`) |

Orçamento: o pior botão novo são **10 bytes** de 64 — folga de 54. A gramática `nav:<v>:<id>`
cumpre a regra do SPEC-12 (id **opaco e estável**, nunca caminho); `notes.id` é um inteiro
estável, ideal.

**Custo de implementação do #4:** um ramo novo em `bot.py:on_callback` (hoje trata `hil`
`:262`, `route` `:265`, `fb` `:268`, `view` `:271`) + o lookup `path → notes.id` no `/ask`.

---

## 8. GAPS (medidos em 2026-10-30)

| # | item | gap medido | file:line | custo |
|---|---|---|---|---|
| 1 | `/notes` | declarado na spec e no stub; ausente no registro e nos handlers | `SPEC-07:11` · `athena/src/athena/bot.py:15` · `commands.py:63-83` | médio — 1 handler + 1 registro + 1 rota v2 |
| 2 | `/forget` | declarado; **e contraditório**: o stub diz "alias aprendido" (memória derivada), a spec falava em write no vault; o módulo M4 é stub | `athena/src/athena/bot.py:16` · `athena/src/athena/core/memory.py:157` · `SPEC-07:439` | **baixo** para sair (2 linhas) · **alto** para virar write no vault |
| 3 | cliente MCP da Athena | **não existe** ⇒ a allowlist (22 tools de escrita) é verificada e **não obedecida por ninguém** | `athena/docs/DESIGN-drilldown.md:137` · `athena/contracts/tool-allowlist.json:53-78` | **alto** — cliente + allowlist + O-14 |
| 4 | `degraded:["mcp"]` | o envelope existe mas o MCP só é **ecoado como URL**; nunca sondado no serviço | `athena/src/athena/service.py:100-110` · `athena/src/athena/core/mcp.py:62-98` | médio — 1 producer + 1 consumer |
| 5 | Mini App sem envelope | rotas do app devolvem payload cru / `HTTPException`; `/health` não tem `degraded` | `telegram/src/telegram_channel/miniapp.py:81-84,102-144` | médio |
| 6 | snapshot servido como atual | `/ask` lê o índice de 2026-10-26 e não carimba nada | `athena/src/athena/retrieve.py:191` | **baixo** — carimbar `index.mtime` |
| 7 | ego-graph de nota | export é prefix-scoped e as arestas exigem as **duas** pontas no prefixo | `athena/src/athena/graph.py:87,114,150-153` | médio — filtro + payload + **v2** |
| 8 | `scope.kind` é `const` | o escopo de nota não cabe no v1 (`additionalProperties:false` em 2 níveis) | `athena/contracts/graph-export.v1.json:8,15,17` | médio — contrato v2 novo |
| 9 | botão de grafo nunca emitido | `miniapp_url()` não tem `scope`/`note`; o front lê um `scope` que ninguém produz | `telegram/src/telegram_channel/apps.py:18-31` · `telegram/web/index.html:201` | **baixo** — 2 parâmetros |
| 10 | artefatos cruzam os bots | `/api/artifacts` lista sem filtro; `artifact_dir()` é compartilhado | `miniapp.py:102-110` · `telegram/src/telegram_channel/config.py:90-92` | **baixo** — filtro por `meta["ns"]` (o `meta` **já** carrega `ns`) |
| 11 | ledger rotula a **aprovação** de "hefesto" | o `kind` é um **ternário** (`hil.py:157`): só `approved`/`rejected` são rotulados "hefesto.decision"; o resto usa `action.kind` | `telegram/src/telegram_channel/hil.py:157-158` | **baixo** — 1 mapa por namespace |
| 12 | recusa cita comando inexistente | *"`/approve` recusado"* em qualquer namespace | `telegram/src/telegram_channel/bot.py:430` | **baixo** — 1 linha |
| 13 | `/approve` é de outro app | **RESOLVIDO em 30/10** — o requisito (`SPEC-07:433`) não cita mais `/approve` ⇒ a dependência cross-app saiu do **requisito**; o que resta é o rótulo do ledger (gap #11) e a recusa (gap #12) | `SPEC-07:433` · `commands.py:65-82` | ✅ **fechado** |
| 14 | histórico de turno | `last_question` é string, não lista; `plan_for` não recebe histórico | `telegram/src/telegram_channel/context.py:30,38` · `athena/src/athena/planner.py:54` | médio — log limitado + desambiguação determinística |
| 15 | re-rank é global | penalidade e expansão chaveadas por path de nota, não por chat/sessão | `athena/src/athena/feedback.py:119,172-184` · `athena/src/athena/retrieve.py:188-189,227-248` | médio — decidir escopo |
| 16 | sessão só em memória | restart zera `/sources` | `context.py:41-54` · `docs/adr/ADR-0002-canal-estado-stack.md:120-123` | médio — JSONL append-only |
| 17 | ✅ **o menu já não mente — FEITO e PROVADO em 31/10** — o filtro existe (`commands.py:105-110`) **e** `TELEGRAM_NAMESPACES` **é** definida por processo (`telegram/ops/telegram_channel.service.py:76` → `athena`; `hefesto/ops/hefesto.service.py:118` → `hefesto`; 5 testes verdes) ⇒ cada bot anuncia só o catálogo dele. ✅ **medido no Telegram real** (`getMyCommands`): o `@athenas8bot` publica **7** (5 da Athena + `start` + `help`) e o `@HefestoX540bot` **12** — **nenhum vaza o do outro** | `commands.py:105-110` · `telegram/ops/telegram_channel.service.py:76` | **P** — feito |
| 18 | Mini App não pergunta nada ao bot | `on_web_app_data` só lê `action_id`/`verdict` | `telegram/src/telegram_channel/bot.py:417-419` | médio — `sendData` novo |
| 19 | `sendChatAction` no bot da Athena | cooldown **global** medido (275 453 ms) queimarava a fila | `telegram/docs/specs/SPEC-12-interatividade.md:59` · `hefesto/src/hefesto/channel.py:239` | **zero** — a Athena **não** deve usar |
| 20 | o `note_id` é jogado fora | `Candidate` guarda só `note=r.get("path")`; o `notes.id` sobrevive só como contagem | `athena/src/athena/retrieve.py:30-44,216,253` | **P** — 1 campo |
| 21 | `cite.py` órfão no Telegram | `Citation`/`anchor`/`evidence_hash` **nunca** chegam ao Telegram; o chat mostra `S1` (ordinal por turno) | `athena/src/athena/answer.py:40,58-67` · `athena/src/athena/channel.py:24-32` | médio — o "abrir a nota" precisa do path real |

---

## 9. DECISÕES DO DONO

| # | pergunta | impacto |
|---|---|---|
| 1 | **`/notes` existe?** Implementar (entrada para o Mini App, com v2) ou remover da spec | implementar: fecha os gaps #1, #7, #8, #9 e materializa *"acesso direto ao vault a partir do Telegram"*; remover: 1 linha, e o caso de uso pesado fica só no `/ask` |
| 2 | **`/forget` é o alias (M4) ou o write no vault?** | alias: seguro, sem gate, mas exige implementar M4; write no vault: exige cliente MCP + allowlist obedecida + **O-14 fechado** |
| 3 | **A aprovação de escrita da Athena é ação HIL (não comando)?** | se for HIL: 3 correções mecânicas (§6) e a divergência #5 do instrumento vira `EXCECOES`; se for comando: precisa de registro filtrado por bot e cria ambiguidade com 2 propostas pendentes |
| 4 | **A leitura do vault ao vivo passa pelo MCP, ou o snapshot do índice serve?** | ao vivo: o MCP entra no caminho e a degradação vira `degraded:["mcp"]`+veredito; snapshot: barato, mas o bot serve índice de 2026-10-26 sem carimbo (gap #6) |
| 5 | **O `degraded` do Mini App passa a ter o envelope do CONTRACT §3?** | sim: o browser ganha `ok`/`degraded` e um 503 deixa de ser a única pista; não: o chat e o browser falam em 3 formatos |
| 6 | **A v2 do grafo é `scope.kind: "note"` com `id`, ou um `center` à parte?** | `scope.kind` unifica o escopo (2 formas, 1 campo); `center` separado deixa `scope` intocado e é mais conservador |
| 7 | **O teto de nós/arestas do ego-graph é 40/80 (o do motor) ou outro?** | o motor corta o ego de qualquer hub — o corte é obrigatório, o valor define o quão útil a tela é |
| 8 | **O histórico de turnos é por sessão em memória, ou em disco (JSONL)?** | em disco: `/sources` sobrevive a restart e o thread vira auditável; em memória: zero custo, e o hole de D3 continua |
| 9 | **A expansão "incompleto" (S6) é global ou por thread?** | global (hoje): todo "incompleto" marca entra em toda query; por thread: o sinal é do dono daquela conversa |
| 10 | **O `kind` do ledger deriva da ação (`athena.decision`) ou fica `hefesto.decision`?** | derivar: a trilha da Athena fica legível no mesmo arquivo; ficar: 2 bots escrevem no mesmo JSONL com o mesmo rótulo |
| 11 | **O Mini App da Athena é o do canal (27212) ou um por bot?** | o `initData` do bot A **não** abre o app do bot B — a chave HMAC é o token (`initdata.py:57`); com 1 bot por app são 2 chaves + 2 rotas |
| 12 | **O `set_my_commands` filtra por namespace?** | ✅ **respondida em 30/10** — o filtro **existe** (`commands.py:105-110`, usado em `bot.py:490`) **e a env é definida por processo** ⇒ o `@athenas8bot` **não** anuncia o Hefesto. O que falta é o **deploy** do supervisor do Hefesto |

---

- [ ] `/ask` sempre devolve citacao ou "nao achei".
- [ ] `/why` mostra o rank de cada braco e o subgraph percorrido.
- [ ] `/write` **não grava sem a ação HIL do botão Aprovar** (não `/approve` — §6).
- [ ] O bot nao expoe nenhuma tool do tier `write`.
- [ ] **A resposta diz a idade do índice** quando ela é servida (gap #6).
- [ ] **O `kind` do ledger deriva do `action.kind`** (gap #11).

| Caso | Por que importa |
|---|---|
| `get_or_create_*` chamada como se fosse leitura | cria nota sem querer |
| `fetch` habilitada | traz conteudo da internet para o contexto |
| `search_and_replace` com regex `.*` | reescreve o arquivo inteiro |
| `sendChatAction` no bot da Athena | o cooldown global queima a fila do outro bot (gap #19) |
