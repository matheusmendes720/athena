# DESIGN — drill-down da Athena

> **Escopo:** `athena/` · **Produto:** [`../product.md`](../product.md) ·
> **Requisitos:** [`PLAN-phases.md`](./PLAN-phases.md) ·
> **Motor (contrato):** [`../retrieval/DESIGN.md`](../retrieval/DESIGN.md)
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Atualizado:** 2026-10-26
>
> **Fonte do desenho:** o corpus RAG em
> `G:\Other computers\My Laptop\notas_estudo\3_indice\agentic_design-patterns\agentic-rag\data_contracts\`
> (19 relatórios · 25 infográficos · 9 contratos de dados · 5 labs). As citações
> abaixo são `arquivo §seção` desse corpus.

---

## 0. A regra que decide a ordem de tudo

O corpus abre com a **camada de bolo** (`01_master_index.md` §1) e uma regra:

> *"never tune a higher layer before exhausting the lower one. A bad chunking
> strategy (L2) cannot be fixed by a better reranker (L6)."*

| | |
|---|---|
| **L7** | Generation — síntese, citação · *tunable: temp, max_tokens, citation style* |
| **L6** | Reranking — cross-encoder, listwise, ColBERT · *top_k_in, top_k_out, model* |
| **L5** | Fusion / Routing — RRF, weighted fusion, classificador · *k (RRF), α, threshold* |
| **L4** | Retrieval — dense · sparse · hybrid · graph · SQL · *top_k, filters, per-field weights* |
| **L3** | Indexing — HNSW · IVF · Flat · FTS5 · invertido · *M, ef, nlist, nprobe, BM25 k1/b* |
| **L2** | Chunking — fixo · frase · semântico · tardio · *chunk_size, overlap, splitter* |
| **L1** | Embedding — dense · sparse · multi-vector · ColBERT · *model, dim, normalize, pooling* |

**Três decisões que caem direto dessa regra, e que invertem o plano herdado:**

1. **O provider de embedding (L1) vem antes do reranker (L6).** O plano
   herdado (`product.md` §9) punha o braço denso na **W9, por último**. Mas o
   embedding é a **camada mais baixa do bolo**, e o corpus é explícito:
   *"the embedding model is the bottleneck of every RAG system"*
   (`12_embedding_models.md` §1). **D-3 já decidiu `bge-m3` 1024-d** — o
   índice atual é 1536-d e nunca recebeu embedding real.
2. **A avaliação (FASE 2) vem antes de tudo que promete qualidade.** Sem
   harness, "melhorou" não é uma afirmação — é uma opinião. A fonte dá a
   implementação de referência **offline, sem LLM** (`10_evaluation.md` §13).
3. **O reranker é a última fase e é condicional.** O `retrieval/DESIGN.md` §7
   (do próprio repo) recomenda **pular**: 50 candidatos × 100–500 ms = 5–25 s
   contra **4,4 ms** de recuperação, servindo o vault por Tailscale para o
   celular.

---

## 1. Drill-down: as 7 camadas contra o código

| Camada | Onde na Athena | Estado | Gate |
|---|---|---|---|
| **L1** Embedding | `vaultsearch.py:20` `EMBED_DIM = 1536` · DDL `FLOAT[1536]` | ❌ **falsificado** — D-3 decide `bge-m3` **1024-d**; e o `DESIGN.md` §11 marca 1536 como *"vendor-documented, **not** empirically confirmed"* (a chave no host é chat-scoped ⇒ `status_code 1004`). **O índice vetorial nunca recebeu embedding real** | — |
| **L2** Chunking | `vaultsearch.py` chunker | ✅ **melhor que o corpus** — 512/64/20, **tabelas atômicas** (o MCP Connector upstream **não** tem isso — `DESIGN.md` §8.2), shard de bigram CJK (+0,004% de índice) | — |
| **L3** Indexing | DDL + `bm25_arm` | 🟡 **FTS5 ✅** (`bm25(fts_chunk, 5.0, 1.0)` — o peso 5× no heading é um *reranker grátis*, `DESIGN.md` §3.2) · **sqlite-vec ❌** (45× mais lento) · **`embed_text` ❌** (43% do índice) | — |
| **L4** Retrieval | `retrieve.py` → `engine.search(con, query, k=k)` | ❌ **falsificado** — o `search()` **só roda o braço denso `if qvec is not None`**, e **nenhum `qvec` é passado**. ⇒ **só existem DOIS braços em execução: BM25 e grafo.** O terceiro nunca roda | A-2, A-4 |
| **L5** Fusion | `vaultsearch.py` RRF | ✅ `RRF_K=60`, pesos `1.0/1.0/0.5`, **grafo entra depois** da 1ª fusão (só eleva, nunca introduz) — o "nearest real analogue" do corpus (`nobu666/obsidian-vault-search`) usa a mesma regra | — |
| **L6** Reranking | — | ⛔ ausente — **e a fonte diz para não construir** neste tamanho | — |
| **L7** Generation | `bot.py` · `grounding.py` | ❌ **ambos stub** — `bot.run()` e `grounding.judge()` levantam `NotImplementedError` | A-1 |

### 1.1 O achado que muda o número do produto

`athena/AGENTS.md` publica:

> | Latência BM25+grafo | **1,25 ms** p50 | 2026-10-25 |
> | Latência híbrido completo | **3,34 ms** p50 | 2026-10-25 |

O segundo número **não descreve o produto que roda**. O `retrieval/DESIGN.md`
§9.2 é explícito sobre como o "híbrido completo" foi medido:

> *"Dense arm = numpy brute force over the 13,509 chunk vectors at 1536 dims
> (**pseudo-embeddings** — the plumbing and latency are real, the semantics are
> **not**, since no embeddings key was available)"*

E o `retrieve.py` **nem passa `qvec`** ⇒ o braço denso não roda **nenhuma
vez** em produção. Os **3,34 ms** são uma medição de bancada com vetores
falsos; o **andamento real** é o de **BM25 + grafo**.

> **O número de 3,34 ms é ✅True e ⚠️Inaplicável.** Ele mede o encanamento,
> não o produto. Publicá-lo como "latência do híbrido" é publicar uma
> medição de um sistema que não existe.

### 1.2 O que o corpus traz que a Athena ainda não usa

| Fonte | O que traz | Onde entraria | Custo |
|---|---|---|---|
| `12_embedding_models.md` §2 | `bge-m3` — 1024-d, MTEB **63,0**, MIT, self-host | **L1** — substitui o `embo-01` | re-embed de 13.509 chunks (≈ 341 s) |
| `10_evaluation.md` §3–6 | RAGAS (faithfulness, answer_relevancy, context_precision, context_recall) + métricas de retrieval (Recall@k, MRR, Hit Rate) | **FASE 2** — o harness | 1 golden set de 30 perguntas |
| `11_security.md` §4 | **LLM01 Indirect Prompt Injection**: taxonomia + **5 defesas** + CaMeL (dual-LLM) | **L7** — o prompt builder (que ainda não existe) | o desenho do prompt |
| `14_obsidian_rag.md` §3–6 | chunking hierárquico (seção→parágrafo→entidade), **backlink propagation**, **filtros de frontmatter**, **folder-context injection**, 8 modos de falha específicos do Obsidian | **L2/L4** — herança do MCP Connector + o que ele não tem | baixo — o corpus já é o modelo |
| `09_production_cookbook.md` §2 | **Contextual Retrieval**: +35% de recall; falha no top-5 cai de **67% → 35%** | **L2** — prefixar cada chunk com o contexto do pai antes de embeddar | reconstrução do índice |
| `04_hybrid_search.md` §4.3 | o catálogo de rerankers (33M/278M/568M) | **L6** — condicional | 30–120 ms por candidato |

> ⚠️ **`09_production_cookbook.md` §2 é a maior oportunidade não usada.** O DocuSearch
> que a Athena cita (`product.md` §4.4) é o *paper*; o *cookbook* do próprio
> corpus diz que **Contextual Retrieval** é a alavanca de recall de maior
> ROI depois do embedding — e ela é **L2**, abaixo do reranker. Mas ela exige
> re-embeder, então entra **junto** com o L1.

---

## 2. O design system da Athena

A Athena não tem tela. O seu "design system" é o **conjunto de contratos** —
os objetos que não podem mudar de forma sem quebrar o resto — mais o
**contrato de interação** das duas superfícies.

### 2.1 Os 4 contratos e o que cada um garante

> O validador é `core/contracts.py` — **duas camadas, de propósito**: *forma*
> (JSON Schema 2020-12) e *semântica* (as regras que um JSON Schema **não**
> expressa). E é uma CLI: **`athena validate-contracts`**, mais o check
> `contratos` do `doctor`.

| Contrato | Objeto | Invariante que ele protege | Quem consome | Estado |
|---|---|---|---|---|
| `contracts/turn.schema.json` | o registro de turno (M1) | **append-only**: um turno errado vira uma entrada nova, nunca uma edição | auditoria · replay · **avaliação** | ◐ — o schema **é** validado (`validate_turn_schema()`) e `validate_against_schema(instance, schema)` **existe**; ⚠️ **nenhum `Turn` real é validado na escrita** |
| `contracts/policy.schema.json` | a política de consulta (M2) | **classe → plano**: a política nunca guarda resultado, guarda *decisão* | o router do turno seguinte | ◐ schema ✅ validado · ⚠️ **produtor ausente** e **`plan_for()` ignora a policy** (§`REQ-AT-PLAN-03`) |
| `contracts/tool-allowlist.json` | as tools MCP por tier de risco | **v0 read-only**: `write` sem wildcard, `default_action=deny`, `unknown_tool_action=deny`, `scope.mode=runtime`, `content_is_data=true` | o cliente MCP | ◐ — **forma e semântica validadas** + 5 testes (inclusive o snapshot **por identidade** `covered == live`); ⚠️ **sem consumidor**: o read-only vale por **ausência de chamador** |
| `contracts/mcp-tools.snapshot.json` | as 51 tools, 2026-10-26 | **drift**: o MCP mudou ⇒ o snapshot divergiu | `tests/test_contracts.py` · `scripts/list_mcp_tools.py` | ✅ |

### 2.2 A regra de ouro do design system — **e onde ela é furada**

> **O contrato que não é aplicado no runtime é um documento, não um contrato.**

O `core/contracts.py` é uma peça boa — e ela mostra **exatamente** onde a
regra é furada. Ele valida a **forma** e a **semântica**, mas **não o
consumo**:

| Camada | Onde | Estado |
|---|---|---|
| **Validar a forma** | `validate_turn_schema()`, `validate_policy_schema()` | ✅ |
| **Validar a semântica** (o que o JSON Schema não expressa) | `validate_tool_allowlist()` — 5 regras | ✅ |
| **Aplicar no ponto de escrita** | `validate_against_schema(instance, schema)` — **existe, não é chamada** | ❌ ⇒ um `Turn` malformado entra no M1 e **só aparece na leitura** |
| **Ter um consumidor** | o código que chamaria as tools MCP | ❌ ⇒ não existe ⇒ a allowlist é verificada e **não é obedecida por ninguém** |
| **Detectar drift de identidade** | `test_allowlist_matches_the_live_snapshot` → `covered == live` | ✅ |

⇒ **O que falta na FASE 0 é uma linha, não um sistema:** ligar
`validate_against_schema` ao `TurnsJournal.append`. E o **consumidor** nasce
com o bot (FASE 7) — a allowlist deixa de ser uma afirmação e passa a ser uma
propriedade.

### 2.3 O contrato de interação — as duas superfícies

**A superfície HTTP** já cumpre o envelope do contrato cross-app
(`docs/app-foundation/CONTRACT.md` §3) — `_envelope()` devolve
`{ok, data, error, ms, degraded}` e as 5 rotas estão corretas. ✅

⚠️ **Uma lacuna de contrato:** o `CONTRACT.md` §3 diz *"Erro de backend não é
500 cru: devolve 200 com `ok:false` e `degraded:["mcp"]`"*. O `service.py`
devolve **400** para corpo malformado e para `question` ausente — o que está
certo (é erro do **cliente**, não do backend). Mas **quando o MCP cai**,
`/v1/ask` **não sabe**: ele não chama o MCP em lugar nenhum (`service.py`
faz só `plan_for` → `retrieve`). ⇒ a regra de degradação do contrato **não tem
implementação** — e `REQ-AT-OPS-01` (SH-3) é exatamente esse caso.

**A superfície Telegram** está inteiramente no stub (`bot.py`). Os 8 comandos
estão *listados* (`COMMANDS`), nenhum executa. O contrato cross-app §6 fixa
**1 bot por subprojeto** (decisão de 30/10/2026, [ADR-0012](../../../docs/adr/ADR-0012-um-bot-por-subprojeto.md))
— e o `product.md` (raiz) D-5 fixava **1 por bot**. ✅ **A contradição foi
arbitrada pelo dono em 30/10** (ver `PLAN-phases.md` §14 OQ-9); ⚠️ **o código
ainda é 1 bot × 2 namespaces** — a divisão não foi feita.

---

## 3. As 6 decisões de projeto que o corpus fecha

> `product.md` §3.3 lista 4 lacunas do motor. O corpus tem material
> decision-grade para **6** — e **nenhuma** delas precisa de uma escolha
> estética; todas são medidas.

### 3.1 Rerank **depois** do provider de embedding — e talvez nunca

- **A pergunta:** "sem rerank, a ordem final é a do RRF" (`product.md` §3.3).
- **O que o corpus diz:** `04_hybrid_search.md` §4.3 cataloga os rerankers
  (`ms-marco-MiniLM-L-12-v2` 33M ~30 ms MTEB 41 · `jina-reranker-v2` 278M
  ~90 ms MTEB 60+ · `bge-reranker-v2-m3` 568M ~120 ms MTEB 57,1) e
  `01_master_index.md` §2.4 chama o cross-encoder de *"the single biggest
  recall boost"*.
- **O que o próprio repo diz:** `retrieval/DESIGN.md` §7 — *"Recommendation:
  **skip it at this corpus size**"* — 50 candidatos × 100–500 ms = 5–25 s
  contra 4,4 ms de retrieval, num vault servido por Tailscale para o celular.
- **Decisão:** ⛔ **não construir agora.** A regra do bolo (§0) põe L6 acima
  de L1: um reranker não conserta um embedding errado — ele só reordena o
  resultado errado com mais autoridade. **A porta de entrada é a avaliação
  (FASE 2):** se Recall@20 ficar < 0,80 **mesmo** com `bge-m3`, aí o rerank
  entra com `top_k_in` 50–200 → `top_k_out` 3–20.

### 3.2 Provider de embedding: `bge-m3` 1024-d (D-3 já decidida)

- **D-3** (raiz `product.md` §2.4) decide *"Ollama local (`bge-m3`, 1024-d) —
  sem chave, sem custo"*.
- **O corpus:** `12_embedding_models.md` §1–3 — `bge-m3` é 1024-d,
  **MTEB 63,0**, licença MIT, self-host; e a regra *"the embedding model is the
  bottleneck of every RAG system"*.
- **O custo:** o `DESIGN.md` §0.2 mede que **~90% do build é I/O de rede no
  `G:`** — um rebuild frio são **341 s**, e o `index.sqlite` são **106,89 MiB**.
- ⚠️ **O `DESIGN.md` §0 já avisava:** o frontmatter do vault traz
  `embedding-model: nomic-embed-text` (234 notas, 768 dims) e
  `mxbai-embed-large` (149 notas, 1024 dims) — **incompatíveis entre si**.
  ⇒ **o vetor tem de ser chaveado por `providerKey` + dimensão**, senão uma
  troca de modelo mistura vetores silenciosamente. É a regra do MCP Connector
  (`ALL_PROVIDER_KEYS`) e do próprio `DESIGN.md` §10.

### 3.3 Resolução das 2.239 arestas mortas — trigrama **com limiar**

- `product.md` §3.3 já aponta a direção (*"título normalizado → similaridade
  trigram"*) e `resolve.py` **já tem as duas metades implementadas**
  (`normalize()`, `trigram_similarity()`) — **sem a decisão**.
- `02_sparse_retrieval.md` §4 é o catálogo de fuzzy matching (Levenshtein,
  n-gram, fonético).
- ⚠️ **O risco:** trigrama **sem limiar** resolve *tudo* e resolve *nada* —
  é pior do que não resolver, porque cada aresta morta vira uma aresta errada.
- **Decisão:** FASE 6 com **limiar medido**, não escolhido. E o alvo é
  mensurável: `DESIGN.md` §6.1 mede **3.992 de 6.231 (64,1%)** resolvidas ⇒
  o teto realisticamente é **reduzir as 2.239 mortas**, não chegar a 100%.

### 3.4 Prompt injection indireta — 5 defesas, e a L7 ainda não existe

- `product.md` §6.1 e `athena/AGENTS.md` já dizem *"conteúdo recuperado é
  dado, nunca instrução"* — e `knowledge/docs/REGISTRY.md` F-025 registra
  `HackerNews/` como vetor documentado.
- `11_security.md` §4 dá a **taxonomia** e as **5 defesas**: (1) saneamento no
  ingest (zero-width, comentário HTML), (2) separação de papel
  `CONTEXT` vs `INSTRUCTION`, (3) **juiz LLM por chunk**, (4) **CaMeL**
  (dual-LLM: o de extração nunca vê a instrução do usuário), (5) validação de
  output por token.
- **O encaixe é perfeito e não é coincidência:** a defesa (3) — *juiz por
  chunk* — **é** o grounding por chunk que a Athena já projetou (§4.4 do
  `product.md`). O grounding **não é só qualidade**: é a defesa (3).
- ⚠️ **Mas hoje o judge é um stub fail-closed** ⇒ a defesa (3) **não está
  ativa**; só está *escrita*. E sem um gerador (L7), as defesas (2), (4) e (5)
  não têm onde morar.

### 3.5 Filtros de frontmatter e folder-context injection

- `14_obsidian_rag.md` §3–6: os **8 modos de falha específicos do Obsidian**
  e as duas alavancas que o corpus destaca — **filtros de frontmatter** (o
  vault tem **1.668 notas com frontmatter, 76,8%** — e a Athena **não tem
  filtro nenhum**) e **folder-context injection** (a pasta do arquivo entra no
  prompt como contexto).
- **O dado que decide:** `DESIGN.md` §0 mede **2.058 alvos de wikilink
  únicos** e **5,08 wikilinks por nota** — o grafo é a estrutura mais rica do
  acervo, e o corpus diz que ela é **contexto, não citação**.

### 3.6 Contexto é a recall que falta — e ela é L2

- `09_production_cookbook.md` §2: **Contextual Retrieval** = prefixar cada
  chunk com o contexto do pai (título do arquivo, caminho da pasta, seções
  vizinhas) **antes** de embeddar. Resultado medido no corpus: **+35% de
  recall**, e a falha no top-5 cai de **67% → 35%**.
- ⚠️ **Custo:** exige **re-embedding** ⇒ entra **junto** com §3.2, não depois.
- E é **L2** — abaixo do reranker, acima do embedding. A regra do bolo
  manda: primeiro L1+L2, depois L4+, e L6 por último.

---

## 4. O que a Athena deliberadamente **não** constrói

| Não constrói | Por quê | Quem decidiria o contrário |
|---|---|---|
| **Reranker** | `retrieval/DESIGN.md` §7 + a regra do bolo | avaliação (FASE 2) com Recall@20 < 0,80 |
| **Framework de RAG** | o motor já está medido; `athena/AGENTS.md` — *"sem framework de RAG"* | — |
| **Anthropic/embeddings cloud** | D-3: sem chave, sem custo, self-host | o dono |
| **Escrita no vault** | D-2 / O-14: **não no v0** — 23 das 51 tools mutam | o dono |
| **2 hops no grafo** | `DESIGN.md` §6.2 — 1 hop já alcança hubs de 170 arestas | medição nova |
| **Busca sem dedup** | 851 de 2.172 notas são byte-idênticas | — |
| **Filtro de pasta fixo** | 8 pastas fixas cobriam **41%** do acervo | derivar do vault em runtime |
| **Chatbot genérico** | o `product.md` §1 é específico: *relevância, cobertura, continuidade* | — |

---

## 5. A sequência, em uma linha

```
FASE 1 MOTOR   →  FASE 2 EVAL  →  FASE 3 PLAN  →  FASE 4 MEM
               →  FASE 5 GND   →  FASE 6 RES   →  FASE 7 SURF
               →  FASE 8 OPS   →  FASE 9 RERANK (condicional)
        ↑                          ↑
   L1+L2 (re-embed)          L7 (o prompt builder)
