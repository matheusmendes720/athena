# AGENTS.md — `docs/`

**Escopo:** o **pipeline de planejamento por requisito** da Athena — 8 specs (+SPEC-09), 11 fases, 62 requisitos, 7 gates. Onde a cadeia `use case → REQ → spec → código → gate → prova` **se quebra**. **45** ficheiros versionados (git ls-files, 2026-11-29).
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do escopo; este arquivo **não** as repete.
**Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`).
**Medido em:** 2026-11-02, PC `FLYTWIST` (working tree sujo, sem commit) · **Reescrito:** 2026-11-02 (o card tinha 445 linhas).
**Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente · ◐ parcial`

## OVERVIEW

Esta pasta é a **única** do repo que guarda o caminho inteiro de um requisito até a prova: `athena/product.md` diz o *que*, [`PLAN-phases.md`](./PLAN-phases.md) diz o *quanto falta*, o código diz o *que roda*. O que mora aqui é a pergunta que os três não respondem: **onde o caminho quebra**.

| Fato | Valor | Medido em |
|---|---|---|
| REQs `REQ-AT-<FASE>-<NN>` na tabela do PLAN | **62** linhas · **62** ids únicos · ✅ **24** · ❌ **19** · ⛔ **13** · ◐ **5** · ⚠️ **1** ⇒ **24 com prova · 38 abertos** | 2026-11-08 (re-medido; [`scripts/count-requirements.py`](../../scripts/count-requirements.py) §2 — marcas duras 56 · fechadas 24) |
| Portões com **código** de gate | **3 de 7** (A-1 · A-2 · A-4) — `athena gate --json` ⇒ `ok: true`, **2 turnos** | 2026-11-04 (`PYTHONPATH=src python -m athena gate --json`, rc=0) |
| Critérios de aceitação nas 8 specs | **34** — **0** com `REQ-AT-*` ⇒ a regra 4 das specs é **inaplicável** | 2026-11-02 (contador §4; `[x]` contados por grep nas 8 specs) |
| REQs **sem** spec | **19** de 62 (BASE-01..07 · EVAL-01..05 · SURF-08..11 · RERANK-01..03) | 2026-11-02 (contador §3 — cobertos 43 · sem spec 19) |
| ADRs do pacote | **9** (`ADR-0033`..`ADR-0039` + `ADR-0041` + `ADR-0042`), todas 🟡 **proposto** | 2026-11-04 (`ls athena/docs/adr/`) |
| Itens do corpus de requisitos | **41** em **4 ondas** (16 · 9 · 11 · 5) | 2026-11-02 (contador §1; ids `RQ-01..RQ-41` em [`requirements/01-corpus.md`](./requirements/01-corpus.md)) |
| Próximo id de ADR livre | **0050** (namespace partilhado com o cockpit; o índice canônico lista até `ADR-0049`) | 2026-11-29 (índice canônico no cockpit) |

## TOPOLOGIA (standalone, 2026-11-29)

Repo **standalone** desde a migração **ADR-0046** — ❌ "a separação não foi executada / um único `.git` HEAD ad2cd83" está **falsificado**. A pipeline `use case → REQ → spec → código → gate → prova` **nasce na Athena e é promovida** ao padrão dos três produtos (ADR-0040, no cockpit); o cluster não entra no caminho. O canon da stack e as ADRs transversais vivem no **cockpit** `mobile-harness`.

## ONDE A CADEIA QUEBRA

- **O A-3 já não é falso-verde por stub**: ❌ "grounding devolve UNGROUNDED sempre, só o teste chama" **falsificado** (2026-11-29) — `grounding.judge` é lexical frase-a-frase (`THRESHOLD_ANSWER=0.5`), **3** importadores de produção; `pipeline._grounding` projeta o veredito. SPEC-04 🟡 parcial.
- **O A-6 já não é falso-verde**: ❌ "health.detect() levanta NotImplementedError" **falsificado** (2026-11-29) — `health.py` (**713**) tem detectores SH-1..4 + `repair_*` + `heal` reais; `test_health.py` tem **581** linhas.
- **O A-5 continua sem artefacto**: `athena/memory/policy.json` **não existe** (medido 2026-11-02, `ls athena/memory/` ⇒ `athena/memory/.gitkeep` + `athena/memory/turns.jsonl`).
- **O A-7 tem a rota e não tem o dado**: `/v1/status` devolve `{state, uptime_s, last_question, last_asked_at, degraded}` — sem `grounding_rate`, sem latência (medido 2026-11-02 em `athena/src/athena/service.py:143`).
- **O journal já é de produção**: `pipeline.run()` (usada por `athena/src/athena/service.py:126` e `athena/src/athena/channel.py:41`) cria o `TurnsJournal` (`athena/src/athena/pipeline.py:184`) e grava o turno (`athena/src/athena/pipeline.py:248`) ⇒ o gap **G1** da ADR-0039 está fechado por código; o journal tem **2 turnos** (20 701 bytes).
- **Divergência de cabeçalho no PLAN**: a linha da FASE 7 diz "3 de 11" (`PLAN-phases.md:79`) e o título da fase diz "5 de 11" (`PLAN-phases.md:233`).
- ⛔ **O backlog fora do escopo ainda publica "58 · 21 · 37"** (`docs/athena-backlog/00_INDEX.md:26` e `:34`); o PLAN já publica **62 · 23 · 39** (`PLAN-phases.md:86`).

