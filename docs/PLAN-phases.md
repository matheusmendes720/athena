# PLAN — fases e requisitos da Athena

> **Escopo:** `athena/` · **Produto:** [`../product.md`](../product.md) ·
> **Specs:** [`specs/00_INDEX.md`](./specs/00_INDEX.md) ·
> **Design:** [`DESIGN-drilldown.md`](./DESIGN-drilldown.md)
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Atualizado:** 2026-10-26
>
> ⚠️ **Este plano é a decomposição de *requisitos*, não de *tarefas*.** Ele diz
> **o que precisa ser verdade** e **qual gate fecha quando**. O estado vivo e
> a ordem de execução são
> [`../../docs/athena-backlog/02-checklist.md`](../../docs/athena-backlog/02-checklist.md)
> — não aqui.

---

## 0. O problema deste documento

O `product.md` da Athena tem **8 specs, 7 gates (A-1…A-7) e 8 ondas (W2…W9)**.
Nenhum dos três conjuntos é **verificável** contra o código, porque:

1. As specs são **⛔ rascunho** (7 de 8) e a única casca ligada (SPEC-03) está
   pendente na decisão D-3.
2. As ondas W2…W9 **não são verificáveis** porque **o código que elasproduced
   não está ligado ao caminho que elas descrevem**: `/v1/ask` faz
   `plan_for` → `retrieve` e **não** passa por `intake.parse()`,
   `grounding.judge()` nem pelo journal M1.
3. Nenhum gate tem **prova nomeada** — a coluna "Prova" do `product.md` §8
   diz o que observar, não **qual arquivo**registra isso.

⇒ **Este documento fecha os três:** dá a cada requisito um **ID estável**,
diz **qual arquivo** é a prova, e diz **qual gate** ele fecha.

---

## 1. Convenção de ID

```
REQ-AT-<FASE>-<NN>
```

| Parte | Valores | Regra |
|---|---|---|
| `REQ-AT` | fixo | o prefixo do escopo (Athena). Hefesto usa `REQ-H-<FASE>-<NN>` |
| `<FASE>` | `BASE` `MOTOR` `EVAL` `PLAN` `MEM` `GND` `RES` `SURF` `OPS` `RERANK` | **estável** — renomear uma fase é um evento datado, não uma edição silenciosa |
| `<NN>` | `01`…`99` | **nunca reutilizado**. Um ID morto fica morto; o número não volta |

> ⚠️ **Não use "W2…W9" para trabalho novo.** Existem **três** numerações de
> onda colidindo no repo: `product.md` (raiz) §9 tem **W0–W5** (a ordem de
> ataque cross-app), `athena/product.md` §9 tem **W2–W9** (as ondas da Athena) e
> `docs/ROADMAP.md` tem **P0–P8** (devbox). "W2" quer dizer três coisas
> diferentes. Este plano usa **FASE-** e não reintroduz uma quarta.

---

## 2. As 11 fases

A ordem **não** é a de `athena/product.md` §9. Duas mudanças, ambas
sustentadas:

- **FASE 2 (EVAL) entra antes de tudo que promete qualidade.** Sem um harness,
  "melhorou" é uma opinião. A fonte `10_evaluation.md` §13 dá a implementação
  de referência **offline, sem LLM**, para as métricas de recuperação.
- **FASE 9 (RERANK) é a última e é condicional.** O `retrieval/DESIGN.md` §7
  recomenda **pular** o reranker neste tamanho de corpus (50 candidatos ×
  100–500 ms = 5–25 s contra 4,4 ms de recuperação). E a regra da fonte
  (`01_master_index.md` §1) é *"nunca ajuste uma camada mais alta antes de
  esgotar a mais baixa"*.

| Fase | Nome | Fecha o gate | Depende de | Estado |
|---|---|---|---|---|
| **FASE 0** | BASE — o que já existe | — | — | ✅ **6 de 10** |
| **FASE 1** | MOTOR — o motor contra o próprio contrato | — | FASE 0 | 🔴 **2 de 8** |
| **FASE 2** | EVAL — o harness que mede | — | FASE 1 | 🔴 **2 de 5** |
| **FASE 3** | PLAN — intake, intent, plano ligado à M2 | A-1 | FASE 2 | 🔴 **1 de 6** |
| **FASE 4** | MEM — M1…M4 + AD-1…AD-4 | A-5 | FASE 3 | 🔴 **2 de 5** |
| **FASE 5** | GND — grounding por chunk + citação ancorada | A-1, A-3 | FASE 4 | 🔴 **0 de 5** |
| **FASE 6** | RES — resolução fuzzy das 2.239 arestas mortas | A-4 | FASE 4 | 🔴 **2 de 4** |
| **FASE 7** | SURF — o caminho real (Telegram + HTTP) | A-1, A-2, A-7 | FASE 5 | 🔴 **3 de 11** |
| **FASE 8** | OPS — auto-cura SH-1…SH-4 + supervisor | A-6 | FASE 7 | 🔴 **3 de 5** |
| **FASE 9** | RERANK — condicional, só se a avaliação pedir | — | FASE 2 | 🔴 **0 de 3** |
| **FASE 10** | DELIVERY — o gate de qualidade, a cadeia `corpus → REQ → spec → portão → prova` e a disciplina de entrega | — | FASE 0..9 | ⛔ **a definir** — a fase existe desde **2026-11-02**; os REQs dela ainda não ([ADR-0034](./adr/ADR-0034-a-fase-10-delivery-e-a-disciplina-cross-scope.md)) |

