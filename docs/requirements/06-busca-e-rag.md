# 06 — Busca e RAG: as armas, as fronteiras e o serviço de embedding

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`../../athena/retrieval/DESIGN.md`](../../retrieval/DESIGN.md)
> (o contrato do motor) · [`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) §0–§1 ·
> [`../GAP-requirements.md`](../GAP-requirements.md) §2–§4 · [`../../product.md`](../../product.md)

---

## 0. A ordem — imposta, não preferida

> **A regra do bolo RAF:** *"never tune a higher layer before exhausting the lower one. A bad
> chunking strategy (L2) cannot be fixed by a better reranker (L6)."*
> ([`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) §0)

| ordem | a camada | o que é | o dado já existe? |
|---|---|---|---|
| **1** | **filtro estrutural por frontmatter** | o `WHERE` | ✅ **sim** — 1 007/1 321 notas |
| **2** | **braço denso** | o embedding que nunca gravou | ⚠️ **~87% calculado, 0 gravado** |
| **3** | **HyDE + query rewriting** | a ponte semântica | ❌ |
| **4** | **community summaries** | a macro-estrutura | ❌ (`edge_type` nem existe) |

⇒ **A ordem começa pelo filtro por frontmatter — que é o que tem o menor insumo.** E é
**exactamente** o que o `GAP-requirements.md` §6 chama *"o gap mais barato de fechar da
Athena"*.

---

## 1. As armas — o que existe, o que está partido

| braço | estado | evidência |
|---|---|---|
| **BM25** | ✅ | `bm25(fts_chunk, 5.0, 1.0)` — o peso 5× no heading é um *reranker grátis*; FTS5 com OR, nunca AND (AND com 3 termos ⇒ **0 linhas**) |
| **grafo** | 🟡 | 6 231 arestas, **2 239 mortas (35,9%)** · `resolve()` devolve **sempre** `unresolved` · `trigram_similarity()` existe e **nunca é chamado** · ⚠️ **sem `edge_type`** ⇒ **toda aresta é indistinguível** |
| **denso** | ❌ | `search()` só corre o braço denso `if qvec is not None`, e **nenhum `qvec` é passado** ⇒ **o braço denso nunca roda em produção** · ~87% dos chunks **têm** embedding calculado e **0 gravados** (`no such module: vec0`) · o índice está em **1536-d** e o D-3 decidiu **1024-d** |

⚠️ **E o motor não expõe o rank por braço** (`REQ-AT-MOTOR-04` ⛔) ⇒ o `turn.schema.json`
exige `rank_bm25`/`rank_dense`/`rank_graph` e **não há como produzi-los** ⇒ **os portões A-2 e
A-4 são insatisfazíveis**.

⇒ **O `recall_at_20` de 0,3810 (alvo 0,80) é um sintoma disto.** O RRF funde **duas** fontes
em vez de três.

---

## 2. A fusão — o RRF e o que ele não consegue pesar

| o que o RRF faz | medido |
|---|---|
| `RRF_K = 60`, pesos `1.0 / 1.0 / 0.5` | ✅ |
| o **grafo entra depois** da 1.ª fusão — só **eleva**, nunca introduz | ✅ (é o *"nearest real analogue"* do corpus RAG) |
| **ponderar por tipo de aresta** | ❌ **impossível** — não há `edge_type` |

⇒ **O `edge_type` é o que falta para o RRF pesar a vizinhança.** E é também o que dá lugar ao
`dataview` pedido em **RQ-01** (`-- 'wikilink', 'fuzzy_m4', 'dataview'` — o transcript usa
**duas** variantes: `dataview_tag` em `:1170`, `dataview` em `:4544`).

⚠️ **E o `dataview` tem uma complication que ninguém mediu:** o acervo tem **1 765 pastas para
2 229 ficheiros** (medido 2026-11-02) ⇒ o "índice estruturado no dataview" do dono é um índice
sobre uma árvore **muito** fragmentada, e o custo do `WHERE` **não** é o do frontmatter.

---

## 3. As 4 fronteiras — o que o dono pediu e o que **nenhuma** spec cobre

| técnica | termo | ocorrências nas 8 specs + no PLAN |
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

⚠️ **O `trigram` e o `fuzzy` que existem resolvem outra coisa**: eles resolvem **arestas
quebradas** (achar o destino provável de um `[[wikilink]]` que não bate), **não** busca
tolerante a erro de digitação. O dono pediu as duas coisas; só uma foi construída.

### 3.1 As 3 "causas" do dono, e o que cada uma custa

| causa | o sintoma | a técnica | o custo |
|---|---|---|---|
| **A · contexto/tipo** | *"o sistema dá notas teóricas quando eu queria a implementação"* | filtro estrutural | ✅ **o dado está lá** — 1 spec + o `WHERE` |
| **B · floresta vs árvores** | *"5 notas isoladas, eu queria o tema espalhado por 30 notas sem links"* | community summaries (Leiden/Louvain) | ❌ depende de `edge_type` **e** de um LLM |
| **C · vocabulário** | *"perguntei em português, a nota está em technobabble"* | HyDE + query rewriting | ❌ depende do **braço denso** + um LLM local rápido |

