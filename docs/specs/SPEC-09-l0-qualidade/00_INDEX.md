# SPEC-09 — L0: a qualidade da Athena (do instrumento ao número)

> **Status:** ⛔ rascunho · **Escopo:** `athena/` (V2.2) · **Owner:** dono
> **Depende de:** SPEC-03 (retrieve) · SPEC-05 (resolve-fuzzy) · ADR-0007 · ADR-0008 · ADR-0004
> **Bloqueia:** SPEC-07 (telegram-surface) · o Mini App · o braço denso
> **Gate do produto:** [R4 · R5](../../../../docs/ROADMAP-PRODUTO.md) — `recall_at_20 ≥ 0,80` · `mrr ≥ 0,65` · `hit_rate_at_20 ≥ 0,95` · **e o gate sai ≠ 0 quando reprova**
> **Medido em:** 2026-11-08, PC `flytwist` (`100.119.110.9`) · vault `G:\Other computers\My Laptop\notas_estudo` (worktree git, HEAD `f94bac7`)
> **Marca:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`../../PLAN-phases.md`](../../PLAN-phases.md) FASE 2 · [`../../../../docs/adr/ADR-0007-filtro-de-aplicabilidade-frontmatter.md`](../../../../docs/adr/ADR-0007-filtro-de-aplicabilidade-frontmatter.md) · [`../../../../docs/adr/ADR-0008-o-eval-e-a-recompensa.md`](../../../../docs/adr/ADR-0008-o-eval-e-a-recompensa.md) · [`../../../../docs/adr/ADR-0004-braco-denso-e-provider.md`](../../../../docs/adr/ADR-0004-braco-denso-e-provider.md)

---

## 0 · A pergunta a que esta spec responde

> **Qual é o próximo trabalho que move um número vermelho da Athena, sem esperar
> por uma decisão que é do dono?**

E a resposta é uma **medição**, não uma construção: o instrumento do filtro, o perfil
com as políticas candidatas e o *hill-climb* **já existem** — e o perfil **recomenda**
uma política que **nunca foi medida**.

---

## 1 · O veredito (o que a medição de 2026-11-08 diz)

| # | Fato medido | Onde | O que obriga |
|---|---|---|---|
| 1 | `recall_at_20` **0,3810** (alvo ≥ 0,80) · `mrr` **0,2857** (≥ 0,65) · `hit_rate_at_20` **0,3810** (≥ 0,95) · `precision_at_20` **0,0500** | `athena/src/athena/eval/metrics.py:6` · medido por `athena eval measure` (2026-11-08, **exit 1**) | ⇒ **o L0 está vermelho** e é o gate |
| 2 | a medição correu com **`filters=[sem filtro]`** | `athena/src/athena/eval/profile.py:106` | ⇒ ⇒ **o Eixo `filters` (camada L4) nunca foi varrido** |
| 3 | o Eixo `filters` já declara **`recommended=POLICIES[2]`** (= `exclude archived` + `exclude wip`) e **4 candidatos** | `athena/src/athena/eval/profile.py:161` · `:164` | ⇒ ⇒ **a política recomendada está escrita e nunca foi provada** |
| 4 | o instrumento do filtro existe: `ApplicabilityPolicy` com `exclude_status` · `exclude_daily` · `require_keys` · `fail-open` | `athena/src/athena/applicability.py:72` · `:78` · `:81` · `:82` | ⇒ ⇒ **o filtro não precisa de ser construído: precisa de ser medido** |
| 5 | o `eval climb` (auto-research por dominância) existe no CLI | `athena/src/athena/__main__.py:254` | ⇒ ⇒ **a varredura é um comando** |
| 6 | as **`edges` não têm `edge_type`** (colunas: `src_id`, `dst_raw`, `dst_id`, `dst_norm`) e há **2239** arestas mortas (**35,9%** de 6231) | `athena/retrieval/vaultsearch.py:114` · medido por `PRAGMA table_info(edges)` (2026-11-08) | ⇒ ⇒ **a R4 pede `edge_type` persistido** ⇒ ⇒ **é o segundo lever, e é de código** |
| 7 | o braço denso **nunca correu**: `sqlite3 index.sqlite` ⇒ `OperationalError: no such module: vec0` ⇒ `vec_chunk` **não existe** | medido 2026-11-08 | ⇒ ⇒ o braço denso está **⛔ bloqueado** numa decisão do dono (o provider, ADR-0004 D-2) |
| 8 | o **eval já sai ≠ 0** quando reprova | `athena eval measure` ⇒ `EXIT=1` (2026-11-08) | ⇒ ⇒ **o gate já é honesto** ⇒ ⇒ o que falta é o **número**, não o portão |

⚠️ **E o que NÃO é o gargalo (medido, para não o atacar):**

| # | Fato | Porquê não é o gargalo |
|---|---|---|
| 9 | o motor está **promovido** (`athena/retrieval/vaultsearch.py`) com dedup (815/2172 byte-idênticas removidas), FTS5 + grafo e RRF | `athena/retrieval/vaultsearch.py:347` ⇒ **a W2/W3 está feita** |
| 10 | o `eval` tem conjunto dourado (**40 notas**), métricas-alvo e *fingerprint* | `athena/src/athena/eval/metrics.py:96` ⇒ **o harness está feito** |
| 11 | o inventário de harnesses do **Hefesto** está medido ao vivo (`omo` ✅, `opencode` ✅, `codex` **401**) | [`../../../../hefesto/docs/REPORT-harness-vivo-omo-opencode.md`](../../../../hefesto/docs/REPORT-harness-vivo-omo-opencode.md) (2026-11-01) · [`../../../../hefesto/scripts/probe_harness_live.py`](../../../../hefesto/scripts/probe_harness_live.py) ⇒ ⇒ **a W1 do Hefesto também está feita** |