> **As contagens são "requisitos com evidência de ✅"** — não "linhas de
> código". Um requisito sem prova medida conta como **não fechado**, mesmo que
> o arquivo exista. **Total: 62 requisitos · 23 com prova · 39 abertos.** (medido 2026-11-01 na
> tabela acima — o cabeçalho dizia "58 · 21 · 37", e o total do `./00_INDEX.md` dizia "✅ 24")

---

## 3. FASE 0 · BASE — o que já existe (✅ 6 de 10)

| REQ | Requisito | Prova (arquivo) | Estado |
|---|---|---|---|
| `REQ-AT-BASE-01` | O registro de turno (M1) tem contrato em JSON Schema | `contracts/turn.schema.json` · `core/contracts.py` | ◐ — o schema **é** validado como schema (`validate_turn_schema()`) e `validate_against_schema(instance, schema)` **existe** — mas **nenhum `Turn` real é validado no momento da escrita** |
| `REQ-AT-BASE-02` | A política de consulta (M2) tem contrato | `contracts/policy.schema.json` | ✅ |
| `REQ-AT-BASE-03` | A allowlist de tools é read-only no v0 | `contracts/tool-allowlist.json` · `core/contracts.py` | ◐ — **forma e semântica** são validadas (`validate_tool_allowlist`: sem curinga em `write`, `default_action=deny`, `unknown_tool_action=deny`, `scope.mode=runtime`, `content_is_data.enabled=true`) e 5 testes cobrem os tiers + o **snapshot por identidade** (`covered == live`). ⚠️ **mas não há consumidor**: nenhum código consulta a allowlist antes de chamar uma tool — o que chamaria as tools MCP ainda não existe ⇒ o read-only do v0 é garantido por **ausência de chamador**, não pela allowlist |
| `REQ-AT-BASE-04` | O snapshot das tools MCP está versionado | `contracts/mcp-tools.snapshot.json` · `scripts/list_mcp_tools.py` | ✅ 51 tools, 2026-10-26 — e `test_allowlist_matches_the_live_snapshot` compara **por identidade**, não por contagem |
| `REQ-AT-BASE-05` | O motor está promovido com o `DESIGN.md` como contrato | `retrieval/` (`vaultsearch.py`, `DESIGN.md`, `bench_final.py`) | ✅ W2 entregue |
| `REQ-AT-BASE-06` | A superfície HTTP cumpre o envelope do contrato cross-app | `src/athena/service.py` | ✅ as 5 rotas devolvem `{ok,data,error,ms,degraded}`; `/health` responde **200 mesmo degradado** |
| `REQ-AT-BASE-07` | O doctor tem check de vazamento de segredo | `src/athena/core/doctor.py` (`secret.leak`) | ✅ varre o repo pelo **valor** do token e nunca imprime o valor |
| `REQ-AT-BASE-08` | O supervisor tem **janela de estabilidade** e não mascara crash loop | `ops/athena.service.py` | ◐ — o código tem `STABLE_SECONDS=60` / `MAX_RESTARTS=5` / `RESTART_DELAY=10` — o **mesmo padrão** foi medido no supervisor do `knowledge` (F-13), mas **não** para a Athena |
| `REQ-AT-BASE-09` | A suíte de testes **sai com 0** | `pyproject.toml` · `tests/` | ✅ **medido 2026-10-26** — `pytest tests -q` → **113 passed**, 1 warning, **6,48 s**, **rc=0** (re-medido 22:4x; eram 40 às 10:1x). ⚠️ o claim *"o teardown do pytest quebra no tmpdir do Windows ⇒ exit 1"* circulava no escopo — **falsificado hoje** |
| `REQ-AT-BASE-10` | A barra de qualidade declarada está **verde** | `pyproject.toml` (`ruff` + `mypy`) | ❌ **medido 2026-10-26**: `ruff check .` → **51 erros** (17 fixáveis) · `ruff format --check .` → **12 arquivos** a reformatar (24 ok) · `mypy src` → **7 erros em 3 arquivos** (19 verificados). ⚠️ `mypy .` dá **rc=2** (*"adding `__init__.py` somewhere"*) ⇒ o escopo é **`src`** |

---

## 4. FASE 1 · MOTOR — o motor contra o próprio contrato (✅ 2 de 8)

> **Esta fase é a mais importante do documento.** O motor carrega o `DESIGN.md`
> como contrato e o **contradiz em três pontos** — cada um com o número medido
> no próprio `DESIGN.md`.

