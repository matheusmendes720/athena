# ADR-0037 — O ciclo completo fora do tailnet: ler, perguntar e escrever

> **Status:** 🟡 **proposto** — decisão do dono em **2026-11-02** (por redigir) · **Data:** 2026-11-02 · **Decisor:** dono
> **Escopo:** o que o telefone tem de conseguir fazer quando a rede não deixa o tailnet.
> **Marca de evidência:** `✅ verificado` · `⚠️ crido, não provado` · `❌ falsificado` · `⛔ ausente`

---

## Contexto

⚠️ **A restrição que a motivou — o dono, 2026-11-02:** *"às vezes não dá pra acessar o tailnet
pela rede da faculdade por exemplo"*.

### O que o repo mediu — e o que **não** mediu

| modo de falha | estado | evidência |
|---|---|---|
| **F1** · o túnel do **celular** cai (a rede está ok, o cliente não) | ✅ **medido** 2026-10-24/25 | [`../../../docs/phone-tailnet-access/00_INDEX.md`](../../../docs/phone-tailnet-access/00_INDEX.md) — a cura era **manual** (o grant do Shizuku/rish estava morto); ⚠️ e o `mh tailscale` **mentia**: *"CAIDO"* com o túnel **no ar** |
| **F2** · a rede **bloqueia** o tailnet (universidade, campus, hotel) | ⚠️ **crido pelo dono, nunca medido** | **zero** ocorrências de "universidade"/"faculdade" no repo ⇒ a causa **pode** ser F1, **pode** ser F2, e o repo **não sabe** |
| **F3** · a rota está **stale** (servidor vivo, 502) | ✅ **medido** | [`../../../bridge/scripts/site-route.ps1`](../../../bridge/scripts/site-route.ps1):73 |

⇒ **E o dado que fecha o furo:** o
[`../../../docs/app-foundation/CONTRACT.md`](../../../docs/app-foundation/CONTRACT.md):16 mediu que
*"o **único** canal do celular que responde hoje é **HTTPS no tailnet**"* ⇒ **hoje não existe
plano B nenhum**, e o requisito do dono (*"de qualquer rede"*) **não é satisfeito** pela
arquitetura atual.

### A resposta do dono à pergunta da degradação (2026-11-02)

**"Ler, perguntar e escrever"** — o ciclo completo, fora do tailnet.

---

## Decisões

### D1 · O ciclo completo tem **quatro** caminhos, não um

| caminho | o que transporta | depende do tailnet? |
|---|---|---|
| **P0 · tailnet privilegiado** | tudo, incluindo escrita | **sim** |
| **P1 · Telegram** | a **perna PC→Telegram** ⇒ o telefone fala com o Telegram, e o PC puxa | **não** |
| **P2 · leitor público da projeção** | respostas, citações, títulos | **não** |
| **P3 · snapshot local** | o acervo (ou parte) no telefone | não, depois de sincronizado |

⇒ ⚠️ **O P1 é o que sobrevive a tudo:** o bot corre **no PC** (long polling) ⇒ o caminho
Telegram→PC **não passa pela rede da faculdade**.

### D2 · As três operações têm **três casas** — e nenhuma exige publicar o corpo cru

| operação | casa | porquê |
|---|---|---|
| **ler** | **P3 · snapshot local** | o acervo mede **2 229 ficheiros · 57,7 MiB** (medido 2026-11-02) ⇒ comprimido ~15–20 MiB ⇒ **cabe num telefone** e **cabe num tailnet** |
| **perguntar** | **P2 · a projeção** | o motor corre no PC; o telefone pede e recebe |
| **escrever** | **P1 · rascunho + aprovação** | o `CONTRACT.md` §2 já diz: *"`/write` cria **rascunho**; nada entra no vault sem aprovação do dono"* |

⇒ **Esta é a consequência que o dono precisa:** *ler, perguntar e escrever* fora do tailnet **não
exige uma rota pública de corpo cru** — e a rota pública **A** (a projeção) expõe **menos** do
que o MCP já expõe hoje.

### D3 · A degradação é **explícita**: a app diz **qual caminho** e **porquê**

⚠️ O envelope já tem `degraded[]` (`CONTRACT.md` §3) — e ele diz **qual serviço** degradou.
**Não** diz que a rede está a faltar. ⇒ um `degraded:["mcp"]` com o MCP vivo e o tailnet fora é
**um diagnóstico errado**.

⇒ **O contrato novo — 4 distinções que hoje são 1:**

