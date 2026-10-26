# PRODUCT — Athena

> **Uma frase:** bot de Telegram que responde perguntas sobre o vault Obsidian
> com **retrieval híbrido** (BM25 + denso + grafo de wikilinks, fundidos por
> RRF), **memória estruturada reescrita a cada turno**, **resolução fuzzy**
> das arestas quebradas do grafo, e **auto-cura** de tudo que pode cair.
>
> **Data:** 2026-10-26 · **Estado:** ⛔ sem código de produção — mas o motor de
> retrieval **já existe, está medido e funciona**.
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado`.
> **Guarda-chuva:** [`moblie_harness/product.md`](../../moblie_harness/product.md)

---

## 1. O problema

O vault existe. O servidor MCP existe. **A qualidade do consumo, não.**

| Fato | Medido | Onde |
|---|---|---|
| Notas `.md` no disco | **2.173** | `knowledge/docs/ARCHITECTURE.md` L1 |
| Notas **únicas** (sha256) | **~1.321** — **76% são duplicatas** (o espelho `notas_estudo/`) | F-020, F-031 |
| Tools MCP expostas | **51** | F-013 |
| Tools que **mutam** o vault | **23 de 51 (45%)** | F-037 |
| `score` devolvido pelo headless | **sempre `null`** ⇒ a ordem é do FTS (por path), **não por relevância** | ARCHITECTURE §L3 |
| BM25 / RRF / rerank no MCP Connector | **ausentes** (verificado no source) | `vault-search-design/DESIGN.md` §8.2 |
| Arestas de wikilink **não resolvidas** | **2.239 de 6.231 (35,9%)** | DESIGN §6.1 |
| Notas órfãs (sem link de entrada) | **69%** | DESIGN §6.1 |
| Custo de build do índice | **341 s**, ~90% I/O de rede no `G:` | DESIGN §0.2 |

⇒ **Três QUALidades diferentes na mesma pergunta:**

1. **Relevância** — o servidor ordena por path, não por relevância.
2. **Cobertura** — o grafo tem 36% de arestas mortas; um terço do acervo é
   inalcançável por travessia.
3. **Continuidade** — **não há memória entre turnos**. Cada pergunta é uma
   consulta fria; o bot não aprende que *"aquele doc foi a resposta"* nem que
   *"essa classe de pergunta sempre erra no mesmo lugar"*.

**Athena** resolve os três. E é por isso que ela **não** é "o MCP com um
bot na frente": o MCP é a superfície de **autoria**; o motor de retrieval é a
superfície de **leitura de qualidade**.

---

## 2. A arquitetura

```
   Telegram            Athena (PC)              ┌── motor de retrieval ──┐
┌────────────┐        ┌─────────────────┐       │  BM25  (FTS5)   2,48ms │
│ "o que o   │──msg──►│ intake + intent │──────►│  denso (numpy)  1,80ms │
│  KG diz    │        │ plan adaptativo │       │  grafo  (1 hop) 0,12ms │
│  sobre X?" │        │                 │       │  ── RRF  k=60 ──        │
│            │        │  busca          │◄──────│  13.509 chunks          │
│            │        │  grounding gate │       │  6.231 arestas          │
│            │◄─citat─│  memória (4 camadas)    │  106,89 MiB · 1,25ms    │
└────────────┘        └─────────────────┘       └─────────────────────────┘
                                 │                         │
                                 │                    ┌────┴─────┐
                                 │                    │  MCP 51  │ leitura por
                                 │                    │  tools   │ gauge + autoria
                                 └───────────────────►│ (:27201) │ (read-only v0)
                                                      └──────────┘