| REQ | Requisito | Prova | Estado |
|---|---|---|---|
| `REQ-AT-MOTOR-01` | O braço denso **não** usa `sqlite-vec` como motor de consulta | `retrieval/vaultsearch.py` | ❌ **falsificado** — `:130` cria `vec_chunk USING vec0(...)` e `vector_arm()` faz `sqlite_vec.load(con)`. O `DESIGN.md` §4.3 mede **197,51 ms p50 vs 4,43 ms** do numpy in-RAM = **45× mais lento**, e `product.md` §3.2 lista *"numpy in-RAM, nunca `sqlite-vec`"* entre as decisões **não negociáveis** |
| `REQ-AT-MOTOR-02` | `embed_text` **não** é coluna | `retrieval/vaultsearch.py` | ❌ **falsificado** — `:75` (DDL), `:323`, `:435`, `:442` (INSERT). O `DESIGN.md` §1.3 mede o custo: **81,7 MiB = 43% do índice** (106,89 MiB), e o próprio texto diz *"do not store `embed_text` as a column"* |
| `REQ-AT-MOTOR-03` | A dimensão do vetor é a do provider decidido | `product.md` (raiz) §2.4 **D-3** | ❌ **contradição** — D-3 decide **`bge-m3`, 1024-d**; `vaultsearch.py:20` é `EMBED_DIM = 1536  # MiniMax embo-01` e o DDL é `FLOAT[1536]`. Agravante: o `DESIGN.md` §11 marca **1536 como "vendor-documented, not empirically confirmed"** (a chave no host é chat-scoped ⇒ `status_code 1004`). ⇒ **o índice vetorial não tem a dimensão do provider decidido, e nunca recebeu embedding real** |
| `REQ-AT-MOTOR-04` | A busca devolve o **rank de cada braço** | `retrieval/vaultsearch.py::search` | ⛔ **ausente** — expõe `chunk_id, note_id, path, heading, text, offset, rrf_score, from_graph`. **Nenhum rank por braço.** ⇒ `turn.schema.json` exige `rank_bm25`/`rank_dense`/`rank_graph` e não há como produzi-los ⇒ **os gates A-2 e A-4 são insatisfazíveis** |
| `REQ-AT-MOTOR-05` | A busca conta as arestas percorridas | `src/athena/retrieve.py` | ⛔ **ausente** — `edges_traversed=0` literal, com o comentário *"o motor nao expoe a contagem de arestas"*. O schema exige o campo; a amostra do `product.md` §4.1 mostra **214** |
| `REQ-AT-MOTOR-06` | O grafo não muta global de módulo | `src/athena/retrieve.py` | ❌ **falsificado** — `engine.GRAPH_HOPS = 1` escreve no módulo importado: vaza entre requisições do mesmo processo |
| `REQ-AT-MOTOR-07` | O dedup por sha256 acontece antes de indexar | `retrieval/vaultsearch.py::dedupe_files` | ✅ 851 de 2.172 notas são byte-idênticas; o corpus real é 1.321 |
| `REQ-AT-MOTOR-08` | FTS5 com OR, nunca AND | `retrieval/vaultsearch.py::bm25_arm` | ✅ AND com 3 termos devolve **0 linhas** |

> **FASE 1 não é refatoramento.** São três contradições entre o código e o
> contrato que ele mesmo carrega, e o item 03 obriga a **re-embeder 13.509
> chunks** na dimensão de D-3. Isso tem custo: o `DESIGN.md` §0.2 mede que
> **~90% do build é I/O de rede no `G:`** — um rebuild frio são **341 s**.

---

## 5. FASE 2 · EVAL — o harness que mede (✅ 2 de 5)

> **Nenhuma melhoria de qualidade é afirmável hoje.** Não existe conjunto
> dourado, não existe métrica, e `product.md` §4.4 cita o *grounding rate* de
> 89,6% do DocuSearch com a marca ⚠️ *"não é medido neste corpus"*.

| REQ | Requisito | Alvo | Estado |
|---|---|---|---|
| `REQ-AT-EVAL-01` | Um conjunto dourado de perguntas do vault, com resposta esperada | ≥ 30 perguntas, anotadas à mão | ◐ — `athena/eval/cases.jsonl` (JSONL, **versionado** desde 2026-11-01) com **21 casos**; o REQ pede ≥30 e o resto é **trabalho do dono** (a anotação à mão não se delega). ⚠️ **os 21 vivem numa pasta só** (`3_indice`) ⇒ o recall medido é o recall de um canto do acervo, não do acervo. O rótulo é o **caminho da nota**, não o `chunk_id` — o `chunk_id` muda quando o chunking muda, e o chunking (L2) é um eixo que o loop pode tocar; um conjunto rotulado por chunk se invalida na primeira experimentação. `athena eval cases` valida e reporta |
| `REQ-AT-EVAL-02` | Métricas de **recuperação** | Recall@20 ≥ 0,80 · MRR ≥ 0,65 · Hit Rate@20 ≥ 0,95 | ✅ — `src/athena/eval/metrics.py`: as fórmulas de `10_evaluation.md` §2 (`recall_at_k`, `precision_at_k`, `hit_rate_at_k`, `mrr`, `ndcg_at_k`) com os alvos em `PRIMARY`. O **aceite** é por **dominância** entre vetores, não por recompensa escalar (ADR-0008 D4) |
| `REQ-AT-EVAL-03` | Métricas de **geração** (RAGAS) | faithfulness ≥ 0,85 · answer_relevancy ≥ 0,85 · context_precision ≥ 0,50 · context_recall ≥ 0,80 | ⛔ — exige LLM; o verificador é o stub (ADR-0005). ⚠️ **dito, não fingido**: o `ScoreVector` já tem o campo `faithfulness` e o papel `GENERATION_OBJECTIVE_ROLES` (a recuperação vira guarda), mas o **valor** só existe quando o juiz existir |
| `REQ-AT-EVAL-04` | O harness roda **offline, sem LLM** nas métricas de recuperação | ✅ referência em `10_evaluation.md` §13 | ✅ — `src/athena/eval/measure.py`: o motor é carregado numa **instância privada** (sem mutar global de módulo) e o índice é aberto **read-only**; **zero chamada de modelo**. `athena eval measure` roda offline |
| `REQ-AT-EVAL-05` | Toda mudança de motor mede **antes e depois** | o número entra no registro do turno | ◐ — o antes e depois está no **ledger** (`src/athena/eval/log.py`, append-only + `fsync`), com o `embed_hash` (a impressão digital do chunking — ADR-0008 D5) e o `case_set_hash` (o `eval_version`). ⚠️ **o número ainda não entra no registro do turno**: `turn.schema.json` **já tem** `cost` e `grounding`, mas **não** tem `recall@20` ⇒ o schema também precisa de campo |

