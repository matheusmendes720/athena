# ADR-0039 — O caminho do produto: uma pipeline, um Turn válido

> **Status:** 🟡 **proposto** — decisões do dono em **2026-11-02** (grill da fase de requisitos) · **Data:** 2026-11-02 · **Decisor:** dono
> **Escopo:** o caminho que leva uma pergunta do Telegram ao acervo e **de volta** — e o registo
> que o torna auditável. ⚠️ Esta ADR **não** decide a exposição (é a
> [ADR-0035](./ADR-0035-a-postura-de-exposicao.md)) nem o provider (é a
> [ADR-0004](../../../docs/adr/ADR-0004-braco-denso-e-provider.md) D2).
> **Marca de evidência:** `✅ verificado` · `⚠️ crido, não provado` · `❌ falsificado` · `⛔ ausente`

---

## Contexto

O dono escolheu, em 2026-11-02, **o caminho do produto** como a primeira frente — a única que
**não precisa de nenhuma das 8 decisões** que ele adiou à fase de research de specs.

A inspecção de todo o código escrito (≈ **55 000 linhas**, 8 escopos) + sondas ao vivo
encontrou **4 gaps**, e **todos são defeitos**, não intenções:

| # | gap | a medição |
|---|---|---|
| **G1** | **o journal M1 nunca é escrito** | `TurnsJournal.append()` existe (`athena/src/athena/core/memory.py:59-64`) e tem **zero chamadores** — grep em `athena/src/` ⇒ **0** ⇒ `athena/memory/turns.jsonl` **nunca existiu** ⇒ **A-1 · A-2 · A-4 · A-5** são **estruturalmente insatisfazíveis** |
| **G2** | **dois groundings, uma palavra** | `answer.py:107` = **mecânico** (usado pelas 2 vias vivas) · `grounding.py` = **chunk-semântico**, **sem chamador de produção** |
| **G3** | **o `bot.py` dos docs não é o bot vivo** | o vivo é `telegram/src/telegram_channel/bot.py` → `importlib.import_module("athena.channel")` (`commands.py:141`) — **import tardio**, invisível a um `grep import` |
| **G4** | **o bot do Hefesto não corre** | o deploy arranca `--surface http` ⇒ `@HefestoX540bot` tem **12 comandos publicados** e **nenhum processo** |

E — ⚠️ **a discovery que reorganiza tudo**: o `turn.schema.json` e o `Turn` runtime
**discordam em 6 campos**.

| campo | schema | runtime | consequência |
|---|---|---|---|
| `ts` | string ISO-8601 | **float** | rejeitado |
| `degraded[]` | enum **SH-1..SH-4** | `motor`/`indice`/`bm25`/`dense`/`graph`/`llm`/`grounding` | rejeitado — e o `CONTRACT.md` §3 manda `degraded:["mcp"]`, que o schema **também** rejeita |
| `plan` | required `arms`,`k`,`weights`,`hops` | `Plan(reason="plano padrao")` | falta tudo |
| `subgraph` | required `notes_reached` | `edges_traversed=0` literal | falta |
| `candidates[]` | `rank_bm25`/`rank_dense`/`rank_graph` | o motor não expõe rank por braço | ⇒ **A-2 · A-4** |
| `grounding.verdict` | enum de **5** | o grounding mecânico devolve um **bool** | ⇒ **A-3** |

⚠️ E o `intake.py` é o único **órfão** do pacote (0 chamadores de produção **e** de teste), com
`parse()` a devolver `intent="unknown"` **sempre** e um `is_answerable()` que **bloqueia**
quando o intent é `unknown` ⇒ ligar o intake à pipeline, tal como está, faria o bot **calar-se
em 100% dos turnos**.

---

## Decisões

### D1 · **Uma pipeline só**

`intake → plan → retrieve → síntese → grounding → journal`, numa função partilhada. O Telegram
e o HTTP **adaptam o formato** (prosa vs envelope) — não repetem a orquestração.

> **Porquê:** as duas vias vivas são **duas cópias** (`channel.py:35-70` e `service.py:116-149`).
> Só a **síntese** foi partilhada (`answer.py`); o `intake`, o `journal` e o `grounding.judge`
> ficaram de fora ⇒ e é **assim** que nasceram o G2 e o G3. O próprio `answer.py` já carrega o
> aviso: *"a MESMA sintese (e o MESMO grounding) do Telegram"*.

