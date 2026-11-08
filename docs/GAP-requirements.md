# GAP — o que o dono pediu nos chats × o que as specs da Athena cobrem

> **Escopo:** `athena/` · **Medido em:** 2026-10-31, PC `FLYTWIST` · **Actualizado:** 2026-11-02
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Fontes primárias:** [`../../docs/SOURCES.md`](../../docs/SOURCES.md)
> — chat "Telegram orchestration" (6811 linhas) · chat "Meta Vibe Coding Mobile" (439 linhas)
>
> ⚠️ **A onda 1 deste inventário (A-01..A-16) tem agora um id canônico:** são os
> **`RQ-01`..`RQ-16`** do [corpus](./requirements/01-corpus.md), e o corpus **cresceu** com mais
> **duas ondas** — a **camada de cluster** (`RQ-17..RQ-25`, a
> [ADR-0033](./adr/ADR-0033-o-corpus-entra-como-camada-de-cluster.md)) e o **pedido de
> 2026-11-02** (`RQ-26..RQ-36`). ⇒ **este ficheiro é a vista da onda 1**; o inventário completo,
> com origem datada, está em [`requirements/01-corpus.md`](./requirements/01-corpus.md) — e a
> **cadeia de rastreabilidade** com a métrica, em
> [`requirements/08-rastreabilidade.md`](./requirements/08-rastreabilidade.md).
> **Complementa (não substitui):** [`00_INDEX.md`](./00_INDEX.md) (a espinha) ·
> [`PLAN-phases.md`](./PLAN-phases.md) (o detalhe por REQ) ·
> [`../../docs/REPORT-decisoes-e-perguntas-abertas.md`](../../docs/REPORT-decisoes-e-perguntas-abertas.md)

---

## 0. O método

Mesma forma do [`../../hefesto/docs/GAP-requirements.md`](../../hefesto/docs/GAP-requirements.md):
origem · camada · coberto por · estado. E a mesma regra do repo — o gap é medido contra **as specs
e o PLAN**, nunca contra o código.

**A Athena é o caso em que isso mais importa.** O dono pediu, no chat, a lista de técnicas que o
motor **deveria** ter. Várias delas são o que hoje **não** produz ranking — e a Athena já tem
os **dados** para três delas.

---

## 1. O inventário — o que o dono pediu, e onde cai