---

## 6. FASE 3 · PLAN — intake, intent, plano (✅ 1 de 6)

Fecha **A-1** (a pergunta precisa chegar ao retrieval como *pergunta*, não como *texto*).

| REQ | Requisito | Prova | Estado |
|---|---|---|---|
| `REQ-AT-PLAN-01` | `intake.parse()` devolve um intent real | `src/athena/intake.py` | ❌ devolve **sempre** `intent="unknown"`; o enum de 7 valores existe e não é usado |
| `REQ-AT-PLAN-02` | As keyphrases são extraídas com critério real | `src/athena/intake.py` | ❌ o critério é `len(w) > 2` |
| `REQ-AT-PLAN-03` | `plan_for(query, policy)` **usa** a policy | `src/athena/planner.py` | ❌ **ignora o 2º argumento** e devolve `Plan(reason="plano padrao")` fixo ⇒ **M2 não chega ao plano** |
| `REQ-AT-PLAN-04` | `ADAPT_RULES` é **executável** | `src/athena/planner.py` | ❌ é um `dict` de **strings de descrição** — não há regra, há um texto sobre a regra |
| `REQ-AT-PLAN-05` | `Plan.without()` remove um braço | `src/athena/planner.py` | ✅ |
| `REQ-AT-PLAN-06` | As classes de consulta (M2) existem e são rotineiras | `contracts/policy.schema.json` | ⛔ o schema tem o campo; nada produz as classes |

---

## 7. FASE 4 · MEM — as 4 camadas e o laço (✅ 2 de 5)

Fecha **A-5** (*o turno 2 usa o que o turno 1 aprendeu*).

| REQ | Requisito | Prova | Estado |
|---|---|---|---|
| `REQ-AT-MEM-01` | M1 · journal append-only com `fsync` | `src/athena/core/memory.py::TurnsJournal` | ✅ JSONL append-only real |
| `REQ-AT-MEM-02` | M2 · política load/save | `src/athena/core/memory.py::PolicyStore` | ✅ |
| `REQ-AT-MEM-03` | M3 · prior de nota (hits, citações, decay) | `src/athena/core/memory.py::NoteMemory.bump` | ❌ `NotImplementedError` |
| `REQ-AT-MEM-04` | M4 · alias de entidade | `src/athena/core/memory.py::EntityMemory.learn` | ❌ `NotImplementedError` ⇒ **a resolução fuzzy não tem onde guardar o que aprendeu** |
| `REQ-AT-MEM-05` | AD-1…AD-4 fecham o laço | `src/athena/planner.py` | ⛔ bloqueado por `PLAN-03`/`PLAN-04` + `MEM-03`/`MEM-04` ⇒ **A-5 é insatisfazível** |

> **O laço do `product.md` §4.3 é um diagrama, não um código.** Para fechá-lo
> precisam-se as 4 coisas de uma vez: policy lida (§PLAN-03), regra executável
> (§PLAN-04), prior de nota (§MEM-03) e alias (§MEM-04). Feitar uma delas
> produz um turno que **parece** adaptar e não adapta.

> ⚠️ **Correção medida em 2026-11-02 — o bloqueio do A-5 está MAL ATRIBUÍDO.**
> O `MEM-03` (*prior de nota: hits, citações, decay*) **está satisfeito por outro módulo**:
> `athena/src/athena/feedback.py:126-133` monta o prior por nota (`count`, `last`, `penalty`,
> com decaimento de **14 dias** em `athena/src/athena/feedback.py:99-103`) e
> `athena/src/athena/retrieve.py:229` **aplica-o e reordena** os candidatos. ⇒ o que está
> `NotImplementedError` é o **símbolo** (`NoteMemory.bump`), não a **capacidade** — é um
> *check que mede a superfície e não o caminho de dados*.
> ⇒ e a **causa real** do A-5 é outra: (i) o **journal M1 nunca é escrito**
> (`TurnsJournal.append()` sem chamador ⇒ `athena/memory/turns.jsonl` não existe ⇒ não há
> "turno 1" para o turno 2 usar) e (ii) as **`ADAPT_RULES` são TEXTO, não código**
> (`athena/src/athena/planner.py:46-51`) — o `plan_for` devolve `Plan(reason="plano padrao")`
> **sem ler a policy que recebe** (`athena/src/athena/planner.py:54-60`).
> ⇒ **a marca e a prova do `MEM-03` ficam para a assinatura do dono**
> ([`requirements/09-decisoes-abertas.md`](./requirements/09-decisoes-abertas.md)) — um agente
> não renomeia a identidade de um requisito. O medido está em
> [`../../docs/CORRECTION-LOG.md`](../../docs/CORRECTION-LOG.md) (2026-11-02).

---

## 8. FASE 5 · GND — grounding por chunk (✅ 0 de 5)

