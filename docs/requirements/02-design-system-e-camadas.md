# 02 — O design system e as camadas da aplicação

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) §2 (o design
> system **já desenhado**) · [`../TECH.md`](../TECH.md) · [`../../product.md`](../../product.md) ·
> [`../../docs/app-foundation/CONTRACT.md`](../../../docs/app-foundation/CONTRACT.md)
>
> ⚠️ **Este documento não repete o design system — aponta para ele e acrescenta o que falta
> depois da mensagem do dono de 2026-11-02.** O que já existe está em
> [`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) §2.1–§2.3.

---

## 0. O que é um "design system" quando a aplicação não tem tela

> **A Athena não tem tela.** O seu design system é o **conjunto de contratos** — os objetos que
> não podem mudar de forma sem quebrar o resto — mais o **contrato de interação** das superfícies.
> ([`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) §2)

⚠️ **E hoje esse design system tem 3 superfícies, não 2.** O `DESIGN-drilldown.md` §2.3 fala da
**HTTP** e do **Telegram**. O dono pediu em 2026-11-02 uma **terceira**: a **TUI em Termux**
(**RQ-27**). ⇒ **O contrato de interação tem de cobrir 3 clientes, e hoje cobre 2.**

---

## 1. Os 4 contratos — o estado, sem repetir o desenho

⚠️ **A tabela completa está em [`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) §2.1.** O que
importa aqui é **a regra de ouro e onde ela é furada**:

> **O contrato que não é aplicado no runtime é um documento, não um contrato.**

| camada | onde | estado |
|---|---|---|
| **validar a forma** | `validate_turn_schema()`, `validate_policy_schema()` | ✅ |
| **validar a semântica** (o que o JSON Schema não expressa) | `validate_tool_allowlist()` — 5 regras | ✅ |
| **aplicar no ponto de escrita** | `validate_against_schema(instance, schema)` — **existe, não é chamada** | ❌ ⇒ um `Turn` malformado entra no M1 e **só aparece na leitura** |
| **ter um consumidor** | o código que chamaria as tools MCP | ❌ ⇒ **não existe** ⇒ a allowlist é verificada e **não é obedecida por ninguém** |
| **detectar drift de identidade** | `test_allowlist_matches_the_live_snapshot` → `covered == live` | ✅ |

⇒ **O que falta na FASE 0 é uma linha, não um sistema** — ligar `validate_against_schema` ao
`TurnsJournal.append`. E o **consumidor** nasce com o bot (FASE 7).

⚠️ **E o design system tem uma 5.ª peça que o corpus não previa** — a **exposição** (§3 da
[`04-exposicao-e-enforcement.md`](./04-exposicao-e-enforcement.md)): o `tool-allowlist.json` é
hoje o **único** artefacto que descreve o que pode ser chamado, e **ele não é a superfície de
rede**. ⇒ **faltam 2 contratos**: o *gateway* (o que a rede deixa) e o *cliente MCP* (o que o
código chama).

---

## 2. A camada de aplicação — o que cada superfície tem de ser

| superfície | o que é | o que o dono usa | o contrato que tem de cumprir | estado |
|---|---|---|---|---|
| **Telegram** (`@athenas8bot`) | o **cockpit de consulta** — o cliente principal | o dia-a-dia: perguntar, ver a citação, aprovar um rascunho | o envelope do `CONTRACT.md` §3 + o `initData` do Mini App (ADR-0012 D3) | 🟡 **o bot sobe e responde** (31/10, `getMyCommands` ⇒ **7**) mas **sem grounding** e com **38% de recall**; o `bot.run()` ainda é `NotImplementedError` |
| **Mini App** | o **"olho"** — o grafo local, o deck de subpastas, a leitura | o *revisar* e o *consumir* — não o editar | a rota e a chave **próprias** (ADR-0012 D3) | ⛔ **não existe** front-end; a `SPEC-07` foi reescrita em 30/10 com **21 gaps** medidos |
| **TUI em Termux** | o **terminal** — o cliente fino | o cockpit e a depuração | o mesmo envelope HTTP + `curl`/`jq` | ⛔ **não existe**; a `tui/` do repo é a CLI do cockpit, **não** uma TUI de consulta |

⚠️ **A regra que atravessa as três** ([`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) §2.3):
**um módulo, vários clientes** — o `answer.py` é chamado pelo bot **e** pela superfície HTTP, e
a regra de grounding **não pode divergir** entre o Telegram e o celular.