| # | requisito | origem | camada | coberto por | estado |
|---|---|---|---|---|---|
| A-01 | **O Conhecimento tem que ser muito bom**: fuzzy + **índices estruturados no dataview** + **mixar graphs com vectors** | `chat-telegram orchestration_.txt:917` | retrieval | SPEC-05 (fuzzy) · SPEC-08 (grafo) | ⚠️ **parcial** — o fuzzy e o grafo existem; o `dataview` e o braço denso, não |
| A-02 | **Community Summaries** (RAPTOR/GraphRAG) com detecção de comunidades (**Leiden**/**Louvain**) | `chat-telegram orchestration_.txt:934` | retrieval | — | ⛔ **gap** — `Leiden`/`Louvain`/`community` = **0** nas specs |
| A-03 | **HyDE + Query Rewriting** com um **LLM local rápido** (ex.: Llama 3 8B no PC) | `chat-telegram orchestration_.txt:938`-`941` | retrieval | — | ⛔ **gap** — `HyDE`/`query rewriting` = **0** |
| A-04 | **"O que vem depois?"** — as 4 fronteiras do RAG, com as causas A/B/C | `chat-telegram orchestration_.txt:961`-`962` | retrieval | — | ⛔ **gap** — o enquadramento **existe**, a implementação não |
| A-05 | **Mini App como "olho" remoto** do vault | `chat-telegram orchestration_.txt:180` | telegram | SPEC-07 | 🟡 **parcial** |
| A-06 | **Stack do Mini App: grafos e navegação sequencial** — React Flow, um "puck" com o grafo local, `pinch-to-zoom`, arrastar, clicar num nó vizinho ⇒ `GET` na API e **substitui o texto da nota** | `chat-telegram orchestration_.txt:986`-`994` | ux | — | ⛔ **gap** — nenhum front-end de grafo |
| A-07 | **Deck** (leitor sequencial de subpastas) ou **Grafo** (explorador) — qual primeiro? | `chat-telegram orchestration_.txt:1041` | ux | — | ⚠️ **aberta** — e o dono desviou (`L1049`) |
| A-08 | **Como implementar o grafo** (a pergunta que o dono fez depois) | `chat-telegram orchestration_.txt:1049` | ux | SPEC-08 | 🟡 **parcial** |
| A-09 | **Semente do grafo**: a nota, a pasta ou a query? | `chat-telegram orchestration_.txt:1576` | retrieval | — | ⚠️ **aberta** |
| A-10 | **Seleção de subpasta em sequência** antes da execução (H.I.L.) | `chat-telegram orchestration_.txt:1041` | governança | — | ⛔ **gap** |
| A-11 | **Knowledge synthesis nativa** — um agente react-reasoning que **recruta** o retriever como sub-agente | (turno 19 do chat) | serviço | — | ⛔ **gap** — e é **ADR-0010**, que é do lado do **Hefesto** |
| A-12 | O **"reasoning tutor"** | (turno 19 do chat) | serviço | — | ⛔ **não existe** — **0 ocorrências** no código da Athena |
| A-13 | **Mapear as feats nativas do Telegram para a Athena** | `chat-telegram orchestration_.txt:967` | telegram | SPEC-12 (no `telegram/`) | ✅ **coberto** — é do escopo do canal |
| A-14 | **`[ ⚒️ Implementar com Hefesto ]`** — a nota manda contexto pro Hefesto via MCP | `chat-telegram orchestration_.txt:1033` | serviço | — | ⛔ **gap** — ver `G-02` do GAP do Hefesto |
| A-15 | Ordem das fundações (3 rodadas de perguntas) | `chat-telegram orchestration_.txt:1964`, `:2353`, `:2905` | governança | — | ⚠️ **aberta** |
| A-16 | Filtro estrutural via **frontmatter** / metadados | (ADR-0007) | retrieval | [ADR-0007](../../docs/adr/ADR-0007-filtro-de-aplicabilidade-frontmatter.md) — **mas 0 menções nas specs** | ❌ **gap de spec, não de dados** — ver §4 |

---

## 2. Os 4 frontiers do RAG — o que o dono pediu e **nenhuma** spec cobre

Medido por contagem de termo nas specs e no plano da Athena (2026-10-31):

| técnica | termo | ocorrências em `athena/docs/specs/` + `PLAN-phases.md` |
|---|---|---|
| HyDE | `HyDE` | **0** |
| Query rewriting | `query rewrite` | **0** |
| Community summaries | `community` | **0** |
| Detecção de comunidades | `Leiden` · `Louvain` | **0** · **0** |
| RAG multi-hop | `multi-hop` | **0** |
| RAG reflexivo | `reflex` | **0** |
| GraphRAG / RAPTOR | `GraphRAG` · `RAPTOR` | **0** · **0** |
| Filtro por metadados | `frontmatter` · `Dataview` | **0** · **0** |
| — | `trigram` | 11 |
| — | `fuzzy` | 9 |

> **O `trigram` e o `fuzzy` que existem resolvem outra coisa**: eles resolvem **arestas quebradas**
> (achar o destino provável de um `[[wikilink]]` que não bate), não **busca tolerante a erro de
> digitação**. O dono pediu as duas coisas; só uma foi construída.

### 2.1 A ordem importa — e é a do bolo RAF

As 4 técnicas se apoiam em camadas diferentes. Na ordem de dependência:

| ordem | técnica | depende de | já tem dado? |
|---|---|---|---|
| **1** | **filtro estrutural por frontmatter** | nada — é o `WHERE` | ✅ **sim, 1007/1321 notas** |
| **2** | **braço denso** (o embedding que nunca gravou) | provider ([ADR-0004](../../docs/adr/ADR-0004-braco-denso-e-provider.md)) | ⚠️ ~87% calculado, **0 gravado** |
| **3** | **HyDE + query rewriting** | um LLM local rápido + o braço denso | ❌ |
| **4** | **community summaries** | o grafo com `edge_type` + um LLM | ❌ (`edge_type` nem existe) |

> **A regra do repo:** *nunca ajustar uma camada mais alta antes de esgotar a mais baixa.*
> HyDE sem braço denso não tem onde buscar. Community summaries sem `edge_type` não sabe o que é
> uma vizinhança. **A ordem começa pelo filtro por frontmatter — que é o que tem o menor
> insumo.**

---

## 3. O gap do `edge_type` — o schema que o chat propose e o repo não persistiu

O chat propõe, duas vezes, um grafo com **tipo de aresta**:

```
edge_type TEXT,   -- 'wikilink', 'fuzzy_m4', 'dataview'
```
— `chat-telegram orchestration_.txt:1170` e `:1276`

E o próprio chat **advertiu** sobre isso, mais adiante:

```
-- ERRADO: edge_type tem baixa cardinalidade (3 valores: wikilink, fuzzy_m4, dataview)
CREATE INDEX idx_edges_wrong ON graph_edges(edge_type, source_id);
```
— `chat-telegram orchestration_.txt:4544`

> ⚠️ **A advertição do chat estava certa — e o outcome foi outro.** O índice construído **não tem
> coluna `edge_type`**:
>
> ```
> colunas de edges: ['src_id', 'dst_raw', 'dst_id', 'dst_norm']
> ```
>
> Não há `wikilink`, não há `fuzzy_m4`, não há `dataview`. **Toda aresta é indistinguível.**
>
> **Consequência:** o RRF **não pode ponderar por tipo de aresta** — não há como dizer "um
> `[[wikilink]]` vale mais que uma aresta resolvida por fuzzy". E o pedido do dono por "índices
> estruturados no dataview" (A-01) **não tem onde ser gravado**: não existe o tipo de aresta
> que o representaria.

### 3.1 A medida do dano — as arestas mortas

| métrica | valor | leitura |
|---|---|---|
| arestas totais | 6 231 | |
| resolvidas (`dst_id` não nulo) | 3 992 | |
| **não resolvidas** (`dst_raw`) | **2 239** | **35,9%** de arestas mortas |

> O número **35,9%** bate com o que o repo já publica. Ele não é um bug do resolvedor: é
> **a mesma aresta sem tipo**, que o RRF não consegue pesar.

---

## 4. ATR-0007 — o gap é de **spec**, não de **dados**

O [ADR-0007](../../docs/adr/ADR-0007-filtro-de-aplicabilidade-frontmatter.md) decide o filtro de
aplicabilidade por frontmatter. A contagem de termo nas specs da Athena: **`frontmatter` = 0**.

A leitura óbvia seria "faltam os dados". **Não faltam.** Medido no índice vivo (read-only):

| métrica | valor |
|---|---|
| notas no índice | 1 321 |
| notas com `frontmatter` **não vazio** | **1 007** (76,2%) |
| notas com `fm_keys` **não vazio** | **1 321** (**100%**) |
| chunks marcados `is_frontmatter` | **613** |
| tabela `meta` | **0 linhas** |

> **O frontmatter está indexado.** Toda nota tem chaves, 3 em cada 4 têm conteúdo de frontmatter,
> e 613 chunks estão marcados como tal. **O que falta é a spec e o `WHERE`** — o ADR existe, o
> dado existe, e a spec que deveria consumir os dois **não existe**.
>
> ⇒ **ATR-0007 é o gap mais barato de fechar da Athena**: não exige re-indexar (que custa
> **341 s** em build frio), não exige provider novo, e não depende de nenhuma decisão do dono.
> Só exige escrever a spec e o `WHERE`.

### 4.1 E a tabela `meta` vazia

`meta` tem **0 linhas**. Logo o índice **não registra** com que modelo foi embutido — e é por
isso que a contradição `embo-01` (1536 dims, no código) vs `bge-m3` (1024 dims, no
[ADR-0004](../../docs/adr/ADR-0004-braco-denso-e-provider.md)) fica **invisível** de dentro do
índice. Registrar `embed_model` e `embed_dim` em `meta` é o que impede que essa contradição
volte.

---

## 5. Os comandos fantasma

| comando | na spec | no registro | no handler | estado |
|---|---|---|---|---|
| `/notes` | ✅ (`SPEC-12:232`) | ❌ | ❌ | ⛔ **fantasma** |
| `/forget` | ✅ (`SPEC-12:233`) | ❌ | ❌ | ⛔ **fantasma** |

O menu real tem **7** comandos (`getMyCommands`, 31/10). A spec descreve **9**. Dois deles são
prometidos ao dono e **não existem** — e a diferença entre a spec e o menu é justamente o que o
dono não consegue ver por dentro.

---

## 6. A síntese — as 3 lacunas que valem o esforço

| ordem | gap | por quê primeiro | o que destrava |
|---|---|---|---|
| **1** | **ATR-0007 materializado** — a spec + o `WHERE` do filtro por frontmatter | **o dado já está indexado** (1007 notas, 1321 com chaves); não custa re-index, nem provider, nem decisão do dono | o filtro de escopo — e o `filters=[sem filtro]` da avaliação deixa de ser o estado |
| **2** | **O braço denso gravado** — provider local + re-embed | ~87% dos chunks **já têm** embedding calculado; **0** foram gravados, porque o `vec0` não carrega. O recall 0,3810 é sintoma | o RRF funde **três** fontes em vez de duas; e a **rota `r-low-risk-single`** volta a ter caso |
| **3** | **`edge_type` no grafo** — `wikilink` / `fuzzy_m4` / `dataview` | sem o tipo, o RRF não pesa a vizinhança e o `dataview` pedido pelo dono **não tem onde ser gravado** | as 35,9% de arestas mortas ganham peso; e o `dataview` vira um `edge_type` real |

> **O que fica de fora, de propósito:** **HyDE**, **community summaries** e o **visualizador de
> grafo** são o "cena ideal" do chat. Eles dependem de 2 e 3 e são caros. Fechar 1 e 2 **antes**
> deles é a regra do bolo RAF aplicada sem discussão.
