# SPEC-06-HEALTH-SELFHEALING — As 4 superficies de auto-cura

> **Status:** ⛔ rascunho · **Escopo:** `athena/` · **Owner:** dono
> **Gate do produto:** A-6 — o criterio que esta spec precisa fechar
> **Atualizado:** 2026-10-26

**Entra:** os 4 detectors (SH-1 indice, SH-2 denso, SH-3 transporte, SH-4 qualidade); os reparos; a porta pinada; a verificacao de rota.

**Nao entra:** o bot (e da SPEC-07); a politica de degradacao (e da SPEC-02).

| Artefato | Onde | Regra |
|---|---|---|
| `health.py` | `src/athena/` | os detectors |
| `core/mcp.py` | `src/athena/core/` | o probe do plano de dados |
| `core/doctor.py` | `src/athena/core/` | os checks |

> SH-3 tem uma armadilha **medida**: o watchdog relanca o headless noutra
> porta, mas a rota do `tailscale serve` **nao acompanha** => **502
> silencioso** com o servidor vivo no PC. A porta e **pinada** e a rota e
> **verificada**.

- [ ] SH-1: mtime do indice vs. do vault => reindex incremental.
- [ ] SH-2: probe do denso por turno => desliga o denso e **rotula** a resposta.
- [ ] SH-3: POST `initialize` no MCP => 200/401/405/502/caido, cada um com seu reparo.
- [ ] SH-4: `grounding_rate` da janela cai => degrada e, persistindo, admite.

| Caso | Por que importa |
|---|---|
| `GET /mcp` devolvendo 405 lido como falha | 405 e sinal de VIDA (o endpoint e POST) |
| 401 lido como "servico fora" | 401 e token errado; o servico esta de pe |
| 502 lido como "mcp morreu" | 502 e rota stale; o headless esta vivo |
| `tailscale ping` verde com o tunel caido | medido em 24/10, 08:00 |

| # | Questao | Impacto se errar | Decisao de |
|---|---|---|---|
| Q1 | O reindex do SH-1 roda no processo do bot ou num watcher? | watcher tira carga do turno | implementacao |
| Q2 | A porta 27201 e fixada de vez? | D-4 no guarda-chuva | **dono** |
| Q3 | Quanto tempo o grounding_rate pode cair antes de SH-4 agir? | define o atraso da deteccao | implementacao |