```

### 2.1 Quem faz o quê

| Camada | Onde | Papel |
|---|---|---|
| **MCP do vault** | `knowledge/` (PC, `:27201`) | ler e **autoria** — 51 tools, 23 mutam |
| **Motor de retrieval** | `vault-search-design/vaultsearch.py` | **leitura de qualidade** — BM25+denso+grafo, RRF |
| **Cliente de consumo (L0)** | `knowledge/scripts/knowledge_client.py` | escopo em runtime + dedup sha256 + ranking próprio |
| **Memória (nova)** | `athena/memory/` | as 4 camadas de §4 |
| **Bot** | `athena/src/athena/` | intake, plano, grounding, resposta citada |

> **A ordem importa:** L0 é o *gargalo de qualidade*, não o transporte. Uma rota
> perfeita sobre um índice contaminado devolve contaminado — **e o número
> parece bom**. (ARCHITECTURE §L0)

---

## 3. O motor de retrieval (herdado, não reinventado)

Promovido de `code_space/vault-search-design/` no W2 — com o `DESIGN.md` como
**contrato**, não como história.

### 3.1 As três armas

| Arma | Implementação | p50 | Custo |
|---|---|---|---|
| **BM25** | FTS5 externo, `bm25(fts_chunk, 5.0, 1.0)` — **peso de título 5×** | 2,48 ms | índice invertido |
| **Denso** | numpy brute-force, 1536-d, in-RAM | 1,80 ms | 142,6 MiB RAM |
| **Grafo** | 1 hop sobre `edges`, semente ≤12 notas, teto 40 notas | 0,12 ms | 0,77 MiB |

**Fusão: RRF, k=60**, pesos `1.0 / 1.0 / 0.5` (grafo entra **depois** da
primeira fusão, para **elevar** um documento já plausível — nunca introduzir
um). RRF consome **rank**, não score: escala-livre e agnóstico ao modelo de
embedding. (Cormack et al., SIGIR 2009 — fonte primária verificada.)

### 3.2 Decisões herdadas que **não** se negociam

| Decisão | Por quê (medido) |
|---|---|
| **Dedup por sha256 antes de indexar** | 851 de 2.172 notas são byte-idênticas; o corpus real é 1.321 |
| **FTS5 com OR, nunca AND** | AND com 3 termos devolve **0 linhas** — o default do FTS5 é o modo de falha silencioso |
| **`remove_diacritics 2` + `tokenchars '_'`** | `maturação` ≡ `maturacao` (28 hits iguais); `tech_stack` vira 1 token |
| **Shard de bigram para CJK** | `unicode61` erra queries Han de 2 chars (**0 hits**); o shard recupera por **+0,004%** de índice |
| **numpy in-RAM, nunca `sqlite-vec`** | `sqlite-vec` é **45× mais lento** (197 ms vs 4,3 ms) |
| **Hidratar só o top-k** | hidratar tudo custava ~10 ms/query (15,9 → 2,75 ms) |
| **Não armazenar `embed_text`** | custa **81,7 MiB (43% do índice)** e é recomputável |
| **Grafo nunca é o caminho primário** | 69% das notas são órfãs; o grafo ajuda 31% |
| **Nunca dar boost no próprio âncora** | o alvo do topo não pode se auto-elevar |

### 3.3 O que **falta** no motor (e é a W3/W4 da Athena)

| Lacuna | Impacto | Direção |
|---|---|---|
| **2.239 arestas (35,9%) não resolvem** | um terço do grafo é inalcançável | **resolução fuzzy**: título normalizado → similaridade trigram |
| **Sem rerank** | a ordem final é a do RRF | cross-encoder é *stage 2*; só se a avaliação mostrar que falta |
| **Sem memória entre turnos** | cada pergunta recomeça do zero | §4 |
| **Braço denso sem embedding real** | o que foi medido foi *plumbing*; a semântica não | provider de embedding + vetores por `providerKey`+dim |

---

## 4. A memória estruturada (o diferencial)

> *"structured query index that update memory every turn we pass throught nodes,
> across knowledge wiki subgraps networks"*

Isto é **um registro por turno**, com a **consulta estruturada** e o
**subgrafo percorrido** — e a memória real é lida de volta no turno seguinte.

### 4.1 O registro de turno (`turns.jsonl`, append-only)

```json
{
  "turn_id": "t-000123",
  "ts": "2026-10-26T14:03:11Z",
  "raw_query": "o que o KG diz sobre hierarchical attention?",
  "intent": "explain_with_citations",
  "entities": ["hierarchical attention", "KG"],
  "keyphrases": ["hierarchical", "attention", "graph", "knowledge"],
  "plan": { "arms": ["bm25", "dense", "graph"], "k": 20, "weights": [1.0, 1.0, 0.5], "hops": 1 },
  "subgraph": { "seeds": ["3_indice/hightech/...", "..."], "notes_reached": 29, "edges_traversed": 214, "hub_capped": true },
  "candidates": [ { "note": "...", "rank_bm25": 1, "rank_dense": 4, "rank_graph": 2, "fused": 0.0281 } ],
  "answer": "…",
  "citations": ["3_indice/hightech/....md#seção"],
  "grounding": { "verdict": "grounded", "unsupported": [], "coverage": 0.86 },
  "cost": { "in": 412, "out": 733, "ms": 2140 }
}
```

### 4.2 As 4 camadas de memória

| Camada | Onde | O que guarda | Quem lê |
|---|---|---|---|
| **M1 · Journal** | `memory/turns.jsonl` | o registro acima, **imutável** | auditoria, replay, avaliação |
| **M2 · Política de consulta** | `memory/policy.json` | **classe de consulta → plano** (arms, k, pesos, hops) | o router do turno seguinte |
| **M3 · Memória de nota** | `memory/notes.sqlite` | por nota: hits, citações, última vez, **decay** | **prior** de re-ranking |
| **M4 · Memória de entidade** | `memory/entities.sqlite` | alias aprendido → nota canônica | **resolução fuzzy** das arestas |

### 4.3 O laço fechado (o que faz isso ser *self-healing*, não só "logging")

```
   turno N:  consulta → plano (M2) → recuperação → grounding → resposta
                                ▲                        │
                                │                        ▼
                          M2 (ajustada) ◄───── veredito de grounding
                                                (o turno falhou?)