Fecha **A-1** (citação de arquivo **e âncora**) e **A-3** (resposta sem chunk
que a sustente não sai).

| REQ | Requisito | Prova | Estado |
|---|---|---|---|
| `REQ-AT-GND-01` | `grounding.judge()` julga de verdade | `src/athena/grounding.py` | ❌ devolve **sempre** `UNGROUNDED, coverage=0.0`. O docstring diz que é **fail-closed deliberado** ("até lá, **não** aprova nada") ⇒ **A-3 é trivial** — o ground sem chão não responde nada. ⚠️ **correcção datada (2026-11-04):** a frase *"e A-1 é impossível"* era **falsa** — o A-1 é a **âncora**, não o veredito semântico ⇒ medido **verde** (o gate não depende do juiz) |
| `REQ-AT-GND-02` | O veredito é **por chunk**, não por resposta | `src/athena/grounding.py` | ⛔ `ChunkJudgement` existe no tipo, o judge não o produz |
| `REQ-AT-GND-03` | A citação tem **âncora de seção** | `src/athena/retrieve.py::_resolve_sections` + `src/athena/cite.py::citation_from_candidate` | ✅ **2026-11-04** — a secção é **resolvida em tempo de consulta**, sem re-index: o chunk de **frontmatter** → `"frontmatter"`; o **preâmbulo** (conteúdo antes do 1.º H1/H2) → o **primeiro heading abaixo**; uma nota **sem headings** → o **título**. ⚠️ a prova que este PLAN citava (`cite.py::anchor_for`) é um **TODO com ZERO chamadores** — a âncora real vinha do índice, e degradava para o caminho cru em **767 de 13 509 chunks (5,7%)**. ⇒ **A-1 passou a exigir `#`** (o formato que o `turn.schema.json` já declarava) |
| `REQ-AT-GND-04` | Conteúdo recuperado é **dado**, nunca instrução | `src/athena/grounding.py` | ⛔ não há prompt, porque não há geração |
| `REQ-AT-GND-05` | `grounding_rate` é reportado por turno | `contracts/turn.schema.json` (`grounding.coverage`) | ⛔ ⇒ **A-7 depende disto** |

---

## 9. FASE 6 · RES — resolução fuzzy (✅ 2 de 4)

Fecha **A-4** junto com a chegada de mais contexto por grafo.

| REQ | Requisito | Prova | Estado |
|---|---|---|---|
| `REQ-AT-RES-01` | `resolve.resolve()` resolve | `src/athena/resolve.py` | ❌ devolve **sempre** `Resolution(link, None, "unresolved")` ⇒ as **2.239 arestas mortas (35,9%)** continuam mortas |
| `REQ-AT-RES-02` | `normalize()` normaliza título | `src/athena/resolve.py` | ✅ NFKD, sem diacrítico nem espaço |
| `REQ-AT-RES-03` | `trigram_similarity()` existe | `src/athena/resolve.py` | ✅ — **implementado e nunca chamado** |
| `REQ-AT-RES-04` | M4 guarda o alias aprendido | `src/athena/core/memory.py` | ⛔ ⇒ `RES-01` não tem para onde gravar |

> ⚠️ **`RES-02` e `RES-03` são as duas metades de `RES-01`.** O trigrama está
> pronto; o que falta é a **decisione**: um limiar. E a fonte warns que
> trigrama **sem limiar** é pior que não resolver — o `DESIGN.md` §6.1 diz que
> a resolução por título normalizado → trigrama "vale tentar antes de
> adicionar mais regras de travessia".

---

## 10. FASE 7 · SURF — o caminho real (✅ 5 de 11)

Fecha **A-1**, **A-2**, **A-7**.

> ⚠️ **O achado mais caro deste documento.** `/v1/ask` é a **superfície que o
> celular chama** — e ela **não é** o caminho que as specs descrevem.
>
> ⚠️ **O que JÁ está provado (F-15, 2026-10-26):** a rota `/athena` está
> instalada, a porta 27210 responde, e o **celular consumiu resultado real** do
> vault. ⇒ **o canal está de pé.** O que **não** existe é o *caminho*: o que o
> celular recebeu foi uma **lista de candidatos**, não uma resposta
> fundamentada com citação ancorada. **Transporte pronto, produto ausente** —
> que é exatamente o que o gate **A-1** mede.

