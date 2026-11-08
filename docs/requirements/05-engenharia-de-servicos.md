# 05 — Engenharia de serviços: persistência, cache, resiliência, validação, observabilidade

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`../../knowledge/docs/ARCHITECTURE.md`](../../../knowledge/docs/ARCHITECTURE.md) ·
> [`../../knowledge/docs/TECH.md`](../../../knowledge/docs/TECH.md) ·
> [`../TECH.md`](../TECH.md) · [`../DESIGN-drilldown.md`](../DESIGN-drilldown.md)
>
> ⚠️ **Este documento organiza a **camada de cluster** (a onda 2 do corpus, `RQ-17..RQ-25`).
> Ele **não** decide nada: a onda 2 entra como **agenda de research** (decisão **D-A**) e as
> respostas são **perguntas**, não decisões.

---

## 0. O ponto de partida — o que o single-player já tem

| o que | medido | porquê importa para a camada de cluster |
|---|---|---|
| o índice | `athena/retrieval/index.sqlite` — **106,9 MiB** · **1 321** notas · **13 509** chunks · **6 231** arestas | é **derivado** e **gitignored** ⇒ **reconstruível** ⇒ o estado do run **não** depende dele |
| o acervo | **2 229** ficheiros · **57,7 MiB** · **1 765** pastas (medido 2026-11-02) | a fonte é o vault, não o índice |
| o dedup | **851** de 2 172 notas são byte-idênticas ⇒ o corpus real é **1 321** | o índice já é o corpus *deduplicado* |
| o build | **341 s** a frio, e **~90%** é I/O de rede no `G:` | ⚠️ o custo **é** o disco, não o CPU |
| o `meta` | **0 linhas** | o índice **não registra** `embed_model` nem `embed_dim` ⇒ a contradição 1536/1024 é invisível de dentro |
| o estado do run | `athena/memory/` — `turns.jsonl` (append-only, `fsync`) + `policy.json` | ⚠️ **ambos vazios** ⇒ nenhum turno foi escrito |

⇒ **A conclusão que organiza este documento:** *tudo o que a Athena faz hoje é reconstruível.*
O índice reconstrói-se, o estado do run é derivado do journal, e a superfície HTTP é sem estado.
⇒ **É isso que torna o cluster uma decisão de desenho, não uma reescrita** (decisão **D-D**).

---

## 1. Persistência — **RQ-19** (SQLite: schema, versionamento, dedup, índices)

**O que o dono perguntou** (6 perguntas, turnos 21–26): schema de versionamento de notas e
grafo · persistência do grafo · dedup · índice de busca para consultas em grafos · índices
compostos.

| o que já existe | o que falta |
|---|---|
| SQLite com FTS5 + `bm25(fts_chunk, 5.0, 1.0)` (o peso 5× no heading é um *reranker grátis*) | ⚠️ **`edge_type`** — a coluna que o chat propôs 2× e que **não existe** ⇒ as **2 239 arestas mortas (35,9%)** são indistinguíveis |
| dedup por sha256 **antes** de indexar (`REQ-AT-MOTOR-07` ✅) | o **`meta`** com `embed_model`/`embed_dim` — para a contradição de dimensão deixar de ser invisível |
| `turn.schema.json` + `policy.schema.json` (a *forma* validada ✅) | ⚠️ o **versionamento** do índice: não há `schema_version` gravado ⇒ migrar é adivinho |

⇒ **A pergunta de versionamento do chat é a pergunta certa, e a resposta do repo já a tem:**
`retrieval/DESIGN.md` versiona o índice e o grafo para *auditoria, replay e auto-cura* — **não**
para guardar o histórico do vault (a Athena é read-only no v0). ⚠️ **O que falta é a coluna
`schema_version` em `meta`** — e `meta` tem **0 linhas**.

---

## 2. Cache — **RQ-21** (a camada mais densa: **11 perguntas**)

⚠️ **Esta é a pergunta que o transcript mais repetiu** — TTL, invalidação, consistência,
concorrência, event-driven, circuit breaker. **E é a que mais ressoa com o que já está
medido no repo.**

| o que o cache teria de guardar | o que a medição diz |
|---|---|
| o **embedding** de uma query | ⚠️ ~87% dos chunks **já têm** embedding calculado e **0 gravados** — o cache aqui é um **problema de persistência**, não de cache |
| a **resposta** a uma pergunta repetida | o `eval` mede `recall_at_20` — sem cache, o piso é o do motor |
| o **índice** | ⚠️ o `G:` é lento e a rede é **~90%** do build ⇒ **o cache do índice** é o que paga o 341 s |

⇒ **A leitura honesta:** o cache **não é o primeiro buraco**. O primeiro buraco é que **o vetor
não foi gravado** e que o `meta` está vazio. ⚠️ **Um cache à frente de um índice que não tem
os dados cacheia a coisa errada.**

⇒ E a **lição do `fetch`**: está na lista de tools de escrita porque **traz conteúdo arbitrário
da internet para dentro do contexto do agente** — não toca o vault, mas é um **vetor de
injeção de conteúdo**. ⚠️ O `tool-allowlist.json` já o marca como `most_dangerous`.

---

## 3. Validação — **RQ-22** (Pydantic v2: 8 perguntas)

| o que o dono perguntou | o que o repo tem |
|---|---|
| sanitização no FastAPI antes da renderização JS | `contracts/` com **2 camadas** — forma (JSON Schema) e semântica (as regras que o schema não expressa) ✅ |
| validadores customizados e condicionais | `validate_tool_allowlist()` — 5 regras ✅ |
| dependências circulares, `forward references`, `TypeAdapter` | ⚠️ **`pyproject.toml` tem `pydantic`?** — a dependência real não está verificada neste marco |
| DTO vs Domain Model | ⚠️ **não medido** |

