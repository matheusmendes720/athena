# AGENTS.md — `athena/docs/adr/`

**Escopo:** as **9 ADRs** do pacote da Athena (V2.2) — a casa de cada decisão que este pacote decide, pela [ADR-0017 D2](../../../docs/adr/ADR-0017-um-registro-canonico-de-decisoes.md) (*"o ADR mora no pacote que o decide"*).
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do escopo; este arquivo **não** as repete.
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

✅ As 9 **já constam do índice canônico** [`../../../docs/adr/00_INDEX.md`](../../../docs/adr/00_INDEX.md) — a ADR-0017 D6 obriga: *"todo ADR do repo, de qualquer pacote, aparece no índice canônico"*.

## O FORMATO DA CASA

- **Cabeçalho:** `Status` · `Escopo` · `Data` · `Decisor` · `Marca de evidência` · e o que a ADR **não** decide (a ADR-0039 remete a exposição para a ADR-0035 e o provider para a ADR-0004 D2).
- **Corpo:** `## Contexto` · `## Decisões` (uma seção `### Dn ·` por decisão) · `## Alternativas rejeitadas` (com a crítica, não só o nome).
- **Cada `Dn` é uma frase**; o *porque* vem logo abaixo.
- **ADR-0017 D3:** nenhum ADR existente é renumerado ⇒ os ids deste pacote nunca se mexem.
- **ADR-0017 D2:** o ADR **vive** no pacote que o decide ⇒ decisão da Athena fica aqui; o índice é onde se consulta.

## TOPOLOGIA (decisão do dono, 2026-11-02)

- O canon da decisão (aplicações de nuvem distintas sobre um substrato compartilhado) está no card raiz [`../../../AGENTS.md`](../../../AGENTS.md) e na [ADR-0040](../../../docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md) (🟡 proposta) — **ambos fora deste pacote**.
- ❌ **Falsificado em 2026-11-02**: *"os clientes são escopos deste repo, não projetos separados"* — sobrevive em [`ADR-0034`](./ADR-0034-a-fase-10-delivery-e-a-disciplina-cross-scope.md) linha 54. A frase estava certa até essa data.
- ⚠️ **A separação não foi executada**: continua **um único `.git`**, `HEAD = ad2cd83` (medido 2026-11-02, `.git/refs/heads/main`).
- **Local a este pacote:** pela ADR-0040 (linha 380) a pipeline `use case -> REQ -> spec -> código -> gate -> prova` **nasce na Athena** e é promovida ao padrão dos três produtos; o cluster da Athena **não entra** no caminho (Q-9, ADR-0040 linha 416) — o que a [`ADR-0036`](./ADR-0036-o-cluster-e-projetado-nao-construido.md) D1 já antecipou.
- **Próximo id livre: `ADR-0045`** (os ids de 4 dígitos `0001..0044` já estão todos usados — `ADR-0043` e `ADR-0044` já existem no índice canônico; medido 2026-11-08 na listagem dos **51** arquivos ADR do repo). ⚠️ [`../../../docs/deep-dive/D7-canoe.md:82`](../../../docs/deep-dive/D7-canoe.md) (medido 2026-11-02 16:41) ainda diz que o próximo livre é `ADR-0041` — **já existe** (é a ADR-0041 desta pasta) ⇒ **está desatualizado**.

## ONDE A CADEIA QUEBRA

- ⛔ **Nenhuma das 9 está assinada** ⇒ o pacote tem decisões propostas, nenhuma em vigor.
- ✅ **O gap G1 da ADR-0039 está fechado por código**: o ADR diz *"o journal M1 nunca é escrito"* (linha 22) e hoje `pipeline.run()` grava o turno (`athena/src/athena/pipeline.py:184`, `athena/src/athena/pipeline.py:248`) ⇒ o journal tem **2 turnos** (medido 2026-11-02). ⇒ **é a ADR que precisa de atualização**, não o código.
- ⛔ **A ADR-0038 D4 está pendente de decisão de outro repo**: *"a casa do gateway é uma decisão do repo, não da Athena"* ⇒ a enforcement do read-only **não tem dono** neste pacote.
- ⚠️ **A ADR-0036 D3 está por fazer**: *"o gatilho tem de ser texto, e ainda não é"*.
- ⛔ **A assinatura da arbitragem dos portões é pendente** ([`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md) **D-3**) ⇒ por isso existem **dois bindings** de `A-1..A-7` (ver o card pai).

## ANTI-PATTERNS

- **Nunca** assinar uma ADR sozinho: `proposto` só vira decisão com o dono.
- **Nunca** renumerar um id (ADR-0017 D3) nem reusar um id: o próximo é **0045**.
- **Nunca** mover uma ADR para `docs/adr/` — a casa dela é este pacote (ADR-0017 D2).
- **Nunca** criar `athena/docs/decisions/`: **não existe** e nunca foi a casa de nenhuma ADR.
- **Nunca** ler uma ADR 🟡 como decisão em vigor — **9 de 9** estão propostas.
- **Nunca** duplicar no índice uma decisão que já tem ADR aqui: o registro é único.

## ONDE AS DECISOES ESTAO

| Pergunta | Onde |
|---|---|
| A decisão é o seu porquê | as 9 ADRs desta pasta |
| O índice canônico (a consulta) | [`../../../docs/adr/00_INDEX.md`](../../../docs/adr/00_INDEX.md) |
| As decisões **abertas** (o que falta assinatura) | [`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md) |
| As ADRs **da raiz** (o namespace do produto) | [`../../../docs/adr/`](../../../docs/adr/) |
