# PRODUCT — Cockpit

> **O produto:** dois clientes Telegram que consomem os serviços que este repo
> já provou. Um para **código** (Hefesto), um para **conhecimento** (Athena).
>
> **Data:** 2026-10-26 · **Revisto:** 2026-11-05 (topologia — o PC deixa de ser o host) ·
> **Escopo:** guarda-chuva de produto + contratos
> compartilhados entre os dois apps.
> **Estado:** ⚠️ **especificação.** Nenhum dos dois apps tem código de
> produção ainda. Os *serviços* que eles consomem são reais e medidos; os
> *clientes* são o que este documento encomenda.
>
> **Marca de evidência (obrigatória):** `✅ verificado · ⚠️ crido, não provado ·
> ❌ falsificado`.

> ⚠️ **TOPOLOGIA — 2026-11-04 (decisão do dono, ✅ aceite).** Este repo **deixa de
> hospedar produto**: passa a ser o **cockpit** e o **substrato**. Os **três produtos**
> (`hefesto/` · `athena/` · `telegram/`) **saem inteiros** para repos cloud-native
> próprios, num **servidor dedicado Linux** —
> [`docs/adr/ADR-0043-o-pc-deixa-de-ser-o-host.md`](./docs/adr/ADR-0043-o-pc-deixa-de-ser-o-host.md)
> (D-1..D-8), que **preenche a lacuna** da
> [ADR-0040](./docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md) (de 02/11,
> que a **predata**).
>
> **Medido 2026-11-05:** a migração **ainda não aconteceu** — há **um** `.git`
> (HEAD `ad2cd83`), os três produtos continuam aqui, o VPS `167.233.192.242:22`
> **não responde**, e **9 das 10** rotas https do tailnet dão **502**. OpenClaw **já
> saiu** (0 processos, 0 tasks); herdr **saiu só em parte** (`herdr.collie` ainda corre
> em `:8787`).
>
> ⚠️ **Este documento tem duas leituras:** as secções marcadas **«estado medido»**
> descrevem **o que o cockpit tinha**; as marcadas **«destino decidido»** descrevem
> **o que o servidor terá**. **Nenhuma delas é o futuro escrito como presente.**

---

## 0. A frase

> Os serviços já existem e estão medidos. Os clientes é que não existem.
> **Hefesto** e **Athena** são a camada de consumo — dois bots Telegram que
> transformam serviço provado em operação de um toque.

O `mobile-harness` é um **ambiente de desenvolvimento dentro do celular** com
um conjunto de serviços **do cockpit** — MCP do vault (`:27201`), contrato de
harness routing, `rish`/Shizuku no aparelho — e, **até 2026-11-04**, o gateway
OpenClaw (`:18789`), que foi **removido por completo** (✅ medido: 0 processos, 0
tasks, o caminho `C:\Users\mathe\openclaw` ausente). Esses serviços tinham
**um consumidor**: o próprio operador, via terminal. Falta a superfície de
consumo por comando, de fora, com histórico e com estado.

---

## 1. A tese (e por que só agora)

Duas peças de pesquisa já existem em `code_space` — **sem versionamento**:

| Workspace | Estado | O que é |
|---|---|---|
| `code_space/command-center/` | ⚠️ **sem `.git`** — pesquisa em prosa, `harness-architectures/` e `loops-engineering/` são placeholders | Orquestração de agentes 24/7: ralph loops, harnesses, gates, observabilidade |
| `code_space/vault-search-design/` | ⚠️ **sem `.git`** — mas com implementação **medida e funcionando** | Motor de retrieval híbrido do vault Obsidian: BM25 + denso + grafo, RRF |
| `hefesto/contracts/` + `hefesto/reference/` | ✅ versionado | Contrato de política de harness routing (JSON Schema + exemplo + driver de referência) |

E duas peças de *serviço* já medidas neste repo:

| Serviço | Estado | Prova |
|---|---|---|
| Gateway OpenClaw (PC, `:18789`) | ❌ **removido em 2026-11-04** (decisão do dono · ADR-0043 D-2) — medido 2026-11-05: **0** processos, tasks `OpenClaw Gateway`/`… Watchdog`/`… Boot Guardian` **ABSENT**, `C:\Users\mathe\openclaw` **ausente** | `docs/CORRECTION-LOG.md` (entrada de 2026-11-04) · `docs/adr/ADR-0043-o-pc-deixa-de-ser-o-host.md` |
| MCP do vault Obsidian (PC, `:27201`, rota `/knowledge`) | ✅ no ar, 51 tools | `knowledge/docs/ARCHITECTURE.md` L0–L5, `REGISTRY.md` F-013/F-019 |
| `rish`/Shizuku (controle de UI do celular, sem PC) | ✅ medido | `CLAUDE.md` 2026-10-23 |
| Canal canônico PC→celular | ✅ SSH/scp `:8022` | `AGENTS.md` da raiz (corrige a mentira do `f8task`) |

⇒ **A tese:** o trabalho de pesquisa está pronto e o trabalho de produto não.
Os dois apps são a **promoção** de pesquisa em produto — com repositório
próprio, contrato próprio, gate próprio e dono próprio.

> **Precedente que já vale neste ambiente:** a paleta `mh` saiu do
> `moblie_harness` e foi para `f8-pro-dotfiles` como **fonte única**, porque o
> espelho era a origem do drift. O mesmo caminho vale aqui: `hefesto/` e
> `athena/` são repositórios **próprios**; este repo guarda só o guarda-chuva
> e os contratos **cross-app**.
>
> ⚠️ **Alvo, não estado (2026-11-02):** a separação **não foi executada** — há
> **um** `.git` (HEAD `ad2cd83`, medido 2026-11-02). A decisão que a motiva:
> [`docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md`](./docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md)
> D-2 (🟡 **proposto**) · o enquadramento no [`AGENTS.md`](./AGENTS.md) da raiz.

---

## 2. Os dois produtos

### 2.1 Hefesto — orquestração de código por Telegram

> Bot Telegram que recebe uma tarefa em linguagem natural, **decompõe**, escolhe
> o **harness** (Claude Code · Codex · OpenCode · OMO), escolhe o **tier de
> modelo por papel**, decide se entra em **loop**, e executa no CLI do PC —
> com **gate mecânico** antes de qualquer commit e **ledger** de tudo.

- Escopo: `moblie_harness/hefesto/` ⚠️ **sai do repo** (ADR-0043 D-4) · doc: [`hefesto/product.md`](./hefesto/product.md)
- Consome: `hefesto/contracts/` (contrato), CLIs do host onde o bot correr,
  Hermes como alternative harness surface ⚠️ (**o OpenClaw saiu** em 2026-11-04)
- Estado: ⛔ sem código de produção. Contrato de política ✅ validado contra o schema.
- **O olho no celular:** Telegram **Mini App** + FastAPI. O bot publica
  **artefatos** (diff · `.md` · log) com id curto e vida curta, e envia
  **deep-links** — o chat vira um feed de eventos, sem poluir com blocos de 400
  linhas. A aprovação volta pelo **mesmo** Telegram (`sendData` →
  `CallbackQuery`), então **todo o histórico fica no chat** — é a trilha de
  auditoria de uma superfície que executa código no PC.
- **Identidade no estilo Hermes** (`channel_profiles`): `telegram_user_id` →
  perfil de agente → workspace permitido. Todo comando resolve um perfil
  **antes** de executar; chat não mapeado não executa nada.

### 2.2 Athena — conhecimento por Telegram

> Bot Telegram que responde perguntas sobre o vault Obsidian com **retrieval
> híbrido** (BM25 + denso + grafo de wikilinks, fundidos por RRF), **memória
> estruturada que é reescrita a cada turno**, **resolução fuzzy** das arestas
> quebradas do grafo e **auto-cura** das quatro superfícies que podem cair.

