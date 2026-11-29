# AGENTS.md — `docs/specs/`

**Escopo:** as **8 specs** + **SPEC-09** (L0 qualidade) do pacote da Athena — o que o código **deve** fazer, escrito antes de o código existir. Onde a spec e o código **discordam**, a spec ganha.
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do escopo; este arquivo **não** as repete.
**Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`).
**Medido em:** 2026-11-02, PC `FLYTWIST` (working tree sujo, sem commit).
**Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente · ◐ parcial`

## OVERVIEW

| Spec | Assunto | Portão | Linhas | Critérios | Estado (índice) |
|---|---|---|---|---|---|
| [`SPEC-01-intake-and-intent.md`](./SPEC-01-intake-and-intent.md) | Intake: pergunta -> intenção, entidades, keyphrases | A-1 | 34 | 3 | ⛔ rascunho |
| [`SPEC-02-planner-and-memory.md`](./SPEC-02-planner-and-memory.md) | O planner é as 4 camadas de memória | A-5 | 38 | 5 | ⛔ rascunho |
| [`SPEC-03-retrieve.md`](./SPEC-03-retrieve.md) | A recuperação híbrida | A-2, A-4 | 51 | 4 | 🟡 casca ligada (braço denso pendente D-3) |
| [`SPEC-04-grounding.md`](./SPEC-04-grounding.md) | O gate de grounding por chunk | A-3 | 58 | 4 | 🟡 parcial (header, 2026-11-29) |
| [`SPEC-05-resolve-fuzzy.md`](./SPEC-05-resolve-fuzzy.md) | A resolução fuzzy das arestas quebradas | A-4 | 35 | 4 | ⛔ rascunho |
| [`SPEC-06-health-selfhealing.md`](./SPEC-06-health-selfhealing.md) | As 4 superfícies de auto-cura | A-6 | 38 | 4 | ⛔ rascunho |
| [`SPEC-07-telegram-surface.md`](./SPEC-07-telegram-surface.md) | A superfície do Telegram da Athena | A-1, A-7 | **452** | 6 | 🟡 em curso (header, 2026-11-29) |
| [`SPEC-08-ops.md`](./SPEC-08-ops.md) | Supervisão, saúde e runbook | A-6 | 36 | 4 | ⛔ rascunho |

**16 ficheiros · 2.049 linhas** (as 8 specs + [`00_INDEX.md`](./00_INDEX.md) + [`TEMPLATE.md`](./TEMPLATE.md) + este card + **[`SPEC-09-l0-qualidade/`](./SPEC-09-l0-qualidade/00_INDEX.md)** com 5 ficheiros, 1.099 linhas) — `git ls-files` + `wc -l`, 2026-11-29. ⚠️ Os headers reais: SPEC-04 🟡 parcial, SPEC-07 🟡 em curso, as outras 6 ⛔ rascunho (a coluna "índice" acima pode divergir do header).

- ✅ **34 critérios** de aceitação nas 8 specs; **4 marcados `[x]`**, todos na SPEC-03 (✅ 2026-10-26) ⇒ **30 por fechar**.
- ⛔ **0 dos 34 critérios tem id `REQ-AT-*`** ⇒ a **regra 4** do índice (*"o que está na spec e não está no PLAN não está requerido"*) é **inaplicável** (`00_INDEX.md:24`) — o próprio índice já o declara (`:26`).
- ✅ **21 perguntas** (`Q1..Q3`) em **7 das 8** specs; a SPEC-07 tem **0** — as perguntas dela estão em `## 9.` (decisões).
- ⚠️ **Só a SPEC-07 é estruturada** com `## N.` (9 seções) ⇒ as outras 7 estão **achatadas**; a SPEC-07 sozinha é **48%** da pasta (452 de 949 linhas).

## O FORMATO DA CASA

O bloco fixo de uma spec (`SPEC-01:1-34` como referência):

1. `# SPEC-0N-SLUG — Assunto` e o blockquote `Status` · `Escopo` · `Owner` · `Gate do produto` · `Atualizado`.
2. **`Entra:`** / **`Nao entra:`** — a fronteira, em uma linha cada.
3. Tabela `Artefato | Onde | Regra` — o artefato que a spec governa.
4. Os **critérios** como `- [ ]` (verificáveis: *"se não dá para provar, o critério está mal escrito"*, `00_INDEX.md:17-18`).
5. Tabela `Caso | Por que importa` e a tabela `# | Questao | Impacto se errar | Decisao de` (`Q1..Q3`).

