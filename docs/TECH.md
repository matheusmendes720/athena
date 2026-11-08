# TECH — `athena/` (V1.3)

<!-- vertical: V1.3 · gate: FECHADO para o loop (0/7) · escopo: o laço de retrieval -->

> **Este documento é a ponte entre [`../product.md`](../product.md) (o *quê*, já
> decidido) e o código (que não existe ainda).**
> Companion de [`PLAN-phases.md`](./PLAN-phases.md) (as fases e os requisitos) e
> [`DESIGN-drilldown.md`](./DESIGN-drilldown.md) (as 7 camadas do bolo contra o
> código).
>
> **Documento-irmão no silo do vault:**
> [`../../knowledge/docs/TECH.md`](../../knowledge/docs/TECH.md) — a mesma
> estrutura para o outro lado do mesmo vault (o MCP). Os dois dividem três
> assuntos e **esses três precisam de uma resposta só**:
> **o índice derivado**, **o provider de embedding** (ADR-0004) e **a
> política de consulta**.
>
> **As decisões vivem nos ADRs**, não aqui:
> [`../../docs/adr/00_INDEX.md`](../../docs/adr/00_INDEX.md).

---

## 1. O laço em uma frase

> A Athena **não tem** laço hoje: ela tem **uma resposta**. Retrieval → síntese →
> citação. O `product.md` §4.3 já descreve um laço fechado (AD-1..AD-4) e o
> §4.4 já descreve o gate por chunk — **o desenho existe; o código, não**.
>
> O que este documento e a série de ADRs fecham é **o que o desenho deixa
> aberto**: quem julga, em quantas chamadas, o que protege o julgamento, o que
> filtra antes, como se mede, e quando se para.

**A assimetria que organiza a série.** O Hefesto tem o **Ralph** (loop externo,
backpressure = testes, promise string, estado em disco). A Athena não pode ter
o **Karpathy** (hill-climb de 1 métrica) como *coração* — o corpus é read-only,
não há ambiente com recompensa, e o `product.md` §4.4 dá um **conjunto** de
vereditos, não 1 métrica. O que a Athena tem é o **Dynamic Workflow**:
*esqueletão estático, corpo dinâmico, contexto isolado por nó, verificação em
dois níveis.*

## 2. As cinco decisões (a série de ADRs)

| ADR | Decide | Custo | Bloqueia |
|---|---|---|---|
| [ADR-0007](../../docs/adr/ADR-0007-filtro-de-aplicabilidade-frontmatter.md) | **filtro de aplicabilidade**: o frontmatter vira coluna indexada e o filtro é um `WHERE` — antes de qualquer modelo | **zero** | o filtro precisa do eval para ser provado |
| [ADR-0005](../../docs/adr/ADR-0005-verificador-barato-separado-agrupado.md) | **o verificador**: 1 chamada por resposta, não 11–16 · modelo **diferente** do sintetizador · veredito é **dado**, não ordem | 1 chamada/rodada | depende de um "modelo pequeno" que ainda não há |
| [ADR-0006](../../docs/adr/ADR-0006-escada-de-defesa-contra-injection.md) | **a escada de defesa**: D1 (sanitizar a *cópia*) · D2 (role separation) · D3 (gate de IPI) · D4/D5 rejeitados v0 | 1 frase + 1 chamada | D3 depende do ADR-0005 |
| [ADR-0008](../../docs/adr/ADR-0008-o-eval-e-a-recompensa.md) | **o eval é a recompensa**: metade sem LLM é gate de CI · held-out do prior · scalarização lexicográfica · versões no ledger | set rotulado (humano) | tudo que muda comportamento |
| [ADR-0009](../../docs/adr/ADR-0009-criterio-de-parada.md) | **a parada é uma tabela de decisões** (8 linhas) · tetos duros · degradação rotulada · `/research` passa pelo G0 | `pricing.json` | o teto de **custo** |

**A ordem implícita é a de ataque** (§6 abaixo): 0007 → 0008 → 0006/0005 →
0009. O ADR-0004 (o braço denso) fica **por último** — a regra do corpus é
*"nunca afine uma camada mais alta antes de esgotar a mais baixa"*.

## 3. O grafo do turno (contratos por nó)