### D2 · **O runtime sobe ao schema**

O `turn.schema.json` **é** o desenho do produto final — o intent de 7 valores, o `plan` com
`arms`/`k`/`weights`/`hops`, os tetos de semente (12) e de total (40), os ranks por braço, o
`verdict` de 5 valores, o `cost`. ⇒ **o código passa a produzir um Turn válido**, e não o
contrato a descer ao código.

⇒ **Fecha A-1, A-2 e A-4** — e A-5, quando o `plan` e o `subgraph` existirem.

### D3 · **A degradação tem 3 níveis**

| nível | onde | o que é |
|---|---|---|
| **componente** | `Turn.degraded` | *o que quebrou* — `motor`/`indice`/`bm25`/`dense`/`graph`/`llm`/`grounding` |
| **auto-cura** | `Turn.healing` (campo novo) | *o gatilho do reparo* — `SH-1`..`SH-4` (as 4 superfícies de auto-cura) |
| **serviço** | o **envelope** HTTP | *o que o cliente precisa de saber* — `mcp`, `llm` — **cross-app, não muda** |

⇒ ⚠️ **O `degraded` do schema é um erro de categoria**: punha o *gatilho do reparo* onde
devia estar o *sintoma*. ⇒ **uma excepção ao D2**: o enum do `degraded` muda e nasce o
`healing`. ⇒ **zero** mudança no `CONTRACT.md` ⇒ **zero** cambio cross-app.

### D4 · **A intenção classifica-se sem chamar modelo na maioria**

**Heurística local primeiro** (padrões: pergunta / listagem / comparação / "explora o grafo") ·
o modelo **só na dúvida** · `unknown` bloqueia **só** quando o sistema genuinamente não sabe.

⇒ **O intent passa a ter emprego real**: ele escolhe o **plano** (`explain_with_citations` ≠
`explore_graph` ⇒ braços e saltos diferentes). ⇒ E o `intake` sai de órfão.

⚠️ **O custo medido:** classificar (às vezes) + sintetizar (sempre) + **julgar** (D5) ⇒ **3**
chamadas no pior caso, **2** no comum.

### D5 · **O grounding: o mecânico é o piso, o semântico é o veredicto**

| nível | o que garante | quem decide se a resposta sai |
|---|---|---|
| **mecânico** (`answer.py:107`) | *nunca cito um trecho que não existe* | **sempre** — 0 custo |
| **semântico** (o juiz por chunk) | *nunca afirmo nada que um trecho não sustente* | **o portão** — e é o que **A-3** pede |

⇒ ⇒ **A-3 fecha literal** e o `product.md` §8 (*"nenhuma resposta é afirmada sem evidência"*)
deixa de ser uma promessa vazia. ⇒ E o `/why` passa a mostrar **os dois** níveis ⇒ **deixa de
haver dois "groundings" sem nome** (o G2).

### D6 · **O verdict declara o nível que o verificou**

O `grounding.verdict` sozinho **não basta**: `grounded` hoje (mecânico) e `grounded` amanhã
(semântico) seriam a **mesma palavra com dois significados** — e a mesma palavra com dois
significados é lixo em 30 dias.

⇒ O schema ganha **`grounding.level`** ∈ {`mechanical`, `semantic`}:
`mechanical` ⇒ os ids citados **existem** nos trechos (a citação EXISTE, mas nada garante
que sustente a frase) · `semantic` ⇒ um chunk **SUSTENTA** a frase.

⇒ O `/why` mostra os dois: *"grounded (mecânico)"* ⇒ e a **mesma** propriedade, mais tarde,
vira `semantic` ⇒ o **antes/depois é comparável**.

### D7 · **As citações são duas: a âncora e a evidência**

⚠️ **Medido 2026-11-02 — o schema proibia a prova que o ADR-0011 D2 exige.** O
`citations[]` era um array de **strings** e o schema tem `additionalProperties: false` ⇒
**um Turn que carregasse o `evidence_hash` era rejeitado** — e o `cite.py` já o produz
(`as_dict()`, :48-55), e o [ADR-0011](../../../docs/adr/ADR-0011-openwiki-padroes-nao-ferramenta.md)
D2 exige-o.