⇒ **Com 3 clientes, essa regra passa a ter 3 consumidores.** E ela é o que impede a divergência:
*"a regra de grounding não pode divergir entre o Telegram e o celular"* ⇒ ⇒ **o `answer.py` tem
de ser o único caminho**, e a TUI tem de herdar o mesmo.

⚠️ **E a lacuna de contrato já medida:** o `CONTRACT.md` §3 diz *"quando o MCP cai, `/v1/ask`
degrada e diz"* — mas o `service.py` **não chama o MCP em lugar nenhum** ⇒ **a regra de
degradação não tem implementação** (`REQ-AT-OPS-01`, SH-3).

---

## 3. O contrato de interação — o que as 3 superfícies têm de partilhar

| o que | o valor | porquê |
|---|---|---|
| o **envelope** | `{ok, data, error, ms, degraded}` | `CONTRACT.md` §3 — uma app, dois (três) clientes, um formato |
| o **veredito de degradação** | `degraded[]` **+** o caminho + o motivo | ver [`03-arquitetura-e-transporte.md`](./03-arquitetura-e-transporte.md) §5 — `degraded` sozinho não separa F1 de F2 de F3 |
| a **âncora da citação** | `path` + `section` + `evidence_hash` | `retrieve.py::_resolve_sections` + `cite.py::citation_from_candidate` — ⚠️ **2026-11-04**: o `REQ-AT-GND-03` é **cumprido**; a prova anterior (`cite.py::anchor_for`) era um **TODO sem chamadores** |
| o **grounding** | `grounded` + `cited[]` + `evidence[]` | `answer.py` — **mecânico**: os ids `[S1]` citados existem nos trechos |
| a **identidade** | o `initData` do Telegram (Mini App) · o bearer (HTTP) | `CONTRACT.md` §5 — o segredo **nunca** no código, nunca no git |
| a **degradação de escrita** | rascunho + aprovação do dono | `CONTRACT.md` §2 — *"`/write` cria **rascunho**; nada entra no vault sem aprovação"* |

⇒ **O contrato de interação é a superfície do design system.** Uma mudança nele muda os 3
clientes ⇒ **mudança de contrato e consumidor no mesmo commit** (a regra do repo).

---

## 4. A disciplina de engenharia — **RQ-31** e **RQ-32**

⚠️ **O dono pediu CI/CD e TDD em 2026-11-02. Hoje: `.github/` não existe.** Zero.

| o que | o que a casa já tem | o que falta |
|---|---|---|
| **TDD** | 120 testes verdes (`athena/`, medido 2026-11-01) · `conftest.py` insere `src/` no `sys.path` | a **regra**: teste antes ⇒ o `eval` já barre por omissão desde 2026-11-01 (a lição do falso-verde) |
| **CI** | o gate determinístico de docs (`bridge/scripts/docs-check.py`) e o `doctor` | ⚠️ **nenhum runner**. Os dois gates existem e **rodam à mão** |
| **CD** | o supervisor por app (`ops/*.service.py`) com janela de estabilidade | ⚠️ **o supervisor não sobe no boot** (`REQ-AT-OPS-05`: a task S4U falha com `Access is denied. 0x80070005`) ⇒ *depois de um reboot sem ninguém logar, a superfície HTTP não volta* |
| **SRE** | o watchdog do `knowledge` (17/17, `HEALTHY`), o `openclaw-attest.ps1` (SLOs), `openclaw-supervisor.ps1` | ⚠️ **a cauda operacional só existe para o silo OpenClaw, em aposentadoria** — e o `RNF-3`/`RNF-4` do T1 estão **⛔ não medidos** |

⇒ **O que este marco decide:** a disciplina de CI/CD/TDD/SRE é **cross-scope** (decisão **D-B**)
— o registo é **transversal** e a **FASE 10 · DELIVERY** da Athena guarda só o que é
especificamente dela. ⇒ o detalhe em [`09-decisoes-abertas.md`](./09-decisoes-abertas.md) **D-2**.

---

## 5. O que o design system **não** faz — de propósito

| não faz | porquê |
|---|---|
| **não** tem componentes de UI | a Athena não tem tela própria — as telas são do Telegram e do WebView do Mini App |
| **não** tem um design token de cor/fonte | o Telegram decide a aparência; o Mini App é uma **web** |
| **não** reimplementa o `CONTRACT.md` | ele é **cross-app** (Athena + Hefesto) e vive em `docs/app-foundation/` |
| **não** fixa o provider de embedding | é **D-3**, e está ⛔ **aberta** (ADR-0004) — a `FASE 2` é que a mede |
| **não** constrói o reranker | a FASE 9 é *condicional* e o `retrieval/DESIGN.md` §7 recomenda **pular** neste tamanho de corpus |