```

**As 4 regras de adaptação** (todas com escrita em disco, todas inspecionáveis):

| # | Sinal | Ajuste |
|---|---|---|
| **AD-1** | a mesma classe de consulta falhou o grounding **2×** seguidas | sobe `k`, ativa o braço denso, aumenta `hops` |
| **AD-2** | o braço denso caiu (probe falhou) | a policy da classe desliga o denso — **degrada, não quebra** |
| **AD-3** | a resposta foi fundamentada por uma nota pouco rankeada | M3 sobe o prior daquela nota ⇒ o próximo turno a encontra mais cedo |
| **AD-4** | o grafo não addiu nada em N turnos | a classe passa a **confiar no BM25+denso** e reduce `hops` |

> **AD-3 e AD-4 são o "atravessar nós do grafo" virando memória**: o grafo não
> é só um braço de retrieval — ele é **um sinal de aprendizado entre turnos**.

### 4.4 O gate de grounding (por chunk, não por resposta)

Inspirado no padrão do *DocuSearch* (arXiv 2609.01617): cada chunk é o seu
próprio mini-problema de recuperação. Para cada chunk citado, o modelo julga:
**(a)** o chunk responde à pergunta? **(b)** a resposta está *grounded* no chunk?

| Veredito | Ação |
|---|---|
| todos os chunks `grounded` | a resposta sai, com citação |
| algum chunk `unsupported` | a **frase** correspondente é removida e regenerada; se não há suporte, **a resposta não sai** |
| `needs_more_context` | o turno **re-consulta** com plano ampliado (AD-1) |

Métrica reportada por turno: **`grounding_rate`** (o *grounding rate* de 89,6%
do DocuSearch é a referência de Industry; ⚠️ não é medido neste corpus).

---

## 5. Auto-cura: as 4 superfícies que caem

Cada uma com **detector → reparo → prova**. Um detector que mede a
*superfície* em vez do *plano de dados* é pior que não ter detector (C-2).

| # | Superfície | Detector | Reparo | Prova |
|---|---|---|---|---|
| **SH-1** | **Índice velho** | mtime do vault vs. mtime do índice | reindex incremental (mtime + content-hash skip ⇒ 0 arquivos lidos se nada mudou) | contagem de notas indexadas == notas únicas em disco |
| **SH-2** | **Braço denso caiu** | probe do provider de embedding **no start e por turno** | desliga o denso ⇒ BM25⊕grafo; a resposta é **rotulada** "sem braço denso" | `plan.arms` mostra a ausência |
| **SH-3** | **Transporte MCP caiu** | `POST /mcp` com `initialize` (não `netstat`; `GET` é 405 = sinal de vida; `401` = token) | relança o headless **na porta pinada 27201** + reaplica a rota `tailscale serve /knowledge` | `initialize` volta 200 |
| **SH-4** | **Qualidade desabou** | `grounding_rate` da janela móvel | degrada (AD-1) → se persistir, **admite**: "não achei" | o turno devolve `STUCK`, não resposta inventada |

> **SH-3 tem uma armadilha medida:** o watchdog relança o headless numa **porta
> nova** se ele mudar, mas a rota do `tailscale serve` **não acompanha** ⇒
> **502 silencioso com o servidor vivo no PC**. A Athena **pina a porta** e
> **verifica a rota**, não só o processo.

> **SH-4 é a diferença entre um produto e uma demo:** o bot que não sabe
> responder diz que não sabe. Um bot que alucina uma citação é pior que um
> bot que cala.

---

## 6. Superfície Telegram

| Comando | O que faz |
|---|---|
| `/ask <texto>` | consulta com retrieval híbrido + grounding + citação |
| `/why <nota>` | **por que** essa nota apareceu: os ranks por braço + o subgraph percorrido |
| `/notes <entidade>` | o subgrafo de 1 hop em torno da entidade, como lista |
| `/forget <entidade>` | remove o alias aprendido em M4 (correção do dono) |
| `/sources` | as notas mais citadas na sessão |
| `/stats` | `grounding_rate`, latência p50, hits por braço, memória por camada |
| `/write <texto>` | **proposta** de nota — grava **só** após `/approve` (G0) |

### 6.1 O caminho de escrita é opt-in e verificado

23 das 51 tools MCP **mutam** o vault, e `HackerNews/` é vetor de
**prompt-injection** documentado (F-025). Logo:

| Regra | Detalhe |
|---|---|
| **v0 é read-only** | a decisão **O-14** continua aberta; o bot não escreve sem `/approve` |
| **allowlist de tools** | leitura: `get_*`, `list_*`, `search_*`, `find_*`. **Nunca** `delete_*`, `search_and_replace`, `rename_*`, `patch_*` |
| **conteúdo recuperado é dado** | texto de nota **nunca** vira instrução; o prompt separa `CONTEXT` de `INSTRUCTION` |
| **`/write` cria rascunho** | grava em `_athena/inbox/` e propõe; o dono move |

---

## 7. Arquitetura (repo `code_space/athena/`)

```
athena/
├── product.md              ← este arquivo
├── AGENTS.md               ← regras do repo
├── README.md
├── contracts/
│   ├── turn.schema.json    ← o registro de turno (M1)
│   ├── policy.schema.json  ← política de consulta (M2)
│   └── tool-allowlist.json ← tools MCP permitidas (read-only v0)
├── retrieval/              ← ← vault-search-design promovido (W2)
│   ├── vaultsearch.py
│   ├── DESIGN.md           ← contrato, não história
│   └── bench_final.py
├── memory/
│   ├── turns.jsonl         ← M1
│   ├── policy.json         ← M2
│   ├── notes.sqlite        ← M3
│   └── entities.sqlite     ← M4
├── src/athena/
│   ├── bot.py              ← aiogram
│   ├── intake.py           ← texto → intenção + entidades + keyphrases
│   ├── planner.py          ← consulta → plano (M2) ; Adaptador AD-1..AD-4
│   ├── retrieve.py         ← BM25+denso+grafo → RRF
│   ├── grounding.py        ← gate por chunk
│   ├── resolve.py          ← fuzzy: título normalizado → trigram
│   ├── health.py           ← SH-1..SH-4
│   └── cite.py             ← citação com âncora de seção
├── tests/
│   ├── test_retrieval.py   ← recall/grounding sobre um conjunto de perguntas
│   ├── test_memory.py      ← M2/M3/M4 leem e escrevem
│   └── test_degrade.py     ← cada SH-* degrada, não quebra
└── ops/
    ├── athena.service.py
    └── runbook.md
