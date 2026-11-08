# ADR-0035 — A postura de exposição: tailnet privilegiado + leitor público read-only

> **Status:** 🟡 **proposto** — decisão do dono em **2026-11-02** (por redigir) · **Data:** 2026-11-02 · **Decisor:** dono
> ⚠️ **Decisão incompleta por escolha do dono:** em 2026-11-02 o dono respondeu à pergunta do
> *conteúdo servido* com *"don't know how at this point.. need to deep inspect and investigate
> what were really actually has"*. ⇒ **a forma está decidida; o conteúdo não.** A investigação
> está em [`../requirements/04-exposicao-e-enforcement.md`](../requirements/04-exposicao-e-enforcement.md).
> **Escopo:** o que é alcançável, de onde, e com que política.
> **Marca de evidência:** `✅ verificado` · `⚠️ crido, não provado` · `❌ falsificado` · `⛔ ausente`

---

## Contexto

O requisito do dono, 2026-11-02: *"o objetivo é ter **full acesso ao vault** utilizando **dados
móveis**, ou **conectado de qualquer outra rede**"*.

### O estado medido da exposição

| o que | medido 2026-11-02 | evidência |
|---|---|---|
| o **MCP do `knowledge`** está **na rota do tailnet** | `/knowledge` → `http://127.0.0.1:27201` — `tailscale serve --set-path` | [`../../../knowledge/README.md`](../../../knowledge/README.md):83 |
| a rota é um **proxy reverso puro**, sem filtro | `tailscale serve --bg --set-path <path> http://127.0.0.1:<port>` | [`../../../bridge/scripts/site-route.ps1`](../../../bridge/scripts/site-route.ps1):50 |
| a superfície do MCP | **51 tools**, das quais **22 mutam** o acervo (43%) | [`../../contracts/tool-allowlist.json`](../../contracts/tool-allowlist.json):6 |
| o servidor **não tem** modo read-only | `--help` medido: só `--no-semantic`, `--http`, `--port`, `--data`, `--print-token` | [`../../../knowledge/docs/REGISTRY.md`](../../../knowledge/docs/REGISTRY.md) **F-013** |
| o servidor é um **artefacto de release** | 2 387 704 bytes, sha256 `807e8b89…` ⇒ **não se pode patchear** | idem |
| a allowlist da Athena **não tem consumidor** | *"o read-only vale por **ausência de chamador**"* | [`../DESIGN-drilldown.md`](../DESIGN-drilldown.md):121 |
| o `read_only_tools` do `knowledge` **também não** | grep de `read_only\|readOnly\|index-policy` em `knowledge/scripts/` ⇒ **0 ocorrências** | [`../../../knowledge/config/index-policy.json`](../../../knowledge/config/index-policy.json):105 |

⇒ ⚠️ **A read-only que o repo promete não é executada em lado nenhum do caminho de rede.** A
única barreira é o **bearer**.

---

## Decisões

### D1 · Duas rotas, duas políticas

| rota | o que serve | quem chega |
|---|---|---|
| **tailnet privilegiado** | tudo — leitura, escrita, deploy, admin, o MCP cru | quem tem o tailnet **e** o bearer |
| **leitor público read-only** | **só leitura** | quem tem a URL **e** a credencial |

⇒ **Duas políticas** a manter e a auditar. ⇒ e **duas** provas de read-only.

### D2 · ⚠️ O **conteúdo** servido pelo leitor público fica **aberto**

⚠️ **Esta é a parte que o dono adiou, e a ADR regista a lacuna em vez de a preencher.**

⇒ As três candidatos (projeção · corpo cifrado no cliente · corpo em claro) estão medidas em
[`../requirements/04-exposicao-e-enforcement.md`](../requirements/04-exposicao-e-enforcement.md) §2,
com o **custo** de cada e a **★ recomendação** (a **projeção**, que já existe como `/v1/ask`).

⇒ **Default enquanto não vem:** **não existe leitor público** — e esse default é o **seguro**.

### D3 · A enforcement **não** é desta ADR — é a [ADR-0038](./ADR-0038-o-read-only-e-enforcement-do-gateway.md)

