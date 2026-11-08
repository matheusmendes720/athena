# ARCHITECTURE · ATHENA — o anexo: as lacunas, as alavancas e os instrumentos

> **O que isto é:** o anexo da [peça de 12 secções](./ARCHITECTURE.md) — as **6 lacunas**
> (a lente L13), as **3 alavancas** que as fecham, e os **instrumentos** que reproduzem
> cada número.
> **Escopo:** `athena/` (V2.2) · **Medido em:** 2026-11-04 · **Marca de evidência:**
> `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> ⚠️ **As citações `file:line` usam o caminho desde a raiz** — o `devbox/phone-tui/` tem
> `health.py` e `memory.py` que **colidem pelo nome** com os da Athena ⇒ uma citação
> curta resolve para o ficheiro **errado** (medido 2026-11-04).

---

## A · As 6 lacunas — o que NÃO tem ninguém que o apanhe

> ⚠️ **A regra da grelha:** *a falha tem de ser apanhada pela **camada mais barata** que a
> consegue ver.* ⇒ ⇒ **não é a soma das camadas — é a ausência de lacunas.**
> ⇒ **um risco tem dono; uma lacuna não tem.**

| # | A lacuna | Porquê **não** é um risco, é uma lacuna | O `PASS` que a fecha |
|---|---|---|---|
| **1** | ⛔ **o grounding semântico** | o A-3 é a **única** coisa que apanha *"a citação existe mas não sustenta"* ⇒ e o portão **verde** hoje **não diz** que a resposta é verdadeira ⇒ ⇒ o portão verde é uma afirmação **mais fraca** do que parece | `judge()` com ≥ **1** importador de produção **e** um turno real com `grounding.level == "semantic"` ⇒ **vermelho** enquanto o nível for `mechanical` |
| **2** | ⛔ **o índice parcial** | sem o H-1, **nenhuma** camada acima vê que o corpus não foi lido inteiro ⇒ ⇒ o `eval` mede a qualidade **de um índice que ninguém sabe se está completo** | o `eval` a correr contra um snapshot com sha256 verificado nas duas pontas **e** `recall_at_20` ≥ **0,80** ⇒ **vermelho** enquanto o `eval` barrar |
| **3** | ⛔ **o `grounding_rate` no `/stats`** | o dono **não tem** o número ⇒ ⇒ o A-7 é insatisfazível e ninguém sabe | o `/stats` expõe o `grounding_rate` do journal real ⇒ **vermelho** enquanto o campo não existe |
| **4** | ⛔ **o `edge_type` ausente** | as arestas mortas (**2239 de 6231**) degradam o braço graph **em silêncio** ⇒ ⇒ o A-4 mede que o grafo promove, **não** que o grafo sabe o que é um wikilink | **0** arestas com `dst_id` NULL **e** a coluna `edge_type` presente ⇒ **vermelho** enquanto houver arestas mortas |
| **5** | ⛔ **a divergência 1536/1024** | `meta` vazio ⇒ o índice **não sabe** que modelo o gerou ⇒ ⇒ o re-index seguinte produz um índice **incomparável** | `meta` com o modelo e a dimensão **e** `EMBED_DIM` a **ler de `meta`** ⇒ **vermelho** enquanto `meta` tiver 0 linhas |
| **6** | ⚠️ **o `scripts/count-requirements.py` não rastreado** | o número dos 62 REQs é de máquina ⇒ ⇒ um clone novo não reconta ⇒ e o `docs-check` **não** o apanha | `git ls-files scripts/count-requirements.py` devolve o ficheiro ⇒ **vermelho** enquanto for `untracked` |

---

## B · As 3 alavancas — o que fecha mais por menos

⚠️ **A alavanca de arcabouço** (L18): *qual é a **menor** mudança estrutural que destrava
**o mais**?* ⇒ aqui, as **7** lacunas fecham com **3** alavancas — e **4** delas (1, 3, 4,
5) fecham com **um re-index** e **um** ficheiro novo.

| Alavanca | Fecha | O que é | O custo |
|---|---|---|---|
| **A · o grounding** | a lacuna **1** | `grounding.py` deixa de devolver `UNGROUNDED` incondicional ⇒ ⇒ o `grounding.level` sobe de `mechanical` para `semantic` | o **modelo** é chamado ⇒ a latência sobe e o `grounding` deixa de ser **mecânico** ⇒ ⇒ o piso continua o mecânico (o semântico é **o veredicto**, não o piso) |
| **B · o dado** | as lacunas **2**, **4**, **5** | **um re-index** que grava `edge_type` e `meta` (modelo + dimensão) **e** um snapshot verificado (o H-1) | o re-index do índice de **106,9 MiB** ⇒ e ⚠️ o `edge_type` muda a **semântica** do RRF ⇒ ⇒ o `eval` tem de correr **depois**, senão a comparação é contra o índice velho |
| **C · a memória** | as lacunas **3** e **6** | o `/stats` expõe o `grounding_rate` ⇒ e o `count-requirements.py` passa a estar **rastreado** | é o mais barato: **um** campo e **um** `git add` |

⇒ ⇒ **a ordem não é pela dificuldade, é pelo que desbloqueia** (L17): **B** primeiro
(o `eval` só mede contra um índice completo e com `meta`), **A** depois (o veredito precisa
do índice em que foi medido), **C** a qualquer momento (não desbloqueia nada) ⇒ ⇒ ⇒ e o
**PASS** de cada alavanca está na [peça](./ARCHITECTURE.md) §8.

---

## C · Os instrumentos — como reproduzir cada número

| O número | O comando (desde a raiz do repo) | A data |
|---|---|---|
| **153 passed** | `cd athena && C:/Python314/python.exe -m pytest tests -q` | 2026-11-04 |
| **40** erros de lint (= baseline) | `cd athena && C:/Python314/python.exe -m ruff check src tests` | 2026-11-04 |
| `"ok": true` (o portão) | `cd athena && PYTHONPATH=src C:/Python314/python.exe -m athena gate --json` | 2026-11-04 |
| `"ok": true` · vault **2206** `.md` · MCP HTTP 200 | `cd athena && PYTHONPATH=src C:/Python314/python.exe -m athena doctor --json` | 2026-11-04 |
| o corpus (**41**) · os REQs (**62**) · os portões (**7**) · as ADRs (**49**/**21**/**9**) | `C:/Python314/python.exe scripts/count-requirements.py` | 2026-11-04 |
| `rc=1` · `recall_at_20` = **0,3810** | `cd athena && C:/Python314/python.exe -m athena eval measure` | 2026-11-04 |
| o artefacto: `validate_all() -> [True, True, True]` | `cd athena && C:/Python314/python.exe -m build --wheel` ⇒ extrair ⇒ correr | 2026-11-04 |

⚠️ **O `scripts/count-requirements.py` não está rastreado** ⇒ o número dos 62 REQs é
**estado de máquina** ⇒ ⇒ a lacuna **6** da tabela acima.

---

## D · Referências

- [`./ARCHITECTURE.md`](./ARCHITECTURE.md) — a peça de 12 secções (§0 o veredito · §1 a pilha · §4 o que está quebrado · §8 os passos · §11 a grelha de falha)
- [`./requirements/09-decisoes-abertas.md`](./requirements/09-decisoes-abertas.md) — a folha de assinatura (as 8 adiadas)
- [`./PLAN-phases.md`](./PLAN-phases.md) — o registo de execução (62 REQs · 10 fases · 7 portões)
- [`../../docs/CORRECTION-LOG.md`](../../docs/CORRECTION-LOG.md) — a fonte de arbitragem (**265** entradas, 2026-11-04)
- [`../../docs/TEMPLATE-stack-map.md`](../../docs/TEMPLATE-stack-map.md) — o molde (a lente **L13** · a **L18**)