| REQ | Requisito | Prova | Estado |
|---|---|---|---|
| `REQ-AT-SURF-01` | `bot.run()` roda | `src/athena/bot.py` | ❌ `NotImplementedError("SPEC-07: o bot ainda nao foi implementado")` ⇒ **A-1, A-2 e A-7 são insatisfazíveis pelo Telegram** |
| `REQ-AT-SURF-02` | Os comandos do bot executam | `src/athena/bot.py::COMMANDS` | ⚠️ os 8 comandos estão **listados**, nenhum executa |
| `REQ-AT-SURF-03` | `/v1/ask` passa por **intake + grounding + journal** | `src/athena/service.py:119-136` | ❌ faz só `plan_for(question, {})` → `retrieve(...)` → `sources`. **Nenhum** `intake.parse()`, **nenhum** `grounding.judge()`, **nenhum** append no M1 ⇒ **A-1, A-3 e A-5 são insatisfazíveis pelo caminho HTTP real** |
| `REQ-AT-SURF-04` | O serviço escuta na porta do contrato e a rota do tailnet aponta para ela | `docs/app-foundation/REGISTRY.md` **F-15** · **probe ao vivo 2026-10-26** | ✅ **medido hoje** — rota `/athena` → `http://127.0.0.1:27210`; **o serviço está no ar agora** (`uptime_s = 4305`); `GET /athena/health` → **200 em 48 ms**; `POST /athena/v1/ask` sem bearer → **401** *"bearer ausente"*; bearer inválido → **401** *"bearer invalido"*; porta fora das 6 ocupadas. ⚠️ **do celular** o round-trip é o da F-15 (herdado) |
| `REQ-AT-SURF-05` | O cliente Telegram força **IPv4** | `docs/app-foundation/CONTRACT.md` §6 | ⛔ o contrato mediu que `api.telegram.org` responde **só por IPv4** |
| `REQ-AT-SURF-06` | O token vem de env/arquivo, nunca de default embutido | `src/athena/core/paths.py` · `config/logs/service-token` | ✅ gitignored, auto-criado com `secrets.token_urlsafe(32)`, **nunca impresso**; **401 sem bearer** (o canal não é aberto) |
| `REQ-AT-SURF-07` | A casca **degrada em vez de inventar** | `src/athena/retrieve.py` | ✅ — sem índice → `degraded:["indice"]`; sem motor → `degraded:["motor"]`; **sem braço denso (D-3) → `degraded:["dense"]`**; índice aberto em **modo read-only** (`file:...?mode=ro`) |

**A FASE 7 ganhou 4 REQs em 30/10/2026** — medidos na reescrita da
[`SPEC-07`](./specs/SPEC-07-telegram-surface.md) (🟡 em curso, 21 gaps medidos):

| REQ | Requisito | Prova | Estado |
|---|---|---|---|
| `REQ-AT-SURF-08` | o bot é o **próprio** (`@athenas8bot`) e o segredo é **por processo** | [`ADR-0012`](../../docs/adr/ADR-0012-um-bot-por-subprojeto.md) · `telegram/src/telegram_channel/config.py:38,78-87` | ✅ **o ambiente por processo está FEITO** (30/10): o token está em `code_space/_secrets/telegram-bot-token.env` e o dono em `.../telegram-owner-ids.env`; **e as envs já são definidas por processo** — `telegram/ops/telegram_channel.service.py:76` (`TELEGRAM_NAMESPACES`→`athena`), `:80` (`TELEGRAM_VAR_DIR`→`var/athena`) — com 5 testes verdes ⇒ os 2 bots **não** caem no mesmo token. ⚠️ o bot da Athena fica no `_secrets` padrão (que **tem** o `minimax.env`) ⇒ a síntese **não** morre em silêncio |
| `REQ-AT-SURF-09` | a aprovação de escrita é uma **ação HIL no chat da Athena** — não o `/approve` do Hefesto | `athena/src/athena/channel.py:173-187` · `telegram/src/telegram_channel/hil.py:113-136` | ✅ **a substância já funciona** (`kind="athena.write"` + `hil:<id>:yes\|no`) — ⛔ **2 correções mecânicas** (a 1ª — reescrever a linha da spec — **já foi feita** em 30/10: o requisito vive em `SPEC-07:439` e **não cita mais** `/approve`): derivar o `kind` do ledger do `action.kind` (`hil.py:157` é um **ternário**), e nomear a **ação** na recusa (`bot.py:430`) |
| `REQ-AT-SURF-10` | o grafo de **uma nota** (o ego-graph), e não só o da pasta | `athena/src/athena/graph.py:87,114,150-153` · `athena/contracts/graph-export.v1.json:8,15,17` | ❌ o export é prefix-scoped e as arestas exigem as **duas** pontas no prefixo; `scope.kind` é `const` ⇒ **não cabe no v1** ⇒ precisa de **v2** do contrato |
| `REQ-AT-SURF-11` | a resposta **caria a idade do índice** | `athena/src/athena/retrieve.py:191` · `athena/retrieval/vaultsearch.py:683-691` · `graph.py:125-131` | ❌ o `/ask` lê o snapshot de **2026-10-26** e não carimba nada ⇒ se o MCP cai, `/ask` **não degrada**: serve índice velho com cara saudável. ⚠️ o `stats` do motor (`vaultsearch.py:683-691`) **não traz data nenhuma** — é lá que a idade teria de entrar |

---

## 11. FASE 8 · OPS — auto-cura e supervisão (✅ 3 de 5)

Fecha **A-6**.

| REQ | Requisito | Prova | Estado |
|---|---|---|---|
| `REQ-AT-OPS-01` | `health.detect()` detecta SH-1…SH-4 | `src/athena/health.py` | ❌ `NotImplementedError("SPEC-06: detectors de auto-cura ainda nao implementados")` ⇒ **A-6 é insatisfazível** |
| `REQ-AT-OPS-02` | O probe do MCP distingue 401 / 405 / 502 / caído | `src/athena/core/mcp.py` | ✅ `alive \| token-errado \| rota-stale \| caido \| metodo-errado \| desconhecido` — e é o **único** check do escopo que mede por **ação** (`POST initialize`), não por superfície ⇒ **C-2 cumprido** |
| `REQ-AT-OPS-03` | O doctor tem check `mcp.plano_dados` | `src/athena/core/doctor.py` | ✅ |
| `REQ-AT-OPS-04` | O doctor tem check `secret.leak` | `src/athena/core/doctor.py` | ✅ |
| `REQ-AT-OPS-05` | O supervisor **sobe no boot**, não só no logon (C-3) | `docs/app-foundation/REGISTRY.md` **F-13** | ❌ **medido e quebrado** — o registro da task S4U falha sem elevação (`Access is denied. 0x80070005`, **3 tentativas**); o supervisor foi pelo **Startup folder** ⇒ **depois de um reboot sem ninguém logar, a superfície HTTP não volta**. O `aiogram` nem está instalado (F-15) |

