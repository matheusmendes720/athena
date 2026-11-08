# 00_INDEX — specs do escopo

> **Escopo:** `athena/` · **Produto:** [`../../product.md`](../../product.md) ·
> **Requisitos:** [`../PLAN-phases.md`](../PLAN-phases.md) ·
> **Design:** [`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) ·
> **Progresso:** [`../../../docs/athena-backlog/`](../../../docs/athena-backlog/)
> **Marca:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado`
> **Atualizado:** 2026-10-26

Uma spec por modulo. Cada uma aponta para o gate do `product.md` que ela
precisa fechar — uma spec sem gate nao sabe dizer quando terminou.

## Como usar

1. A **questao aberta** (`§6`) e o que se refina. As specs nascem com as
   perguntas Hard, nao com respostas.
2. O **criterio de aceitacao** (`§4`) e verificavel — se nao da para provar,
   o criterio esta mal escrito.
3. Mudou o contrato? Mude a spec **no mesmo commit** que muda o contrato.
4. Cada criterio de uma spec tem um **ID de requisito** em
   [`../PLAN-phases.md`](../PLAN-phases.md) (`REQ-AT-<FASE>-<NN>`), com o
   estado e a prova medida. **O que está em uma spec e não está no PLAN não
   está requerido.**
   ⚠️ **2026-11-02: esta regra é INAPLICÁVEL hoje** — os **34** critérios das 8 specs têm
   **0** ids `REQ-AT` (medido por `scripts/count-requirements.py`). ⇒ a correcção é **mecânica**:
   pôr o id em cada critério. Ver [`../requirements/08-rastreabilidade.md`](../requirements/08-rastreabilidade.md) §3.

> ⚠️ **O arbitrador dos portões A-1…A-7** (2026-11-02): o **mesmo conjunto de ids** é definido
> **três vezes** num escopo. O [`../../product.md`](../../product.md) §8 e o
> [`../PLAN-phases.md`](../PLAN-phases.md) §13.1 **concordam**; ⚠️ o
> [`../00_INDEX.md`](../00_INDEX.md) §1 renumerou em silêncio. ⇒ **★ o `product.md` §8 manda**
> (é a definição de *"pronto"* da Athena) — a assinatura está pendente em
> [`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md) **D-3**.
>
> ⚠️ **E há uma FASE 10 · DELIVERY** desde **2026-11-02** ([ADR-0034](../adr/ADR-0034-a-fase-10-delivery-e-a-disciplina-cross-scope.md)):
> ela guarda o que é *da Athena* na cadeia `corpus → REQ → spec → portão → prova`. ⇒ **ela ainda
> não tem spec** — e a spec dela é o **primeiro** item da fase de specs research.

## Como as specs se ligam aos requisitos

| Spec | REQs | Gate | Verdade |
|---|---|---|---|
| [`SPEC-01-intake-and-intent`](SPEC-01-intake-and-intent.md) | `PLAN-01`, `PLAN-02` | A-1 | ⛔ rascunho · **0** fechado |
| [`SPEC-02-planner-and-memory`](SPEC-02-planner-and-memory.md) | `PLAN-03`…`PLAN-06`, `MEM-01`…`MEM-05` | A-5 | ⛔ rascunho · **2** fechados |
| [`SPEC-03-retrieve`](SPEC-03-retrieve.md) | `MOTOR-01`…`MOTOR-08` | A-2, A-4 | 🟡 casca ligada · **2** fechados — **e o D-3 pendente é uma contradição de dimensão** (o código está em 1536-d, D-3 decidiu 1024-d) |
| [`SPEC-04-grounding`](SPEC-04-grounding.md) | `GND-01`…`GND-05` | A-1, A-3 | ⛔ rascunho · **0** fechado |
| [`SPEC-05-resolve-fuzzy`](SPEC-05-resolve-fuzzy.md) | `RES-01`…`RES-04` | A-4 | ⛔ rascunho · **2** fechados |
| [`SPEC-06-health-selfhealing`](SPEC-06-health-selfhealing.md) | `OPS-01`…`OPS-03` | A-6 | ⛔ rascunho · **2** fechados |
| [`SPEC-07-telegram-surface`](SPEC-07-telegram-surface.md) | `SURF-01`…`SURF-07` | A-1, A-2, A-7 | ⛔ rascunho · **3** fechados — e os 3 são da **superfície HTTP**, não do Telegram (o bot é stub) |
| [`SPEC-08-ops`](SPEC-08-ops.md) | `OPS-04`, `OPS-05`, `BASE-08`…`BASE-10` | A-6 | ⛔ rascunho · **1** fechado |

> ⚠️ **A ordem de implementação abaixo é a do `product.md` §9 e ela está
> errada** — ver [`../PLAN-phases.md`](../PLAN-phases.md) §2: a **FASE 2 (EVAL,
> o harness)** tem que vir antes de tudo que promete qualidade, e o
> **reranker (FASE 9) é a última e é condicional**. A regra do bolo RAF é
> *"nunca ajuste uma camada mais alta antes de esgotar a mais baixa"* — e o
> embedding (L1) está **abaixo** do retrieval (L4).

| Spec | Assunto | Gate | Status |
|---|---|---|---|
| [`SPEC-01-intake-and-intent`](SPEC-01-intake-and-intent.md) | Intake: pergunta -> intencao, entidades, keyphrases | A-1 | ⛔ rascunho |
| [`SPEC-02-planner-and-memory`](SPEC-02-planner-and-memory.md) | O planner e as 4 camadas de memoria | A-5 | ⛔ rascunho |
| [`SPEC-03-retrieve`](SPEC-03-retrieve.md) | A recuperacao hibrida | A-2, A-4 | 🟡 casca ligada (braco denso pendente D-3) |
| [`SPEC-04-grounding`](SPEC-04-grounding.md) | O gate de grounding por chunk | A-3 | ⛔ rascunho |
| [`SPEC-05-resolve-fuzzy`](SPEC-05-resolve-fuzzy.md) | A resolucao fuzzy das arestas quebradas | A-4 | ⛔ rascunho |
| [`SPEC-06-health-selfhealing`](SPEC-06-health-selfhealing.md) | As 4 superficies de auto-cura | A-6 | ⛔ rascunho |
| [`SPEC-07-telegram-surface`](SPEC-07-telegram-surface.md) | A superficie do Telegram da Athena | A-1, A-7 | ⛔ rascunho |
| [`SPEC-08-ops`](SPEC-08-ops.md) | Supervisao, saude e runbook | A-6 | ⛔ rascunho |
| [`SPEC-09-l0-qualidade/`](SPEC-09-l0-qualidade/00_INDEX.md) | **O L0: a qualidade medida** — 4 fases (a linha de base · a varredura do Eixo `filters` de L4 · o `edge_type` e as 2239 arestas mortas · o seam do braco denso) | **R4 · R5** | ⛔ rascunho — **medido 2026-11-08**: `recall_at_20` **0,3810** (alvo ≥ 0,80) · `filters=[sem filtro]` · `edge_type` **ausente** · **2239** arestas mortas (35,9%) ⇒ ⇒ as fases 1–3 **não dependem de nenhuma assinatura** |

## Ordem de implementacao

```
  1. SPEC-01-intake-and-intent  — Intake: pergunta -> intencao, entidades, keyphrases
  2. SPEC-02-planner-and-memory  — O planner e as 4 camadas de memoria
  3. SPEC-03-retrieve  — A recuperacao hibrida
  4. SPEC-04-grounding  — O gate de grounding por chunk
  5. SPEC-05-resolve-fuzzy  — A resolucao fuzzy das arestas quebradas
  6. SPEC-06-health-selfhealing  — As 4 superficies de auto-cura
  7. SPEC-07-telegram-surface  — A superficie do Telegram da Athena
  8. SPEC-08-ops  — Supervisao, saude e runbook
```

## Regra de ouro

> A spec que descreve o que o codigo **faz** e um bug esperando. A spec
> descreve o que o codigo **deve** fazer; o codigo segue a spec, e quando
> discordam, a spec ganha.
