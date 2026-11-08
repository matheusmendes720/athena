# 00_INDEX — a espinha da Athena

> **Escopo:** `athena/` · **Produto:** [`../product.md`](../product.md)
> **Medido em:** 2026-10-31, PC `FLYTWIST` — suíte **120 passed / 0 failed** · `doctor` ok=true exit 0
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`PLAN-phases.md`](./PLAN-phases.md) (o detalhe por REQ) ·
> [`TECH.md`](./TECH.md) (a técnica-ponte) · [`DESIGN-drilldown.md`](./DESIGN-drilldown.md) ·
> [`GAP-requirements.md`](./GAP-requirements.md) (o gap contra os requisitos dos chats) ·
> [`../../docs/REPORT-decisoes-e-perguntas-abertas.md`](../../docs/REPORT-decisoes-e-perguntas-abertas.md)

---

## 0. Como usar esta espinha

Este arquivo **não** é uma segunda fonte de verdade: é a **espinha dorsal** que amarra as que já
existem, na ordem que o dono pediu — *use case → reqs → specs → gap → ADR*.

```
   use case          o que o dono pergunta no Telegram
        ↓
   REQ               o requisito que precisa ser verdade   (62 na Athena)
        ↓
   SPEC              a spec que descreve o que DEVE acontecer (8 na Athena)
        ↓
   ADR               a decisão que já fecha a dúvida        (7 na Athena)
        ↓
   código            o arquivo que implementa
        ↓
   prova             o comando que mostra que roda
```

**A regra antifragil:** *nenhuma linha existe sem uma prova que a produza.* Uma linha sem prova
é hipótese, e hipótese **não entra na contagem**. O §9 é o comando que re-conta tudo.

> ⚠️ **Onde o tracking da Athena mora hoje — e por que isso é um defeito.** O `PLAN-phases.md`
> diz, no cabeçalho: *"O estado vivo e a ordem de execução são
> [`../../docs/athena-backlog/02-checklist.md`](../../docs/athena-backlog/02-checklist.md) — não
> aqui."* Ou seja: **o estado vivo de um escopo do repo mora fora do escopo.** Isso é a
> inconsistência que a espinha começa a corrigir — a Athena é um universo, e o tracking dela
> deveria estar **dentro** de `athena/docs/`.

---

## 1. O produto e o portão

> Bot Telegram que responde perguntas sobre o vault Obsidian com **retrieval híbrido**
> (BM25 + denso + grafo de wikilinks, fundidos por RRF), **memória estruturada** reescrita a
> cada turno, **resolução fuzzy** das arestas quebradas do grafo e **auto-cura** das quatro
> superfícies que podem cair.

| gate | o que ele segura | quem fecha |
|---|---|---|
| **A-1** | intake + intent | PLAN |
| **A-2** | o motor contra o próprio contrato | MOTOR |
| **A-3** | o harness que mede | EVAL |
| **A-4** | as 4 camadas de memória | MEM |
| **A-5** | **grounding por chunk** — a citação sustenta a resposta? | GND |
| **A-6** | resolução fuzzy das arestas | RES |
| **A-7** | auto-cura e supervisão | OPS |

---

## 2. A cadeia: as 11 fases

Contagem **medida por script** em 2026-10-31 (`python logs/count-reqs.py`):

| fase | REQs | estado no plano | o que fecha |
|---|---|---|---|
| **BASE** o que já existe | 10 | ✅ 6 de 10 | o motor promovido do `vault-search-design` |
| **MOTOR** o motor contra o próprio contrato | 8 | ✅ 2 de 8 | o `retrieve` casa com o contrato |
| **EVAL** o harness que mede | 5 | ✅ 2 de 5 | as métricas de recall |
| **PLAN** intake, intent, plano | 6 | ✅ 1 de 6 | a pergunta vira consulta |
| **MEM** as 4 camadas e o laço | 5 | ✅ 2 de 5 | a memória reescrita por turno |
| **GND** grounding por chunk | 5 | ⛔ **0 de 5** | **a resposta sem fonte é impedida** |
| **RES** resolução fuzzy | 4 | ✅ 2 de 4 | as arestas quebradas |
| **SURF** o caminho real | 11 | ✅ **5 de 11** (medido 2026-11-01; o cabeçalho da FASE 7 dizia "3 de 7") | do Telegram ao `retrieve` |
| **OPS** auto-cura e supervisão | 5 | ✅ 3 de 5 | um serviço cai ⇒ o bot diz que caiu |
| **RERANK** condicional | 3 | ⛔ 0 de 3 | o re-rank adaptativo |
| **DELIVERY** o gate e a cadeia | 0 | ⛔ **a definir** — a fase existe desde **2026-11-02** | a cadeia `corpus → REQ → spec → portão → prova` |
| **total** | **62** | ✅ 23 · ❌ 20 · ⛔ 13 · ◐ 5 · ⚠️ 1 | **62** marcas em **62** linhas (medido 2026-11-01) |