---

## 12. FASE 9 · RERANK — condicional (✅ 0 de 3)

> **Não é uma fase que abre. É uma fase que a avaliação pode abrir.**
> O `retrieval/DESIGN.md` §7 recomenda **pular** o reranker neste corpus
> (dá o porquê: 50 candidatos × 100–500 ms = 5–25 s contra 4,4 ms de
> recuperação, servindo o vault por Tailscale para o celular).

| REQ | Requisito | Estado |
|---|---|---|
| `REQ-AT-RERANK-01` | O cross-encoder entra **só se** a avaliação mostrar que falta | ⛔ bloqueado por FASE 2 |
| `REQ-AT-RERANK-02` | Se entrar: `top_k_in` 50–200 → `top_k_out` 3–20 | ⛔ |
| `REQ-AT-RERANK-03` | O custo cabe no orçamento do tailnet | ⛔ |

**O catálogo, para quando abrir** (fonte `04_hybrid_search.md` §4.3):

| Modelo |.Params | Latência | MTEB |
|---|---|---|---|
| `ms-marco-MiniLM-L-12-v2` | 33 M | ~30 ms | 41 |
| `bge-reranker-v2-m3` | 568 M | ~120 ms | 57,1 |
| `jina-reranker-v2` | 278 M | ~90 ms | 60+ |

---

## 13. O mapa spec → REQ → gate

| Spec | REQs | Gate | Verdade |
|---|---|---|---|
| SPEC-01 intake | `PLAN-01`, `PLAN-02` | A-1 | ⛔ rascunho, 0 fechado |
| SPEC-02 planner + memória | `PLAN-03`…`PLAN-06`, `MEM-01`…`MEM-05` | A-5 | ⛔ rascunho, 2 fechado |
| SPEC-03 retrieve | `MOTOR-01`…`MOTOR-08` | A-2, A-4 | 🟡 casca ligada, 2 fechado — **e o D-3 pendente é uma contradição de dimensão** |
| SPEC-04 grounding | `GND-01`…`GND-05` | A-1, A-3 | ⛔ rascunho, 0 fechado |
| SPEC-05 resolve fuzzy | `RES-01`…`RES-04` | A-4 | ⛔ rascunho, 2 fechado |
| SPEC-06 health | `OPS-01`…`OPS-03` | A-6 | ⛔ rascunho, 2 fechado |
| SPEC-07 telegram | `SURF-01`…`SURF-11` | A-1, A-2, A-7 | 🟡 **em curso** — reescrita em **30/10/2026** com o desenho medido (os 2 fantasmas, o stateful, a degradação, a **v2 do grafo**, a aprovação já-HIL, **21 gaps**). ⚠️ os 3 fechados são da **superfície HTTP**, não do Telegram: o bot é stub (`NotImplementedError`) e o `aiogram` **nem está instalado** (F-15) |
| SPEC-08 ops | `OPS-04`, `OPS-05`, `BASE-08`, `BASE-09`, `BASE-10` | A-6 | ⛔ rascunho, 1 fechado |

### 13.1 Os gates, um a um — **qual arquivo é a prova**

| Gate | Critério (`product.md` §8) | **Arquivo da prova** | Hoje |
|---|---|---|---|
| **A-1** | pergunta real sai com citação de arquivo **e âncora** | `memory/turns.jsonl` (um `Turn` com `citations[]` e `grounding.verdict=grounded`) | ⛔ `GND-03` + `SURF-03` bloqueiam |
| **A-2** | a ordem **não** é a ordem do FTS por path | `memory/turns.jsonl` (um `Turn` com `rank_bm25 ≠ rank_fused`) | ⛔ `MOTOR-04` bloqueia |
| **A-3** | resposta **sem** chunk que a sustente **não sai** | `tests/test_grounding.py` (pergunta sem resposta no vault ⇒ `may_answer()` falso) | ⚠️ **trivially true hoje** — o judge nunca aprova nada. Falta o outro lado |
| **A-4** | o grafo **adiciona** contexto que o lexical não tinha | `memory/turns.jsonl` (um `Turn` com `rank_graph` preenchido) | ⛔ `MOTOR-04` bloqueia |
| **A-5** | o turno 2 usa o que o turno 1 aprendeu | `memory/policy.json` (o `plan` difere entre os turnos) + `memory/turns.jsonl` | ⛔ `PLAN-03` + `MEM-03` bloqueiam |
| **A-6** | derrubar o MCP ⇒ o bot **degrada e diz** | `tests/test_health.py` (SH-3 ⇒ `degraded:["mcp"]`, sem traceback) | ⛔ `OPS-01` bloqueia |
| **A-7** | `/stats` mostra `grounding_rate` e latência | `GET /v1/status` (o corpo) | ⛔ `SURF-01` + `GND-05` bloqueiam |

