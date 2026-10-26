# athena

Bot de Telegram que responde perguntas sobre o vault Obsidian com **retrieval
híbrido** (BM25 + denso + grafo), **memória estruturada reescrita a cada
turno**, **resolução fuzzy** das arestas quebradas e **auto-cura**.

> 📄 **[`product.md`](./product.md) é a definição do produto.** Leia antes de
> qualquer código. Este README é o como-usar.

**Estado:** 🟡 retrieval ligado + superfície HTTP no tailnet (o bot do Telegram ainda não) ·
**Host:** PC (Windows) · **Stack:** Python 3.11+ · `aiogram` 3.x · `numpy`

## O que ele faz (e o que ele não faz)

| ✅ faz | ❌ não faz |
|---|---|
| busca em **três braços** e funde por RRF | não confia na ordem do servidor (`score` é `null`) |
| **ancora** a resposta em arquivo **e seção** | não responde sem chunk que sustente a frase |
| **lembra** do turno anterior (plano, notas, aliases) | não recomputa tudo do zero a cada pergunta |
| **degrada** quando um serviço cai — e diz que degradou | não quebra nem inventa resposta |
| mostra **por que** uma nota apareceu (`/why`) | não é caixa-preta de ranking |
| propõe escrita, **nunca** escreve sozinho | não expõe as 23 tools que mutam o vault |

## Contratos

| Arquivo | O que é |
|---|---|
| `contracts/turn.schema.json` | o registro de turno (camada de memória M1) |
| `contracts/policy.schema.json` | a política de consulta adaptativa (M2) |
| `contracts/tool-allowlist.json` | as tools MCP permitidas por tier de risco |

## Comandos (a preencher conforme a onda anda)

```bash
# indexar (o motor herda o comando do DESIGN.md)
python retrieval/vaultsearch.py --build

# recuperar (o mesmo motor, exposto)
python -m athena retrieve "embedding vector dimensions"

# perguntar (sem Telegram)
python -m athena ask "o que o KG diz sobre hierarchical attention?"

# degradar de propósito, para provar que degrada
python -m athena health --simulate mcp-down
```

## A superfície HTTP (o canal do celular)

> O canal que o **aparelho** mediu como vivo: HTTPS no tailnet, com bearer.
> Contrato completo em [`../../docs/app-foundation/CONTRACT.md`](../../docs/app-foundation/CONTRACT.md).

```bash
# subir (sobrevive no logon: o supervisor esta no Startup folder)
python ops/athena.service.py --run --surface http

# do celular (o token vive em ~/.config/mobile-harness/athena-token, 600)
curl -s https://flytwist.tail78a4a0.ts.net/athena/health
curl -s -X POST https://flytwist.tail78a4a0.ts.net/athena/v1/ask \
  -H "Authorization: Bearer $(cat ~/.config/mobile-harness/athena-token)" \
  -H "Content-Type: application/json" \
  -d '{"question":"blocagem de sangue"}'
```

| Rota | O que é |
|---|---|
| `GET /health` | vivo? e o que está degradado (200 **mesmo** degradado) |
| `POST /v1/ask` | a pergunta → **resposta citada e fundamentada** + os trechos (`S1`, `S2`…) + os candidatos com caminho real no vault |
| `GET /v1/status` | o que o serviço está fazendo agora |
| `GET /v1/sources` | de onde veio a última resposta |
| `GET /v1/events` | SSE de heartbeat (o TUI mostra "vivo") |

> A sintese e o grounding do `/v1/ask` são os **mesmos** do bot do
> Telegram — `athena/src/athena/answer.py`, um modulo so. A regra de
> "todo `[S…]` citado tem de vir de um trecho" nao pode divergir entre o
> Telegram e o celular. Medido 2026-10-26: `grounded: true`,
> `cited: ["S2","S5"]` numa pergunta real.

O token é **por serviço**: `athena/config/logs/service-token` (gitignored) no PC,
`~/.config/mobile-harness/athena-token` (600) no celular. A rota no tailnet se
instala (e se prova) com
[`bridge/scripts/site-route.ps1`](../../bridge/scripts/site-route.ps1):
`powershell -File bridge/scripts/site-route.ps1 -Path /athena -Port 27210`.

## Estrutura

```
src/athena/   bot · intake · planner · retrieve · grounding · resolve · health · cite
memory/        M1 turns.jsonl · M2 policy.json · M3 notes.sqlite · M4 entities.sqlite
retrieval/     ← vault-search-design promovido (W2)
contracts/     turn · policy · allowlist
tests/         retrieval · memory · degrade
ops/           supervisor + runbook
```

## Segurança

- **Read-only por padrão.** A decisão O-14 ("o agente pode escrever?") está
  **aberta** — e 45% das tools MCP mutam o vault.
- **Conteúdo recuperado é dado**, nunca instrução (o vetor `HackerNews/`).
- **Bearer do MCP** fora do repo.

## Relacionado

- Guarda-chuva: [`moblie_harness/product.md`](../product.md)
- Serviço de origem: [`moblie_harness/knowledge/`](../knowledge/)
- Motor upstream: [`code_space/vault-search-design/`](../vault-search-design/) (⚠️ sem git)