> ⚠️ **Duas discrepâncias de contagem, medidas:**
>
> | onde | o que diz | o que a tabela tem |
> |---|---|---|
> | FASE 7 SURF (cabeçalho) | *"✅ 3 de 7"* | **11** REQ-IDs `REQ-AT-SURF-01`..`11` |
> | §14 (cabeçalho) | *"As perguntas abertas (**24** das 8 specs)"* | a tabela tem **12** linhas (`OQ-1`..`OQ-12`) |
>
> E **nenhuma** linha de REQ está **sem marca** (medido 2026-11-01): as **62** linhas têm marca, mas **6** só têm `◐` (5) ou `⚠️` (1) — e o contador (`logs/count-reqs.py`) **só conta as 3 marcas duras**, o que produz o "58 marcas" e o "✅ 24" (um ✅ que está fora da tabela). ⇒ **o número estava certo e o reprodutor media a coisa errada**: o contador versionado é a [ADR-0025](../../pmo/docs/adr/ADR-0025-a-iteracao-do-backlog.md) D3 (`scripts/count-backlog.py`), ainda por escrever.

---

## 3. Quanto falta para usar cada feat no Telegram

> **A resposta curta:** o bot **sobe e responde** (medido 31/10: `@athenas8bot` em long-polling,
> menu real com **7** comandos). Mas ele responde **sem grounding** e com **38% de recall** —
> e o gate de qualidade **sai 0**.

| feat | o dono já pode usar? | o que falta | prova do que falta |
|---|---|---|---|
| **o bot responde** | ✅ **sim** | — | `getMyCommands` ⇒ 7 (31/10) |
| **`/ask` com citação** | ⚠️ **sim, mas degradado** | o **braço denso nunca rodou** | `degraded: dense` no `eval measure` |
| **a citação sustenta a resposta** | ❌ | a fase **GND está 0 de 5** | `PLAN-phases.md` FASE 5 |
| **resposta sem fonte é impedida** | ❌ | o gate de grounding **não existe** | violação do critério 2 do portão |
| **`/stats`** | ✅ sim | — | `athena/src/athena/channel.py:144` |
| **`/write` propõe rascunho** | ✅ sim | — | grava só em `_athena/inbox/`, após `/approve` |
| **`/why`** | ❌ | o grafo v2 não está ligado | `SPEC-07` (v2 do grafo) |
| **`/notes`** | ❌ | **comando fantasma**: está na spec e no stub, não existe no registro nem no handler | `SPEC-12:232` |
| **`/forget`** | ❌ | **comando fantasma** | `SPEC-12:233` |
| **filtro de escopo (subpasta)** | ❌ | `filters=[sem filtro]` na avaliação — mas o **dado está lá**: 1007/1321 notas com `frontmatter` | `eval measure` + `notes.frontmatter` no índice |
| **filtro estrutural (ATR-0007)** | ❌ | **0 menções** nas specs — e **0** re-index necessário | [ADR-0007](../../docs/adr/ADR-0007-filtro-de-aplicabilidade-frontmatter.md) |
| **re-rank adaptativo com o sinal do dono** | ✅ **o laço está fechado** (medido 2026-11-02) | ⚠️ só falta **ele ter corrido**: `athena/config/feedback-features.json` **não existe** ⇒ nenhum 👎/🧩 foi apertado | o botão (`channel.py:113-114`) → `athena.channel:feedback` (`:195`) → `fb_mod.record()` + `write_features()` (`:210-211`) → `athena/src/athena/retrieve.py:229` `apply_penalty` ⇒ **o `retrieve` pesa** — ⚠️ o card anterior dizia o contrário |
| **auto-cura quando um serviço cai** | 🟡 | SH-2 existe como invariante, o watchdog é outro escopo | `knowledge/docs/ARCHITECTURE.md` §L3 |
| **o "reasoning tutor"** | ❌ | **0 ocorrências** no código da Athena | o termo existe só no ADR-0010 (camada de raciocínio, do lado do Hefesto) |
| **visualizador de grafo no Mini App** | ❌ | não existe | `chat-telegram orchestration_.txt:1049` |

