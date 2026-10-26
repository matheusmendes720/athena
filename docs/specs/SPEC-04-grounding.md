# SPEC-04-GROUNDING — O gate de grounding por chunk

> **Status:** ⛔ rascunho · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-3 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-26

**Entra:** o julgamento por chunk (responde? grounded?); a remocao de frases sem suporte; a re-consulta (AD-1); a recusa de responder.

**Nao entra:** a recuperacao (e da SPEC-03); a politica de plano (e da SPEC-02).

| Artefato | Onde | Regra |
|---|---|---|
| `grounding.py` | `src/athena/` | julga chunk a chunk |
| `turn.schema.json` | `contracts/` | o `grounding` do registro |

> Se nenhum chunk sustenta a resposta, a resposta **nao sai**. O bot diz
> que nao achou. Um bot que alucina uma citacao e pior que um bot que cala.

- [ ] Uma implementacao ausente de grounding devolve `UNGROUNDED` — **nunca** `GROUNDED`.
- [ ] A frase sem chunk de suporte e removida, nao enviada.
- [ ] `needs_more_context` dispara uma re-consulta com plano ampliado.
- [ ] A `grounding_rate` da janela e exposta em `/stats`.

| Caso | Por que importa |
|---|---|
| Aprovacao por confianca do modelo | o modelo e confiante e errado |
| Avaliar a resposta inteira | uma frase boa "puxa" as ruins |
| Nunca re-consultar | a primeira query ruim vira a resposta |

| # | Questao | Impacto se errar | Decisao de |
|---|---|---|---|
| Q1 | O juiz e um modelo diferente do que respondeu? | o mesmo modelo se autoaprova | implementacao |
| Q2 | Qual o limiar de `coverage` para responder? | define a taxa de "nao achei" | dono |
| Q3 | O juiz roda local (braco denso do mesmo host) ou na nuvem? | latencia e custo por turno | implementacao |