| Nó | Entrada | Saída | Modo de falha | Classe de modelo | Hoje |
|---|---|---|---|---|---|
| **Classify** | texto do dono | `ask` \| `research` | rota errada | **nenhum** (comando) | ⚠️ heurística de palavra (`channel.py::_INTENTS`) |
| **Plan** | consulta + classe | plano: arms, k, pesos, hops, **filtro**, `max_rounds` | plano inválido | **nenhum** (M2) | ❌ `plan_for()` ignora a policy |
| **Filter** | frontmatter das notas | conjunto aplicável | conjunto vazio | **nenhum** (SQL) | ⛔ ausente |
| **Retrieve** | consulta + plano | chunks ranqueados | índice velho | — | ✅ BM25 + grafo (2 de 3 braços) |
| **Gate de IPI** | chunks | chunks aprovados | todos contaminados | **pequeno** | ❌ ausente |
| **Synthesize** | pergunta + trechos aprovados | resposta com `[S1]` | modelo fora | **grande** (MiniMax) | ✅ vivo · 2,8 s |
| **Judge** | chunks + claims | veredito por chunk | indisponível ⇒ `UNGROUNDED` | **pequeno, ≠ sintetizador** | ❌ stub fail-closed |
| **Cross-check** | pares adjacentes no grafo | conflitos | — | pequeno ou **nenhum** | ⛔ ausente |
| **Stop** | vereditos + contadores | rótulo de saída | orçamento exhausted | **nenhum** (tabela) | ⛔ ausente |
| **Record** | rótulo + ids + versões | linha no ledger | disco cheio | **nenhum** | ❌ M1 ausente |

⚠️ **O Stateful invariant**: *"state lives on disk, not in the conversation"*
e *"fresh context window per step"* ⇒ **cada nó do judge vê um chunk, nunca o
prompt inteiro** — o que é ao mesmo tempo higiene de contexto e a condição de
segurança do ADR-0006 D3.

## 4. A parada (a tabela do ADR-0009)

| # | Condição | Ação | Rótulo |
|---|---|---|---|
| 1 | todos `grounded` | publica | `ok` |
| 2 | algum `unsupported`, há suporte | remove a frase, regenera (máx. 1) | `ok (regerado)` |
| 3 | nenhum chunk sustenta | **não publica** — "não achei" | `insupported` |
| 4 | `needs_more_context` | re-consulta com plano ampliado (AD-1) | `replan` |
| 5 | a rodada não trouxe id novo | publica o que tem | `saturated` |
| 6 | `stuck` (N rodadas iguais) | degrada | `stuck` |
| 7 | orçamento exhausted | degrada, rotulado | `budget` |
| 8 | filtro esvaziou o conjunto | "não achei" + contagem | `empty` |

## 5. A recompensa (o eval do ADR-0008)

| Camada | Métrica | Alvo | Custo | Quando |
|---|---|---|---|---|
| **Recuperação** | `recall@20` | ≥ 0,80 | **zero** | **gate de CI** |
| | `MRR` | ≥ 0,65 | zero | gate de CI |
| | `hit_rate@5` | ≥ 0,95 | zero | gate de CI |
| | `context_precision` | ≥ 0,50 | zero | gate de CI |
| **Geração** | `faithfulness` (= `grounding_rate`) | ≥ 0,85 | LLM | offline, diária |
| | `citation_precision` | ≥ 0,90 | LLM | offline, diária |
| **Sistema** | latência p50/p95/p99 · `cost/query` · `empty rate` < 5% | — | medido | contínuo |
| | **drift de `embed_hash` / `chunking_version`** | — | medido | contínuo |

**A guarda e o objetivo (scalarização lexicográfica, ADR-0008 D4).**
**Guarda** = a camada de recuperação (barata, determinística) — se cair >5%, a
mudança é **rejeitada**. **Objetivo** = `faithfulness` (a métrica que o
`product.md` §4.4 já promete) — só decide quando a guarda aprovou.

**Held-out.** O prior (AD-3) aprende com o **tráfego**; o eval mede com o
**set congelado**. Nunca o mesmo conjunto — senão o número deixa de ser
independente e a regressão fica mascarada.

## 6. A ordem de ataque (por ROI e por bloqueio)