- Escopo: `moblie_harness/athena/` · doc: [`athena/product.md`](./athena/product.md)
- Consome: `knowledge/` (MCP, 51 tools), `vault-search-design/` (motor
  medido: 13.509 chunks · 6.231 arestas · **1,25 ms** p50 BM25+grafo)
- Estado: ⛔ sem código de produção. Motor de retrieval ✅ medido e funcionando.
- **Reusa o olho do Hefesto:** os artefatos da Athena são **notas inteiras**
  (o Telegram não mostra um `.md` de 8.000 palavras) — mesmo padrão de id
  curto + deep-link, backend FastAPI, `initData` validado.

### 2.3 Por que dois bots e não um

| | Hefesto | Athena |
|---|---|---|
| Superfície de risco | **escrita em repositório** | **leitura (+ escrita opcional) no vault** |
| Classe de falha perigosa | *commit quebrado*, *loop infinito* | *resposta não fundamentada*, *alucinação de citação* |
| Modelo de gate | **mecânico** (test/typecheck) | **grounding** (a citação sustenta a resposta?) |
| Ciclo de vida do dado | efêmero (working tree) | **persistente** (o vault é a fonte) |
| Custo de uma resposta errada | código quebrado em produção | **decisão errada tomada em cima de nota inventada** |

Um bot único com dois modos teria um único blast radius. Dois bots, dois
tokens, dois contratos de gate, duas superfícies de blast.

> ⚠️ **Restrição dura:** os dois bots precisam de **tokens Telegram
> próprios**. Dois processos em long-polling sobre o mesmo token se matam
> (409 Conflict). O canal Telegram do gateway OpenClaw (`ai.openclaw.app` +
> Telegram, ativo desde 23/10) era um **terceiro** bot — e **já não existe**:
> o OpenClaw foi removido em 2026-11-04 ⇒ não é substrate do Hefesto nem da
> Athena, **nem vai ser**.

### 2.4 Decisões abertas (o dono decide)

| # | Decisão | Estado | Recomendação |
|---|---|---|---|
| **D-1** | **Granularidade da aprovação** no Hefesto: micro (cada comando) ou plano (o bloco inteiro)? | ⚠️ aberta — a conversa original cortou antes da resposta | **plano**, escalando para micro quando o comando excede o perfil |
| **D-2** | **A Athena pode escrever no vault?** (decisão O-14 do `knowledge/`) | ⚠️ aberta | **não no v0** — 23 das 51 tools mutam; `/write` propõe rascunho |
| **D-3** | **Provider de embedding** para o braço denso | ⚠️ aberta — nunca foi plugado · **proposta registrada em [`ADR-0004`](./docs/adr/ADR-0004-braco-denso-e-provider.md)**: o **eval precede o provider**, o store é **numpy in-RAM** (não `sqlite-vec`, 45× mais lento), e a dimensão se decide **antes** do re-embedding | local (`bge-m3`, 1024-d) — sem chave, sem custo — **mas só depois do eval** (FASE 3) |
| **D-4** | **Porta/rota do MCP**: fixar `:27201` ou descobrir a cada boot? | ⚠️ aberta — a rota `tailscale serve` não acompanha porta nova | **fixar a porta** e reaplicar a rota |
| **D-5** | **Mini App**: um app só para os dois bots, ou um por bot? | ⚠️ nova | **um por bot** — o Hefesto mostra diff, a Athena mostra nota; o backend é que se parece |

---

## 3. Mapa de serviços consumidos (estado medido)

### 3.1 Os dois bots herdam — medido no **cockpit**, destino no **servidor**

> ⚠️ **A coluna «Host» é a medição em dois hosts** (ADR-0040 D-11 · ADR-0043 D-5/D-6).
> **@ cockpit** = medido nesta máquina em 2026-11-05 · **@ servidor** = o destino
> **decidido** em 2026-11-04, **ainda não medido** (⛔ o VPS `167.233.192.242:22` não
> responde — `Test-NetConnection`).