⇒ **O que já existe é melhor do que a pergunta supõe:** a Athena já tem o padrão
**"duas camadas de propósito"** (`core/contracts.py`) — *forma* e *semântica*. ⇒ **o que falta
não é Pydantic: é o `pydantic` onde ele deve estar** — na fronteira da rede (o `service.py`),
e **não** na allowlist.

---

## 4. Resiliência — **RQ-24** (Redis Sentinel, circuit breaker)

⚠️ **O single-player não tem dependências remotas** — o motor é local, o índice é local, o MCP
é local (`127.0.0.1`). ⇒ **o circuit breaker e o Sentinel resolvem um problema que o
single-player não tem.**

⇒ **O que o single-player tem, e é a mesma coisa:** a **degradação por tier**. O `retrieve.py`
já degrada: sem índice → `degraded:["indice"]` · sem motor → `degraded:["motor"]` · sem braço
denso → `degraded:["dense"]` (`REQ-AT-SURF-07` ✅). E o `CONTRACT.md` §3 fixa: *"erro de
backend não é 500 cru — devolve 200 com `ok:false` e `degraded:["mcp"]`"*.

⇒ **O circuit breaker do cluster é o mesmo padrão, com um trigger de tempo.** E ⚠️ **a lição
do repo:** *"um watchdog que alerta pelo canal que morreu não alerta"* ⇒ **o breaker tem de
medir o **plano de dados**, não a superfície.**

---

## 5. Observabilidade — **RQ-25** (latência, hit rate, `pg_stat_statements`)

| o que o dono perguntou | o que o repo mede |
|---|---|
| latência de leitura e escrita do cache | o `eval` mede p95 **25,9 ms** quente / **43,5 ms** frio |
| hit rate por domínio | ❌ **não existe** — e é **a** métrica que diz se o cache serve |
| `pg_stat_statements` / `EXPLAIN ANALYZE` | ❌ **não aplicável** — não há Postgres; o motor é SQLite + numpy in-RAM |
| índices em BD relacional além do SQLite | ⛔ **adiado** — e o `retrieval/DESIGN.md` §7 recomenda **pular o reranker** neste tamanho |

⇒ **A honestidade do counter:** o `pg_stat_statements` é a pergunta mais específica e a menos
aplicável. Ela **pertence ao cluster** (RQ-23), e só faz sentido **depois** de o Postgres
existir — o que, pela decisão **D-D**, é **projetado, não construído**.

⇒ **O que o repo já tem e é melhor:** o `doctor` (que mede o **plano de dados**:
`POST initialize` → 200 no MCP, 401 = vivo, 405 = vivo, 502 = upstream não responde) e o
`openclaw-attest.ps1` (SLOs, `exit ≠ 0` se viola). ⇒ **o instrumento de observabilidade
existe; é a métrica de hit rate que não.**

---

## 6. O caminho de cluster — a decisão **D-D**

> **O cluster é projetado, não construído — com um gatilho escrito.**

### 6.1 As 3 condições que o desenho de hoje já satisfaz

| condição | como está satisfeita |
|---|---|
| o **estado do run é derivado** | `turns.jsonl` é append-only e é o registo; o `policy.json` é derivado dele ⇒ numa 2.ª instância, o estado **reconstroi-se** |
| o **índice é reconstruível** | `index.sqlite` é **derivado** e gitignored ⇒ uma 2.ª instância **reindexa** (341 s) |
| a **superfície HTTP é sem estado** | as 5 rotas não guardam sessão ⇒ **qualquer instância** serve qualquer pedido |

⇒ **Nenhuma destas três condições precisa de trabalho hoje.** ⇒ **o cluster não fecha a porta**,
e isso é exactamente o que a decisão pede.

### 6.2 ⚠️ O gatilho — o texto que ainda falta

⚠️ **Um gatilho sem texto é uma intenção.** A decisão **D-D** diz *"quando houver a 2.ª
instância, isto passa a gate"* — mas **não diz o que conta como "2.ª instância"**.

| o que tem de estar escrito | porquê |
|---|---|
| **o gatilho** (a condição mensurável) | sem ele, ninguém sabe se o cluster entra |
| **o que o gatilho destrava** | a FASE 10 · DELIVERY? um registo novo? a RQ-23? |
| **o default enquanto não vem** | o single-player **continua** — e as decisões da camada de cluster **ficam adiadas** |

⇒ ⇒ **O gatilho é uma das decisões em aberto** ([`09-decisoes-abertas.md`](./09-decisoes-abertas.md) **D-5**).

---

## 7. O pipeline — a ordem que a escada impõe

```
  1 · indexar      (o build: 341 s, ~90% I/O de rede no G:)      ← o mais lento, e é derivado
  2 · embedding    (L1 — o provider bge-m3 1024-d; ~87% calculado, 0 gravado)
  3 · recuperação  (L4 — BM25 + grafo; o denso NÃO roda)
  4 · fusão        (L5 — RRF k=60, pesos 1.0/1.0/0.5)
  5 · grounding    (L7 — hoje devolve sempre UNGROUNDED)
  6 · resposta     (a superfície: HTTP · Telegram · Mini App · TUI)
  7 · cache        (a hit rate, por domínio)
  8 · observabilidade (o doctor, o attest, o watchdog)
```

⚠️ **A ordem não é preferida — é imposta** pela regra do bolo RAF: *"nunca ajustar uma camada
mais alta antes de esgotar a mais baixa"*. E o **3** está partido: o `recall_at_20` de **0,3810**
é um sintoma de **2** e **3**, não de 5.

⇒ **O cache (7) vem depois de 3 — e 3 só fecha quando 2 fechar.** ⚠️ **Um cache à frente de um
índice sem vetores cacheia a coisa errada.**
