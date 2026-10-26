# SPEC-02-PLANNER-AND-MEMORY — O planner e as 4 camadas de memoria

> **Status:** ⛔ rascunho · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-5 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-26

**Entra:** o `Plan` (arms, k, pesos, hops); as regras AD-1..AD-4; as camadas M1 (journal), M2 (policy), M3 (nota), M4 (entidade); a gravacao do turno.

**Nao entra:** a execucao da recuperacao (e da SPEC-03); o veredito de grounding (e da SPEC-04).

| Artefato | Onde | Regra |
|---|---|---|
| `planner.py` | `src/athena/` | monta o plano |
| `core/memory.py` | `src/athena/core/` | M1..M4 |
| `policy.schema.json` | `contracts/` | a forma da M2 |
| `turn.schema.json` | `contracts/` | a forma do registro de turno |

> A memoria e **append-only**: uma resposta errada vira uma entrada nova que
> a corrige, nunca uma edicao. E o laco fecha porque o **veredito de
> grounding** reescreve a M2.

- [ ] Cada turno grava um registro validando contra `turn.schema.json`.
- [ ] AD-1: 2 falhas de grounding na mesma classe ampliam o plano.
- [ ] AD-2: o braco denso caiu => o plano perde o denso (**degrada**).
- [ ] AD-3: uma nota pouco rankeada fundamentou => sobe o prior na M3.
- [ ] AD-4: o grafo nao contribuiu N turnos => a classe confia em bm25+denso.

| Caso | Por que importa |
|---|---|
| Reescrever a M1 para "limpar" | perde a unica memoria |
| M3 sem decay | uma nota velha dominaria o re-ranking para sempre |
| M2 crescendo sem limite | a politica vira ruido |

| # | Questao | Impacto se errar | Decisao de |
|---|---|---|---|
| Q1 | A M2 e por classe de intencao ou por similaridade da consulta? | classe e mais barata; similaridade e mais precisa | implementacao |
| Q2 | O decay da M3 e temporal (tempo) ou por contagem? | decide se a nota antiga ainda sobe | implementacao |
| Q3 | A M3 e sqlite ou JSON? | sqlite escala; JSON e legivel | implementacao |