| Serviço | Host | Endpoint / caminho | Estado (medido 2026-11-05) | Consumido por |
|---|---|---|---|---|
| MCP do vault | **@ cockpit** · destino ⛔ por decidir (ADR-0043 Q-4: *no cockpit, como hoje*) | `https://flytwist.tail78a4a0.ts.net/knowledge/mcp` (loopback `127.0.0.1:27201`) | ✅ o MCP **responde** (51 tools) · ❌ **não serve o vault**: `get_vault_overview` → `totalNotes 0`, `search` → 0 hits ⇒ **«2.131 notas indexadas» é falsificado** (medido 2026-11-01) | Athena |
| Motor de retrieval | repos | `code_space/vault-search-design/vaultsearch.py` | ✅ medido · 1,25 ms p50 | Athena |
| Contrato de harness routing | **aqui** → dependency versionada (D-5) | `hefesto/contracts/harness-routing.schema.json` | ✅ validado | Hefesto |
| CLIs de agente | **@ servidor** (decidido) · ⛔ **não medidos lá** | `claude -p` (JSONL/`stream-json`), OpenCode (API HTTP de sessão), Codex (JSONL) | ✅ na máquina (**cockpit**, medido 2026-10-26) | Hefesto |
| Gateway OpenClaw | — | `ws://127.0.0.1:18789` | ❌ **removido em 2026-11-04** (ADR-0043 D-2) — 0 processos, 0 tasks | — (era referência/alternativa) |
| Watchdog | **@ cockpit** | `bridge/scripts/health-watchdog.ps1` (17 checks) | ⛔ **o script existe, mas nada o dispara** (medido 2026-11-05: `Get-ScheduledTask` ⇒ **0** tarefas de watchdog) | ambos (padrão de supervisão) |

### 3.2 Celular — o que os dois apps **não** consomem (e por quê)

| Serviço | Papel | Por que não é consumido |
|---|---|---|
| `rish`/Shizuku | controle de UI do aparelho, `uid=2000(shell)` | É a mão no celular; os dois bots rodam **no host do produto** — hoje o cockpit, depois o **servidor dedicado** (ADR-0043 D-4). Não há mão no celular nesta geração. |
| Canal SSH `:8022` | transporte PC→celular | Não é caminho de dados dos bots: os dois apps rodam no host do produto e falam com serviços **daquele** host. Fica como **superfície de recuperação** (ex.: o celular avisa que caiu) — e é o canal do **cockpit**, que **fica** neste repo. |
| OMO no Termux | cliente TUI, cérebro MiniMax cloud | É o cockpit do **celular**; o cockpit do **PC** é Hefesto. Não misturar: *"um harness chamando outro harness não faz sentido"* (`docs/STUDY-02-HANDOFFS.md` §H10). |
| Stack local de inferência (V2, 6 portas) | inferência on-device | ⛔ fora de escopo — compete pela RAM do aparelho com a V0. Nenhum número de V2 entra numa decisão deste produto. |

---

## 4. Contratos compartilhados (herdados pelos dois apps)

Estes seis contratos são a **boundary cross-app**. Viver aqui é o que impede
a deriva entre Hefesto e Athena.

### C-1 · Protocolo de evidência

Todo número em qualquer artefato dos dois apps carrega **data** e **marca**.
`✅ verificado · ⚠️ crido, não provado · ❌ falsificado`. Um achado sem o
comando que o reproduz **não entra**.

*Origem:* `docs/AGENTS.md` (CONVENTIONS) · `knowledge/AGENTS.md`.

### C-2 · health check ≠ prova de canal

Um check que responde verde **no caminho errado** é pior que nenhum check.
Regra: **medir o plano de dados, não a superfície.**
- `tailscale ping` verde ≠ canal verde (medido 2026-10-24 08:00, curado 08:04).
- `omo doctor` verde enquanto todo modelo 401a (medido 2026-10-22).
- `netstat LISTENING` ≠ serviço MCP respondendo.
- `405` em `GET /mcp` = **sinal de vida** (o endpoint é POST), não de erro.
- `401` = token errado, **nunca** "o serviço está fora".

