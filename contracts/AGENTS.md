# AGENTS.md — `athena/contracts/`

**Escopo:** os **5** contratos JSON da Athena — a fronteira entre a camada de aplicacao e tudo abaixo dela (politica de escrita no vault, forma do registro de turno, politica de consulta, payload do ego-graph, superficie de tools do MCP). **459** linhas de conteudo / **458** de `wc -l` (medido 2026-11-03, `python` `splitlines()` sobre `athena/contracts/*.json`).
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do escopo; este card nao as repete.
**Irmao de forma:** [`../src/athena/core/AGENTS.md`](../src/athena/core/AGENTS.md) — o validador que vive ao lado.

## TOPOLOGIA (local)
Os 5 JSON sao a **fronteira de dados** da aplicacao de nuvem **Athena** — o bloco canonico da decisao do dono (**2026-11-02**) esta no [card raiz](../../AGENTS.md) e na [`ADR-0040`](../../docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md) (🟡 **proposto**); localmente, o contrato e **dela**, nao do substrato compartilhado.

❌ *"escopos deste repo"* — **falsificado em 2026-11-02**; a separacao **nao foi executada** (ver o bloco canonico no card raiz).

## OVERVIEW

Contrato aqui e **fronteira**, nao documento: *que forma o dado tem? quem o produz? quem o consome?* A resposta honesta e curta — **1 contrato tem produtor e consumidor vivos** (`graph-export.v1.json`), **1 tem produtor vivo e consumidor de teste** (`mcp-tools.snapshot.json`), **3 tem consumidor vivo, mas por vias diferentes**: `turn.schema.json` valida a **instancia** em runtime (`athena/src/athena/pipeline.py:235`, `athena/src/athena/gate.py:236`), e `policy.schema.json` + `tool-allowlist.json` sao validados como **documento** pelo `doctor` (`athena/src/athena/core/contracts.py:179` → `athena/src/athena/core/doctor.py:123`). O que falta nao e consumidor: e o **ponto de aplicacao** da policy e dos tiers da allowlist.

## WHERE TO LOOK

| Pergunta | Onde |
|---|---|
| forma do registro de turno (M1) | [`turn.schema.json`](./turn.schema.json) — 161 linhas (HEAD: 129; o crescimento e **nao commitado**) |
| forma da politica de consulta (M2) | [`policy.schema.json`](./policy.schema.json) — 74 linhas |
| tiers de risco das tools MCP | [`tool-allowlist.json`](./tool-allowlist.json) — 103 linhas |
| payload do ego-graph / superficie de tools do MCP | [`graph-export.v1.json`](./graph-export.v1.json) — 63 linhas · [`mcp-tools.snapshot.json`](./mcp-tools.snapshot.json) — 58 linhas (o unico sem newline final) |
| quem valida / quem carrega | [`../src/athena/core/contracts.py`](../src/athena/core/contracts.py) · [`../src/athena/core/paths.py`](../src/athena/core/paths.py) |

## PRODUTOR E CONSUMIDOR (grep sobre a **arvore de trabalho**, 2026-11-03 — `git grep` nao ve ficheiros nao commitados)

| Contrato | Quem produz | Quem consome |
|---|---|---|
| `turn.schema.json` | ✅ a pipeline (`athena/src/athena/pipeline.py`) grava o Turn; a forma e o dataclass `Turn` + `TurnsJournal.append` | ✅ o portao (`athena/src/athena/gate.py:236`) e a **pipeline** (`athena/src/athena/pipeline.py:235`) validam a **instancia** via `validate_turn_instance` (`athena/src/athena/core/contracts.py:83`) |
| `policy.schema.json` | ⛔ **nada em runtime** — `PolicyStore.save` tem **1 chamador, e e de teste** (`athena/tests/test_memory.py:50`) ⇒ `athena/memory/policy.json` **nao existe** (medido 2026-11-03) | ⚠️ parcial — `plan_for(query, policy)` le a policy e o **documento** e validado pelo `doctor` (`athena/src/athena/core/doctor.py:123`), mas a CLI ainda passa `{}` |
| `tool-allowlist.json` | ⛔ ninguem — mantido a mao | ⛔ **nada em runtime obedece**: o pacote so faz `initialize` e `tools/list` ⇒ os tiers sao **verificados, nao obedecidos** (o `doctor` so valida o **documento**, `athena/src/athena/core/doctor.py:123`) |
| `graph-export.v1.json` | ✅ `graph.py` monta o payload (indice derivado lido em `mode=ro`) | ✅ cross-repo — `telegram/src/telegram_channel/miniapp.py` (rota `GET /api/graph`, payload **cru**) |
| `mcp-tools.snapshot.json` | ✅ `../scripts/list_mcp_tools.py` grava o `tools/list` ao vivo | ✅ so de teste — `../tests/test_contracts.py` compara por **identidade** de conjunto |