⚠️ **Uma decisão, uma ADR** (a [ADR-0017](../../../docs/adr/ADR-0017-um-registro-canonico-de-decisoes.md) D1).
⇒ **onde vive a enforcement** e **como se prova** são a
[ADR-0038](./ADR-0038-o-read-only-e-enforcement-do-gateway.md).

O que esta ADR fixa, e que a 0038 tem de respeitar:

| o que | porquê |
|---|---|
| a enforcement vive **à frente** do MCP, **nunca** dentro dele | ⚠️ o servidor **não tem** modo read-only (o `--help` é medido) · é um **artefacto de release** com sha256 fixo ⇒ **não se pode patchear** · a rota é um **proxy reverso puro** |
| o **gateway vem antes** de qualquer rota pública | uma rota pública publicada antes do gateway **publica uma superfície de escrita** |

---

## Alternativas rejeitadas

| opção | por que foi rejeitada |
|---|---|
| **só o tailnet** | o requisito do dono é *de qualquer rede*; e a rede da faculdade **às vezes não deixa** |
| **uma flag no servidor** | **não existe** (o `--help` é medido) |
| **patchear o bundle** | é um artefacto de release com sha256 fixo |
| **confiar na allowlist** | ela é *validada* e **não obedecida por ninguém** — 2 politicas sem consumidor |
| **só a allowlist + um cliente novo** | protegeria a Athena, e **não** a rota `/knowledge`, que vai direto ao servidor |

---

## Consequências

**Gains**

- O requisito do dono (*"de qualquer rede"*) fica **desenhado**, com as suas rotas e a sua
  política.
- O read-only deixa de ser uma **afirmação** e passa a ser uma **propriedade verificada**.
- A **lacuna D-2** fica registada com o seu default seguro, em vez de ser silenciosamente
  preenchida por um agente.

**Ruins**

- ⚠️ **Dois perímetros** em vez de um ⇒ **duas** políticas para manter e auditar.
- ⚠️ **O gateway é trabalho novo** — e o `knowledge` é **outro escopo** (V1.1). ⇒ o gateway
  **não** pode ser um `REQ-AT-DEL-\<NN\>` da Athena sem ser contaminação: ou é cross-scope, ou
  vive no `knowledge`. ⇒ **a casa desta decisão não está assinada.**
- ⚠️ **Uma rota pública é uma superfície pública.** O acervo é **pessoal** e **22 das 51 tools**
  o mutam ⇒ a mitigação **não** é "não publicar notas", é "**não publicar escrita**".

---

## O que faria esta decisão ser revista

| gatilho | o que dispara | o que muda |
|---|---|---|
| o dono assinar o conteúdo (projeção / cifrado / em claro) | D2 fecha | D2 |
| o `knowledge` ganhar um modo read-only | o gateway pode ser mais fino | D3 |
| uma 2.ª instância | a superfície exposta dobra | D1 |
| o portão **A-7** fechar | o `/v1/status` passa a ter `grounding_rate` | o `degraded` do leitor público fica informativo |

---

## Referências

- [`../requirements/04-exposicao-e-enforcement.md`](../requirements/04-exposicao-e-enforcement.md)
  — a investigação completa, com o custo de cada candidato
- [`../requirements/03-arquitetura-e-transporte.md`](../requirements/03-arquitetura-e-transporte.md)
  — os 4 caminhos (P0 tailnet · P1 Telegram · P2 pública · P3 snapshot)
- [`../../../docs/app-foundation/CONTRACT.md`](../../../docs/app-foundation/CONTRACT.md) §1 (o
  canal) · §3 (o envelope) · §5 (o segredo)
- [`../../../knowledge/docs/REGISTRY.md`](../../../knowledge/docs/REGISTRY.md) **F-013** · **F-037**
- [`../../contracts/tool-allowlist.json`](../../contracts/tool-allowlist.json) — os 3 tiers
- [`../../../docs/adr/ADR-0017-um-registro-canonico-de-decisoes.md`](../../../docs/adr/ADR-0017-um-registro-canonico-de-decisoes.md)
  D2 — *cada ADR mora no pacote que o decide*
