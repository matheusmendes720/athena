# 07 — UI e clientes: Telegram, Mini App e TUI

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`../specs/SPEC-07-telegram-surface.md`](../specs/SPEC-07-telegram-surface.md)
> (a spec da superfície, reescrita em 30/10 com **21 gaps** medidos) ·
> [`../../docs/app-foundation/CONTRACT.md`](../../../docs/app-foundation/CONTRACT.md) §3 · §6 · §8 ·
> [`../../docs/DESIGN-ATHENA.html`](../../../docs/DESIGN-ATHENA.html)

---

## 0. As 3 superfícies — e o porquê desta doc

| superfície | o papel | quem manda | o cliente preferred |
|---|---|---|---|
| **Telegram** (`@athenas8bot`) | o **cockpit de consulta** — perguntar, ver a citação, aprovar | o dono, no dia-a-dia | **principal** (decisão do dono, 2026-11-02) |
| **Mini App** | o **"olho"** — o grafo local, o deck de subpastas, a leitura | o dono, a rever | o *revisar*, não o editar |
| **TUI em Termux** | o **terminal** — o cliente fino | o dono e os agentes | o cockpit e a depuração |

⚠️ **A Mini App não é o "cockpit"** — o chat é explícito: *"Você edita no terminal, mas **revisa**
e **consome** na interface gráfica do Mini App"* ⇒ **editar é do TUI; ver é do Mini App; e
perguntar é do Telegram.**

---

## 1. Telegram — o cliente principal, e o que ele já faz

### 1.1 O que está de pé (medido)

| o que | medido |
|---|---|
| o bot | `@athenas8bot` em **long polling**, no **PC** (não no telefone) · token e dono **por processo** (ADR-0012) · **IPv4 forçado** (`api.telegram.org` responde só por IPv4) |
| o menu real | `getMyCommands` ⇒ **7** comandos (31/10) |
| o bot responde | ✅ **sim** — mas **sem grounding** e com **38% de recall** |
| a degradação | `/ask` devolve `degraded: dense` — o braço denso nunca rodou |
| `/stats` | ✅ existe · ⚠️ **mas `grounding_rate` não** (`REQ-AT-GND-05` ⛔) ⇒ o portão **A-7** não fecha |
| `/write` | ✅ **propõe rascunho** — grava só em `_athena/inbox/`, **após** `/approve` ⇒ nada entra no vault sem o dono |
| o stub | `bot.run()` ⇒ `NotImplementedError` · o `aiogram` **nem está instalado** |

### 1.2 Os 2 comandos fantasma — a diferença entre a spec e o menu

| comando | na spec | no menu | no handler | estado |
|---|---|---|---|---|
| `/notes` | ✅ | ❌ | ❌ | ⛔ **fantasma** |
| `/forget` | ✅ | ❌ | ❌ | ⛔ **fantasma** |

⇒ **A spec descreve 9 comandos; o menu real tem 7.** Os 2 que faltam são **prometidos ao dono**
— e a diferença entre a spec e o menu é **justamente o que o dono não consegue ver por dentro**.

⇒ **Isto é um caso de UI feature engineering, não de bug:** o que a *interface* promete e o que
a *superfície* entrega divergem, e a divergência é **invisível** para quem não lê os dois lados.

### 1.3 A aprovação de escrita — a peça que **já funciona**

`REQ-AT-SURF-09` ✅: a aprovação é uma **ação HIL no chat da Athena** (`kind="athena.write"`,
`hil:<id>:yes|no`) — **não** o `/approve` do Hefesto. ⇒ **o modelo de escrita por rascunho + G0
já tem a sua interface.** Falta o caminho de rede (§4).

---

## 2. Mini App — o "olho"

| o que o dono pediu | o que o chat desenhou | o estado |
|---|---|---|
| **grafo local** de cada nota, no meio da nota | um *"puck"* (bolha) com o grafo de 1-hop · `pinch-to-zoom`, arrastar · clicar num vizinho ⇒ **`GET` na API e substitui o texto da nota** | ⛔ **não existe** front-end |
| a **stack** | **Cytoscape.js** ou **React Flow** — *"o Cytoscape renderiza em Canvas/WebGL; lida com milhares de arestas"* | ⛔ |
| o **deck** (leitor sequencial de subpastas) **ou** o **grafo** (explorador) — qual primeiro? | as duas opções | ⚠️ **aberta** (RQ-07) — o dono desviou |
| a **semente** do grafo: a nota, a pasta ou a query? | a nota como semente (`/graph <nota>`) | ⚠️ **aberta** (RQ-09) |
| o **grafo de uma nota** (ego-graph) | ⚠️ o export atual é **prefix-scoped** e as arestas exigem **as duas** pontas no prefixo ⇒ **não cabe no contrato v1** ⇒ precisa de **v2** | ❌ `REQ-AT-SURF-10` |
| o **H.I.L.** com subpasta | seleção dinâmica antes da execução | ⛔ (RQ-10/RQ-18) |

