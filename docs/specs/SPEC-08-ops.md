# SPEC-08-OPS — Supervisao, saude e runbook

> **Status:** ⛔ rascunho · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-6 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-26

**Entra:** o supervisor; o `doctor`; o runbook; a politica de reinicio; a politica de privilegio (C-3).

**Nao entra:** o bot em si.

| Artefato | Onde | Regra |
|---|---|---|
| `ops/athena.service.py` | `ops/` | o supervisor |
| `ops/runbook.md` | `ops/` | o procedimento |
| `core/doctor.py` | `src/athena/core/` | os checks |

> O `doctor` da Athena mede o **plano de dados** do MCP: um POST
> `initialize` com classificacao (200 / 401 / 405 / 502 / caido). Um
> `netstat` nao prova nada.

- [ ] O supervisor sobe com privilegio >= ao do servico.
- [ ] O `doctor` distingue "canal vivo sem token" de "canal caido".
- [ ] O `doctor` nunca imprime o valor do bearer.
- [ ] O runbook tem: como ver, como reiniciar, como recuperar a memoria.

| Caso | Por que importa |
|---|---|
| Watchdog que reinicia o MCP noutra porta | 502 silencioso |
| Supervisor que so reinicia o bot e nao o MCP | o chat volta, o vault nao |
| `doctor` que so verifica se o processo existe | verde com o MCP em 502 |

| # | Questao | Impacto se errar | Decisao de |
|---|---|---|---|
| Q1 | O mesmo supervisor serve os dois escopos ou um por escopo? | um por escopo isola a queda | implementacao |
| Q2 | O reindex do SH-1 entra no supervisor? | evita processo extra | implementacao |
| Q3 | A memoria (M1..M4) faz backup e como? | perder a M1 e perder a aprendizado | implementacao |