⇒ **`citations[]` fica** (as âncoras `caminho#secao`, o que o schema já declarava) e
**nasce `evidence[]`**: os objectos `{path, section, line, anchor, evidence_hash}` — que
**é exactamente** a forma do `data.evidence[]` do envelope (`evidence_of()`, `cite.py:75`).

⇒ ⇒ **o envelope passa a ser uma projecção do Turn**, não uma re-codificação ⇒ **zero**
mudança no `CONTRACT.md` ⇒ **zero** mudança cross-app. ⇒ e o `/why` mostra o hash — que
o Telegram **não tinha** (não há envelope lá).

---

## Alternativas rejeitadas

| opção | por que foi rejeitada |
|---|---|
| o **schema descer ao runtime** | apaga o desenho do produto — o Turn deixa de especificar o que um turno tem de ser |
| **dois Turn** (auditoria + operação) | duas verdades que divergem sem ninguém as reconciliar |
| **o `unknown` não bloquear** | contradiz o schema, e o `is_answerable()` já está escrito a bloquear |
| **um modelo por turno** (para o intent) | 2 chamadas sempre, quando a heurística cobre a maioria |
| **o intake só por heurística** | o `unknown` continua frequente ⇒ o bot cala-se em muitos turnos |
| **o semântico só medir** (não bloquear) | o A-3 pede **bloqueio**, não medição |
| **só o mecânico** | o `product.md` §8 promete o semântico ⇒ reformular o portão é uma **segunda** excepção |

---

## Consequências

**Gains**

- O bot **já responde** ⇒ o que falta não é a resposta: é a **auditabilidade** e a **promessa**.
- **4 dos 7 portões** fecham (A-1, A-2, A-4, A-5) e o **A-3** fecha com o D5.
- O `turns.jsonl` passa a existir ⇒ o `eval`, o `/why` e o `/stats` ganham **a mesma** fonte.
- **Uma** pipeline ⇒ o G2 e o G3 não voltam a nascer.

**Ruins**

- ⚠️ **3 chamadas de LLM por turno** no pior caso ⇒ custo e latência. ⚠️ e o `/stats` mede latência
  ⇒ o `/stats` passa a ser o instrumento que **vigia** essa decisão.
- ⚠️ **O juiz semântico é novo** (`grounding.py` está escrito mas fail-closed e órfão) ⇒ é o
  trabalho mais caro do marco.
- ⚠️ **O `turn.schema.json` muda** (o enum do `degraded` + o campo `healing`) ⇒ e com ele o
  `contracts/AGENTS.md` e os 5 testes dos contratos.
- ⚠️ **G4 não é REQUIREMENT — é defeito de deploy**: o `@HefestoX540bot` não responde hoje.
  A cura é **subir o `--surface bot`**, e é do **PMO** (operação), não deste produto.

---

## O que faria esta decisão ser revista

| gatilho | o que dispara | o que muda |
|---|---|---|
| o `eval` medir o recall com o Turn gravado | o antes/depois passa a ser comparável | D2 |
| a latência por turno passar do orçamento | o semântico passa a medir-only | D5 |
| a superfície HTTP ser abandonada | o envelope deixa de ter 2 níveis | D3 |
| o **`O-14`** fechar (o agente pode escrever?) | o `write` deixa de ser rascunho | D1 (o journal passa a gravar escrita) |

---

## Referências

- [`../requirements/01-corpus.md`](../requirements/01-corpus.md) §6 (os 4 gaps medidos) ·
  §4 (a onda 4)
- [`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md) — as 8
  decisões que esta ADR **não** toca
- [`../../contracts/turn.schema.json`](../../contracts/turn.schema.json) — o desenho do produto
- [`../../src/athena/core/memory.py`](../../src/athena/core/memory.py):59-64 — o `TurnsJournal`
  que ninguém chama
- [`../../src/athena/intake.py`](../../src/athena/intake.py):37-48 — o `is_answerable()` que
  bloqueia, e o `parse()` que nunca classifica
- [`../../src/athena/answer.py`](../../src/athena/answer.py):92 — o grounding **mecânico**
- [`../../src/athena/channel.py`](../../src/athena/channel.py):35-70 · [`../../src/athena/service.py`](../../src/athena/service.py):116-149 — as duas cópias
- [`../../../telegram/src/telegram_channel/commands.py`](../../../telegram/src/telegram_channel/commands.py):141
  — o **import tardio** que esconde a camada da Athena