*Origem:* `docs/AGENTS.md` (ANTI-PATTERNS) · `knowledge/docs/ARCHITECTURE.md` §L3.

### C-3 · Paridade de privilégio no supervisor

Um supervisor que roda com **menos** privilégio que o serviço vigiado não
vigia nada: se o serviço sobe sem logon e o supervisor não, o watchdog
**simplesmente não existe** — e não reporta falha, o que é pior.

*Origem:* `docs/PLAN-openclaw-production.md` §P0 (`LogonType=Interactive` →
`S4U`) · lição do `mobile-harness`.

### C-4 · Superfície de escrita é privileged-by-default

Qualquer ferramenta que **muta** dado externo entra num nível de risco
explícito e **não** é exposta por padrão.
- Vault: **23 das 51 tools MCP (45%) mutam** (F-037) ⇒ leitura primeiro.
- Código: commit só **depois** de gate verde (I3) — commit é checkpoint,
  não tentativa.
- Anotação na conta do Telegram: `ownerAllowFrom` **não pode** apontar para
  um canal desativado (foi exatamente o bug de 23/10: o sender não era owner e
  o denylist `GATEWAY_OWNER_ONLY_CORE_TOOLS` era aplicado).

*Origem:* `knowledge/docs/ARCHITECTURE.md` §L3 · `hefesto/contracts/README.md` §I3 · `CLAUDE.md` 2026-10-23.

### C-5 · Segredo nunca no repo

Token do Telegram, bearer do MCP, `ANTHROPIC_API_KEY`: resolvidos em runtime
(env → arquivo → `~/.config/mobile-harness/secrets.env`), **fora do git**.
`.env*` no `.gitignore` de qualquer repo novo.

*Origem:* `AGENTS.md` da raiz (CONVENTIONS) · `knowledge/AGENTS.md`.

### C-6 · Idempotência e "nunca confiar em instalado"

Um serviço que responde `401` não está "instalado mas com token errado" —
está **fora**. Um `.so` em disco não é GPU offload. Um `--version` não é prova.
Um "`npm i -g` rodou" não é prova de que o binário **executa**.

*Origem:* `AGENTS.md` da raiz (ANTI-PATTERNS).

---

## 5. Mapa dos escopos

> ⚠️ **Actualizado em 2026-11-05.** A afirmação *"Hefesto e Athena são
> subsistemas deste repo … Não são repositórios novos"* está **ERRADA** — e deixou de
> estar apenas "prevista": é **decidida e assinada**. A
> [ADR-0040](./docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md) D-2
> (🟡 **proposto** em 2026-11-02) previu a saída; a
> [ADR-0043](./docs/adr/ADR-0043-o-pc-deixa-de-ser-o-host.md) (✅ **aceito** — decisão do
> dono em **2026-11-04**) deu-lhe o **host** e o **gatilho**. `hefesto/` · `athena/` ·
> `telegram/` **saem** deste repo para repos cloud-native próprios, e este repo guarda o
> substrato do aparelho (`devbox/` · `bridge/` · `knowledge/` · `tui/` · `docs/` ·
> `pmo/`). ⚠️ a separação **não foi executada** (um `.git`, HEAD `ad2cd83`, medido
> 2026-11-05) ⇒ o parágrafo abaixo é o estado **anterior** à decisão.
> Enquadramento: [`AGENTS.md`](./AGENTS.md) ·
> [`docs/arquitetura/01-observacao-arquitetura-por-composicao.md`](./docs/arquitetura/01-observacao-arquitetura-por-composicao.md).

