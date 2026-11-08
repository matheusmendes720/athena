# 03 — Arquitetura e transporte: como o dado chega ao telefone, e o que acontece quando a rede não deixa

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`../../docs/SPEC-transport-data-plane.md`](../../../docs/SPEC-transport-data-plane.md)
> (o transporte do **cockpit**) · [`../../docs/app-foundation/CONTRACT.md`](../../../docs/app-foundation/CONTRACT.md)
> (o contrato cross-app) · [`04-exposicao-e-enforcement.md`](./04-exposicao-e-enforcement.md) (a exposição)

---

## 0. Os **dois** transportes — e a confusão entre eles

⚠️ **O repo tem um spec de transporte e não tem o outro.** O que existe é o transporte do
**cockpit**; o que o dono pediu hoje é o transporte do **acervo**. São caminhos **diferentes**,
com **modos de falha diferentes**.

| | **T1 · transporte do cockpit** | **T2 · transporte do conhecimento** |
|---|---|---|
| **o que atravessa** | a **sessão humana e de agente** — o terminal, o contexto, o diff | o **acervo**: a resposta, a citação, a nota |
| **quem são as pontas** | PC ⟷ telefone | acervo ⟷ telefone ⟷ agentes de IA |
| **o spec** | ✅ [`../../docs/SPEC-transport-data-plane.md`](../../../docs/SPEC-transport-data-plane.md) — RF-1…RF-6 · NFR-1…NFR-7 · matriz de aceitação | ⛔ **não existe** — este documento é a sua **fase de requisitos** |
| **o canal medido** | SSH/tmux/Mosh sobre o tailnet | HTTPS + bearer sobre o tailnet (`CONTRACT.md` §1) |
| **os clientes** | o cockpit (o humano) | **Telegram** (principal) · Mini App · **TUI em Termux** |
| **o portão** | — | A-1, A-2, A-7 |

⇒ **A regra:** *T1 não é o transporte de T2.* Uma sessão de terminal viva **não** prova que o
acervo é alcançável, e o `/v1/ask` a responder **não** prova que o cockpit está de pé.

---

## 1. O caminho do dado — do acervo à tela

```
   vault (G:\...\notas_estudo · 2 229 notas · 57,7 MiB)
      ↓  index (athena/retrieval/index.sqlite · 106,9 MiB · 1 321 notas · 13 509 chunks)
   motor (vaultsearch.py) — BM25 + grafo; o braço denso NÃO roda (MOTOR-01/03/04)
      ↓  retrieve.py → answer.py → grounding
   superfície  ──▶  HTTP  /v1/ask  ·  /health  ·  /v1/status  ·  /v1/sources  ·  /v1/events
      ↓                                        (CONTRACT §3 · envelope {ok,data,error,ms,degraded})
   tailnet: /athena  ──▶  127.0.0.1:27210
   tailnet: /knowledge ──▶ 127.0.0.1:27201  (MCP · 51 tools · 22 mutam)
      ↓
   TELEGRAM (o bot)  ·  MINI APP (o "olho")  ·  TUI em TERMUX
```

⚠️ **O que este diagrama mostra e que não se vê no `product.md`:** o caminho do acervo tem
**duas** pontas na rede (`/athena` e `/knowledge`) e **uma** delas é a de **escrita**. ⇒ ver
[`04-exposicao-e-enforcement.md`](./04-exposicao-e-enforcement.md).

---

## 2. T1 — o transporte do cockpit: o que já está especificado

⚠️ **Não se reconstrói.** O spec tem RF-1…RF-6, NFR-1…NFR-7, uma matriz de aceitação de **21
linhas**, riscos e uma ordem de execução.

O que importa aqui é **o que ele não cobre**:

| o que o T1 resolve | o que fica de fora — e a quem pertence |
|---|---|
| a sessão humana (tmux/Mosh), a sessão do agente (portal), o plano de dados (ler 50 arquivos em **1** transferência), a identidade, a observabilidade | **o acervo**: a resposta citada, o snapshot do índice, o grafo de uma nota, o rascunho de escrita |
| o **cockpit** como cliente | o **Telegram**, o **Mini App** e a **TUI** — que são os clientes do T2 |

