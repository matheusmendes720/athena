# SPEC-01-INTAKE-AND-INTENT — Intake: pergunta -> intencao, entidades, keyphrases

> **Status:** ⛔ rascunho · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-1 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-26

**Entra:** texto -> `Query` (intencao, entidades, keyphrases); deteccao de `unknown`; a citacao com ancora (arquivo + secao).

**Nao entra:** a recuperacao (e da SPEC-03).

| Artefato | Onde | Regra |
|---|---|---|
| `intake.py` | `src/athena/` | normaliza |
| `cite.py` | `src/athena/` | ancora arquivo + secao |

> As keyphrases alimentam o FTS5 — e o FTS5 e **OR**, nunca AND. Com 3
> termos em AND, a consulta devolve **0 linhas**, que e o modo de falha
> silencioso.

- [ ] `unknown` nao gera resposta: gera pergunta de volta.
- [ ] Uma citacao tem arquivo **e** ancora de secao.
- [ ] As keyphrases nunca viram uma query AND.

| Caso | Por que importa |
|---|---|
| Pergunta ambigua | responder "nao achei" e melhor que inventar |
| 3 termos em AND | 0 resultados, sem erro |
| `maturacao` vs `maturação` | sem normalizar, metade do acervo some |

| # | Questao | Impacto se errar | Decisao de |
|---|---|---|---|
| Q1 | A intencao e classificada por regras ou por LLM? | LLM custa por turno | implementacao |
| Q2 | Entidades vem de NER do modelo ou de casamento com o titulo? | casamento e mais barato e mais preciso aqui | implementacao |
| Q3 | A ancora de secao e o heading mais proximo ou o bloco exato? | bloco exeto fundamenta melhor | implementacao |
