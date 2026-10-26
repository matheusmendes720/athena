# SPEC-03-RETRIEVE — A recuperacao hibrida

> **Status:** ⛔ rascunho · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-2, A-4 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-26

**Entra:** a casca sobre o motor promovido; a fusao RRF; a subgraph expansion; as caps de semente e de total.

**Nao entra:** o motor em si (que e `retrieval/`, promovido do upstream).

| Artefato | Onde | Regra |
|---|---|---|
| `retrieval/vaultsearch.py` | `retrieval/` | o motor medido (W2) |
| `retrieval/DESIGN.md` | `retrieval/` | o **contrato** do motor |
| `retrieve.py` | `src/athena/` | a casca |

> RRF consome **rank**, nao score. O grafo entra **depois** da primeira
> fusao, com peso 0.5, para **elevar** um documento ja plausivel — nunca
> introduzir um.

- [x] A ordem final **nao** e a ordem do FTS por path. — ✅ verificado 2026-10-26: a ordem sai do RRF (`fused`), nao do `ORDER BY path`; a escada de scores medida e 0.01639 / 0.01613 / 0.01587 / 0.01562 / 0.01538.
- [x] `hops` nunca passa de 1. — ✅ verificado 2026-10-26: o motor carrega `GRAPH_HOPS = 1`; a casca (`src/athena/retrieve.py`) ainda **forca 1** se o plano pedir mais.
- [x] Semente <= 12 e total <= 40 (sem o total, um hub puxou **142** notas). — ✅ verificado 2026-10-26: `GRAPH_MAX_SEEDS = 12` e `GRAPH_MAX_NOTES = 40` no motor promovido.
- [x] O grafo nunca da boost no proprio ancora. — ✅ verificado 2026-10-26: `graph_arm()` comeca com `seen = set(seed_note_ids)`, e a ancora nao entra em `out`.

| Caso | Por que importa |
|---|---|
| 2 hops | o barulho explode; 1 hop ja alcanca hubs de 170 arestas |
| Sem teto de semente | um hub adjacente dominou a resposta |
| `sqlite-vec` como motor | **45x** mais lento que numpy in-RAM |
| FTS5 com AND | 0 linhas, sem erro |

| # | Questao | Impacto se errar | Decisao de |
|---|---|---|---|
| Q1 | O motor e promovido (copiado) ou dependido (importado) do upstream? | promovido = contrato estavel dentro do repo | implementacao |
| Q2 | O braco denso usa embeddings de qual provider? | D-3 no guarda-chuva | **dono** |
| Q3 | A rerank (cross-encoder) entra depois? | so se a avaliacao mostrar que falta | implementacao |

## Medido (2026-10-26) — a W2 fechou

| Medida | Valor | Como reproduzir |
|---|---|---|
| corpus | 2.172 arquivos → **1.321 notas unicas** (851 duplicatas removidas) | `python retrieval/vaultsearch.py --build` |
| indice | **13.509 chunks**, 6.231 arestas, **106,89 MiB** | idem (build: **120 s** nesta maquina; 341 s no build frio do upstream) |
| latencia | p50 **1,25 ms** (BM25+grafo), 3,34 ms (hibrido completo) | `python retrieval/vaultsearch.py "embedding vector dimensions"` |
| a casca responde | `athena ask "embedding vector dimensions"` → 20 candidatos com caminho real, `degraded: dense` | `PYTHONPATH=src python -m athena ask "..."` |
| o braco denso | **fora** — sem provider (Q2/D-3 em aberto) ⇒ aparece como `degraded`, nunca como resultado inventado | idem |

⚠️ **O que ainda nao existe:** o braco denso (Q2), o grounding (SPEC-04) e a
resolucao fuzzy (SPEC-05) sao outras specs. Esta spec fecha quando a casca
esta ligada — e ela esta.