⇒ **T1 é a camada de baixo da *infraestrutura* e não do *produto*.** O T2 assenta em cima dele
(e reusa o `bridge`, o `tailscale serve` e a sonda `site-probe.py`).

---

## 3. T2 — o transporte do conhecimento: o que tem de satisfazer

O T2 nasce de **um requisito, não de um desenho**: **RQ-26** — *"acesso total ao acervo por
dados móveis, ou de qualquer outra rede"* — e **RQ-28** — *"ler, perguntar e escrever"* fora do
tailnet.

| # | o que o T2 tem de satisfazer | de onde vem | estado |
|---|---|---|---|
| **T2-1** | **Alcançar o acervo** de qualquer rede | RQ-26 | ⛔ **não satisfeito** — hoje só há tailnet |
| **T2-2** | **Dizer qual caminho usou** e porquê | RQ-28 · D-E | ⛔ — o envelope tem `degraded[]`, mas **não** diz *"o tailnet não está"* |
| **T2-3** | **Ler** offline | RQ-28 | ⛔ — o acervo mede 57,7 MiB (compressível para ~15–20 MiB) |
| **T2-4** | **Perguntar** sem o tailnet | RQ-28 | ⛔ — precisa da rota pública da **projeção** (R4 §5) |
| **T2-5** | **Escrever** sem o tailnet, como **rascunho** | RQ-28 · `CONTRACT.md` §2 | 🟡 **o modelo já existe** (`/write` cria rascunho + aprovação) — falta o **caminho** |
| **T2-6** | **Não mutar** o acervo por acidente | `REQ-AT-BASE-03` · O-14 | ❌ **falsificado** — ver R4 §1.2 |
| **T2-7** | **Provar** que o caminho é read-only | D-F | ⛔ — o gate **tem de ser negativo** (R4 §4) |
| **T2-8** | **Uma** fonte de veredito para o canal | `CONTRACT.md` §4 | ✅ — `bridge/scripts/site-probe.py` é a **única** sonda |

### 3.1 Os quatro caminhos que o T2 tem de oferecer

| caminho | o que é | transporta | depende do tailnet? |
|---|---|---|---|
| **P0 · tailnet privilegiado** | a rota `/athena` + o MCP | tudo, incluindo **escrita** | **sim** |
| **P1 · Telegram** | o bot, que corre no PC e fala com o Telegram | a **perna PC→Telegram** é independente da rede do telefone ⇒ **o telefone não precisa do tailnet** | **não** |
| **P2 · rota pública da projeção** | `/v1/ask` exposto com auth | respostas, citações, títulos | **não** |
| **P3 · snapshot local** | o acervo (ou uma parte) no telefone | leitura **sem rede nenhuma** | não, depois de sincronizado |

⇒ **A perna do Telegram é a que sobrevive a tudo.** O `CONTRACT.md` §6 já mede que
`api.telegram.org` responde **só por IPv4** — e o bot corre **no PC** (long polling), logo o
caminho Telegram→PC **não passa pela rede da faculdade**.

---

## 4. A matriz de alcançabilidade — ⛔ **ainda não medida**

> ⚠️ **Esta matriz é a lacuna que a mensagem do dono abriu.** O repo mediu **F1** (o túnel do
> celular cai) e **F3** (a rota fica stale), e **nunca mediu F2** (a rede bloqueia).
> ⇒ a tabela abaixo é a **estrutura**; as células são **⛔ desconhecidas** até haver medição.

| perfil de rede | P0 tailnet | P1 Telegram | P2 pública | P3 snapshot | **o que o utilizador obtém** |
|---|---|---|---|---|---|
| **casa (WiFi)** | ✅ provado 2026-10-26 (F-15: o celular consumiu resultado real) | ✅ os 2 bots no ar (31/10) | ⛔ não existe | ⛔ não existe | **tudo** |
| **faculdade (WiFi institucional)** | ⚠️ **crido pelo dono, nunca medido** — F1? F2? | ✅ *provável* — mas **não medido** | ⛔ não existe | ⛔ não existe | ⛔ **desconhecido** |
| **dados móveis (4G/5G)** | ⚠️ **não medido** | ✅ *provável* — mas **não medido** | ⛔ não existe | ⛔ não existe | ⛔ **desconhecido** |
| **hotel / café / rede pública** | ⚠️ **não medido** | ✅ *provável* — **não medido** | ⛔ não existe | ⛔ não existe | ⛔ **desconhecido** |
| **túnel do celular caído (F1)** | ❌ | ✅ | ⛔ | ✅ | **o que o snapshot tiver** |
| **PC desligado** | ❌ | ❌ | ❌ | ✅ | **o que o snapshot tiver** |

