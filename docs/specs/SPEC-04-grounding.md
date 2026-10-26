# SPEC-04-GROUNDING — O gate de grounding por chunk

> **Status:** 🟡 parcial · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-3 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-26

**Entra:** o julgamento por chunk (responde? grounded?); a remocao de frases sem suporte; a re-consulta (AD-1); a recusa de responder.

**Nao entra:** a recuperacao (e da SPEC-03); a politica de plano (e da SPEC-02).

| Artefato | Onde | Regra |
|---|---|---|
| `grounding.py` | `src/athena/` | julga chunk a chunk |
| `turn.schema.json` | `contracts/` | o `grounding` do registro |
| `answer.py` | `src/athena/` | **o gate implementad** (ver “o que existe”) |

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

## O que existe (medido 2026-10-26)

O gate **por chunk** (a spec completa) nao existe. O que existe e o gate
**por id citado**, que ja vale para os dois clientes:

- `athena/src/athena/answer.py` — `passages()` numera os trechos (`S1`,
  `S2`...), `grounded()` confere **mecanicamente** se todo `[S…]` citado
  existe nos trechos, `answer()` chama o modelo e devolve o resultado
  **mesmo quando o modelo falha** (o erro vira `degraded`, a resposta
  some, os trechos ficam).
- **Um modulo, dois clientes**: o bot do Telegram e a superficie HTTP
  chamam o mesmo `answer()` — a regra de grounding nao pode divergir
  entre o Telegram e o celular.
- Medido: `POST /v1/ask` → `grounded: true`, `cited: ["S2","S5"]`
  (resposta real do MiniMax sobre "o que e hiperfoco", 2026-10-26).
- Testes: `athena/tests/test_answer.py` (10) + `athena/tests/test_service.py`
  (a sintese pelo HTTP, com o modelo dublado — a suite nao toca a rede).

> ⚠️ **Falta**: o juiz por chunk (remove a frase sem suporte, em vez de
> reprovar a resposta inteira), a re-consulta (`needs_more_context`) e a
> `grounding_rate` no `/stats`.