> ⚠️ **A-3 é o único gate que "passa" hoje — e é o que menos prova.** Ele passa
> porque o grounding **não existe**, não porque a recusa foi testada. Um gate
> que fecha por ausência de implementação é um gate **falso-verde** (a classe
> CL-1 da V1). A-3 só fecha com **A-1 fechado junto**: uma resposta **com**
> chunk que a sustente **tem que sair**.

---

## 14. As perguntas abertas (24 das 8 specs)

As 8 specs nascem com 3 perguntas cada (Q1–Q3). Consolidadas:

| # | Pergunta | Quem decide | Estado |
|---|---|---|---|
| **OQ-1** | O provider de embedding (D-3): `bge-m3` 1024-d já está decidido — falta o **re-embed** dos 13.509 chunks | **dono** (D-3 já respondida) | ⚠️ decidido, **não executado** — e o código está em 1536-d |
| **OQ-2** | Athena **escreve** no vault? (D-2 / O-14) | **dono** | ✅ **não no v0** — `/write` propõe rascunho |
| **OQ-3** | Limiar de aceitação da resolução trigram | sistema | ⛔ |
| **OQ-4** | O modelo avaliador do grounding (LLM? heurística?) | dono | ⛔ — e o `grounding.py` já está escrito **fail-closed** esperando isso |
| **OQ-5** | `grounding_rate` alvo | dono | ⚠️ o DocuSearch dá 89,6% como referência de indústria; **não medido neste corpus** |
| **OQ-6** | Onde fica o `turn_id`? (`^t-[0-9]{6}$` no schema ⇒ **6 dígitos = 1.000.000 de turnos**) | sistema | ⛔ |
| **OQ-7** | O que `hub_capped` faz quando o grafo **não** adiciona nada? | sistema | ⛔ (AD-4 responde isso, mas AD-4 não é executável) |
| **OQ-8** | A porta da app: 27210 (contrato cross-app) ou outra | **dono** (D-4 é a do MCP) | ✅ **resolvida de fato** — a rota `/athena` → **27210** está instalada e provada do celular (F-15). ⚠️ o `REGISTRY.md` **O-3** ainda a lista como aberta (dono) — **o registro está defasado** |
| **OQ-9** | O bot no Telegram: 1 bot 2 namespaces (contrato) ou 2 bots (D-5)? | **dono** | ✅ **RESOLVIDA em 30/10/2026** — o dono decide **1 bot por subprojeto** ([ADR-0012](../../docs/adr/ADR-0012-um-bot-por-subprojeto.md)); o `CONTRACT.md` §6 e a D2 do `ADR-0002` já ganharam a remissão. ⚠️ **o código ainda é 1 bot × 2 namespaces** — a divisão em 2 processos não foi feita |
| **OQ-10** | O golden set: quem anota as 30 respostas esperadas? | **dono** | ⛔ |
| **OQ-11** | O `retrieval/index.sqlite` é re-embutido in-place ou ao lado? | sistema | ⛔ (o antigo está gitignored; o build frio são 341 s) |
| **OQ-12** | A degradação SH-2 desliga o denso — mas o denso **nunca esteve ligado** | sistema | ⛔ |

> ✅ **OQ-9 foi arbitrada em 30/10/2026.** O
> `product.md` (raiz) §2.4 D-5 decide *"um por bot"*; o
> `docs/app-foundation/CONTRACT.md` §6 decidia *"**1 bot, 2 namespaces**"*.
> **O dono respondeu: 1 bot por subprojeto** — e a resposta virou o
> [ADR-0012](../../docs/adr/ADR-0012-um-bot-por-subprojeto.md), que
> **supersede** a D2 do `ADR-0002`. O `CONTRACT.md` §6 já foi corrigido.
> ✅ **as envs por processo JÁ são definidas** (30/10:
> `hefesto/ops/hefesto.service.py:112-116` · `telegram/ops/telegram_channel.service.py:76,80`; 5 testes
> verdes) ⇒ os 2 bots **não** caem no mesmo token (**409**). ✅ **e o deploy está feito**
> (31/10): os **2 bots estão no ar**, cada um no seu token e no seu long-polling — e o
> **menu real** de cada um prova a separação (`getMyCommands`: `@HefestoX540bot` ⇒ **12**,
> `@athenas8bot` ⇒ **7**). ⚠️ o que **ainda** falta é a **divisão do processo** (o
> `telegram/` ainda é 1 repo com 2 clientes, não 2 processos separados) e a **rota e a
> chave do Mini App** do app (ADR-0012 D3).

---

## 15. O que continua aberto (e é do dono)

1. **OQ-9** — um bot ou dois? (D-5 vs CONTRACT §6 se contradizem; o `REGISTRY.md` O-2 já registra a pergunta)
2. **OQ-1** — autorizar o **re-embed** dos 13.509 chunks (≈ 341 s de build + I/O de rede no `G:`)
3. **OQ-4** — qual modelo avaliador o grounding usa
4. **OQ-10** — quem anota o golden set (e quando)
5. **OQ-2** — quando (e se) o v0 deixa de ser read-only
6. **OQ-13 (nova)** — **rodar `install_task.ps1` como administrador** para registrar a task S4U ⇒ o supervisor passa a subir **no boot**, e não só no logon (F-13, C-3). *Acesso negado sem elevação, 3 tentativas, `0x80070005`*

---

*Criado em 2026-10-26. Acompanhe o estado vivo em
[`../../docs/athena-backlog/`](../../docs/athena-backlog/).*