- **Regra de ouro** (`00_INDEX.md:85`): *"a spec descreve o que o código **deve** fazer; o código segue a spec, e quando discordam, a spec ganha"*.
- **Regra 3**: mudou o contrato? muda a spec **no mesmo commit** (`00_INDEX.md:19`).
- **Regra 2**: o critério é verificável (`00_INDEX.md:17`).
- [`TEMPLATE.md`](./TEMPLATE.md) (43 linhas, 7 seções `## N.`) é o molde — **1 de 8** specs o segue; as outras 7 estão achatadas. ⚠️ **O TEMPLATE diz `Escopo: hefesto/`** (copiado do Hefesto, não corrigido — lido 2026-11-29).

## TOPOLOGIA (standalone, 2026-11-29)

Repo **standalone** desde a migração **ADR-0046** — ❌ "a separação não foi executada / um único `.git`" está **falsificado**. A spec é o contrato **do pacote Athena**; a pipeline `use case → REQ → spec → código → gate → prova` nasce aqui (ADR-0040, no cockpit). ⚠️ Os headers da SPEC-07 ainda linkam `../../telegram/` e `../../docs/adr/ADR-0012` — **cross-repo (cockpit)**, quebrados como links relativos aqui.

## ONDE A CADEIA QUEBRA

- ⛔ **A rastreabilidade spec -> REQ não existe** (0 ids) ⇒ **19 de 62** REQs estão sem spec (BASE-01..07 · EVAL-01..05 · SURF-08..11 · RERANK-01..03). A correção é **mecânica**: por o id em cada critério ([`../requirements/08-rastreabilidade.md`](../requirements/08-rastreabilidade.md) §3).
- ⛔ **A arbitragem dos portões está pendente** (D-3 em [`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md)) ⇒ o mesmo conjunto de ids `A-1..A-7` está definido **três vezes**; o **canônico** é [`../../product.md`](../../product.md) §8 (linhas 298-304) (`00_INDEX.md:28`).
- ⚠️ **A ordem de implementação do índice está errada** (`00_INDEX.md:52`): é a do `athena/product.md` §9, mas a **FASE 2 (EVAL, o harness)** tem de vir antes de tudo que promete qualidade e o **reranker (FASE 9) é a última e condicional** ⇒ não usar [`00_INDEX.md`](./00_INDEX.md) §"Ordem de implementação" (linhas 70-81) como plano.
- ⚠️ **Duas tabelas de mapeamento em conflito**: o índice diz que a SPEC-07 cobre `SURF-01..07` e o [`../PLAN-phases.md`](../PLAN-phases.md) §13 diz `SURF-01..11` ⇒ o número de REQs sem spec é **19 ou 15**, conforme a fonte.
- ⚠️ **O índice tem duas tabelas de estado** (`00_INDEX.md:43-50` com os REQs fechados por spec · `:61-68` com o estado da spec) ⇒ a coluna acima é a segunda; ⚠️ e elas **discordam nos portões**: `:46` dá à SPEC-04 `A-1, A-3` e `:49` dá à SPEC-07 `A-1, A-2, A-7`, enquanto `:64` e `:67` dão `A-3` e `A-1, A-7`.
- ✅ **A SPEC-03 é a única com prova** (4 `[x]`) e a única "casca ligada" — mas o **braço denso** continua pendente de D-3.
- ⛔ **A FASE 10 · DELIVERY não tem spec** (`00_INDEX.md:35`) ⇒ é o **primeiro** item da fase de specs research.

## ANTI-PATTERNS

- **Nunca** marcar um critério como fechado sem o **id `REQ-AT-*`** — e o que a regra 4 exige e o que hoje não existe.
- **Nunca** descrever o que o código **faz**: a spec descreve o que ele **deve** fazer.
- **Nunca** usar a ordem do índice como plano de implementação: ela está errada e diz isso.
- **Nunca** contar a SPEC-07 como "spec plana" (tem 9 seções) nem contar as perguntas `Q1..Q3` nela (não tem).
- **Nunca** dizer que a regra 4 está implementada: ela está **declarada e inaplicável**.
- **Nunca** editar [`00_INDEX.md`](./00_INDEX.md) para resolver um conflito de mapeamento: o conflito é do PLAN.

## ONDE TO LOOK

| Pergunta | Onde |
|---|---|
| O índice, as 4 regras e a regra de ouro | [`00_INDEX.md`](./00_INDEX.md) |
| O molde de uma spec | [`TEMPLATE.md`](./TEMPLATE.md) |
| O detalhe por requisito (62 ids, estado, prova) | [`../PLAN-phases.md`](../PLAN-phases.md) |
| As decisões que ao longo da spec | [`../adr/AGENTS.md`](../adr/AGENTS.md) |
| A correção da rastreabilidade | [`../requirements/08-rastreabilidade.md`](../requirements/08-rastreabilidade.md) §3 |