⇒ ⇒ **a escolha "Hefesto W1/W3 ou Athena W2/W3" já caducou**: os dois caminhos estão
**medidos e feitos**. ⇒ **a pergunta viva é: qual dos três levers vermelhos se ataca
primeiro?** ⇒ e a resposta é a ordem do **eixo de tuning por camadas** (L1→L7), que
diz: *nunca mexer numa camada alta antes de esgotar a baixa*.

---

## 2 · O mapa das fases

| fase | ficheiro | o que faz | ⛔? | o portão que fecha |
|---|---|---|---|---|
| **1** | [`01_baseline_e_portoes.md`](./01_baseline_e_portoes.md) | fixa a linha de base num ficheiro versionado e os portões que não podem regredir | não | a linha de base **é** o portão |
| **2** | [`02_varredura_do_filtro.md`](./02_varredura_do_filtro.md) | varre o Eixo `filters` (L4) — as **4** políticas — e escolhe por **número** | não | `filters ≠ [sem filtro]` **e** `recall_at_20` **melhorou** |
| **3** | [`03_arestas_tipadas_e_cura.md`](./03_arestas_tipadas_e_cura.md) | persiste o `edge_type` e resolve as 2239 arestas mortas | não | `edge_type` presente **e** arestas mortas < 5% |
| **4** | [`04_braco_denso_e_superficie.md`](./04_braco_denso_e_superficie.md) | o **seam** do braço denso (a interface, não a escolha) e a superfície Mini App (**por último**) | **⛔** (o provider) | o provider assinado |

⇒ ⇒ **a ordem não é uma preferência: é a ordem das camadas** (L1 embedding → L4
retrieval → L5 fusão). ⇒ ⇒ e o **⛔ do provider** fica no fim **de propósito**: o dono
pode assiná-lo a qualquer momento, e até lá o trabalho não para.

---

## 3 · A tabela do que JÁ está pago (o anti-duplicação)

⚠️ **Esta tabela existe porque sete transcrições de desenho propuseram construir
coisas que o repo já tem.** Ela é o filtro de entrada de qualquer proposta nova.

| o que as transcrições propõem | o que o repo **já** tem | veredito |
|---|---|---|
| `graph_nodes` + `graph_edges` (schema novo de grafo) | `notes` · `edges` · `chunks` em `index.sqlite` (1321 · 6231 · 13509) | **já pago** — falta `edge_type`, não falta a tabela |
| um *parser* de wikilinks com normalização | `build()` varre o vault e extrai as arestas (`athena/retrieval/vaultsearch.py:366`) | **já pago** |
| dedup por SHA-256 (`notes_canonical` + `note_aliases`) | `dedupe_files()` remove 815 de 2172 byte-idênticas (`athena/retrieval/vaultsearch.py:347`) | **já pago** |
| invalidação de cache com **Redis** pub/sub | o repo **não tem Redis** e decidiu o volume 2 em **SQLite** (ADR-0045 D-2) | ⛔ **fora** — um serviço novo é o oposto da decisão |
| validar o `initData` do Telegram **na Athena** | a validação vive no escopo `telegram/` e valida contra o **token deste bot** (ADR-0012 D4) | ⛔ **fora** — reimplementar aqui duplica **e** viola a anti-contaminação |
| um `Pydantic` para a API | a superfície HTTP já existe (`athena/src/athena/service.py:81`) e devolve o **envelope** | **parcial** — o envelope está; o *scope* allowlist não |
| Cytoscape.js / Swiper.js no Mini App | — | **fora de fase** (é superfície, e a superfície é a última) |

---

## 4 · As perguntas abertas (as que são do dono)

| # | Pergunta | Impacto se errar | Default provisório |
|---|---|---|---|
| **Q-1** | **O provider do embedding** (ADR-0004 D-2) | o braço denso não existe ⇒ o `degraded: dense` fica | ⛔ **sem default** — é a decisão que bloqueia a fase 4 |
| **Q-2** | **O filtro passa de heurística a coluna tipada + `WHERE`?** (ADR-0007 D1) | a heurística **encurta** o top-k (o resultado vem hidratado); o `WHERE` devolve o top-k cheio ⇒ ⇒ as duas medem coisas diferentes | medir com a heurística (o instrumento); a **promoção** fica para depois, com o número na mão |
| **Q-3** | **A aresta fuzzy entra com `edge_type='fuzzy_m4'` ou fica separada?** | o Mini App desenha a inferência como **linha pontilhada** ⇒ ⇒ precisa de um tipo próprio | `edge_type` com 3 valores: `wikilink` · `fuzzy_m4` · `dataview` |
| **Q-4** | **O que é um "turno" no `Turn`?** (o `enum` de `degraded` é verificado em runtime) | o `Turn` **não** transporta estados de transporte | o `degraded` do **envelope** (lista livre) é o lugar do transporte |

---

## 5 · A regra desta spec

> **Nenhum número sem data e sem comando. Nenhum critério sem `PASS` falsificável.
> Nenhuma fase que dependa de uma assinatura para começar.**

As fases 1–3 **não dependem de nenhuma assinatura** ⇒ podem começar já. A fase 4
depende da **Q-1** ⇒ e está escrita como **seam** (a interface que o provider vai
implementar), para que a assinatura seja o **único** que falta.

---

## 6 · História

- **2026-11-08** — criada a partir da medição de 2026-11-08 (`athena eval measure`
  ⇒ `recall_at_20` 0,3810, `filters=[sem filtro]`, `EXIT=1`) e da constatação de que
  o Eixo `filters` **já declara** uma política recomendada que nunca foi medida.
