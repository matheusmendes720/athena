# ADR-0034 — A FASE 10 · DELIVERY, e a disciplina CI/CD·TDD·SRE é cross-scope

> **Status:** 🟡 **proposto** — decisão do dono em **2026-11-02** (por redigir) · **Data:** 2026-11-02 · **Decisor:** dono
> **Escopo:** onde vivem os requisitos de *entrega* da Athena, e o que é do repo e não do escopo ·
> ⚠️ Esta ADR **não** decide eixo de tag (é a [ADR-0018](../../../docs/adr/ADR-0018-as-tags-vertical-tipo-e-fase.md)).
> **Marca de evidência:** `✅ verificado` · `⚠️ crido, não provado` · `❌ falsificado` · `⛔ ausente`

---

## Contexto

Em 2026-11-02 o dono pediu, entre outras coisas: *"design da aplicabilidade prática para uso na
correria do dia a dia entre **site-reliability**, **forward deployment**, **constant increases**!
**CI/CD**, **TDD** … incluindo esses **REQs que não têm spec**, preciso disso tudo **rastreado e
metricificado**"*.

### O que existe — e o que não existe

| o que | estado medido 2026-11-02 | evidência |
|---|---|---|
| **TDD** | 🟡 **120 testes verdes** · `conftest.py` insere `src/` no `sys.path` · o `eval` **barra por omissão** desde 2026-11-01 | [`../AGENTS.md`](../AGENTS.md) · `athena/src/athena/__main__.py:148-155` |
| **CI** | ⛔ **zero** — `.github/` **não existe**; os dois gates que existem (`docs-check.py`, `doctor`) **rodam à mão** | — |
| **CD / supervisor** | ❌ **medido e quebrado** — a task S4U falha sem elevação (`Access is denied. 0x80070005`); o supervisor foi pelo *Startup folder* ⇒ **depois de um reboot sem ninguém logar, a superfície HTTP não volta** | `REQ-AT-OPS-05` |
| **SRE** | ⚠️ a cauda operacional existe **só** para o silo OpenClaw (em aposentadoria): `openclaw-attest.ps1` (SLOs, `exit ≠ 0` se viola), `openclaw-supervisor.ps1` (health + órfãos) | `bridge/scripts/` |
| **SLO do transporte** | ⛔ **RNF-3** (disponibilidade ≥ 95% em 24 h) e **RNF-4** (recuperação ≤ 60 s) — **não medidos** | [`../../../docs/SPEC-transport-data-plane.md`](../../../docs/SPEC-transport-data-plane.md) §5 |
| **rastreabilidade** | ❌ **19 de 62** REQs sem spec · **34** critérios sem id `REQ-AT` · **0 de 7** portões fecham | [`../requirements/08-rastreabilidade.md`](../requirements/08-rastreabilidade.md) |

⇒ **O pedido do dono é real e não está satisfeito.** E ⚠️ **o `PLAN-phases.md` já tem 10 fases
(FASE 0…FASE 9) — todas de *produto*.** A entrega não tem fase.

---

## Decisões

### D1 · A Athena ganha a **FASE 10 · DELIVERY**

Os requisitos de entrega da Athena entram numa **fase nova**, com a família de ids
`REQ-AT-DEL-<NN>` — **sem renomear nenhum id existente**.

⚠️ **A regra do repo:** os ids de fase são **do dono** e **nunca** são renomeados
([`../../../docs/REPORT-tags-e-nomenclatura.md`](../../../docs/REPORT-tags-e-nomenclatura.md) §9)
⇒ **a FASE 10 é acrescentada, não substitui**.

### D2 · A disciplina **CI/CD·TDD·SRE é cross-scope**

⚠️ **O que é da Athena e o que é do repo é a linha que este marco tem de traçar.**

| o que | onde vai | porquê |
|---|---|---|
| o **gate de qualidade da Athena** (o `eval` que barra, a suíte, o `doctor`, o `docs-check` do escopo) | **FASE 10 · DELIVERY** da Athena | é a **definição de pronto** *deste* produto |
| a **política** de CI/CD·TDD·SRE (o que tem de correr, em que gatilho, com que exemptions) | **cross-scope** — registo transversal + ADR | é a mesma política para a Athena, o Hefesto, o Telegram e o `bridge` — e **4 registos são 4 verdades** |
| o **SLO e a cauda operacional** | **cross-scope**, com a **medição** na FASE 10 da Athena | a política é do repo; o número é do produto |