⚠️ `pipeline.py` e `gate.py` sao **nao commitados** (working tree, medido 2026-11-03) ⇒ um `git grep` **nao os ve** — quem mede tem de varrer a arvore de trabalho.

## DIALECT

- **3 de 5** declaram draft 2020-12 (`turn`, `policy`, `graph-export.v1`); **2 nao tem `$schema` nem `$id`** (medido 2026-11-03) — e nao e falha: o allowlist e validado por **regras semanticas escritas a mao** (`athena/src/athena/core/contracts.py`) porque um JSON Schema nao expressa "nenhum curinga no tier de escrita"; o snapshot por **igualdade de conjunto**.
- ⚠️ **dois hosts de `$id`** — `github.com/matheusmendes720` e `athena.local`; o segundo **nao resolve** ⇒ `$id` e rotulo, nunca referencia dereferenciavel. Sem `jsonschema` instalado a falha vira **erro de validacao**, nao traceback ⇒ `doctor` rebaixa para `WARN` e `validate-contracts` sai rc=1 sem quebrar.

## DRIFT (medido 2026-11-02 sobre a arvore de trabalho; reconfirmado em 2026-11-03)

- **D-1 ✅** — a **instancia** passou a ser validada: `validate_turn_instance` (`athena/src/athena/core/contracts.py:83`) valida um Turn vivo; a pipeline valida **antes** de gravar (`athena/src/athena/pipeline.py:235`) e o portao valida cada turno (`athena/src/athena/gate.py:236`). `validate_all()` continua a ser a de **documento** — as duas coisas coexistem.
- **D-2 ✅** — o `degraded` do schema passou a ser o vocabulario de **componente** do runtime e nasceu o `healing` para o gatilho `SH-1..SH-4`. ⚠️ `health.detect()` ainda levanta `NotImplementedError` ⇒ os turnos gravados tem `healing: []`.
- **D-3 ✅** — o `ts` e ISO-8601 UTC e o `turn_id` e o **maior** id gravado + 1 (nao a contagem) ⇒ uma purga nao faz o contador recuar nem reusar id.
- **D-4 ✅ (no Turn)** — `plan{arms,k,weights,hops}`, `subgraph`, `grounding{verdict,level}` e `cost{ms}` tem default **valido**. ⚠️ o mesmo padrao continua na M2: `PolicyStore.load` devolve `default_plan: {}`, que viola `$defs/plan`.
- **D-5 ✅ (leitura corrigida)** — os ranks por braco nao eram insatisfaziveis, eram **descartados**: ja existiam dentro de `search()` e saiam da fusao. A cura foi de **exposicao** (o motor emite os tres ranks por linha).
- **D-7 ⚠️** — a policy ja e lida, mas `PolicyStore.save` so tem chamador **de teste** (`athena/tests/test_memory.py:50`) ⇒ em runtime nao ha gravador ⇒ o plano adaptativo (AD-1..AD-4) continua **prosa**, nao codigo (A-5 aberto).
- **D-8 ⛔** — a allowlist nao tem consumidor de runtime: `default_action: deny`, `unknown_tool_action: deny`, `scope.mode: runtime` e `content_is_data.enabled: true` sao **declaracoes sem ponto de aplicacao**.
- **D-9 ⚠️** — `validate_all()` devolve **3** resultados (turn, policy, tool-allowlist) e o `doctor` chama-o em `athena/src/athena/core/doctor.py:123`; `graph-export.v1.json` (o unico com produtor e consumidor vivos) e `mcp-tools.snapshot.json` ficam **fora** da validacao de runtime.
- **D-10 ✅** — o `candidates[]` gravado tem so os 6 campos do schema (a pipeline projeta) e o schema ganhou **`evidence[]`** — o `additionalProperties: false` proibia o `evidence_hash` que o ADR-0011 D2 exige.
- **D-11 ⚠️ + D-12 ⚠️** — `graph-export.v1.json` proibe o envelope na raiz ⇒ envelopar **quebra** o front, o teste e o contrato (a mudanca correcta e um `v2` novo); e os hosts de `$id` divergem (ver DIALECT).
- **D-13 ✅ (2026-11-04)** — a **secção** da citação e **resolvida em tempo de consulta** (`athena/src/athena/retrieve.py::_resolve_sections`, **sem re-index**): o chunk de *frontmatter* → `"frontmatter"`, o *preâmbulo* → o **primeiro heading abaixo**, uma nota **sem headings** → o **titulo**. ⚠️ o `heading_path` ("H1 > H2" breadcrumb) e **declarado no schema e sempre NULL** (100% medido) ⇒ exige **re-index** ⇒ adiado. ⇒ o `A-1` passou a exigir `caminho#secao` — o formato que o `turn.schema.json` **ja declarava** e o runtime nao cumpria (767 de 13 509 chunks, 5,7%, nasciam sem `heading`).
- **D-14 ✅ (2026-11-04)** — o contrato **agora viaja no wheel**: o `pyproject.toml` empacota a pasta `contracts/` com `force-include` ⇒ o artefacto tem a **mesma forma** que a arvore. ⚠️ **o `_PKG` estava um nivel abaixo** (`parents[0]` = `athena/core`, em vez de `parents[1]` = `athena`) ⇒ **mesmo com o empacotamento correcto, o recurso empacotado nao era encontrado** ⇒ `validate_all()` devolvia `[False, False, False]` **no artefacto** ⇒ **nenhum turno era gravado**. ⇒ o pacote e `parents[1]` **nos dois** e o escopo so existe na arvore (detectado pelo `src/`) — medido **por execucao** do artefacto: `validate_all() -> [True, True, True]`, `validate_turn_instance -> []`, **1 turno gravado e legivel**. ⇒ [ADR-0042](../docs/adr/ADR-0042-o-artefacto-com-a-forma-da-arvore.md) · gate: `athena/tests/test_packaging.py` (o `force-include` e **exactamente** a lista do que o runtime le).

