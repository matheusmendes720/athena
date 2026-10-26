# athena

Bot de Telegram que responde perguntas sobre o vault Obsidian com **retrieval
híbrido** (BM25 + denso + grafo), **memória estruturada reescrita a cada
turno**, **resolução fuzzy** das arestas quebradas e **auto-cura**.

> 📄 **[`product.md`](./product.md) é a definição do produto.** Leia antes de
> qualquer código. Este README é o como-usar.

**Estado:** ⛔ sem código de produção (o motor de retrieval já existe e está medido) ·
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

- Guarda-chuva: [`moblie_harness/product.md`](../moblie_harness/product.md)
- Serviço de origem: [`moblie_harness/knowledge/`](../moblie_harness/knowledge/)
- Motor upstream: [`code_space/vault-search-design/`](../vault-search-design/) (⚠️ sem git)