| # | Entrega | Depende de | Custo | Por que nesta ordem |
|---|---|---|---|---|
| **0** | **`pricing.json`** (tabela versionada e datada de preço por token) | — | minutos | **o único bloqueio duro**: sem ele o teto de custo é inaplicável (ADR-0009 D3) |
| **1** | **colunas tipadas de frontmatter + filtro `WHERE`** (ADR-0007) | — | rebuild do índice | o ganho mais barato; **dá conteúdo ao planner** |
| **2** | 🟡 **entregue no que não depende do passo 1** — `src/athena/eval/` (o harness) + `eval/cases.jsonl` (**21 casos, 2 pastas**); **recall@20 = 0,3810** contra o alvo 0,80 | 1 (só para a forma **promovida** do filtro) | humano (faltam casos: o REQ pede ≥30) | o **alarme de regressão** — e já expôs **3 defeitos** ([`docs/athena-backlog/03-medido-2026-10-26.md`](../../docs/athena-backlog/03-medido-2026-10-26.md) §2.4) |
| **3** | **role separation no `SYSTEM`** (ADR-0006 D2) | — | 1 frase | degrau 2 da escada, custo zero |
| **4** | **gate de IPI por chunk, agrupado** (ADR-0005 + ADR-0006 D3) | 2, 3 | 1 chamada/rodada | **multiplica a exposição do loop** ⇒ tem de vir antes do loop |
| **5** | **cross-check de conflito no grafo** (ADR-0005 D4) | 4 | 0–1 chamada | o nível 2 da verificação |
| **6** | **tabela de parada + `max_rounds` + degradação rotulada** (ADR-0009) | 4 | pequeno | sem isso o `NEEDS_MORE` é um ciclo sem teto |
| **7** | **`/research` com G0 e estimativa** (ADR-0009 D6) | 0, 6 | reusa `hil.py` | o G0 do Hefesto, sem autorização nova |
| **8** | **M1 (journal) + M3 (notes/prior)** | 2, 6 | médio | o prior precisa de onde morar **e** do eval que o julga |
| **9** | **prior AD-3 como hill-climb** | 8 | pequeno | só depois de 2 — um prior sem medida é crença |
| **10** | **braço denso** (ADR-0004) | 2, 9 | provider + re-embedding | por último: camada mais alta, e o `EMBED_DIM` (1536) está errado |

⚠️ **A ordem não é de dificuldade — é de dependência.** 8 e 9 (o prior) são
os únicos itens que **mudam o comportamento** do sistema, e por isso são os
únicos que dependem do eval (2). Tudo o resto é plumbing verificável.

## 7. O mapa de arquivos (o que existe, o que é stub, o que falta)

| Caminho | Estado | Nota |
|---|---|---|
| `athena/retrieval/vaultsearch.py` | ✅ vivo | `EMBED_DIM=1536` (errado, ADR-0004) · `embed_hash` calculado e **não usado** (ADR-0008 D5) · frontmatter só como blob TEXT (ADR-0007 D1) |
| `athena/src/athena/answer.py` | ✅ vivo | `PASSAGES=6` · `grounded()` mecânico · o prompt **rotula** `TRECHOS:`/`PERGUNTA:` mas **não instrui** o modelo a tratá-los como dado (ADR-0006 D2) |
| `athena/src/athena/service.py` | ✅ vivo | o envelope `degraded` — o padrão da degradação (ADR-0009 D4) |
| `athena/src/athena/eval/` | ✅ vivo | **o harness que mede** (a metade sem LLM do ADR-0008 D1): `cases` (o conjunto dourado, rotulado por **caminho da nota**) · `metrics` (as fórmulas do corpus + o vetor + a dominância) · `profile` (o espaço de ação **ordenado por camada** L1..L7) · `measure` (motor em **instância privada**, índice read-only) · `ledger` (append-only) · `hillclimb` (coordenada descendente, aceite por dominância, eixos esgotados) |
| `athena/src/athena/applicability.py` | ✅ vivo | o portão de aplicabilidade: **fail-open** (ADR-0007 D3). ⚠️ é o **instrumento** (filtro pós-hidratação), **não** a forma promovida (coluna tipada + `WHERE`, ADR-0007 D1) |
| `athena/eval/cases.jsonl` | ✅ vivo | o **conjunto dourado**, versionado — **14 casos-semente**; o REQ-AT-EVAL-01 pede ≥30, e o resto é trabalho do dono |
| `athena/src/athena/grounding.py` | ⚠️ **stub** | 5 vereditos prontos · `judge()` fail-closed · falta o modelo (ADR-0005) |
| `athena/src/athena/planner.py` | ⚠️ **stub** | `ADAPT_RULES` prontos · `plan_for()` ignora a policy (ADR-0007 D2) |
| `athena/src/athena/core/memory.py` | ⚠️ **stub** | M3 e M4 levantam `NotImplementedError` (`:101`, `:116`) |
| `athena/src/athena/health.py` | ⚠️ **stub** | SH-1..SH-4 levantam (`:44`) |
| `athena/src/athena/bot.py` | ⚠️ **stub** | `/stats` declarado (`:18`) mas `run()` levanta (`:31`) |
| `athena/memory/` | ⛔ **vazio** | **só `.gitkeep`** ⇒ M1, M2, M3, M4 **inexistentes** |
| `athena/contracts/turn.schema.json` | ⚠️ | exige `rank_bm25`/`rank_dense`/`rank_graph` ⇒ os gates A-2/A-4 são **insatisfazíveis** hoje |
| `athena/contracts/policy.schema.json` | ⚠️ | o schema é validado; **o produtor não existe** |
| `athena/docs/PLAN-phases.md` | ✅ | FASE 3 (EVAL) · 58 requisitos · 19 com prova |