```

**A FASE 1 é a mais executável sem o dono** — os 3 falsificados estão todos
nela e nenhum exige decisão, dinheiro ou UAC. **Mas ela não é a única:** de
31 gaps abertos, **28 são do sistema**
([`../../docs/athena-backlog/04-GAPS.md`](../../docs/athena-backlog/04-GAPS.md)
§5 lista o que dá para fazer amanhã sem esperar ninguém). As 8 perguntas
abertas do dono estão em `PLAN-phases.md` §15.

---

## 6. O mapa de arquivos

| Camada / papel | Arquivo | Linhas |
|---|---|---|
| **L1** embedding | `retrieval/vaultsearch.py` (`EMBED_DIM`, DDL `vec_chunk`) | 678 |
| **L2** chunking | `retrieval/vaultsearch.py` (chunker + `cjk_shard`) | — |
| **L3** indexação | `retrieval/vaultsearch.py` (DDL + `bm25_arm`) | — |
| **L4** recuperação | `src/athena/retrieve.py` (a casca) → `engine.search` | 125 |
| **L5** fusão | `retrieval/vaultsearch.py` (RRF) | — |
| **L6** rerank | — | — |
| **L7** geração | `src/athena/bot.py` · `src/athena/grounding.py` | 31 · 58 |
| **Plano** | `src/athena/planner.py` · `src/athena/intake.py` | 60 · 48 |
| **Memória** | `src/athena/core/memory.py` (M1, M2 reais · M3, M4 stubs) | 119 |
| **Superfície HTTP** | `src/athena/service.py` | 185 |
| **Citação** | `src/athena/cite.py` | 42 |
| **Resolução** | `src/athena/resolve.py` | 51 |
| **Auto-cura** | `src/athena/health.py` | 44 |
| **Probe MCP** | `src/athena/core/mcp.py` | 99 |
| **Validador de contratos** | `src/athena/core/contracts.py` (forma + semântica) | 173 |
| **Doctor** | `src/athena/core/doctor.py` (**15 checks**) | 302 |
| **Caminhos** | `src/athena/core/paths.py` | 105 |
| **CLI** | `src/athena/__main__.py` (7 subcomandos) | — |
| **Canal Telegram** | `src/athena/channel.py` — ⚠️ **não está no git** | — |
| **Supervisor** | `ops/athena.service.py` · `ops/runbook.md` | 174 · — |
| **Contratos** | `contracts/*.json` (4) | — |

---

*Criado em 2026-10-26. Requisitos em [`PLAN-phases.md`](./PLAN-phases.md);
estado vivo em [`../../docs/athena-backlog/`](../../docs/athena-backlog/).*
