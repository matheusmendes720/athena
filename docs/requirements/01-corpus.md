# 01 — O corpus: o que o dono pediu, e onde cada coisa vive

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Fonte primária:** [`../../../docs/SOURCES.md`](../../../docs/SOURCES.md) ·
> chat "Telegram orchestration" (`chat-telegram orchestration_.txt`, 6 811 linhas, **33 turnos USER**) ·
> chat "Meta Vibe Coding Mobile" (`chat-branch·Meta Vibe Coding Mobile.txt`, 439 linhas, 12 turnos)
> **Complementa (não substitui):** [`../GAP-requirements.md`](../GAP-requirements.md) (a vista anterior, A-01..A-16)

---

## 0. O método — e as **duas** naturezas de origem

Cada item do corpus é uma linha: `RQ-<NN>` · o que é · **origem** · camada · estado · cobertura.

⚠️ **A origem tem duas naturezas, e o corpus obriga a distinguê-las.** Isto não é um detalhe
formal: muda o que "origem" significa para o valor da prova.

| marca | o que é | o que prova | o que **não** prova |
|---|---|---|---|
| **P** | o **pedido** do dono — uma linha `### USER` | que o dono **quis** aquilo | que ele **sabia** o que estava a pedir |
| **R** | uma **resposta** do assistente — uma proposta que o dono **aceitou** ao continuar | que a **ideia** foi posta em causa e aceite | que a ideia **foi pensada por conta própria** |

⇒ **A wave 1 é quase toda `R`.** O dono não desenhou HyDE; o assistente propôs e o dono respondeu
*"continue expandindo!!"* (`chat-telegram orchestration_.txt:917`) — a aceitação
é **por continuação**, nunca por frase. ⇒ um item `R` herda **a autoridade da fonte que o
originou**: o transcript, que per [`../../../docs/SOURCES.md`](../../../docs/SOURCES.md) §2 é
fonte de **desenho**, não de **decisão**.

⇒ **A wave 2 é toda `P`, e são perguntas.** Não são pedidos de feature: são *"como faço X?"*.
A wave 2 entra no corpus como **agenda de research** (decisão **D-A**, 2026-11-02), não como
trabalho a implementar.

---

## 1. Onda 1 — os requisitos de produto (turnos 1–19) · `RQ-01..RQ-16`

Os mesmos 16 itens do [`../GAP-requirements.md`](../GAP-requirements.md) §1, com a **origem
corrigida** (o GAP não distinguia `P` de `R`) e a **cobertura** re-verificada contra as 8 specs.

