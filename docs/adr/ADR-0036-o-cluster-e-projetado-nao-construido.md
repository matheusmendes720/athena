# ADR-0036 — O cluster é projetado, não construído, com gatilho escrito

> **Status:** 🟡 **proposto** — decisão do dono em **2026-11-02** (por redigir) · **Data:** 2026-11-02 · **Decisor:** dono
> ⚠️ **O texto do gatilho falta** — é a pendência D-5 de
> [`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md).
> **Escopo:** o caminho para N instâncias, e o que o desenho de hoje tem de já satisfazer.
> **Marca de evidência:** `✅ verificado` · `⚠️ crido, não provado` · `❌ falsificado` · `⛔ ausente`

---

## Contexto

O dono, 2026-11-02: *"minha aspiração ainda é fazer um **cluster entre instâncias** para que os
processos **algoritmicos de estudo, pesquisa e aprendizado** sejam **cloud-native** 110% … mas por
enquanto vamos hospedar as notas no PC mesmo, servindo dados para pesquisa estruturada de ai
agents"*.

⚠️ **E a assinatura de 2026-11-02 foi:** o cluster é **projetado**, **não** construído — e o
desenho de hoje **não pode fechar a porta**.

---

## Decisões

### D1 · O cluster **não** se constrói agora

⇒ A Athena é **single-player, self-hosted**, e continua a ser. ⇒ a camada de cluster da onda 2 do
corpus (a [ADR-0033](./ADR-0033-o-corpus-entra-como-camada-de-cluster.md) D2) é **agenda de
research**, e não trabalho.

### D2 · As 3 condições que o desenho de hoje **já** satisfaz

⚠️ **Estas três são a razão pela qual a decisão é barata** — e elas **não precisam de trabalho
hoje**:

| condição | como está satisfeita (medido 2026-11-02) |
|---|---|
| o **estado do run é derivado** | `athena/memory/turns.jsonl` é append-only com `fsync` (`REQ-AT-MEM-01` ✅) e é o registo; o `policy.json` é derivado dele ⇒ numa 2.ª instância, o estado **reconstrói-se** |
| o **índice é reconstruível** | `athena/retrieval/index.sqlite` (106,9 MiB) é **derivado** e **gitignored** ⇒ uma 2.ª instância **reindexa** (build frio: 341 s) |
| a **superfície HTTP é sem estado** | as 5 rotas (`/health` · `/v1/ask` · `/v1/status` · `/v1/sources` · `/v1/events`) não guardam sessão ⇒ **qualquer instância** serve qualquer pedido |

⇒ **O cluster não fecha a porta.** É exactamente o que o pedido diz.

### D3 · ⚠️ O gatilho tem de ser **texto**, e ainda não é

⚠️ **Um gatilho sem texto é uma intenção.** A assinatura diz *"quando houver a 2.ª instância, isto
passa a gate"* — mas **não diz o que conta como "2.ª instância"**.

⇒ **O gatilho tem de declarar três coisas:**

| o quê | porquê |
|---|---|
| a **condição mensurável** | senão ninguém sabe se o cluster entra |
| **o que destrava** | a camada de cluster (Postgres · cache distribuído · observabilidade de BD) — e o que **continua adiado** até lá |
| o **default enquanto não vem** | o single-player **continua**; as decisões da camada de cluster **ficam adiadas** |

⇒ **★ Recomendação** (a assinatura tem de a confirmar): gatilho = *"uma 2.ª instância a servir o
mesmo acervo, em produção, durante ≥ 7 dias"* ⇒ destrava a camada de cluster e **não** antes.

### D4 · O que o cluster **não** muda — e é o que o torna barato

| o que | por que não muda |
|---|---|
| os **portões** A-1…A-7 | são **do produto**, não da topologia ⇒ uma 2.ª instância não os abre nem os fecha |
| a **cadeia de rastreabilidade** | `corpus → REQ → spec → portão → prova` é **independente** do número de instâncias |
| o **contrato de interação** | as 3 superfícies falam o mesmo envelope, seja qual for a instância que respondeu |
| a **decisão de exposição** | a [ADR-0035](./ADR-0035-a-postura-de-exposicao.md) não muda — e ⚠️ é por isso que o **gateway** é a pré-condição, não o cluster |

---

## Alternativas rejeitadas

| opção | por que foi rejeitada |
|---|---|
| **construir o cluster agora** | o single-player **não está satisfeito** (o recall é 0,3810 contra o alvo 0,80) ⇒ a regra do bolo |
| **não projetar o cluster** (não pensar nele) | o dono pediu explicitamente que a porta **não** se feche; e o desenho de hoje, por acidente, já não a fecha |
| **"quando for preciso"** | um gatilho sem condição mensurável **não é** um gatilho |
| **o cluster decide a exposição** | a exposição é do **produto**, não da topologia |

---

## Consequências

**Gains**

- O desenho de hoje **continua single-player** e **não fecha a porta** ⇒ a decisão custa **zero**
  trabalho agora.
- A onda 2 do corpus fica **explicitamente adiada**, com o gatilho escrito ⇒ ninguém a implementa
  por engano.
- Os três requisitos de cluster (Postgres · cache distribuído · observabilidade) ganham **um
  lugar** e **um gatilho**.

**Ruins**

- ⚠️ **O gatilho não está escrito** ⇒ a decisão, sozinha, **não** é executável.
- ⚠️ **O "projetado" é fácil de prometer e difícil de manter.** ⇒ o risco é o desenho acquire
  pressupostos de instância única sem que ninguém diga. ⇒ os 3 pontos de D2 são a lista de
  verificação.

---

## O que faria esta decisão ser revista

| gatilho | o que dispara | o que muda |
|---|---|---|
| o texto do gatilho ser assinado | a decisão fica executável | D3 |
| uma 2.ª instância entrar | o cluster deixa de ser projetado | D1 |
| o `recall` chegar ao alvo **e** o `A-1` fechar | o single-player fica sólido e o cluster é o próximo passo | D1 |

---

## Referências

- [`../requirements/05-engenharia-de-servicos.md`](../requirements/05-engenharia-de-servicos.md)
  §6 — o caminho de cluster e as 3 condições
- [`../requirements/01-corpus.md`](../requirements/01-corpus.md) §2 — a onda 2 (camada de cluster)
- [`../PLAN-phases.md`](../PLAN-phases.md) §2 — a FASE 9 (RERANK) é a única fase **condicional**;
  o cluster segue o mesmo padrão
- [`../../retrieval/DESIGN.md`](../../retrieval/DESIGN.md) §7 — *skip it at this corpus size*:
  o precedente de **não** construir por estar cedo