**⚠️ Estado anterior à decisão (2026-11-04), kept para o histórico:** Hefesto e Athena
eram **subsistemas deste repo** — pastas com escopo próprio, como `devbox/`, `bridge/` e
`knowledge/`. Não eram repositórios novos: um git, um histórico, um `.gitignore` na raiz.
**Hoje:** o repo do produto é **separado** e vive num **servidor dedicado Linux**; o
contrato e o consumidor saem de volta a ser **dois factos** — e a separação passa a
depender de um **gate de drift** (D-5) que **não existe ainda** (⛔).

```
moblie_harness/                    ← ESTE repo. Um git, o substrato compartilhado.
├── product.md                     ← o guarda-chuva (este arquivo)
├── AGENTS.md                      ← regras da raiz
├── README.md                      ← mapa de escopos
│
├── devbox/                        ← V0: ambiente Termux, kit f8boot
├── inference/                     ← V2: stack local de inferência (6 portas) — ⚠️ ARQUIVADA em 2026-10-31 (→ `archive/inference/`)
├── bridge/                        ← V1: transportes PC ⟷ telefone
├── knowledge/                     ← V1.1: silo do vault + MCP (51 tools)
│
├── hefesto/                       ← ESCOPO NOVO: roteador de harness
│   ├── product.md                 ←   definição do produto
│   ├── AGENTS.md                  ←   regras do escopo
│   ├── contracts/                 ←   schema + política + perfis de identidade
│   ├── docs/specs/                ←   as specs do escopo
│   └── src/hefesto/               ←   código
│
└── athena/                        ← ESCOPO NOVO: RAG sobre o vault
    ├── product.md                 ←   definição do produto
    ├── AGENTS.md                  ←   regras do escopo
    ├── contracts/                 ←   turn / policy / tool-allowlist
    ├── docs/                      ←   PLAN-phases (58 REQs) · DESIGN-drilldown · specs/
    ├── retrieval/                 ←   ← vault-search-design promovido (W2)
    ├── memory/                    ←   M1..M4 (derivado, fora do git)
    └── src/athena/                ←   código
```

> ⚠️ **A árvore acima é de 2026-10-28 e está desatualizada:** faltam
> `telegram/` · `tui/` · `pmo/` · `archive/`. O mapa vivo está em
> [`README.md`](./README.md) e [`docs/VERTICALS.md`](./docs/VERTICALS.md).

**Fora do repo (irmãos, não escopos):**

| Pasta | Papel |
|---|---|
| `code_space/command-center/` | ⚠️ pesquisa upstream do Hefesto (sem git) |
| `code_space/vault-search-design/` | ⚠️ motor upstream da Athena (sem git) |

**Regra de propriedade:**

| Artefato | Dono |
|---|---|
| Serviço (MCP, gateway, transporte) | o escopo que o serve (`knowledge/`, `bridge/`, …) |
| Contrato cross-app (C-1…C-6) | `product.md` (raiz) |
| Contrato do app | `hefesto/contracts/` · `athena/contracts/` |
| Pesquisa upstream | `command-center/` · `vault-search-design/` — **promovida** para o escopo (W1/W2) |

