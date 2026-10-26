# SPEC-07-TELEGRAM-SURFACE — A superficie do Telegram da Athena

> **Status:** ⛔ rascunho · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-1, A-7 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-26

**Entra:** os comandos (`/ask`, `/why`, `/notes`, `/forget`, `/sources`, `/stats`, `/write`); a resposta citada; o `/why` (ransparency do ranking); o `/write` como **proposta**.

**Nao entra:** a recuperacao (e da SPEC-03); o grounding (e da SPEC-04).

| Artefato | Onde | Regra |
|---|---|---|
| `bot.py` | `src/athena/` | comandos |
| `contracts/tool-allowlist.json` | `contracts/` | o que a Athena pode chamar |

> A resposta **sempre** vem com a fonte. E `/write` **propoe** — a decisao
> O-14 ("o agente pode escrever?") continua **aberta**, e 22 das 51 tools
> mutam o vault.

- [ ] `/ask` sempre devolve citacao ou "nao achei".
- [ ] `/why` mostra o rank de cada braco e o subgraph percorrido.
- [ ] `/write` nao grava sem `/approve`.
- [ ] O bot nao expoe nenhuma tool do tier `write`.

| Caso | Por que importa |
|---|---|
| `get_or_create_*` chamada como se fosse leitura | cria nota sem querer |
| `fetch` habilitada | traz conteudo da internet para o contexto |
| `search_and_replace` com regex `.*` | reescreve o arquivo inteiro |

| # | Questao | Impacto se errar | Decisao de |
|---|---|---|---|
| Q1 | `/write` grava rascunho em `_athena/inbox/` ou pede confirmacao no chat? | rascunho e mais seguro | implementacao |
| Q2 | As respostas vao com o texto inteiro da nota ou com um trecho? | tamanho da mensagem do Telegram | implementacao |
| Q3 | A sessao do Telegram guarda estado entre perguntas? | define o uso da M2 | implementacao |