### 3.1 O falso-verde — o defeito mais caro da Athena

```
C:/Python314/python.exe -m athena eval measure
```
```
recall_at_20  0.3810   (alvo >= 0.80)
mrr           0.2857   (alvo >= 0.65)
hit_rate_at_20 0.3810  (alvo >= 0.95)
bracos: bm25, graph   degraded: dense   filters=[sem filtro]
exit 0
```

> **O gate vermelho que não barra — RESOLVIDO em 2026-11-01.** Era isto: o `eval` media, o resultado
> reprovava os alvos, e o **exit status era 0**. Um gate que reprova e sai 0 é pior que um
> gate ausente: dá confiança falsa ao CI e ao dono.
>
> ✅ **Agora `athena eval measure` barra por omissão** (`rc=1`; `--no-gate` para o modo «só
> mostra»). O mecanismo **existia** — a flag `--gate` estava lá e nunca foi o default. ⇒ a
> barreira **não era de engenharia**: era uma omissão de uma linha.

### 3.2 A contradição do braço denso — a camada mais baixa do bolo

```
C:/Python314/python.exe -c "import sqlite3;c=sqlite3.connect('file:athena/retrieval/index.sqlite?mode=ro',uri=True);print(c.execute('select count(*) from vec_chunk').fetchone())"
# sqlite3.OperationalError: no such module: vec0
```

| fato | medida |
|---|---|
| `sqlite-vec` instalado | 0.1.9 |
| `vec_chunk_chunks` | **0** |
| `vec_chunk_rowids` | **0** |
| `embed_hash == content_hash` | **1786 de 13 509** chunks ⇒ **~87% têm** embedding calculado, e **nenhum** foi gravado |
| `vec_chunk_chunks` / `vec_chunk_rowids` | **0** / **0** |
| índice | 112 082 944 b (106,9 MiB) · 1321 notas · 13 509 chunks · 6231 edges |
| tabela `meta` | **VAZIA** (0 linhas) — o índice não registra `embed_model` nem `embed_dim` |
| colunas de `edges` | `['src_id', 'dst_raw', 'dst_id', 'dst_norm']` — **sem `edge_type`** |
| arestas não resolvidas | **2239 de 6231** = **35,9%** de arestas mortas |
| notas com `frontmatter` | **1007 de 1321** (76,2%) |
| notas com `fm_keys` | **1321 de 1321** (100%) |
| chunks marcados `is_frontmatter` | **613** |
| `EMBED_MODEL` no código | `"embo-01"` (MiniMax, **1536** dims) |
| [ADR-0004](../../docs/adr/ADR-0004-braco-denso-e-provider.md) | provider **local** `bge-m3` (**1024** dims) |

> **A correção que importa.** A leitura "o índice foi construído sem embedding" está **errada**:
> ~87% dos chunks **têm** embedding calculado. O que houve é que **os vetores foram calculados e
> nunca persistidos** — porque o `vec0` não carrega (`no such module: vec0`). Isso é **pior** que
> "não calculado": é trabalho jogado fora, e um índice que **parece** ter braço denso.
>
> **E o `edge_type` que não existe** é a segunda ferida: sem tipo de aresta, o RRF **não pode
> pesar** a vizinhança — e o "índice estruturado no dataview" que o dono pediu no chat
> (`chat-telegram orchestration_.txt:917`) **não tem onde ser gravado**.
>
> **E o ATR-0007 é o gap mais barato da Athena:** o frontmatter **está indexado**. O que falta é
> a spec e o `WHERE` — **não** um re-index (que custa 341 s).