## CONVENTIONS

- **Bilingue por arquivo, nao por secao** — narrativa pt-BR, operacional em EN.
- **O schema fecha a forma; a semantica mora no codigo** — e porque `athena/src/athena/core/contracts.py` existe ao lado de um JSON Schema. **Mudar um contrato e mudar o consumidor no mesmo commit.**
- **Numero sem data e lixo em 30 dias** — toda medicao deste card traz data e instrumento.

## ANTI-PATTERNS

| Nunca | Por que (medido) |
|---|---|
| escrever "o schema e valido" como se a instancia fosse | `validate_all()` so faz `check_schema_is_valid`; `validate_against_schema` (`athena/src/athena/core/contracts.py:70`) tem **0 chamadores** na Athena (grep recursivo, 2026-11-03) — o `hefesto/` tem implementacao **propria** (`hefesto/src/hefesto/core/contracts.py:69`), e essa e a que e chamada |
| enrolar o export do grafo no envelope | `graph-export.v1.json:8` e `additionalProperties:false` na raiz ⇒ o envelope **quebra** o contrato, o front e o teste |
| confiar num `$id` como URL | o de `graph-export.v1.json` e `https://athena.local/...` — host que **nao resolve** |
| republicar as 427/426 do card pai sem remedir | a arvore de trabalho tem **459/458** (2026-11-03): o `turn.schema.json` cresceu 129 -> 161 **nao commitado** |
| publicar um contrato que o **artefacto** nao leva | o `force-include` do `pyproject.toml` tem de ser **exactamente** a lista do que o runtime le (`_asset("...")`) — o gate e `athena/tests/test_packaging.py` |

## STATE (medido 2026-11-03)

| Medida | Valor |
|---|---|
| Arquivos | **5** JSON — **459** linhas de conteudo · **458** de `wc -l` (o `mcp-tools.snapshot.json` nao tem newline final) — `splitlines()` sobre `athena/contracts/*.json`, 2026-11-03 |
| Tools no allowlist | `read` **24** · `guarded` **5** · `write` **22** = **51** (= `_count` do snapshot, `_date: 2026-10-26`) — leitura de `athena/contracts/tool-allowlist.json`, 2026-11-03 |
| Turnos gravados | `athena/memory/turns.jsonl` existe com **2** turnos (20.701 B) e e gitignored (`athena/.gitignore:20`) — medido 2026-11-03 |
| `jsonschema` no host | **4.26.0** (+ `jsonschema_specifications 2025.9.1`) — `C:/Python314/Lib/site-packages/jsonschema-4.26.0.dist-info`, 2026-11-03 |

⛔ **O que eu nao medi:** nenhum trafego de rede — nem `tools/list` ao vivo (o snapshot e de 2026-10-26), nem probe do MCP, nem MiniMax, nem Telegram; as afirmacoes sobre MCP e MiniMax vem do **codigo**.