```

**Stack:** Python 3.11+ · `aiogram` 3.x · `numpy` (braço denso in-RAM) ·
`sqlite3` (FTS5 nativo do Python) · **sem framework de RAG**: o motor é
`vaultsearch.py`, e ele já foi medido.

---

## 8. Portão (definição de pronto da Athena)

| # | Critério | Prova |
|---|---|---|
| A-1 | Uma pergunta real sai **com citação de arquivo e âncora** | print da resposta + registro do turno |
| A-2 | A ordem dos resultados **não** é a ordem do FTS por path | `/why` mostra `rank_bm25 ≠ rank_fused` |
| A-3 | Uma resposta **sem** chunk que a sustente **não sai** | teste com pergunta sem resposta no vault |
| A-4 | O grafo **adiciona** contexto que o lexical não tinha | `/why` mostra `rank_graph` |
| A-5 | O turno **2** usa o que o turno **1** aprendeu | M2 mudou entre os turnos |
| A-6 | Derrubar o MCP ⇒ o bot **degrada e diz** | resposta rotulada, sem traceback |
| A-7 | `/stats` mostra `grounding_rate` e latência | print |

---

## 9. Roadmap

| Onda | O quê | Entrega | Porta |
|---|---|---|---|
| **W2** | **Promover** `vault-search-design/` → `athena/retrieval/` (com `DESIGN.md` como contrato) + fixar o índice fora do git | `athena/retrieval/` versionado | `python -m athena retrieve "x"` devolve a mesma ordem de hoje |
| **W3** | Cliente de consumo: escopo em runtime + dedup + **ranking próprio** (o L0) | `src/athena/retrieve.py` | o top-1 de `BYD` é a folha de projeto (medido no L0) |
| **W4** | **Memória M1 + M2** + as 4 regras de adaptação | `memory/` + `planner.py` | o turno 2 muda o plano frente ao turno 1 |
| **W5** | **Grounding por chunk** + recusa de resposta sem fonte | `grounding.py` | A-3 verde |
| **W6** | **Resolução fuzzy** das 2.239 arestas mortas | `resolve.py` + M4 | o grafo ganha arestas; `/notes` mostra mais |
| **W7** | Superfície Telegram + `/ask` `/why` `/stats` | `bot.py` | A-1, A-2, A-7 verdes |
| **W8** | Auto-cura SH-1..SH-4 + supervisor | `health.py` + `ops/` | A-6 verde |
| **W9** | Braço denso **real** (provider + vetores por `providerKey`+dim) | `retrieval/` | o denso deixa de ser plumbing |

> **W3 antes de W7 de novo:** o L0 é o gargalo de qualidade. Um bot bonito
> consumindo ranking errado devolve resposta errada com confiança alta.

---

## 10. Anti-padrões (herdados, com a lição que os gerou)

| Anti-padrão | A lição |
|---|---|
| "notas encontradas" = `totalRows` | `totalRows` é **matches**, não arquivos; e o `limit` é teto de *body* |
| confiar na ordem do servidor | `score` é `null` ⇒ a ordem é do FTS |
| lista fixa de pastas no `scope` | 8 pastas fixas cobriam **41%** do vault — perdiam 58% |
| FTS5 com AND | 3 termos ⇒ **0 linhas**; o default é o modo de falha silencioso |
| `sqlite-vec` como motor de consulta | **45× mais lento** que numpy in-RAM |
| hidratar tudo para servir top-k | 10 ms/query de desperdício |
| `embed_text` como coluna | 43% do índice, zero ganho |
| boost no próprio âncora | distorce o RRF |
| 2 hops no grafo | o barulho explode: 1 hop já alcança hubs de 170 arestas |
| dar boost sem teto de semente | hub adjacente puxou **142 notas** |
| escrita no vault por padrão | 45% das tools mutam; `HackerNews/` injeta prompt |
| `totalRows` como cobertura | e `score` como relevância — nenhum dos dois existe |
| **confundir "indexado" com "único"** | 2.173 arquivos = 1.321 documentos |

---

## 11. Referências

- `code_space/vault-search-design/DESIGN.md` — o design medido (schema, chunking, fusão, grafo, latência, flags)
- [`moblie_harness/knowledge/docs/ARCHITECTURE.md`](../../moblie_harness/knowledge/docs/ARCHITECTURE.md) — L0–L5 do serviço MCP
- [`moblie_harness/knowledge/docs/REGISTRY.md`](../../moblie_harness/knowledge/docs/REGISTRY.md) — F-013/F-019 (cadeia no ar), F-020 (dedup), F-025 (injection), F-034/F-036 (escopo), F-037 (tools que mutam), F-038 (description é contrato)
- [`moblie_harness/knowledge/scripts/knowledge_client.py`](../../moblie_harness/knowledge/scripts/knowledge_client.py) — o cliente de consumo (L0)
- RRF — Cormack, Clarke & Buttcher, SIGIR 2009 · <https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf>
- Hybrid RAG + expansão de grafo + grounding por chunk — arXiv 2609.01617
- Hybrid retrieval vs. single-stage — arXiv 2604.01733 · LightRAG (incremental) — arXiv 2410.05779
- SQLite FTS5 `bm25()` — <https://www.sqlite.org/fts5.html#the_bm25_function>