> **Por que isto é a primeira coisa a resolver.** O `recall_at_20` de 0,3810 é um sintoma; a
> causa está **uma camada abaixo**: sem braço denso, o RRF funde só duas fontes, e o grafo
> responde com 35,9% de arestas mortas. **A regra do bolo RAF vale aqui:** provider (camada 1)
> antes de re-rank (camada 5). E o [ADR-0004](../../docs/adr/ADR-0004-braco-denso-e-provider.md)
> já diz a ordem certa: **o eval precede o provider** — o que também significa que **D-3 é a
> decisão que mais destrava**.

---

## 4. As perguntas do dono (OQ-1..OQ-12) e onde cada uma foi parar

| # | pergunta | quem decide | estado |
|---|---|---|---|
| **OQ-1** | o **re-embed** dos 13 509 chunks (D-3 já respondida: `bge-m3` 1024-d) | dono | ⚠️ **decidido, não executado** — e o código está em 1536-d |
| **OQ-2** | a Athena **escreve** no vault? (D-2 / O-14) | dono | ✅ **não no v0** — `/write` propõe rascunho |
| **OQ-3** | limiar de aceitação da resolução trigram | sistema | ⛔ |
| **OQ-4** | o **modelo avaliador** do grounding (LLM ou heurística?) | dono | ⛔ — e o `grounding.py` já está escrito **fail-closed** esperando isso |
| **OQ-5** | `grounding_rate` alvo | dono | ⚠️ o DocuSearch dá 89,6% como referência de indústria; **não medido neste corpus** |
| **OQ-6** | onde fica o `turn_id`? (`^t-[0-9]{6}$` ⇒ 1.000.000 de turnos) | sistema | ⛔ |
| **OQ-7** | o que `hub_capped` faz quando o grafo **não** adiciona nada? | sistema | ⛔ |
| **OQ-8** | a porta da app: 27210 ou outra | dono | ✅ **resolvida de fato** — a rota `/athena` → **27210** está instalada e provada do celular |
| **OQ-9** | 1 bot × 2 namespaces ou 2 bots? | dono | ✅ **RESOLVIDA em 30/10** — [ADR-0012](../../docs/adr/ADR-0012-um-bot-por-subprojeto.md); os 2 bots estão no ar (31/10) |
| **OQ-10** | o golden set: quem anota as 30 respostas esperadas? | dono | ⛔ |
| **OQ-11** | o `index.sqlite` é re-embutido in-place ou ao lado? | sistema | ⛔ (o antigo é gitignored; o build frio são 341 s) |
| **OQ-12** | a degradação SH-2 desliga o denso — mas o denso **nunca esteve ligado** | sistema | ⛔ |

> **OQ-9 e OQ-8 mostram o padrão:** as duas perguntas "resolvidas" continuam listadas como
> abertas em outros documentos (§14, `REGISTRY.md` O-2/O-3). É o mesmo drift do §5 do
> [REPORT](../../docs/REPORT-decisoes-e-perguntas-abertas.md): **decisão respondida, doc
> desatualizado**.

---

## 5. Do ponto atual ao cenário ideal

```
   HOJE (31/10)                 PRÓXIMO (W3)                  IDEAL (W4 → W9)
   ─────────────                ────────────                  ───────────────
   o bot responde       ──▶     o braço denso     ──▶         toda resposta
   mas degradado               roda (provider             tem citação que a
   recall 0,3810               local + re-embed)          sustenta, ou não
   e sem grounding                                     sai — o portão é
   gate vermelho sai 0                               Atomicidade real
```

| onda | o que ela entrega | onde está hoje |
|---|---|---|
| **W2** | promover o motor para dentro do repo | ✅ BASE |
| **W3** | o motor contra o próprio contrato | 🟡 MOTOR |
| **W4** | gate de grounding + fuzzy | ⛔ GND · 🟡 RES |
| **W5** | memo por turno + re-ranking | 🟡 MEM · ⛔ RERANK |
| **W6** | a superfície | 🟡 SURF |
| **W7** | auto-cura | 🟡 OPS |

---

## 6. As 3 próximas ações — **praticidade primeiro, usável enquanto developing**

