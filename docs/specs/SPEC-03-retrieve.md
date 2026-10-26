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

- [ ] A ordem final **nao** e a ordem do FTS por path.
- [ ] `hops` nunca passa de 1.
- [ ] Semente <= 12 e total <= 40 (sem o total, um hub puxou **142** notas).
- [ ] O grafo nunca da boost no proprio ancora.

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