## WHERE TO LOOK

| Pergunta | Onde |
|---|---|
| As **8 ADRs** do pacote e o registro das decisões | [`adr/AGENTS.md`](./adr/AGENTS.md) |
| As **8 specs**, os **34 critérios** e o template | [`specs/AGENTS.md`](./specs/AGENTS.md) |
| O **corpus** (41 itens, 4 ondas) e a rastreabilidade | [`requirements/AGENTS.md`](./requirements/AGENTS.md) |
| O detalhe requisito por requisito | [`PLAN-phases.md`](./PLAN-phases.md) |
| A espinha do escopo | [`00_INDEX.md`](./00_INDEX.md) |
| O gap entre o que o dono pediu e o que as specs cobrem | [`GAP-requirements.md`](./GAP-requirements.md) |
| As 7 camadas (L1..L7) contra o código | [`DESIGN-drilldown.md`](./DESIGN-drilldown.md) |
| A **peça de 12 secções** (o veredito · a pilha · a escada · as costuras · o que está quebrado · as decisões) | [`ARCHITECTURE.md`](./ARCHITECTURE.md) · o anexo [`ARCHITECTURE-anexo.md`](./ARCHITECTURE-anexo.md) |
| A ponte `athena/product.md` -> código | [`TECH.md`](./TECH.md) |
| A definição **canônica** dos 7 portões | [`../product.md`](../product.md) §8 (linhas 298-304) |

## CONVENTIONS

- **As regras herdadas (não repetidas aqui):** ver [`../AGENTS.md`](../AGENTS.md) — marca de evidência, data, segredo em runtime e conteúdo externo estão no card raiz; e aqui: **prosa em pt-BR, operação em EN por arquivo**, **o vault é a fonte e o índice é derivado**, e **número sempre com o comando que o reproduz**.
- **Toda contagem desta pasta é medida**: instrumento + data, no card que a usa. O contador canônico do repo é [`scripts/count-requirements.py`](../../scripts/count-requirements.py) — ele lê os registros canônicos e nunca os escreve.
- **O `PLAN-phases.md` já publica o total certo** ("62 · 23 · 39", `PLAN-phases.md:86`) ⇒ o "58 · 21 · 37" que resta é do backlog, fora do escopo.
- **Um REQ cuja prova é um artefacto de runtime que ninguém produz não está fechado** — e não é testável.
- **Há dois bindings de `A-1..A-7`**: o canônico é [`../product.md`](../product.md) §8 (linhas 298-304); [`00_INDEX.md`](./00_INDEX.md) §1 (linhas 51-59) reusa os mesmos 7 ids para 7 outros ⇒ "o gate X está fechado" só é frase válida com o binding escrito.

## ANTI-PATTERNS

- **Nunca** citar "58 requisitos" ou "21 com prova" — o medido é **62 · 24 · 38**.
- **Nunca** dizer "o gate A-3 passa" sem dizer **por que**: o grounding já é real (lexical, 2026-11-29), mas o critério A-3 (resposta sem chunk não sai) exige prova — SPEC-04 🟡 parcial.
- **Nunca** marcar um REQ como `✅` por causa de um arquivo que existe: `athena/src/athena/bot.py` (31 linhas) existe e `bot.run()` levanta `NotImplementedError` (linha 31).
- **Nunca** ler "a tabela de mapeamento" como a verdade — há **duas** neste escopo ([`specs/00_INDEX.md`](./specs/00_INDEX.md) e [`PLAN-phases.md`](./PLAN-phases.md) §13) e discordam no bloco `SURF`.
- **Nunca** tratar `athena/memory/turns.jsonl` como arquivo ausente — existe, mas é artefacto local git-ignored, com **2 turnos** e não um contrato.
- **Nunca** repetir aqui o bloco de topologia do card raiz: aponta para ele.

## COMMANDS

```bash
PYTHONPATH=src C:/Python314/python.exe -m athena gate --json   # rc=0 => "ok": true (A-1/A-2/A-4)
```
⚠️ O gate de docs (`bridge/scripts/docs-check.py`) e o contador (`scripts/count-requirements.py`) vivem no **cockpit** `mobile-harness`, não aqui.