⇒ **A regra da casa que isto aplica:** *os clientes são escopos deste repo, não projetos
separados* — e a política de entrega também é.

### D3 · Nenhum id existente é renomeado, e a regra anti-contaminação fica intacta

⚠️ **O risco óbvio** de criar uma FASE de *entrega* dentro da Athena é ela virar um registo
paralelo — e *"dois registos são duas verdades"* (a [ADR-0025](../../../pmo/docs/adr/ADR-0025-a-iteracao-do-backlog.md) D2).

⇒ **D3 é a salvaguarda:** a FASE 10 guarda **só** o que é *especificamente* da Athena. O que é
do repo **não** é copiado para lá — é **referenciado**.

### D4 · A **cadeia de rastreabilidade** é o que a FASE 10 entrega

A FASE 10 não é uma lista de tarefas de infraestrutura: é o que **fecha a cadeia**
`corpus → REQ → spec → portão → prova`, que hoje está partida nas duas pontas
([`../requirements/08-rastreabilidade.md`](../requirements/08-rastreabilidade.md) §1).

⚠️ **E o que ela NÃO é:** uma fase que se abre antes de a cadeia fechar. A regra do bolo RAF
aplica-se também às fases: **a FASE 10 começa pelo que é barato** — os **34** ids nos
critérios (mecânico) e os **19** REQs sem spec (que são **1** spec nova + **1** correcção +
**1** excepção + **3** adiadas).

---

## Alternativas rejeitadas

| opção | por que foi rejeitada |
|---|---|
| **meter a entrega nas fases existentes** | FASE 0…9 são de *produto*; a entrega é transversal e não fecha nenhum portão de produto |
| **um `PLAN` de entrega só na Athena** | a política de CI/CD é do repo; 4 cópias são 4 verdades |
| **renomear as fases para incluir a entrega** | os ids de fase são do dono e **nunca** são renomeados |
| **abrir a FASE 10 já, com tudo por fazer** | a regra do bolo: nada se abre antes de a camada mais baixa fechar |

---

## Consequências

**Gains**

- O pedido de CI/CD/TDD/SRE **deixa de ser um pedido** e passa a ser **REQ-AT-DEL-\<NN\>** —
  rastreado, com a fase e o portão.
- Os **34** critérios ganham id, e a cadeia `spec → REQ` **passa a ser aplicável** — hoje não é.
- A política de entrega fica **num** lugar, e o que é do produto fica **no** produto.

**Ruins**

- ⚠️ **A FASE 10 é um registo novo** — e o risco é duplicar o `logs/` (fora do git) em vez do
  `scripts/` (versionado). ⇒ o contador **tem** de ser versionado (a [ADR-0025](../../../pmo/docs/adr/ADR-0025-a-iteracao-do-backlog.md) D3).
- ⚠️ **"Cross-scope" é uma palavra que esconde um dono.** Quem mantém a política de CI/CD?
  ⇒ o default provisório: **o PMO agenda, o repo decide** — e a assinatura está pendente.

---

## O que faria esta decisão ser revista

| gatilho | o que dispara | o que muda |
|---|---|---|
| o `.github/` existir | o CI deixa de ser um REQ e passa a ser um facto | D1 |
| o **supervisor** deixar de falhar no boot (`REQ-AT-OPS-05`) | o CD sai da FASE 10 | D1 |
| a política de CI passar a ter **outro** dono | o registo transversal muda de casa | D2 |

---

## Referências

- [`../requirements/08-rastreabilidade.md`](../requirements/08-rastreabilidade.md) — a cadeia e
  as 4 lacunas medidas
- [`../requirements/02-design-system-e-camadas.md`](../requirements/02-design-system-e-camadas.md)
  §4 — a disciplina de engenharia
- [`../PLAN-phases.md`](../PLAN-phases.md) §1 (a convenção de id) · §2 (as 10 fases) · §13.1 (os portões)
- [`../../../docs/SPEC-transport-data-plane.md`](../../../docs/SPEC-transport-data-plane.md) §5
  (RNF-3 · RNF-4) · §6 (a matriz de aceitação)
- [`../../../pmo/docs/adr/ADR-0025-a-iteracao-do-backlog.md`](../../../pmo/docs/adr/ADR-0025-a-iteracao-do-backlog.md)
  D2 · D3 — o contador lê e nunca escreve; e é versionado