⇒ **A regra do Mini App:** ele **não tem tela própria** — é um WebView dentro do Telegram ⇒ a
superfície é **HTTP + `initData`**, e a **rota e a chave são próprias** (ADR-0012 D3).

---

## 3. A TUI em Termux — o cliente fino

> **`CONTRACT.md` §8:** *"Onde: Termux no celular · Canal: **HTTP no tailnet**, com o mesmo
> bearer do serviço — **não** SSH, **não** WebSocket · Cliente: um `curl`-like fino."*

⚠️ **O repo já tem `tui/` — e ele é o outro cliente.** A `tui/` é a CLI do **cockpit** (o
terminal do harness), **não** uma TUI de consulta ao acervo. ⇒ **T2 exige um cliente novo**, e
ele herda o mesmo envelope HTTP.

⚠️ **As três limitações físicas do aparelho** (chat "Meta Vibe Coding Mobile") — que o TUI
herda e não pode ignorar:

| limitação | o que obriga |
|---|---|
| a **tela** do Termux é pequena e o teclado rouba metade | o TUI tem de ser **pouco por página** e **navegável sem pointer** |
| o **Android mata** processos em background | o cliente tem de **reconectar** sem intervenção — e ⚠️ é por isso que o `tailnet` do telefone às vezes cai (**F1**) |
| **entrada ≠ saída** | o TUI **não** é um editor do acervo — é um **leitor**; editar é do `nvim` no Termux |

⇒ **E o `nvim` no Termux resolve a edição** — é o que o dono já faz ⇒ **o TUI não compete com
ele; compete com o Telegram.**

---

## 4. O que a UI diz quando o tailnet cai

> **Decisão D-E:** degradação **explícita** — a app diz qual caminho usou e porquê.

| o utilizador fez | o que ele vê | o que a app diz |
|---|---|---|
| perguntou no Telegram com o tailnet **de pé** | a resposta com citação | *"fonte: tailnet"* |
| perguntou no Telegram com o tailnet **caído** | a resposta pelo caminho alternativo | *"fonte: telegram · o tailnet não respondeu"* + o motivo |
| abriu o Mini App com o tailnet **caído** | ⚠️ **hoje: um request pendurado** | ⚠️ **o `degraded` não distingue "a rede não deixou" de "o serviço está mal"** |
| perguntou offline, com snapshot | a resposta do que está no telefone | *"fonte: snapshot (offline) · índice de 2026-11-02"* |
| tentou **escrever** | o rascunho | *"rascunho pendente · sincroniza quando o tailnet voltar"* |

⚠️ **O caso do Mini App é o pior**, porque é o único em que o utilizador **não tem o Telegram
como alternativa**: ele vê uma tela branca. ⇒ **o `timeout` do cliente tem de ser explícito e
dizer o motivo** — e o motivo tem de ser **medido**, não adivinhado (F1? F2? F3?).

---

## 5. O que é comum às 3 — a UI feature engineering

| o que | o valor | porquê |
|---|---|---|
| o **envelope** | `{ok, data, error, ms, degraded}` | uma app, 3 clientes, um formato |
| o **veredito de caminho** | `caminho` + `motivo` | §4 e [`03-arquitetura-e-transporte.md`](./03-arquitetura-e-transporte.md) §5 |
| a **âncora da citação** | `path` + `heading` + `evidence_hash` | sem âncora, a citação não é clicável ⇒ o `REQ-AT-GND-03` |
| o **grounding** | `grounded` + `cited[]` + `evidence[]` | **um módulo, 3 clientes** ⇒ a regra não pode divergir |
| a **idade do dado** | a data do índice | ⚠️ o `REQ-AT-SURF-11` ❌ — hoje o `/ask` **não carimba nada** ⇒ se o MCP cai, o `/ask` **não degrada**: serve índice velho com cara saudável |
| a **identidade** | `initData` (Mini App) · bearer (HTTP) · o token do bot (Telegram) | `CONTRACT.md` §5 — o segredo **nunca** no código, nunca no git |

⇒ **A regra de ouro da UI:** *uma pergunta feita por Telegram e a mesma pergunta feita pelo
Mini App têm de dar **a mesma resposta com a mesma citação**.* ⇒ o `answer.py` é o **único**
caminho — e é o que já está feito (`DESIGN-drilldown.md` §2.3).