⇒ **A ordem de custo é A → C → B**, e é **a ordem do bolo RAF** outra vez: A não depende de
nada, C depende do braço denso, B depende do grafo com tipo.

---

## 4. O serviço de embedding — a camada mais baixa

> **"The embedding model is the bottleneck of every RAG system"** — o corpus RAG, citado em
> [`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) §1.2.

| o que está decidido | o que está em contradição |
|---|---|
| **D-3**: `bge-m3`, **1024-d**, local (Ollama), sem chave, sem custo | o código: `EMBED_DIM = 1536  # MiniMax embo-01` · o DDL `FLOAT[1536]` · ⚠️ o `DESIGN.md` §11 marca 1536 como *"vendor-documented, **not** empirically confirmed"* |
| o **armazenamento**: numpy in-RAM, **nunca** `sqlite-vec` (45× mais lento) · **nunca** `embed_text` como coluna (81,7 MiB = **43%** do índice) | ⚠️ o `sqlite-vec` **está** no código e o `embed_text` **está** como coluna ⇒ `REQ-AT-MOTOR-01` e `MOTOR-02` são **falsificados** |
| o **chaveamento**: por `providerKey` + dimensão, senão uma troca de modelo mistura vetores **silenciosamente** | ⚠️ o `meta` tem **0 linhas** ⇒ o `embed_model`/`embed_dim` **não** são gravados ⇒ a troca é **indetectável** |

⇒ **O `meta` com 0 linhas é a mesma ferida do `edge_type`:** uma tabela que deveria registrar a
identidade do que foi gravado, e que está vazia.

---

## 5. O que a **fase de specs research** tem de investigar

⇒ Esta é a **entrada** da research (SDD). Não são decisões — são **perguntas com o insumo
medido**.

| # | a pergunta | o insumo que já temos | o que a resposta desbloqueia |
|---|---|---|---|
| **Q-1** | O `WHERE` do filtro por frontmatter: que chaves, que operadores, que semântica de herança? | 1 007/1 321 notas · 1 321/1 321 com `fm_keys` · 613 chunks marcados | o filtro de escopo ⇒ `filters=[sem filtro]` deixa de ser o estado |
| **Q-2** | O `edge_type`: `wikilink` / `fuzzy_m4` / `dataview` — e **`dataview` ou `dataview_tag`?** | o transcript discorda consigo mesmo (`:1170` vs `:4544`) · o chat advertiu que 3 valores têm **baixa cardinalidade** | o RRF pesa a vizinhança · o `dataview` tem onde ser gravado |
| **Q-3** | O `schema_version` no `meta`, e a migração | `meta` = 0 linhas · o índice é **derivado** ⇒ recomeçar é aceitável | a auto-cura (SH-1) tem um alvo |
| **Q-4** | O **provider**: `bge-m3` 1024-d exige re-embed de **13 509 chunks** (≈ 341 s) — ou o `embo-01` 1536-d serve e a ADR-0004 muda? | ADR-0004 D2 ⛔ **aberta**, à espera do `eval` | o braço denso ⇒ o recall |
| **Q-5** | **Contextual Retrieval** (prefixar o chunk com o contexto do pai): +35% de recall | o corpus mede *"a falha no top-5 cai de 67% → 35%"* ⇒ **exige re-embeder** ⇒ entra **junto** com L1 | ⚠️ **a maior oportunidade não usada** |
| **Q-6** | HyDE: **qual** LLM local rápido, e **qual** a latência aceitável num turno de Telegram? | o `planner.py` hoje devolve `Plan(reason="plano padrao")` fixo — **ignora a policy** | a causa **C** |
| **Q-7** | Community summaries: Leiden **ou** Louvain, e **onde** vivem os nós sintéticos? | o grafo **não** tem `edge_type` ⇒ a vizinhança é indefinida | a causa **B** |
| **Q-8** | O **reranker**: `top_k_in` 50–200 → `top_k_out` 3–20 — **se** a avaliação pedir | ⛔ **condicional**: o `retrieval/DESIGN.md` §7 recomenda **pular** neste tamanho | a FASE 9 |

⇒ ⚠️ **Q-4 está bloqueada por uma decisão que é do dono** (ADR-0004 D2), e o `eval` **já
barra** (desde 2026-11-01) ⇒ **a pré-condição está cumprida** ⇒ só falta a assinatura.

---

## 6. O que este documento **não** decide

- ❌ **O provider** (ADR-0004 D2) — ⛔ **aberta**, do dono.
- ❌ **O `edge_type`** — o valor exacto é a decisão **D-6**.
- ❌ **O `WHERE`** do frontmatter — é a fase de specs research.
- ❌ **O reranker** — condicional, e a FASE 9 é a última.