### 4.1 ⚠️ O que esta matriz **tem** de conter antes de estar cheia

⚠️ **Três perguntas que a matriz não responde, e que são as que o dono encontrou:**

| pergunta | porquê | como se mede |
|---|---|---|
| **F1 ou F2?** | a cura é **diferente**: F1 ⇒ o cliente do telefone (Shizuku/Tailscale, **vertical V0**); F2 ⇒ o caminho (P1/P2/P3) | `ifconfig` no aparelho (**não** `mh tailscale` — ele mente) + `curl` da rota |
| **quanto tempo** o tailnet leva a voltar? | o `RNF-4` do T1 pede **≤ 60 s sem humano, ≤ 5 min com humano** — e **está ⛔ não medido** | cronometrar da queda à volta |
| **a rota está *stale* ou *morta*?** | o sintoma "502 com o servidor vivo" é o **F3** — e é **indistinguível** do F2 pela resposta | `site-route.ps1` distingue: 502 = stale · timeout/DNS = rede |

⇒ **O `bridge/scripts/site-probe.py` é a sonda única** (`CONTRACT.md` §4) ⇒ é ela que preenche
a matriz, e **não** uma sonda nova.

---

## 5. O contrato de degradação — o que a app tem de dizer

> **Decisão D-E (2026-11-02):** o ciclo completo fora do tailnet. ⇒ a degradação tem de ser
> **explícita**: a app **diz qual caminho usou e porquê**, e nunca deixa um pedido pendurado.

⚠️ **O que existe hoje:** o envelope `CONTRACT.md` §3 tem `degraded[]` e diz *"erro de backend
não é 500 cru: devolve 200 com `ok:false` e `degraded:["mcp"]` — o cliente decide o que fazer,
o serviço não morre"*. ⇒ **o mecanismo existe e é correto.**

⚠️ **O que não existe:** `degraded` diz **qual serviço** degradou. **Não diz que a rede está a
faltar.** Um `degraded:["mcp"]` com o MCP vivo e o tailnet fora é **um diagnóstico errado** —
e o repo já tem o precedente: `mh tailscale` dizia *"CAIDO"* com o túnel **no ar**
([`../../docs/phone-tailnet-access/00_INDEX.md`](../../../docs/phone-tailnet-access/00_INDEX.md)).

⇒ **O contrato novo — 4 distinções que hoje são 1:**

| o cliente diz | quando | o que o utilizador entende |
|---|---|---|
| `"caminho": "tailnet"` | o P0 respondeu | *estou no caminho rápido* |
| `"caminho": "telegram"` | o P0 falhou e o P1 respondeu | *a rede está a falhar, mas ainda responde* |
| `"caminho": "snapshot"` | só o P3 tem o dado | *estou offline; responde do que tenho* |
| `"motivo": "rede\|stale\|servico\|auth"` | **porquê** | *é a rede, é a rota, é o serviço ou a minha chave?* |

⇒ E o **motivo** é o que separa **F1** de **F2** de **F3** — sem ele, o diagnóstico é uma
aposta.

---

## 6. O que este documento **não** decide

- ❌ **A ordem de execução** do T2 — é do PMO (o `pmo/docs/PLANO-PMO.md`).
- ❌ **O desenho do gateway** — ver R4 §3 e §6.
- ❌ **A autenticação da rota pública** — ver R4 §6.
- ❌ **O `RNF-4`** (tempo de recuperação do túnel) — ⛔ **não medido**, e é **V0** (a cura do
  cliente no aparelho é do `devbox/`, não da Athena).
