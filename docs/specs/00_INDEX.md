# 00_INDEX — specs do escopo

> **Escopo:** `athena/` · **Produto:** [`../product.md`](../product.md)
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