| RQ | o que é | origem | tipo | camada | estado | cobertura |
|---|---|---|---|---|---|---|
| **RQ-01** | fuzzy + **índices estruturados no dataview** + **mixar graphs com vectors** | `:917` | **P** | retrieval | ⚠️ **parcial** — o fuzzy e o grafo existem; o `dataview` e o braço denso, não | SPEC-05 · SPEC-08 |
| **RQ-02** | **Community Summaries** (RAPTOR/GraphRAG) com **Leiden**/**Louvain** | `:934` | **R** | retrieval | ⛔ **gap** — `Leiden`/`Louvain`/`community` = **0** nas specs | — |
| **RQ-03** | **HyDE + Query Rewriting** com um **LLM local rápido** | `:938` | **R** | retrieval | ⛔ **gap** — `HyDE`/`query rewriting` = **0** | — |
| **RQ-04** | As **4 fronteiras** do RAG, com as causas A/B/C | `:961` | **R** | retrieval | ⛔ **gap** — o enquadramento existe, a implementação não | — |
| **RQ-05** | Mini App como **"olho" remoto** do vault | `:180` | **R** | telegram | 🟡 **parcial** | SPEC-07 |
| **RQ-06** | Stack do Mini App: **grafo local** (`puck`), pinch-to-zoom, clicar num vizinho ⇒ `GET` e **substitui o texto da nota** | `:986` | **R** | ux | ⛔ **gap** — nenhum front-end de grafo | — |
| **RQ-07** | **Deck** (leitor sequencial de subpastas) **ou** **Grafo** (explorador) — qual primeiro? | `:1041` | **P** | ux | ⚠️ **aberta** — o dono desviou (`:1049`) | — |
| **RQ-08** | **Como implementar o grafo** | `:1049` | **P** | ux | 🟡 **parcial** | SPEC-08 |
| **RQ-09** | **Semente do grafo**: a nota, a pasta ou a query? | `:1576` | **P** | retrieval | ⚠️ **aberta** | — |
| **RQ-10** | **Selecção de subpasta em sequência** antes da execução (H.I.L.) | `:1041` | **P** | governança | ⛔ **gap** | — |
| **RQ-11** | **Knowledge synthesis nativa** — agente react-reasoning que **recruta** o retriever | `:1033` | **R** | serviço | ⛔ **gap** — e é **ADR-0010**, do lado do **Hefesto** | — |
| **RQ-12** | O **"reasoning tutor"** | `:1033` | **R** | serviço | ⛔ **não existe** — **0 ocorrências** no código da Athena | — |
| **RQ-13** | Mapear as **feats nativas do Telegram** para a Athena | `:967` | **P** | telegram | ✅ **coberto** — é do escopo do canal | SPEC-12 (no `telegram/`) |
| **RQ-14** | **`[ ⚒️ Implementar com Hefesto ]`** — a nota manda contexto pro Hefesto via MCP | `:1033` | **R** | serviço | ⛔ **gap** — ver o GAP do Hefesto | — |
| **RQ-15** | Ordem das **fundações** (3 rodadas de perguntas) | `:1964` | **R** | governança | ⚠️ **aberta** | — |
| **RQ-16** | Filtro estrutural via **frontmatter** / metadados | ADR-0007 | **R** | retrieval | ❌ **gap de spec, não de dados** — o frontmatter **está** indexado | ADR-0007 · **0 menções** nas specs |

### 1.1 O item mais barato do corpus — e por que ele é o primeiro

**RQ-16** é o único gap do corpus cujo insumo **já está pago**:

| métrica (índice vivo, read-only) | valor |
|---|---|
| notas no índice | 1 321 |
| notas com `frontmatter` **não vazio** | **1 007** (76,2%) |
| notas com `fm_keys` **não vazio** | **1 321** (**100%**) |
| chunks marcados `is_frontmatter` | **613** |
| tabela `meta` | **0 linhas** |

⇒ **não** exige re-index (build frio = **341 s**), **não** exige provider novo, **não** depende de
decisão do dono. Só exige **a spec e o `WHERE`**. É o **ATR-0007**, e ele fecha a primeira coisa
da cadeia `corpus → REQ → spec → portão → prova` que hoje está partida.

### 1.2 O `edge_type` — o schema que o chat propôs e o repo não persistiu

```
edge_type TEXT,               -- 'wikilink', 'fuzzy_m4', 'dataview_tag'      (:1170)
weight REAL,                  -- Para o RRF ou filtros de força
PRIMARY KEY (source_id, target_id, edge_type)
```

⚠️ **O próprio chat é inconsistente:** `:1170` escreve `'dataview_tag'` e `:4544` escreve
`'dataview'`. O [`../GAP-requirements.md`](../GAP-requirements.md) §3 cita a **segunda** variante
sem o registo da primeira. ⇒ o corpus regista **as duas**, e a decisão fixa **uma** (R9).

E o próprio chat **advertiu** — e o outcome foi outro:

```
-- ERRADO: edge_type tem baixa cardinalidade (3 valores: wikilink, fuzzy_m4, dataview)   (:4544)
```

O índice construído **não tem** a coluna: `['src_id', 'dst_raw', 'dst_id', 'dst_norm']`.
⇒ **toda aresta é indistinguível** ⇒ o RRF **não pode ponderar** por tipo ⇒ o `dataview` pedido
em **RQ-01** **não tem onde ser gravado**. E **2 239 de 6 231 aristas (35,9%)** estão mortas.

---

## 2. Onda 2 — a camada de cluster (turnos 20–33) · `RQ-17..RQ-25`

> **Decisão D-A (2026-11-02, dono's signature):** estes turnos **entram no corpus**, marcados
> como **camada de cluster**. **Não bloqueiam o single-player.**
> ⚠️ **Reclassifica** [`../../../docs/SOURCES.md`](../../../docs/SOURCES.md) §1, que os classificava
> como *"Q&A genérico de infraestrutura"* — uma decisão de escopo **sem assinatura**.

**Turnos 20–33 = 14 turnos, 39 perguntas**, todos `P`, todos sobre **infraestrutura e serviço**.
O `SOURCES.md` conta *"L1048–L6811, ~84%"* do ficheiro — medido: **L1048–L6811, 39 perguntas**.

### 2.1 Os 9 temas

| RQ | tema | origem | turnos | estado | perguntas |
|---|---|---|---|---|---|
| **RQ-17** | **O visualizador de grafo** no Mini App: stack, dados e integração | `:1049` `:1108` `:1110` `:1112` `:1243` | 20, 21 | ⛔ **pergunta de research** | 5 |
| **RQ-18** | **O fluxo H.I.L.** com subpastas: seleção, volume, cache | `:1108` `:1247` `:1587` | 21, 22, 23 | ⛔ **pergunta de research** | 3 |
| **RQ-19** | **SQLite**: schema, versionamento, dedup, índices | `:1110` `:1243` `:1585` `:1973` `:2360` `:2912` | 21–26 | ⛔ **pergunta de research** | 6 |
| **RQ-20** | **Segurança e sanitização** no FastAPI | `:1245` `:1589` `:1977` | 22–24 | ⛔ **pergunta de research** | 3 |
| **RQ-21** | **Cache distribuído Redis**: TTL, invalidação, consistência, concorrência, event-driven | `:1587` `:1975` `:2362` `:2914` `:3505` `:4028` `:4518` `:5076` `:5632` `:6231` `:6809` | 23–33 | ⛔ **pergunta de research** | 11 |
| **RQ-22** | **Pydantic v2**: validação, validadores customizados, condicionais, dependências circulares | `:1589` `:1977` `:2364` `:2916` `:3509` `:4032` `:4516` `:5078` | 23–30 | ⛔ **pergunta de research** | 8 |
| **RQ-23** | **PostgreSQL**: índices compostos, B-Tree vs Hash, migração além do SQLite | `:3507` `:4030` `:4514` `:5080` `:5634` `:6235` | 27–32 | ⛔ **pergunta de research** | 6 |
| **RQ-24** | **Alta disponibilidade**: Redis Sentinel e circuit breaker | `:5630` `:6231` | 31, 32 | ⛔ **pergunta de research** | 2 |
| **RQ-25** | **Observabilidade**: latência, hit rate, `pg_stat_statements` | `:3505` `:5080` `:5634` `:6233` `:6235` | 27, 30–32 | ⛔ **pergunta de research** | 5 |

> ⚠️ **O grupo de 11 perguntas de cache (RQ-21) e as 8 de Pydantic (RQ-22) são as duas**
> repetições mais densas — e é por isso que o corpus **agrupa por tema**, não por pergunta. Uma
> pergunta repetida 11 vezes **não** é 11 requisitos: é **uma** pergunta, e é a que mais pesa.

### 2.2 O que a onda 2 **é**, e o que ela **não** é

| é | não é |
|---|---|
| a **agenda de research** da camada de cluster | trabalho a implementar agora — não bloqueia o single-player |
| o **catálogo de técnicas** a pesquisar na fase de specs (SDD) | as **respostas** do transcript — que per `SOURCES.md` §2 são fonte de **desenho**, não de **decisão** |
| a **camada que escala** — de 1 instância para N | a camada que **serve** hoje o telefone — isso é a onda 1 e a onda 3 |

### 2.3 A escada de maturidade que o próprio transcript desenha

A ordem das perguntas **é** a ordem de maturidade, e é a mesma do bolo RAF do repo
(*"nunca ajustar uma camada mais alta antes de esgotar a mais baixa"*):

```
  local e single-player        SQLite · dedup · índices              →  RQ-19
        ↓
  a camada de serviço          FastAPI · segurança · validação       →  RQ-20 · RQ-22
        ↓
  a escala                     cache distribuído · Postgres           →  RQ-21 · RQ-23
        ↓
  a resiliência                Sentinel · circuit breaker             →  RQ-24
        ↓
  a operação                   hit rate · latência · pg_stat          →  RQ-25
```

⇒ **Um item de topo da escada é inaplicável enquanto o de baixo não está resolvido.** É a
razão pela qual a onda 2 entra como camada de cluster e não como FASE: ela **depende** do
single-player estar sólido, não o contrário.

---

## 3. Onda 3 — a mensagem do dono de 2026-11-02 · `RQ-26..RQ-36`

> **Origem:** a mensagem do dono nesta sessão, marcada **`**S**`** (sessão). **Sem `file:linha`** —
> é fala, não é ficheiro.
> ⚠️ **Regra do repo:** *"Nunca escrever um estado 'atual' sem a data da medição."* ⇒ esta onda
> está datada e é a **primeira** entrada do corpus sem origem citável. Quando o dono a
> transcrever para um ficheiro versionado, a origem passa a ser `file:linha` e o `**S**` cede
> ao `**P**`.

| RQ | o que é | origem | camada | estado | cobertura |
|---|---|---|---|---|---|
| **RQ-26** | **Acesso total ao acervo** por **dados móveis**, ou de **qualquer outra rede** | **S** | transporte | 🟡 **novo** | — |
| **RQ-27** | **Telegram como cliente principal**, + uma **TUI em Termux** no Android | **S** | produto | 🟡 **novo** | SPEC-07 (parcial) |
| **RQ-28** | **Ciclo completo fora do tailnet** — *ler, perguntar e escrever* | **S** | transporte | 🟡 **novo** | — |
| **RQ-29** | **O tailnet às vezes não está alcançável** (ex.: rede da faculdade) | **S** | transporte | ⚠️ **crido pelo dono** — **nunca medido** | — |
| **RQ-30** | **Cluster entre instâncias**, com os processos de estudo/pesquisa/aprendizado **cloud-native** | **S** | serviço | 🟡 **novo** | — |
| **RQ-31** | **CI/CD e TDD** | **S** | engenharia | 🟡 **novo** — **zero** `.github/` | — |
| **RQ-32** | **SRE** sob *site-reliability*, *forward deployment*, *constant increases* | **S** | engenharia | 🟡 **novo** | — |
| **RQ-33** | A **documentação completa**: design systems · arquitectura e transporte · engenharia de serviços e pipeline · camadas de aplicação · UI feature engineering · algoritmos de busca · RAG para grafos Obsidian → serviços de embedding | **S** | governança | ✅ **este pacote** | R2–R6 |
| **RQ-34** | **Refinar o escopo** e o **design de aplicabilidade prática** para o uso diário | **S** | governança | 🟡 **novo** | — |
| **RQ-35** | **Os REQs sem spec, rastreados e metricificados** — e o ciclo *discovery → reqs analysis* **expansível** | **S** | governança | ✅ **este marco** | R8 · o contador |
| **RQ-36** | **A exposição do acervo**: o que é alcançável, por quem, e como se prova o read-only | **S** | transporte | ⛔ **aberta** — o dono adiou: *"don't know how at this point.. need to deep inspect"* | R4 |

### 3.1 RQ-29 — o único item do corpus que é uma **falha medida por outrem**

| modo de falha | estado | evidência |
|---|---|---|
| **F1** · o túnel do **celular** cai (a rede está ok, o cliente não) | ✅ **medido** 2026-10-24/25 | [`../../../docs/phone-tailnet-access/00_INDEX.md`](../../../docs/phone-tailnet-access/00_INDEX.md) — a cura era **manual** (o grant do Shizuku/rish estava morto); ⚠️ e o `mh tailscale` **mentia**: *"CAIDO"* com o túnel **no ar** |
| **F2** · a rede **bloqueia** o tailnet (universidade, campus, hotel) | ⚠️ **crido pelo dono, nunca medido** | **zero** ocorrências de "universidade"/"faculdade" no repo ⇒ a causa **pode** ser F1, **pode** ser F2, e o repo **não sabe** |
| **F3** · a rota está **stale** (servidor vivo, 502) | ✅ **medido** | [`../../../bridge/scripts/site-route.ps1`](../../../bridge/scripts/site-route.ps1) |
| **F4** · o **verificador mente** | ✅ **medido** | `mh tailscale` ≠ `ifconfig` ⇒ *"um verificador que mente é pior do que nenhum verificador"* |

⇒ **ORequirement que sai daqui é de duas ordens:** (1) a app tem de **deter** o estado do túnel e
**dizê-lo**, em vez de pendurar o pedido; (2) a **causa** tem de ser **medida**, senão a cura é
chute. ⇒ [`04-exposicao-e-enforcement.md`](./04-exposicao-e-enforcement.md) §5 e
[`03-arquitetura-e-transporte.md`](./03-arquitetura-e-transporte.md) §4.

---

## 4. Onda 4 · o caminho do produto (as 5 decisões do grill, 2026-11-02) · `RQ-37..RQ-41`

> **Origem:** as respostas do dono a **5 perguntas de decisão** durante o *grill* da fase de
> requisitos, depois da inspecção do código escrito. **Marcadas `**S**`** (sessão) como a onda 3.
>
> ⚠️ **O que as 5 decisões têm em comum:** nenhuma delas precisa de uma das **8** decisões que o
> dono adiou à fase de research de specs ⇒ **são todas executáveis agora**. E todas fecham
> buracos **medidos** (§6), não intenções.

| RQ | o que é | origem | camada | estado | cobertura |
|---|---|---|---|---|---|
| **RQ-37** | **Uma pipeline só** — intake → plan → retrieve → síntese → grounding → **journal**, partilhada por todas as superfícies; o Telegram e o HTTP **adaptam o formato**, não repetem a orquestração | **S** | governança | ✅ **decidido** — o escritor do journal num sítio só ⇒ o `turns.jsonl` tem **um** formato | ADR-0039 D1 |
| **RQ-38** | **O runtime sobe ao schema** — o `turn.schema.json` **é** o desenho do produto final; o código passa a produzir um Turn **válido** (`ts` ISO · `plan` com arms/k/weights/hops · `subgraph` · ranks por braço · `verdict` de 5 valores · `citations` com âncora) | **S** | governança | ✅ **decidido** ⇒ fecha **A-1 · A-2 · A-4** | ADR-0039 D2 |
| **RQ-39** | **A degradação tem 3 níveis, não 1** — `degraded` = **o componente** (motor/indice/bm25/dense/graph/llm/grounding) no Turn · `healing` = **a superfície de auto-cura** (SH-1..SH-4) · o **envelope** = **o serviço** (cross-app, **não muda**) | **S** | governança | ✅ **decidido** ⇒ **uma excepção ao schema** (o enum do `degraded`) e **zero** mudança cross-app | ADR-0039 D3 |
| **RQ-40** | **A intenção classifica-se sem chamar modelo na maioria** — heurística local primeiro; o modelo **só na dúvida**; `unknown` bloqueia **só** quando o sistema genuinamente não sabe ⇒ e o intent **escolhe o plano** | **S** | governança | ✅ **decidido** ⇒ o `intake` sai de **órfão** e ganha emprego | ADR-0039 D4 |
| **RQ-41** | **A promessa do grounding** — o **mecânico** é o **piso** (nunca citar o que não existe, 0 custo) e o **semântico** é o **veredicto** (remove as frases sem chunk, dá o `grounding_rate`) ⇒ o **A-3 fecha literal** e o `product.md` §8 deixa de ser uma promessa vazia | **S** | governança | ✅ **decidido** | ADR-0039 D5 |

---

## 5. A síntese — o corpus em números

| onda | itens | natureza | bloqueia o single-player? |
|---|---|---|---|
| **1** — produto (turnos 1–19) | **16** (`RQ-01..16`) | `P` e `R` misturados | **sim** — é o escopo |
| **2** — cluster (turnos 20–33) | **9** (`RQ-17..25`) | `P` (perguntas) | **não** (decisão D-A) |
| **3** — o dono hoje | **11** (`RQ-26..36`) | fala datada | **parcial** — RQ-26..29 e RQ-36 são de **transporte** |
| **4** — o caminho do produto (o grill) | **5** (`RQ-37..41`) | decisões datadas | **não** — nenhuma depende das 8 adiadas |
| **total** | **41** | | |

⚠️ **A contagem é reproduzível** — [`scripts/count-requirements.py`](../../../scripts/count-requirements.py)
lê este ficheiro e imprime o total por onda. Um número escrito à mão envelhece.

### 5.1 O que o corpus **não** contém — e devia

| o que falta | porquê importa |
|---|---|
| **o chat "Meta Vibe Coding Mobile"** (12 turnos) | está no `SOURCES.md` §4 como **fonte primária** e **não** foi transcrito para o corpus. ⚠️ o `GAP-requirements.md` cita **só** o chat do Telegram ⇒ **os 12 turnos do cockpit estão por ler** — e é onde está o Telegram-como-cockpit, o *device / context / agent→human half-loop* e as três limitações do aparelho |
| **o `product.md` §2.4 D-1..D-5** | as decisões já assinadas — não são *pedidos*, são **respostas** a pedidos que o corpus **não contém** ⇒ há um buraco na origem |
| **as perguntas do dono no chat do Telegram depois do turno 19** | ⚠️ **o corpus para no turno 19** e retoma no 33 — os turnos 20–32 são os de infra, e a **onda 3** (a mensagem de hoje) **não está no transcript**. O corpus está, portanto, **desligado do canal vivo** |

---

## 6. Os 4 gaps medidos — o que a inspecção do código encontrou (2026-11-02)

> A inspecção de todo o código escrito (≈ **55 000 linhas** em 8 escopos) + sondas ao vivo
> (HTTP nas 7 portas, `tailscale serve status`, `getMe`/`getMyCommands` nos 2 bots).
> ⇒ **4 achados**, e todos os 4 são **defeitos**, não intenções.

| # | o gap | a medição | o que a onda 4 decide |
|---|---|---|---|
| **G1** | **O journal M1 nunca é escrito.** `TurnsJournal.append()` existe e está correcta (`athena/src/athena/core/memory.py:59-64`, com `fsync`) — mas **zero chamadores**: grep de `TurnsJournal\|turns_path\|policy_path` em `athena/src/` ⇒ **0**. `athena/memory/turns.jsonl` **nunca existiu**. | ⇒ os portões **A-1 · A-2 · A-4 · A-5** não estão "não fechados": são **estruturalmente insatisfazíveis**, porque o artefacto que exigem não é produzido. ⚠️ o repo atribui o bloqueio a `MOTOR-04`/`SURF-03` (campos em falta) — a causa real é **não haver escritor** | **RQ-37 · RQ-38** |
| **G2** | **Dois groundings, uma palavra.** `answer.py:107 grounded()` = **mecânico** (os ids `[S1]` citados existem nos trechos) — é o que as **duas** vias vivas usam (`channel.py:61`, `service.py:135`). `grounding.py` = **chunk-semântico**, fail-closed, e **sem nenhum chamador de produção**. | ⇒ os docs dizem *"o bot responde sem grounding"* e *"o `/v1/ask` não tem grounding"* — **ambos falsos**. E o **A-3** está insatisfeito por uma **razão diferente**: não é "o judge nunca aprova nada", é **"o judge não está no caminho"** | **RQ-41** |
| **G3** | **O `bot.py` que os docs chamam de "o bot" não é o bot vivo.** O vivo é `telegram/src/telegram_channel/bot.py` (587 linhas), que despacha por `commands.py` → `importlib.import_module("athena.channel")` (`commands.py:141`). O `athena/src/athena/bot.py` que levanta `NotImplementedError` **não está no caminho** — e `athena/channel.py` (toda a camada Telegram da Athena) **não tem nenhum import estático**. | ⚠️ **a armadilha do método:** um `grep import` **não vê import tardio** ⇒ *qualquer* auditoria de "quem chama o quê" por grep **erra** — e o meu próprio primeiro mapa errou por causa disto | **RQ-37** |
| **G4** | **O bot do Hefesto não está a correr.** O código está certo (`hefesto/ops/hefesto.service.py:116` tem a superfície `bot`, com token e namespace próprios), mas o deploy arranca `--surface http` — que dá só `hefesto serve-http` (`:112-113`). | ⇒ `@HefestoX540bot` tem **12 comandos publicados** (`getMyCommands` ao vivo) e **nenhum processo** ⇒ `/task` **não responde**. O menu é um **fóssil** de 31/10. ⚠️ *o menu não é prova de vida* — persiste no servidor depois do processo morrer | — (é **defeito de deploy**, não de requisito) |

### 6.1 E o que estava vivo, para não exagerar o pessimisticismo

| o quê | medido 2026-11-02 |
|---|---|
| as **7 rotas do tailnet** | `/` → 7317 · `/athena` → 27210 · `/harness` → 27213 · `/hefesto` → 27211 · `/openclaw` → 18789 · `/telegram` → 27212 · `/knowledge` → 27201 — **todas com backend em LISTEN** |
| a Athena HTTP | de pé há **43 h** (uptime 155 977 s) · `/health` 200 · `/v1/status` 401 sem bearer |
| o MCP do acervo | 405 em GET (= vivo) · 401 em POST sem bearer |
| o bot da Athena | `@athenas8bot` em long-polling, **7** comandos publicados, processo vivo (`-m telegram_channel bot`) |
| o **produto** | ⚠️ o bot **responde hoje**, com citação e com grounding **mecânico** ⇒ o que falta não é a resposta — é a **auditabilidade** e a **promessa** |
| o **laço do re-rank adaptativo** | ✅ **fechado ponta a ponta** — o botão 👎/🧩 (`athena/src/athena/channel.py:113-114`) → `athena.channel:feedback` (`:195`) → `fb_mod.record()` + `write_features()` (`:210-211`) → `athena/src/athena/retrieve.py:78` → `athena/src/athena/retrieve.py:229` `apply_penalty` (**reordena**) · ⚠️ mas **vazio**: `athena/config/feedback-features.json` **não existe** ⇒ nenhum feedback foi nunca dado · ✅ e o julgamento do dono **não vai para o git** (`athena/.gitignore:22-23` cobre o ledger e o derivado) |