| o cliente diz | quando | o que o utilizador entende |
|---|---|---|
| `"caminho": "tailnet"` | o P0 respondeu | *estou no caminho rápido* |
| `"caminho": "telegram"` | o P0 falhou e o P1 respondeu | *a rede está a falhar, mas ainda responde* |
| `"caminho": "snapshot"` | só o P3 tem o dado | *estou offline; responde do que tenho* |
| `"motivo": "rede\|stale\|servico\|auth"` | **porquê** | *é a rede, é a rota, é o serviço ou a minha chave?* |

⇒ E o **motivo** é o que separa **F1** de **F2** de **F3** — sem ele, o diagnóstico é uma
aposta.

### D4 · ⚠️ A **causa** tem de ser **medida**, senão a cura é chute

⇒ **F1** ⇒ a cura é do **cliente no aparelho** (o Tailscale / o grant do Shizuku) — e isso é
**vertical V0** (`devbox/`), **não** da Athena. ⇒ **F2** ⇒ a cura é o **caminho** (P1/P2/P3).

⇒ **A Athena pode exigir que a app detecte e explique o estado do túnel; não pode curar o
aparelho** — seria contaminação de vertical.

⚠️ **E o instrumento:** `ifconfig` no aparelho, **nunca** `mh tailscale` — porque ele **mente**
(o grant do Shizuku está morto ⇒ falso negativo).

---

## Alternativas rejeitadas

| opção | por que foi rejeitada |
|---|---|
| **só o tailnet** | o requisito é *de qualquer rede*, e a faculdade **às vezes não deixa** |
| **resolver tudo com o Telegram** | o Telegram não carrega o acervo (2 229 notas) nem é um leitor de nota |
| **publicar o corpo cru para resolver o offline** | resolve o offline ao custo de publicar o acervo pessoal — e o P3 resolve o offline **sem publicar nada** |
| **deixar o pedido pendurado quando a rede falha** | *"um pedido pendurado"* é indistinguível de *"a app está morta"* |

---

## Consequências

**Gains**

- O requisito do dono fica **satisfezível** sem expor o acervo.
- A **degradação** deixa de ser um booleano e passa a ser um **diagnóstico** ⇒ o `degraded` do
  `CONTRACT.md` §3 ganha uma dimensão.
- A distinção **F1/F2** fica nomeada ⇒ a cura certa fica endereçável.

**Ruins**

- ⚠️ **O snapshot é trabalho novo** (construção · versionamento · chave · delta) — e é a peça
  mais cara desta ADR.
- ⚠️ **O envelope muda** ⇒ os 3 clientes (Telegram · Mini App · TUI) têm de o consumir ⇒
  **mudança de contrato e consumidor no mesmo commit**.
- ⚠️ **O P3 (snapshot) tem um custo de exposição** — mesmo local, o acervo inteiro está num
  dispositivo que se pode perder ⇒ o `D-8` (a chave) é a decisão que o fecha.

---

## O que faria esta decisão ser revista

| gatilho | o que dispara | o que muda |
|---|---|---|
| a matriz de alcançabilidade ser **medida** (D-10) | F1 e F2 separam-se | D4 |
| o `P2` (leitor público) existir | o "perguntar" deixa de depender do tailnet | D1 |
| o `P3` existir | o "ler" deixa de depender de rede | D1 |
| o dono pedir **escrita directa** (não rascunho) fora do tailnet | o `CONTRACT.md` §2 é revisto | D2 |

---

## Referências

- [`../requirements/03-arquitetura-e-transporte.md`](../requirements/03-arquitetura-e-transporte.md)
  — os 4 caminhos, a matriz de alcançabilidade e o contrato de degradação
- [`../requirements/04-exposicao-e-enforcement.md`](../requirements/04-exposicao-e-enforcement.md)
  §2.1 — a medição do acervo (2 229 · 57,7 MiB)
- [`../../../docs/phone-tailnet-access/00_INDEX.md`](../../../docs/phone-tailnet-access/00_INDEX.md)
  — o diagnóstico de F1/F3/F4
- [`../../../docs/app-foundation/CONTRACT.md`](../../../docs/app-foundation/CONTRACT.md) §2 (o
  rascunho) · §3 (o envelope) · §6 (o Telegram)
- [`../../../bridge/scripts/site-probe.py`](../../../bridge/scripts/site-probe.py) — a **única**
  sonda de canal (`CONTRACT.md` §4)
