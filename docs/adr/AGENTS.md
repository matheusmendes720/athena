# AGENTS.md — `docs/adr/`

**Escopo:** as **9 ADRs** do pacote da Athena — a casa de cada decisão que este pacote decide, pela ADR-0017 D2 (*"o ADR mora no pacote que o decide"*; a ADR-0017 vive no cockpit).
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do escopo; este arquivo **não** as repete.
**Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`, main).
**Medido em:** 2026-11-02, PC `FLYTWIST` (working tree sujo, sem commit) — as **8 ADRs** desta pasta · **2026-11-04** (as **9** ADRs, com a contagem de linhas re-medida).
**Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente · ◐ parcial`

## OVERVIEW

| ADR | O que decide | Linhas | Estado |
|---|---|---|---|
| [`ADR-0033-o-corpus-entra-como-camada-de-cluster.md`](./ADR-0033-o-corpus-entra-como-camada-de-cluster.md) | os turnos 20–33 entram no corpus como **camada de cluster** (D1..D4) | 150 | 🟡 proposto |
| [`ADR-0034-a-fase-10-delivery-e-a-disciplina-cross-scope.md`](./ADR-0034-a-fase-10-delivery-e-a-disciplina-cross-scope.md) | a **FASE 10 · DELIVERY** e a disciplina CI/CD·TDD·SRE cross-scope (D1..D4) | 128 | 🟡 proposto |
| [`ADR-0035-a-postura-de-exposicao.md`](./ADR-0035-a-postura-de-exposicao.md) | a postura de exposição: **duas rotas, duas políticas**; o enforcement é da ADR-0038 (D1..D3) | 127 | 🟡 proposto |
| [`ADR-0036-o-cluster-e-projetado-nao-construido.md`](./ADR-0036-o-cluster-e-projetado-nao-construido.md) | o cluster é **projetado, não construído**; 3 condições e um gatilho textual (D1..D4) | 121 | 🟡 proposto |
| [`ADR-0037-o-ciclo-completo-fora-do-tailnet.md`](./ADR-0037-o-ciclo-completo-fora-do-tailnet.md) | o ciclo completo tem **quatro** caminhos, não um; degradação explícita (D1..D4) | 145 | 🟡 proposto |
| [`ADR-0038-o-read-only-e-enforcement-do-gateway.md`](./ADR-0038-o-read-only-e-enforcement-do-gateway.md) | a enforcement vive **a frente** do MCP; read-only provado por gate negativo (D1..D5) | 166 | 🟡 proposto |
| [`ADR-0039-o-caminho-do-produto.md`](./ADR-0039-o-caminho-do-produto.md) | o caminho do produto: uma pipeline, um Turn válido (D1..D7) | 194 | 🟡 proposto |
| [`ADR-0041-o-portao-da-memoria-com-limite-declarado.md`](./ADR-0041-o-portao-da-memoria-com-limite-declarado.md) | duas provas, uma verdade; o journal é best-effort (D8 · D9 · D10) | 146 | 🟡 proposto — **emendada 2026-11-04** |
| [`ADR-0042-o-artefacto-com-a-forma-da-arvore.md`](./ADR-0042-o-artefacto-com-a-forma-da-arvore.md) | o artefacto com a forma da árvore: o cliente vive no pacote; o wheel leva o que o runtime lê (D1..D6) | 156 | 🟡 proposto — **implementado e medido 2026-11-04**, assinatura em aberto |

✅ **Todas as 9 estão 🟡 `proposto` e nenhuma está assinada** (medido 2026-11-04, campo `Status` do cabeçalho das 9) ⇒ nenhuma decisão deste pacote está **em vigor**.

✅ As 9 constam do índice canônico (`docs/adr/00_INDEX.md` no **cockpit**) — a ADR-0017 D6 obriga: *"todo ADR do repo, de qualquer pacote, aparece no índice canônico"*.

