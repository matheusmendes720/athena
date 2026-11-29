# AGENTS.md — `contracts/`

**Escopo:** a fronteira de dados da Athena — **6** JSON + `MANIFEST.json` + `vendor/` (3 ficheiros), **10** entradas versionadas (`git ls-files`, 2026-11-29).
**Pai:** [`../AGENTS.md`](../AGENTS.md). **Irmão de forma:** [`../src/athena/core/AGENTS.md`](../src/athena/core/AGENTS.md) — o validador ao lado.
**Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`). O contrato transversal herdado vive em `vendor/`, com proveniência no `MANIFEST.json` (gate de drift D-5, ADR-0040).

## OVERVIEW

Contrato é **fronteira**: que forma o dado tem, quem produz, quem consome. `turn.schema.json` valida a **instância** em runtime (`pipeline.py:235`, `gate.py:236`); `policy.schema.json` + `tool-allowlist.json` são validados como **documento** pelo doctor. O que falta não é consumidor: é o **ponto de aplicação** da policy e dos tiers da allowlist.

## WHERE TO LOOK

| Pergunta | Onde |
|---|---|
| forma do turno (M1) | [`turn.schema.json`](./turn.schema.json) — 16 propriedades, required 9 |
| política de consulta (M2) | [`policy.schema.json`](./policy.schema.json) |
| tiers de risco das tools MCP | [`tool-allowlist.json`](./tool-allowlist.json) — read 24 / guarded 5 / write 22 = 51 |
| payload do ego-graph | [`graph-export.v1.json`](./graph-export.v1.json) — `additionalProperties:false` na raiz |
| superfície de tools do MCP | [`mcp-tools.snapshot.json`](./mcp-tools.snapshot.json) — 51 tools, `_date 2026-10-26` |
| protocolo WS (herdado) | [`vendor/ws-protocol.schema.json`](./vendor/ws-protocol.schema.json) (165) |
| contrato transversal + produto | [`vendor/CONTRACT.md`](./vendor/CONTRACT.md) (268) · [`vendor/product.md`](./vendor/product.md) (438) |
| proveniência / gate de drift | [`MANIFEST.json`](./MANIFEST.json) — sha256 por ficheiro, origem `mobile-harness@8f27826`, gate v1.1.1 |
| quem valida / carrega | [`../src/athena/core/contracts.py`](../src/athena/core/contracts.py) · [`paths.py`](../src/athena/core/paths.py) |

## PRODUTOR E CONSUMIDOR (2026-11-29)

| Contrato | Produz | Consome |
|---|---|---|
| turn.schema | pipeline grava o Turn (`core.memory.Turn` + `TurnsJournal.append`) | ✅ instância via `validate_turn_instance` (pipeline+gate) |
| policy.schema | ⛔ nada em runtime (`PolicyStore.save` só tem chamador de teste) | ⚠️ `plan_for` lê; doctor valida o documento |
| tool-allowlist | ⛔ mantido à mão | ⛔ nada em runtime obedece (tiers verificados, não obedecidos) |
| graph-export.v1 | ✅ `graph.py` (índice `mode=ro`) | ⚠️ cross-repo: o Mini App do `telegram` (cockpit) consumia o payload cru |
| mcp-tools.snapshot | ✅ `scripts/list_mcp_tools.py` (ao vivo) | ✅ teste (`test_contracts.py`, identidade de conjunto) |
| ws-protocol (vendor) | herdado do cockpit | ✅ `service.py` `/v1/ws` (ws.v2) |

## DIALECT
**3 de 6** declaram draft 2020-12 (turn, policy, graph-export); allowlist valida por **regras semânticas** à mão, snapshot por **igualdade de conjunto**. ⚠️ **Dois hosts de `$id`**: `github.com/matheusmendes720/athena` (turn, policy) e `athena.local` (graph-export, **não resolve**) ⇒ `$id` é rótulo, nunca dereferenciável; sem `jsonschema` a falha vira erro de validação (doctor rebaixa a `WARN`).

## DRIFT (estado 2026-11-29)
- **D-1 ✅** instância validada (`validate_turn_instance`, pipeline antes de gravar + gate). `validate_all()` é a de documento — coexistem.
- **D-2 ✅ + corrigido** `degraded` = vocabulário de **componente** (**8** valores: motor, indice, bm25, dense, graph, llm, grounding, **sanitizer**); `healing` = SH-1..4. ❌ "health.detect() levanta NotImplementedError" **falsificado** — `health.py` (713) tem detectores/repairs/heal reais.
- **D-3 ✅** `ts` ISO-8601 UTC; `turn_id` = maior id + 1 (purga não recua nem reusa). **D-4 ✅** `plan/subgraph/grounding/cost` têm default válido no Turn; ⚠️ M2 `PolicyStore.load` devolve `default_plan:{}` (viola `$defs/plan`).
- **D-7 ⚠️** policy lida, mas sem gravador de produção ⇒ plano adaptativo (AD-1..4) continua prosa (A-5 aberto). **D-8 ⛔** allowlist sem ponto de aplicação: `default_action:deny`, `scope.mode:runtime`, `content_is_data.enabled:true` são declarações.
- **D-9 ⚠️** `validate_all()` devolve 3 (turn, policy, tool-allowlist); graph-export e mcp-tools ficam fora da validação de runtime.
- **D-13 ✅** secção da citação resolvida em tempo de consulta (`retrieve.py::_resolve_sections`, sem re-index); `heading_path` sempre NULL (exige re-index, adiado).
- **D-14 ✅** o contrato viaja no wheel (`pyproject.toml` force-include); `core/paths.py` resolve `parents[1]` na árvore e no wheel (ADR-0042, gate `test_packaging.py`).
- **D-5 (gate) ✅** o gate de drift cross-repo **existe**: `tools/contract-drift-check.py --manifest contracts/MANIFEST.json --check-latest` (falha fechado sem token de leitura).

## CONVENTIONS
- **Bilingue por arquivo**: prosa pt-BR, operacional EN.
- **O schema fecha a forma; a semântica mora no código.** Mudar um contrato é mudar o consumidor no mesmo commit.
- **Número sem data é lixo em 30 dias** — toda medição traz data + instrumento.

## ANTI-PATTERNS
| Nunca | Porquê |
|---|---|
| escrever "o schema é válido" como se a instância fosse | `validate_all()` só faz `check_schema_is_valid`; `validate_against_schema` tem **0 chamadores**; a instância viva é `validate_turn_instance` |
| envelopar o export do grafo | `graph-export.v1.json` `additionalProperties:false` na raiz ⇒ quebra front+teste+contrato (a cura é um `v2`) |
| confiar num `$id` como URL | `athena.local` não resolve |
| publicar contrato que o artefacto não leva | force-include = exatamente o que o runtime lê (gate `test_packaging.py`) |
| declarar read-only pela allowlist | não tem consumidor; read-only vale por ausência de chamador; enforcement à frente do MCP (ADR-0038) |

## STATE
| Medida | Valor | Medido |
|---|---|---|
| contratos | 6 JSON + MANIFEST + vendor/3 = 10 entradas | git ls-files, 2026-11-29 |
| turn.schema | 16 props, required 9, degraded enum 8 | python json, 2026-11-29 |
| allowlist | read 24 / guarded 5 / write 22 = 51 (= snapshot `_count`) | python json, 2026-11-29 |
| journal | `memory/turns.jsonl` existe (runtime, gitignored) | ls, 2026-11-29 |

⛔ Não medido: tráfego de rede (tools/list ao vivo, probe MCP, MiniMax, Telegram) — as afirmações vêm do código.