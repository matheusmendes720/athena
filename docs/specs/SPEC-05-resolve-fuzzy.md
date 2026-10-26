# SPEC-05-RESOLVE-FUZZY — A resolucao fuzzy das arestas quebradas

> **Status:** ⛔ rascunho · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-4 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-26

**Entra:** a resolucao em 3 passos (exato -> normalizado -> trigram); a memoria de alias (M4); o `/forget`.

**Nao entra:** a recuperacao (e da SPEC-03).

| Artefato | Onde | Regra |
|---|---|---|
| `resolve.py` | `src/athena/` | a resolucao |
| `core/memory.py` (M4) | `src/athena/core/` | os aliases aprendidos |

> **2.239 de 6.231 arestas (35,9%) nao resolvem.** Resolver e o que devolve
> um terco do acervo a travessia de grafo. E a M4 e o que faz a resolucao
> melhorar com o uso.

- [ ] A resolucao normalizada (sem diacriticos, sem espacos) precede a trigram.
- [ ] A similaridade trigram esta implementada no repo (sem dependencia).
- [ ] Todo alias aprendido pode ser removido pelo dono (`/forget`).
- [ ] O alias aprendido tem precedencia sobre a heuristica.

| Caso | Por que importa |
|---|---|
| So busca exata | 36% do grafo continua morto |
| Trigram sem normalizar | `maturação` vs `maturacao` nao se aproximam |
| Alias aprendido e nao removivel | o dono perde o controle da memoria | 

| # | Questao | Impacto se errar | Decisao de |
|---|---|---|---|
| Q1 | `rapidfuzz` entra (e medido) ou a implementacao propria da trigram basta? | dependencia a menos | implementacao |
| Q2 | Qual o limiar de aceitacao da trigram? | decide quantas arestas falsas entram | implementacao |
| Q3 | O alias learned e global ou por vault? | por vault e mais seguro | implementacao |