| # | ação | por quê primeiro | como se prova |
|---|---|---|---|
| **1** | ~~**O `eval` vira barreira**~~ ✅ **feito em 2026-11-01** — `exit ≠ 0` quando uma métrica fica abaixo do alvo | ⚠️ **meio feito**: o gate **barra** (`rc=1`), mas o número **ainda não sai no `doctor`** — o `doctor` não pode correr o harness sem abrir o índice de 106,9 MiB | `athena eval measure` ⇒ **rc=1** com `recall_at_20` 0,3810 |
| **2** | **O provider local e o re-embed** ([ADR-0004](../../docs/adr/ADR-0004-braco-denso-e-provider.md)): `bge-m3` 1024-d, store numpy in-RAM, `embed_hash ≠ content_hash` | sem braço denso o RRF funde **duas** fontes em vez de três; é a causa do recall | `vec_chunk_chunks > 0` e `degraded: dense` **ausente** no `eval measure` |
| **3** | **O gate de grounding fecha** (FASE 5 GND, 0 de 5): resposta sem chunk que a sustente **não sai** | é o **critério 2** do portão do produto: *"nenhuma resposta é afirmada sem evidência"* | derruba o MCP e o bot responde **degradado**, nunca afirmativo |

> **E o "reasoning tutor"?** Ele **não existe** — 0 ocorrências no código da Athena. O termo
> existe no [ADR-0010](../../docs/adr/ADR-0010-camada-de-raciocinio.md) como *camada de
> raciocínio*, que é do lado do **Hefesto** (sessões stateful dos harnesses). **Não são a mesma
> coisa**, e essa confusão é a que o dono precisa ver antes de decidir D-20..D-27.

---

## 7. Os documentos deste escopo

| documento | o que ele é |
|---|---|
| [`requirements/`](./requirements/00_INDEX.md) | **o pacote de requisitos** (medido 2026-11-02) — o **corpus** do que o dono pediu · a cadeia de rastreabilidade com a métrica · a folha de assinatura · o dossiê da exposição |
| [`PLAN-phases.md`](./PLAN-phases.md) | **o detalhe por REQ** — 62 REQs, com fase, prova e portão |
| [`TECH.md`](./TECH.md) | a técnica-ponte: o grafo do turno, os contratos por nó, a ordem de ataque |
| [`DESIGN-drilldown.md`](./DESIGN-drilldown.md) | o desenho de 7 camadas |
| [`specs/00_INDEX.md`](./specs/00_INDEX.md) | as **8 specs**, com o gate que cada uma fecha |
| [`GAP-requirements.md`](./GAP-requirements.md) | **o gap** entre os requisitos dos chats e as specs |
| [`retrieval/DESIGN.md`](../retrieval/DESIGN.md) | o contrato do motor promovido |
| [`../../docs/adr/`](../../docs/adr/00_INDEX.md) | as decisões do repo (7 tocam a Athena) |
| [`../../docs/DESIGN-ATHENA.html`](../../docs/DESIGN-ATHENA.html) | a anatomia visual — do Telegram ao vault |
| ⚠️ [`../../docs/athena-backlog/`](../../docs/athena-backlog/) | o tracking **fora do escopo** — a inconsistência a corrigir |

---

## 8. Como recontar

```powershell
# 1. REQ-IDs e marcas por fase (a fonte das contagens desta espinha)
C:/Python314/python.exe logs/count-reqs.py
```
```
=== ATHENA: 62 REQ ids unicos (athena/docs/PLAN-phases.md) ===
  BASE     10
  EVAL     5
  GND      5
  MEM      5
  MOTOR    8
  OPS      5
  PLAN     6
  RERANK   3
  RES      4
  SURF     11
  linhas de tabela com REQ: 62
  marcas: {'✅': 24, '❌': 20, '⛔': 14}
```

```powershell
# 2. o gate de qualidade — e o falso-verde
cd athena; C:/Python314/python.exe -m athena eval measure
# recall_at_20 0.3810 (alvo >= 0.80) · exit 0   <-- o gate que não barra
```

```powershell
# 3. o gate determinístico de docs (links e citações arquivo:linha)
C:/Python314/python.exe bridge/scripts/docs-check.py athena/docs/00_INDEX.md
# [OK   ] ...\athena\docs\00_INDEX.md
```

> **Nenhuma contagem nesta espinha é escrita à mão.** Se um número mudar, o número muda aqui
> **e** no comando que o produz — no mesmo commit.