## O FORMATO DA CASA

- **Cabeçalho:** `Status` · `Escopo` · `Data` · `Decisor` · `Marca de evidência` · e o que a ADR **não** decide (a ADR-0039 remete a exposição para a ADR-0035 e o provider para a ADR-0004 D2).
- **Corpo:** `## Contexto` · `## Decisões` (uma seção `### Dn ·` por decisão) · `## Alternativas rejeitadas` (com a crítica, não só o nome).
- **Cada `Dn` é uma frase**; o *porque* vem logo abaixo.
- **ADR-0017 D3:** nenhum ADR existente é renumerado ⇒ os ids deste pacote nunca se mexem.
- **ADR-0017 D2:** o ADR **vive** no pacote que o decide ⇒ decisão da Athena fica aqui; o índice é onde se consulta.

## TOPOLOGIA (standalone, 2026-11-29)

Este repo é **standalone** desde a migração **ADR-0046** — ❌ "a separação não foi executada / um único `.git` HEAD ad2cd83" está **falsificado**. As 9 ADRs desta pasta são as decisões **do pacote Athena**; a pipeline `use case → REQ → spec → código → gate → prova` nasce aqui (ADR-0040) e o cluster não entra no caminho (ADR-0036 D1). O **índice canônico** e as ADRs transversais (0017/0040/0043/0044/0046/0047/0048/0049) vivem no **cockpit** `mobile-harness`, não aqui.
- **Próximo id livre: `ADR-0050`** (namespace partilhado com o cockpit; o índice canônico lista até `ADR-0049`, medido 2026-11-29). Esta pasta tem `0033..0039` + `0041` + `0042`. ⚠️ O card anterior dizia `0045` — **datado**.

## ONDE A CADEIA QUEBRA

- ⛔ **Nenhuma das 9 está assinada** ⇒ o pacote tem decisões propostas, nenhuma em vigor.
- ✅ **O gap G1 da ADR-0039 está fechado por código**: o ADR diz *"o journal M1 nunca é escrito"* e hoje `pipeline.run()` grava o turno (`pipeline.py:248`); `memory/turns.jsonl` existe (runtime, gitignored). ⇒ **é a ADR que precisa de atualização**, não o código.
- ⛔ **A ADR-0038 D4 está pendente de decisão de outro repo**: *"a casa do gateway é uma decisão do repo, não da Athena"* ⇒ a enforcement do read-only **não tem dono** neste pacote.
- ⚠️ **A ADR-0036 D3 está por fazer**: *"o gatilho tem de ser texto, e ainda não é"*.
- ⛔ **A assinatura da arbitragem dos portões é pendente** ([`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md) **D-3**) ⇒ por isso existem **dois bindings** de `A-1..A-7` (ver o card pai).

## ANTI-PATTERNS

- **Nunca** assinar uma ADR sozinho: `proposto` só vira decisão com o dono.
- **Nunca** renumerar um id (ADR-0017 D3) nem reusar um id: o próximo é **0050**.
- **Nunca** mover uma ADR para o `docs/adr/` do cockpit — a casa dela é este pacote (ADR-0017 D2).
- **Nunca** criar `docs/decisions/`: **não existe** e nunca foi a casa de nenhuma ADR.
- **Nunca** ler uma ADR 🟡 como decisão em vigor — **9 de 9** estão propostas.
- **Nunca** duplicar no índice uma decisão que já tem ADR aqui: o registro é único.

## ONDE AS DECISOES ESTAO

| Pergunta | Onde |
|---|---|
| A decisão é o seu porquê | as 9 ADRs desta pasta |
| O índice canônico (a consulta) | `docs/adr/00_INDEX.md` no **cockpit** `mobile-harness` |
| As decisões **abertas** (o que falta assinatura) | [`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md) |
| As ADRs transversais (0017/0040/0044/0046…) | `docs/adr/` no **cockpit** |