> ⚠️ **Actualizado em 2026-11-05.** A razão de ser desta seção ("por que escopo
> e não repo") **mudou** — a decisão do dono de **2026-11-02**
> ([`ADR-0040`](./docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md)
> D-2, 🟡 **proposto**) é que os produtos cloud-native **saem** para repos
> próprios, com o contrato herdado como **dependência versionada** (D-5) e um
> gate de divergência (D-6). ⚠️ E a de **2026-11-04**
> ([`ADR-0043`](./docs/adr/ADR-0043-o-pc-deixa-de-ser-o-host.md), ✅ **aceito**) acrescenta
> o **host**: os produtos vão para um **servidor dedicado Linux** e este repo passa a ser
> o **cockpit** + **substrato**. O texto abaixo é o estado **anterior** às duas
> decisões; ⚠️ a separação **não foi executada** (um `.git`, HEAD `ad2cd83`, medido
> 2026-11-05).

> **⚠️ Estado anterior às decisões (2026-11-02 / 2026-11-04), kept para o histórico:**
> **Por que escopo e não repo:** o Hefesto validava um contrato que vivia em
> `hefesto/contracts/`; a Athena consumia um serviço que vivia em
> `knowledge/`. Separar em repos diferentes faria esses contratos ganharem
> *drift* silencioso — o mesmo motivo que tirou a paleta `mh` de dentro deste repo e
> levou para o `f8-pro-dotfiles`. A solução era a **oposta**: manter o
> contrato e o consumidor **no mesmo repo**, com escopos nomeados, para que
> a mudança do contrato e a mudança do consumidor caísse no **mesmo commit**.
>
> **O que muda em 2026-11-05:** o *drift* deixa de ser um medo e passa a ser um
> **gate** — mas um gate **que ainda não existe** (D-5, ⛔). Until lá, a mitigação
> prometida pela ADR-0040 (a espinha versionada antes de migrar, D-9) está a **0%** no
> scope que a ADR declara canónico (`pmo/` tem **0** ficheiros versionados).

---

## 6. O que este guarda-chuva **não** é

- ❌ **Não é uma spec.** As specs do wiki (`docs/SPEC-*.md`) descrevem módulos
  de runtime. Oito delas descrevem ficção (`/home/yolo/src/…`, LiteRT-LM) e
  estão marcadas como tal. Este documento é um **product doc**: diz o que
  existe, o que falta, e como se sabe que terminou.
- ❌ **Não abre vertical nova.** `docs/VERTICALS.md` é sobre o ambiente
  *dentro do celular*. Hefesto e Athena são **produto** — hoje **PC-side**, e depois
  **server-side** num servidor dedicado Linux (ADR-0043 D-4) — e **não tocam** o
  aparelho nesta geração. A V2 (inferência local) continua ⛔ fora de escopo.
- ❌ **Não é um plano de 6 meses.** É o mapa dos dois produtos e o portão que
  cada um tem de atravessar. O plano por app está no `product.md` de cada app.
- ❌ **Não substitui o `docs/` wiki.** Este arquivo aponta para ele; não
  repassa seu conteúdo.

---

## 7. Portão do produto (definição de pronto)

O Cockpit está pronto quando **os dois** bots satisfazem:

| # | Critério | Como se prova |
|---|---|---|
| 1 | Um humano manda uma mensagem no Telegram e recebe o resultado **sem tocar no PC** | print da conversa + log do bot |
| 2 | Nenhuma resposta é afirmada sem evidência (citação de arquivo **ou** `STUCK` explícito) | o log mostra `grounded=true` **ou** `stuck` |
| 3 | Um serviço caído **degrada** o bot, não o derruba | derrubar o MCP e ver o bot responder degradado |
| 4 | O bot não executa nada fora do escopo do owner | tentar com um chat não-owner e ver o bloqueio |
| 5 | Existe **histórico** consultável do que aconteceu | `ledger.jsonl` consultável por turno |
| 6 | O custo por turno é **visível** | `cost` por turno no ledger |

> O critério 3 é o que separa um produto de uma demo. O `knowledge_watchdog.py`
> já distingue `http-down-stdio-ok` — *"um supervisor que reporta verde
> enquanto o transporte do celular está caído é pior que não ter supervisor"*.

---

## 8. Riscos (com dono e mitigação)

| # | Risco | Impacto | Mitigação |
|---|---|---|---|
| R-1 | **Dois bots, um token** — long-polling conflitante | 409 constante | token por app; smoke test de boot verifica `getMe` |
| R-2 | **Telegram como superfície de execução remota** | RCE no host do produto a partir de uma mensagem — **o PC deixa de ser esse host** (ADR-0043 D-1): o risco migra para o **servidor** | owner-only; G0 humano para operação destrutiva; allowlist de caminho reaproveitando a semântica `P0..P5/PROIBIDO` do `mh profile` |
| R-3 | **Loop que não termina** (Ralph) | gastando até o teto | teto de iterações **é** a rede; orçamento reservado antes de gastar; `STUCK` ≠ `FAILED` |
| R-4 | **Prompt-injection via vault** | Athena cita e obedece nota maliciosa | F-025 já documenta o vetor; leitura por padrão; o conteúdo recuperado é **dado**, nunca instrução |
| R-5 | **Resposta não fundamentada** | decisão errada com confiança alta | gate de grounding por chunk: citação que não sustenta ⇒ a resposta não sai |
| R-6 | **Deriva entre pesquisa e produto** | o app diverge do `vault-search-design` medido | W0 promove o motor **para dentro** do repo da Athena, com o `DESIGN.md` como contrato |
| R-7 | **Os workspaces de pesquisa não têm git** | perda de histórico | `.git` no primeiro commit, antes de qualquer escrita |

---

## 9. Ordem de ataque

| Onda | O quê | Porta |
|---|---|---|
| **W0** | `git init` nos dois repos + este guarda-chuva | ❌ **não feito** — há **um** `.git` (HEAD `ad2cd83`, medido 2026-11-05); a separação segue **⛔ por executar** |
| **W1** | Hefesto: promover o driver de referência + política de exemplo → contrato do app | o bot **roteia** uma tarefa real de ponta a ponta |
| **W2** | Athena: promover `vault-search-design/` (código + `DESIGN.md`) para `athena/retrieval/` | o bot **responde** uma pergunta real com citação |
| **W3** | Ledger + supervisor dos dois (privilegiário igual ao do serviço, C-3) | um serviço cai e o bot **diz** que caiu |
| **W4** | Gate de grounding da Athena + fuzzy resolution das arestas | resposta sem fonte é **impedida** |
| **W5** | Memo por turno + re-ranking adaptativo | o bot **lembra** do que aprendeu no turno anterior |

---

## 10. Referências

**Dentro deste repo**
- [`hefesto/contracts/README.md`](./hefesto/contracts/README.md) — contrato de política + invariantes I1–I7
- [`hefesto/docs/REPORT-harness-routing-ralph-loops.md`](./hefesto/docs/REPORT-harness-routing-ralph-loops.md) — a taxonomia dos 4 "routings" e os 10 modos de falha do Ralph
- [`knowledge/docs/ARCHITECTURE.md`](./knowledge/docs/ARCHITECTURE.md) — L0–L5 do serviço MCP do vault
- [`knowledge/docs/REGISTRY.md`](./knowledge/docs/REGISTRY.md) — 38 achados com evidência
- [`docs/PLAN-openclaw-production.md`](./docs/PLAN-openclaw-production.md) — o que "produção" significa neste ambiente
- [`docs/AGENTS.md`](./docs/AGENTS.md) — convenções e anti-padrões do wiki

**Irmãos** (fora do repo, mas consumidos por ele)
- [`code_space/command-center/`](../command-center/) — pesquisa de orquestração (Hefesto)
- [`code_space/vault-search-design/DESIGN.md`](../vault-search-design/DESIGN.md) — design medido do retrieval (Athena)

**Origem do desenho**
- `chat-telegram orchestration_.txt` (na raiz do repo) — a conversa original que desenhou o cockpit: Telegram Mini App como "olho", `tmux`/`libtmux` como adaptador universal, contratos de identidade no estilo Hermes (`channel_profiles`), e a pergunta da granularidade da aprovação (D-1). **Fonte primária das decisões de produto — herda o ponto aberto, não o resolve.**

**Fontes primárias (citadas no design dos apps)**
- RRF — Cormack, Clarke & Buttcher, SIGIR 2009 · <https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf>
- Harness tokenomics / router de sessão — arXiv 2609.28919
- RAG híbrido com expansão de grafo + RRF + grounding por chunk — arXiv 2609.01617
- Hybrid retrieval + rerank vs. single-stage — arXiv 2604.01733
- LightRAG — indexação incremental de grafo (arXiv 2410.05779)
- SQLite FTS5 / `bm25()` — <https://www.sqlite.org/fts5.html#the_bm25_function>