⚠️ **A área de memória inteira não existe.** `athena/memory/` tem um único
arquivo de 0 byte. Todo o laço — o journal, a policy, o prior — mora ali.

⇒ **Correção (2026-10-26, medido):** o **ADR-0008 (o eval) não** está blocked
pelo diretório vazio — a **metade sem LLM** já existe em
`athena/src/athena/eval/` (conjunto dourado + aritmética + gate de CI). O que
o diretório vazio bloqueia é o **outro** lado: o **journal M1** e o **prior M3**,
onde o AD-3 mora (o ADR-0008 D3), e a **policy M2**, onde o filtro de
aplicabilidade vai morar (o ADR-0007 D2). ⇒ o **ADR-0009 (a parada)** segue
blocked pelo journal.

## 8. O que **não** está decidido (pertence ao dono)

| # | Pergunta | Onde | Por que é do dono |
|---|---|---|---|
| 1 | **Qual modelo julga?** — pequeno na cloud (padrão) · local no celular (fallback) · local no PC (reabre a V2) | ADR-0005 D3 | o fallback local no celular **inverte** a topologia do ADR-0002 |
| 2 | **Qual é o escalar do hill-climb?** — hoje: guarda = retrieval, objetivo = `faithfulness` | ADR-0008 D4 | a escolha do objetivo é uma escolha de produto |
| 3 | **O valor do `max_rounds`** — 3 (1 + 1 replan + 1 regeneração) | ADR-0009 D3 | 3 pode truncar perguntas legítimas |
| 4 | **O que faz `/research` no G0?** — estimativa + botão (o padrão do Hefesto) | ADR-0009 D6 | o dono decide quanto quer ser interrompido |
| 5 | **O set rotulado: como é feito?** — `TestsetGenerator` (1 geração offline, revisão humana) · à mão | ADR-0008 D2 | é o artefato mais caro em trabalho humano |
| 6 | **A policy real (M2) vai em `policy.local.json`?** — fora do git, ausência = erro | ADR-0007 D2 | é a política de consulta — segue o `policy.local.json` do Hefesto |
| 7 | **O esqueleto do laço é compartilhado?** — primitiva de loop no `app-foundation` (as 6 dimensões de harness são idênticas para Hefesto e Athena) ou dois laços bespoke | — | **é a pergunta maior que qualquer um dos dois laços** |

## 9. Referências

**Do repo**
- [`../product.md`](../product.md) — o *quê* (M1..M4, AD-1..AD-4, o gate, SH-1..SH-4)
- [`PLAN-phases.md`](./PLAN-phases.md) — as fases e os 58 requisitos
- [`DESIGN-drilldown.md`](./DESIGN-drilldown.md) — as 7 camadas do bolo contra o código
- [`../../knowledge/docs/TECH.md`](../../knowledge/docs/TECH.md) — **o documento-irmão** (o outro lado do mesmo vault)
- [`../../docs/adr/00_INDEX.md`](../../docs/adr/00_INDEX.md) — a série de ADRs
- [`../../docs/app-foundation/CONTRACT.md`](../../docs/app-foundation/CONTRACT.md) — o contrato que a Athena implementa
- [`../../docs/DESIGN-SYSTEM.html`](../../docs/DESIGN-SYSTEM.html) — a anatomia do sistema (L6 Algoritmos, L7 Workflows)

**Do corpus** (`G:\Other computers\My Laptop\notas_estudo\3_indice\`)
- `agentic_design-patterns/agentic-rag/data_contracts/10_evaluation.md` — as 4 camadas, os alvos, o harness offline (§13)
- `…/11_security.md` — §4 (IPI) e as 5 defesas, §5 (LLM02)
- `…/14_obsidian_rag.md` — §4 (backlink), §5 (filtros), §11 (modos de falha)
- `harness_engineering/meta-analysis-loop-engineering-stacks.md` — as 8 famílias, as 4 invariantes, os 5 riscos
- `harness_engineering/deep-dive-dynamic-workflows.md` — o grafo, os contratos por nó, o spec em Markdown, §13 Q2
- `harness_engineering/Mastery_of_Agentic_Skills…md` — `S=(M,R,C)`, a falácia da similaridade, as 4 famílias de aquisição

**Citação** no formato `arquivo §seção`, como o `DESIGN-drilldown.md` §3 faz.
