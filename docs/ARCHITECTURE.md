# ARCHITECTURE · ATHENA (V2.2) — a peça de 12 secções

> **O que isto é:** a peça técnica de **arquitectura** da Athena, escrita no
> [molde](../../docs/TEMPLATE-stack-map.md) — as **12 secções**, a **escada**, a **matriz de
> interdependência**, as **costuras** e o **fluxo inverso**.
> **O que isto NÃO é:** um mapa. O mapa vivo do sistema é o
> [`../../docs/DESIGN-SYSTEM.html`](../../docs/DESIGN-SYSTEM.html) (§L0..§L9, §⊞) — e a anatomia visual
> da orquestração e do conhecimento é o [`../../docs/DESIGN-ATHENA.html`](../../docs/DESIGN-ATHENA.html).
> **Escopo:** `athena/` (V2.2) · **Medido em:** 2026-11-04 · **Marca de evidência:**
> `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** o [molde](../../docs/TEMPLATE-stack-map.md) · o
> [prompt da Athena](../../docs/PROMPTS-agentes-isolados.md) §2 · as
> [ADR-0039](./adr/ADR-0039-o-caminho-do-produto.md) (o caminho) ·
> a [ADR-0041](./adr/ADR-0041-o-portao-da-memoria-com-limite-declarado.md) (o portão) ·
> a [ADR-0042](./adr/ADR-0042-o-artefacto-com-a-forma-da-arvore.md) (o artefacto) ·
> o [`PLAN-phases.md`](./PLAN-phases.md) (a execução) ·
> o [`requirements/`](./requirements/00_INDEX.md) (o requerido) ·
> o [`CORRECTION-LOG.md`](../../docs/CORRECTION-LOG.md) (a arbitragem)
>
> ⚠️ **Todo o número aqui traz a data e o instrumento.** ⚠️ **A prova de um número hoje
> é a medição de hoje** — o que o repo afirmava em 2026-11-02 e que a medição de
> 2026-11-04 **refutou** está marcado `❌`, com a entrada do log que o refutou.
> ⚠️ **As citações `file:line` usam o caminho desde a raiz** — o `devbox/phone-tui/`
> tem `health.py` e `memory.py` que **colidem pelo nome** com os da Athena ⇒ uma
> citação curta resolve para o ficheiro **errado** (medido 2026-11-04).

---

## §0 · O veredito

**A Athena é um produto de conhecimento que lê um vault Obsidian local, responde por
Telegram com citação ancorada e degrada com honestidade — diz quando não sabe.** O que a
faz produto e não script é o **Turn**: o registo append-only de cada turno, validado
contra um contrato (`turn.schema.json`) que **é** o desenho do produto final. O que a
faz produto e não demo é o **portão**: `athena gate --json` prova as propriedades do que
foi gravado e **declara o seu limite** — *"não prova que nada se perdeu"*.

**O diagrama do runtime real** (o que corre hoje, não o que deve correr):

```text
Telegram ──telegram_channel/apps.py──▶ athena.channel ─┐
                                                        │
HTTP ─────athena/src/athena/service.py :create_app ───/v1/ask────▶┤
                                                        ▼
        pipeline.run()  (athena/src/athena/pipeline.py:181)
            intake → plan → retrieve → síntese → grounding → journal
              │          │         │           │           │          │
        heurística   BM25+denso  MiniMax cloud  mecânico  Turn    turn.schema.json
        local        +grafo     (athena.llm)   (§S1)      │            │
              │         │           │            │        │            │
              │         │           │            │        ▼            ▼
              │         │           │            │   memory/turns.jsonl  validate_turn_instance
              │         │           │            │        │            │
              │         │           │            │        ▼            ▼
              │         │           │            │   athena gate --json  (o portão)
              │         │           │            │
              │         │           └────────────┴──▶ degraded: ["llm"] (answer.py:137)
              │         │                              degraded: ["grounding"] (answer.py:142)
              │         │
              │         └──▶ athena/retrieval/vaultsearch.py (o motor) ◀──read-only── retrieval/index.sqlite (106,9 MiB)
              │                                                                ▲
              └──▶ vault Obsidian (2 206 .md) ──sync──┘ (o índice é DERIVADO)
```

⚠️ **Três coisas que o diagrama diz e um sumário não diria:**
1. **O único writer do journal é o `pipeline`** — nem o HTTP nem o Telegram escrevem
   (`athena/src/athena/service.py:131,135` reusam o `Turn` do pipeline) ⇒ **o tradutor é fino** (L10).
2. **A escrita contínua no vault não existe** — o vault é a fonte, o índice é derivado e
   **read-only** (`athena/src/athena/retrieve.py:191`, `mode=ro`) ⇒ **quem escreve no vault é o dono** (L11).
3. **O `grounding` semântico não está no caminho** — o veredito é **mecânico** ⇒ o
   `grounding.level` de cada turno gravado é `mechanical` ⇒ o portão prova que a
   **citação existe**, não que ela **sustenta** a frase.

---

## §1 · A pilha

| # | Camada | O que segura | Medidor @PC | Medidor @cloud | Regra de sustento |
|---|---|---|---|---|---|
| **L0** | **Propósito** | o que o dono consome (`product.md` §1) | o portão da resposta | o mesmo | não depende de nada |
| **L1** | **Modelo mental** | o `Turn` + o `turn.schema.json` + a ontologia do corpus | `validate_turn_instance` ⇒ `[]` | o mesmo | só depende do **Propósito** |
| **L2** | **Dado** | o vault (fonte) + o índice derivado | `doctor` ⇒ `retrieval.index` 106,9 MiB | ⛔ **não copiável** | depende do **Modelo** |
| **L3** | **Serviço** | as regras: grounding · relação · idempotência · secção | `athena/src/athena/answer.py:137,142` (a degradação) | o mesmo | depende do **Modelo** |
| **L4** | **Transporte** | MCP · `initData` · o portão owner-only | `doctor` ⇒ `mcp.plano_dados` HTTP 200 | o mesmo | depende do **Serviço** |
| **L5** | **Runtime** | o harness (o `omo`, o `pi`) | `omo doctor` | ⚠️ **PC só** | depende do **Transporte** |
| **L6** | **Aplicação** | a cadeia de tool-calling (o `pipeline`) | `athena gate --json` ⇒ `ok: true` | o mesmo | depende do **Serviço** |
| **L7** | **Cliente** | Telegram · HTTP · a TUI | `athena service --check` | o mesmo | depende da **Aplicação** |

⚠️ **A coluna @cloud é a que dói** (R1): o **corpus** é o dado, e o dado **não é copiável**
— o share serve **leituras curtas** ⇒ na cloud, a camada **L2** não se reconstrói por
cópia, reconstrói-se por **snapshot verificado** (o H-1, §11).

### §1.1 · A escada de estabilidade

> **Uma camada só pode depender de camadas mais estáveis que ela.** ⇒ a seta aponta
> **sempre para baixo**.

| distância | o que acontece quando a de baixo muda | onde está na Athena |
|---|---|---|
| **1** (directa) | a de cima leva o embate **inteiro** | Cliente↔Aplicação · Aplicação↔Serviço · Serviço↔Modelo |
| **2–3** | a mudança **atravessa** as costuras do meio ⇒ raio **atenuado** — **se** as costuras estiverem declaradas | Aplicação↔Transporte (MCP) · Runtime↔Transporte |
| **4+** | só chega se **todas** as costuras do caminho **falharem em silêncio** | L1 (Turn) ↔ L7 (Telegram): 6 degraus |

⇒ **A régua que decorre:** *distância **curta** sem contrato é **pior** que distância
**longa** com contrato.* ⇒ e a forma de reduzir o raio **não** é pôr as camadas mais
perto — é **declarar a costura**.

⚠️ **A distância mais perigosa da Athena não é a mais longa: é a mais curta.** L6↔L7
(distância **1**) é o par onde o `athena/src/athena/channel.py` importa **4 tipos** do escopo do canal
(`athena/src/athena/channel.py:23-26`) ⇒ **contrato implícito** ⇒ distância curta + contrato implícito é
**o pior caso** ⇒ ⇒ a costura **tem de ser nomeada** (§1.3, costura C6).

### §1.2 · A matriz estabilidade × interdependência

| camada | medidor @PC | medidor @cloud | depende de | distância | **raio ↑** (se esta mudar) | **raio ↓** (se a de baixo mudar) | forma |
|---|---|---|---|---|---|---|---|
| **L7 Cliente** | `athena service --check` | idem | L6 | 1 | **nada** (é o topo) | **todo** o formato da resposta | **folha** — deixa-a ser concreta e não a Worry |
| **L6 Aplicação** | `athena gate --json` ⇒ `ok: true` | idem | L3 · L1 | 1 | o Cliente inteiro | o `Turn` inteiro | **gargalo** — é aqui que o portão está |
| **L5 Runtime** | `omo doctor` | ⚠️ PC só | L4 | 2 | o canal | o MCP | **folha morta** — está no diagrama e não faz nada (a Athena não usa o harness) |
| **L4 Transporte** | `doctor` ⇒ HTTP 200 | idem | L3 | 2 | as 51 tools | o veredito | **folha** |
| **L3 Serviço** | `athena/src/athena/answer.py:137,142` | idem | L1 | 1 | o veredito de *todo* o pipeline | o `Turn` | **espinho** — ou se embrulha num contrato, ou se corta a dependência |
| **L1 Modelo** | `validate_turn_instance` ⇒ `[]` | idem | L0 | 0 | **tudo** | nada | **gargalo** — o portão da memória vive aqui |
| **L2 Dado** | `doctor` ⇒ 106,9 MiB | ⛔ não copiável | o vault | 1 | **toda** a resposta | **um re-index inteiro** | **espinho** — ⚠️ é o H-1 |

⇒ **Ler a matriz de cima para baixo** diz onde está o estrangulamento: **L1 (o `Turn`) e
L2 (o dado)**. **De baixo para cima** diz o que acontece quando o chão muda: em **L2**, o
chão (o vault) muda ⇒ **re-index** ⇒ e sem o H-1 **ninguém vê** que o índice ficou parcial.

⇒ ⚠️ **O `espinho` do L3 é o que hoje não está embrulhado:** o Serviço (grounding,
secção) depende do Modelo (o `Turn`) a **distância 1**, e o `Turn` muda quando o schema
muda ⇒ ⇒ **a costura L1↔L3 tem de ser o `turn.schema.json`**, e não o `Turn` em Python.
Hoje é o schema ✔ (embrulhado) ⇒ ⇒ **o que não está embrulhado é o L2** (o `edge_type`,
o `meta`, o `heading_path` — que são **colunas** do índice, não contrato).

### §1.3 · As costuras — as 4 perguntas

| # | Costura | O que atravessa | Em que formato | **Como falha** (o modo nomeado) | Quem apanha |
|---|---|---|---|---|---|
| **C1** | vault ⇄ índice | o ficheiro `.md` | o chunk + `embed_text` | *"o índice está parcial ⇒ a resposta é **correcta mas incompleta**"* | ⛔ **ninguém** — é a lacuna L0 (§11) |
| **C2** | retrieve ⇄ síntese | os trechos + o `prompt` | texto + os ids `[S1]` | *"o modelo não volta ⇒ `degraded: ["llm"]` e a resposta sai **vazia**"* | `athena/src/athena/answer.py:137` ⇒ degrada, não quebra ✅ |
| **C3** | síntese ⇄ journal | o `Turn` | `turn.schema.json` (JSON Schema 2020-12) | *"o `Turn` não valida ⇒ `degraded: ["contrato"]` e **o turno não é gravado**"* | `athena/src/athena/pipeline.py:239` ✅ |
| **C4** | pipeline ⇄ disco | a linha JSONL | append-only | *"a escrita falha ⇒ o turno **não existe** e a resposta sai na mesma"* | `athena/src/athena/pipeline.py:256` (`degraded: ["journal"]`) ✅ |
| **C5** | disco ⇄ portão | o `Turn` lido | JSONL | *"zero turnos ⇒ `ok=None` (**inconclusivo**), nunca verde"* | `athena/src/athena/gate.py:248` ✅ |
| **C6** | Telegram ⇄ Athena | o `update_id` + o texto | a mensagem do Bot API | *"o `initData` de outro bot ⇒ **401/404**"* | o portão owner-only do canal ✅ |
| **C7** | HTTP ⇄ Athena | o `Authorization: Bearer` | o token de `code_space/_secrets/` | *"o token errado ⇒ **401**"* | `athena/src/athena/service.py` ✅ |
| **C8** | indice ⇄ sintese | o chunk + a secção | `(note, chunk, heading, section)` | *"a secção não resolve ⇒ a âncora degrada para o **caminho cru**"* | ✅ **resolvido 2026-11-04** — `athena/src/athena/retrieve.py:100` (20/20) |

⚠️ **A costura que não tem modo de falha nomeado é uma costura que ainda não foi pensada.**
⇒ **C1 é a única sem dono** — e é a que custa mais (§11).

### §1.4 · O fluxo inverso — o que sobe

| o que sobe | a degradação que devia ter | o que aconteceu |
|---|---|---|
| a **degradação** do pipeline | 3 níveis: componente no `Turn` · auto-cura no `healing` · serviço no envelope | ✅ **2 dos 3 existem**: o componente (`degraded: [...]`) e o serviço (`{ok:false, degraded:[...]}`) |
| a **auto-cura** | o `healing[]` diz o que o motor tentou | ⛔ **nunca populado** — `athena/src/athena/health.py:44` levanta `NotImplementedError` ⇒ `athena/src/athena/pipeline.py:227` ⇒ `healing: []` em **100%** dos turnos |
| o **segredo** | nunca sai, nunca é impresso | ✅ `secret.leak` ⇒ *"token nao aparece em nenhum arquivo do repo"* (`doctor.py:254`) |

⇒ ⇒ **um nível declarado e nunca populado é um nível que não existe** ⇒ a degradação da
Athena tem **2** níveis, não 3 — e isso é uma **afirmação**, não uma medição.

### §1.5 · Os dois sentidos de leitura

- **De cima para baixo** (a dependência): *"quebrar o `Turn`, o que cai?"* ⇒ o `Client`, o
  portão e o journal — tudo o que está em cima do `schema.json`.
- **De baixo para cima** (a construção): *"para isto funcionar, o que tem de existir
  primeiro?"* ⇒ o vault ⇒ o índice ⇒ o motor ⇒ o `Turn` ⇒ o `pipeline` ⇒ a superfície.

⚠️ **Uma peça que só tem um dos sentidos está incompleta.** ⇒ e o erro tem nome: um
produto construído de baixo para cima sem o sentido de cima produz *"trabalho invisível"*
— é o que aconteceu com o **wheel** antes de 2026-11-04: o artefacto existia, e não
sabia fazer o que a árvore fazia (§4, item 16).

---

## §2 · A justificativa

### §2.1 · Porquê **7** portões (A-1..A-7) e não 2

Porque cada portão apanha uma **classe de falha disjunta** — e colapsar é perder a
cobertura, não simplificar o desenho:

| portão | o que apanha | **o que os outros não apanham** |
|---|---|---|
| **A-1** | a citação não existe, ou não tem sítio | o *conteúdo* da resposta — ninguém valida |
| **A-2** | a ordem dos candidatos é a do FTS por path | o *ranking* — o A-1 não olha para a ordem |
| **A-3** | o grounding **semântico** não sustenta a frase | o *veredito* — o A-1 só prova que o id existe |
| **A-4** | o braço do grafo **não adiciona** contexto | a *contribuição* — o A-2 só olha para a ordem |
| **A-5** | o turno 2 **não usa** o que o 1 aprendeu | a *aprendizagem* — o A-1 é por turno |
| **A-6** | derrubar o MCP **não degrada** | a *dependência* — o A-1 não sabe de rede |
| **A-7** | o `/stats` **não mostra** o `grounding_rate` | a *observabilidade* — o resto é invisível ao dono |

⇒ ⇒ **um portão único ("responde?")** passaria as **cinco** primeiras falhas ⇒ ⇒ o
**custo** de ter 7 é a manutenção; o **custo** de ter 1 é um falso-verde.

⚠️ **E o estado real:** **3** fecham (A-1 · A-2 · A-4, `athena gate --json` ⇒ `ok: true`,
2026-11-04) · **1** tem prova versionada mas **não** artefacto de runtime (**A-5** — o
`policy.json` não existe) · **3** são **insatisfazíveis** por peça ausente: **A-3** (o juiz
semântico não existe) · **A-6** (os detectores não existem) · **A-7** (o `/stats` do
canal não expõe o `grounding_rate`).

### §2.2 · Porquê o grounding **mecânico** é o piso

Porque o **semântico não existe** (`athena/src/athena/grounding.py:52` ⇒ `judge()` tem **0** importadores de
produção) e o piso tem de ser **fail-closed**: ⛔ **não** se pode exigir um veredito que
ninguém produz ⇒ ⇒ o piso é *"a citação que o modelo citou **existe** nos trechos que
lhe foram dados"*, e o `grounding.level` diz qual é o piso (`mechanical`).

⚠️ **A alternativa rejeitada:** *"esperar pelo juiz semântico e só depois ter o portão"* ⇒
crítica: **deixa o A-1 fora do caminho durante a espera** ⇒ responde-se sem âncora
verificável — exactamente o que o `product.md` §8 proíbe.

---

## §3 · A ponte que já existe

> *"O que já está pago?"* — a secção que mais trabalho poupa (R4) e **a que se salta**.

| # | O que **já** está pronto | Onde | Por que é a ponte |
|---|---|---|---|
| 1 | **O `turn.schema.json` É o desenho do produto final** | `contracts/turn.schema.json` · [ADR-0039](./adr/ADR-0039-o-caminho-do-produto.md) | não há um "modelo do produto" à parte — o contrato **é** o modelo |
| 2 | **O `NoteMeta` já filtra** | `athena/src/athena/applicability.py` | filtra por `status` e por prefixo de path ⇒ a **segunda dimensão** do dado já existe |
| 3 | **A postura de exposição e o read-only já decididos** | [ADR-0035](./adr/ADR-0035-a-postura-de-exposicao.md) · [ADR-0038](./adr/ADR-0038-o-read-only-e-enforcement-do-gateway.md) | o gate do gateway **não** precisa de ser desenhado — precisa de ser escrito |
| 4 | **O MCP já responde com 51 tools** | `doctor` ⇒ `mcp.plano_dados` HTTP 200, `protocolVersion 2024-11-05` | 24 `read` · 5 `guarded` · 22 `write` (`tool-allowlist.json`, `_date: 2026-10-26`) |
| 5 | **O `doctor` mede o plano de dados, não a superfície** | `athena/src/athena/core/doctor.py:228` | 15 checks · POST `initialize` ⇒ uma superfície viva sem bearer **passa** — que é o correcto |
| 6 | **O portão da memória tem duas provas** | [ADR-0041](./adr/ADR-0041-o-portao-da-memoria-com-limite-declarado.md) | a verdade (o registo real) e a regressão (a amostra versionada) ⇒ **a CI já tem o que ler** |
| 7 | **O `eval` já barra por omissão** | `athena eval measure` ⇒ `rc=1` | o falso-verde do exit code **está fechado** desde 2026-11-01 |
| 8 | **A porta de SQLite já tem um drill de restore provado** | `bridge/scripts/agent_db_maintenance.py` (deep-dive D6) | a peça difícil (o backup) está feita |
| 9 | ✅ **O wheel já é a forma da árvore** | [ADR-0042](./adr/ADR-0042-o-artefacto-com-a-forma-da-arvore.md) | medido **por execução**: `validate_all() -> [True, True, True]` e 1 turno gravado a partir do artefacto ⇒ **o contentor não precisa de redesenho** |
| 10 | ✅ **O cliente do modelo já vive dentro do pacote** | `athena/src/athena/llm.py` | ⇒ o **núcleo** não depende do transporte ⇒ **0** imports de `telegram_channel` fora de `athena/src/athena/channel.py` |

⇒ ⇒ **10 peças já pagas.** ⚠️ E a que é a mais barata de todas: o **produto final já
tinha a sua forma escrita** — o `schema.json` — ⇒ a peça que faltava não era o
**desenho**, era a **costura** entre o desenho e o artefacto (§4, item 16).

---

## §4 · O que está quebrado agora

> **Evidência**, não impressão: `file:line`, número, data.

| # | O defeito | A evidência (2026-11-04) | O custo |
|---|---|---|---|
| **1** | ⛔ **O grounding semântico não existe** | `athena/src/athena/grounding.py:52` — `judge()` tem **0** importadores de produção | o `grounding.level` é `mechanical` ⇒ o veredito prova que a citação **existe**, não que **sustenta** |
| **2** | ⛔ **O índice não tem `edge_type`** | a tabela `edges` tem **4** colunas (`src_id, dst_raw, dst_id, dst_norm`); **2239 de 6231** arestas (35,9%) **não resolvem** | o alcance do braço graph é **64%** do declarado, **em silêncio** |
| **3** | ⛔ **`heading_path` é 100% NULL** | declarado no schema, nunca escrito ⇒ **13509 de 13509** NULL | usá-lo exige **re-index** ⇒ fica para depois |
| **4** | ⛔ **O braço denso não tem vetores** | `vec_chunk_chunks` = **0** linhas | `degraded: dense` é **estrutural**, não configuração |
| **5** | ⛔ **`meta` está vazio** | **0** linhas | a divergência **1536/1024** não é resolvível pelo índice |
| **6** | ⛔ **Não há snapshot verificado do corpus (H-1)** | o share serve **leituras curtas** ⇒ 118 de 120 notas amostradas batem no sha256, mas o truncamento é **1** ficheiro em 120 | ⛔ **nenhuma camada acima vê** que o índice está parcial ⇒ o §11 é a lacuna |
| **7** | ⚠️ **A qualidade do retrieval está abaixo do alvo** | `recall_at_20` = **0,3810** (alvo ≥ 0,80) · 2 medições em 2026-11-04 | o `eval` **barra** (`rc=1`) ⇒ o portão está vermelho **por omissão** (isto é o bom: o gate sabe falhar) |
| **8** | ⚠️ **M3 e M4 são stubs** | `athena/src/athena/core/memory.py:144,159` — `NotImplementedError` | o **A-5** não tem chão: o `policy.json` não é gravado em runtime |
| **9** | ⚠️ **Os detectores de auto-cura não existem** | `athena/src/athena/health.py:44` — `NotImplementedError` | `healing: []` em 100% dos turnos ⇒ **um dos 3 níveis de degradação não existe** |
| **10** | ⚠️ **As duas políticas são controlos sem consumidor** | o `tool-allowlist.json` e o `read_only_tools` são **validados** (5 regras, 5 testes) e **não têm quem os obedça** (grep em 5 escopos) | o read-only é uma **allowlist declarada**, não uma propriedade ⇒ a enforcement tem de viver **à frente** do MCP (ADR-0038) |
| **11** | ⚠️ **141 notas (10,7%) com `n_chunks=0`** | censo `sqlite3` em `mode=ro` | invisíveis a **qualquer** braço ⇒ a cobertura é menor do que o número de notas |
| **12** | ⚠️ **O vault contém-se a si mesmo** | **815** `.md` duplicados no nível de topo (`notas_estudo/notas_estudo/`), **1** indexado | o número "2206" do repo está **inflado** ⇒ o índice tem **1321** notas |
| **13** | ⚠️ **O `scripts/count-requirements.py` não está rastreado** | vive em `scripts/` (raiz), git-ignored | o número dos **62** REQs é **estado de máquina**, não de repo ⇒ um clone não reconta |
| **14** | ⚠️ **`athena/product.md:8` diz "⛔ sem código de produção"** | **nunca foi verdade** — o `product.md` entrou no mesmo commit que criou os 30 `.py` | o cartão do topo mente sobre o estado |
| **15** | ⚠️ **`bot.py` não é o bot** | `athena/src/athena/bot.py:31` — `NotImplementedError` | a superfície viva é `telegram_channel` ⇒ ler o `bot.py` é ler uma **decoy** |
| **16** | ✅ **O artefacto não sabia o que a árvore sabia** — **FECHADO hoje** | antes: `validate_all() -> [False, False, False]`, `validate_turn_instance -> ['arquivo ausente: …']`, **nenhum turno gravado**, a resposta **vazia** ⇒ agora: `[True, True, True]`, `[]`, **1 turno**, `athena.llm` presente | ⇒ ⇒ o **L8** fecha: a forma do artefacto **é** a forma do runtime |
| **17** | ✅ **A citação aponta para o ficheiro, não para o sítio** — **FECHADO hoje** | antes: **767 de 13509** chunks (5,7%) nasciam sem secção (613 de *frontmatter* + 153 de *preâmbulo*) ⇒ agora: **20 de 20** com `caminho#secao` | ⇒ ⇒ o `A-1` passou a exigir o `#` — o formato que o schema **já declarava** |
| **18** | ✅ **O núcleo importava o transporte** — **FECHADO hoje** | `athena/src/athena/answer.py:128` importava `telegram_channel.llm` ⇒ uma seta para **cima** ⇒ agora importa `athena.llm` ⇒ **0** imports de `telegram_channel` fora de `athena/src/athena/channel.py` | ⇒ ⇒ **4 remendos de `PYTHONPATH` removidos** (a suite · o supervisor · a superfície HTTP — um deles **morto**) |
| **19** | ⚠️ **A `docs-check` está vermelha** | **8** citações quebradas: **6** desde 31/10 (escopos `hefesto/` e `telegram/`) e **2** em ficheiros editados hoje | o portão de documentação é **vermelho** ⇒ nenhuma citação nova deve entrar sem data |

⇒ **O resumo em uma frase:** *o desenho está certo e o contrato está escrito; o que falta são as **provas** — o grounding semântico, o snapshot do corpus e o vetor denso.*

---

## §5 · O inventário

| Veredito | O quê | Onde | Porquê (a razão, por linha) |
|---|---|---|---|
| **KEEP** | o `turn.schema.json` | `contracts/` | **é** o desenho do produto final ⇒ mudar o contrato é mudar o produto |
| **KEEP** | o `athena/retrieval/vaultsearch.py` (1 ficheiro) | `retrieval/` | o motor é um ficheiro; o resto da pasta é **estado** e **prosa** |
| **KEEP** | o `doctor` (15 checks) | `core/doctor.py` | mede o **plano de dados**, não a superfície ⇒ é o instrumento certo |
| **KEEP** | o portão da memória (2 provas) | `gate.py` | provam o mesmo código sobre inputs diferentes ⇒ a CI já tem o que ler |
| **KEEP** | o `eval` como **barreira** | `athena/src/athena/eval/measure.py` | barra por omissão ⇒ o gate sabe falhar (o contra-exemplo mais caro do repo era o oposto) |
| **KEEP** | o `athena/src/athena/applicability.py` (`NoteMeta`) | `src/athena/` | filtra por `status` e por prefixo ⇒ é a **segunda dimensão** do dado, já feita |
| **MOVE** | o cliente do modelo | `telegram/src/telegram_channel/llm.py` ⇒ **`athena/src/athena/llm.py`** | o núcleo **não** pode depender do transporte ⇒ **feito 2026-11-04**; o destino final é **um** cliente (quando os repos se separarem, ADR-0040 D-2) |
| **MOVE** | o `scripts/count-requirements.py` | `scripts/` (git-ignored) ⇒ **rastreado** | o número dos REQs tem de ser de repo, não de máquina ⇒ **pendente** |
| **DROP** | `cite.anchor_for` | `athena/src/athena/cite.py` | era um **TODO com 0 chamadores** ⇒ o `PLAN-phases` media **código morto** ⇒ o corpo fica no `CORRECTION-LOG` (entrada de 2026-11-04) e a verdade está em `citation_from_candidate` |
| **DROP** | `paths.docs_dir` · `specs_dir` · `adr_dir` · `ops_dir` · `src_dir` | `core/paths.py` | **0** chamadores ⇒ e no artefacto apontavam para directorios que o wheel **não leva** ⇒ armadilhas ⇒ **removidos 2026-11-04** |
| **DROP** | o remendo de `PYTHONPATH` da superfície HTTP | `athena/src/athena/service.py` | **morto** desde que o cliente do modelo saiu do escopo do canal ⇒ **removido 2026-11-04** |
| **NOVO** | o **gate de divergência** entre as duas cópias do cliente | o escopo que o decide | ⛔ **não existe** ⇒ as duas podem divergir em silêncio ⇒ é uma **decisão do dono** (§10, D-5) |
| **NOVO** | o **H-1** — o snapshot verificado do corpus | `athena/scripts/` | ⛔ **não existe** ⇒ é a **L0** (§11) |
| **NOVO** | o `edge_type` + o `meta` (modelo + dimensão) | o motor, e um **re-index** | o RRF não pesa a vizinhança; a divergência 1536/1024 não é resolvível pelo índice |
| **NOVO** | o **grounding semântico** | `grounding.py` | o A-3 ⇒ **a única** peça que falta para o veredito deixar de ser mecânico |

⚠️ **`apagar` e `deixar de publicar` são coisas diferentes** (R): o `DROP` diz **onde fica
o corpo** — o `cite.anchor_for` fica no `CORRECTION-LOG`; os 4 resolvers mortos ficam no
`git diff` e na entrada do log; o remendo morto fica no histórico.

---

## §6 · O recorte do dia zero

> *O que entra agora, o que fica depois, e **onde está a linha**.*

**Entra:**
1. O **corpus indexado num store**, com chunking de pesquisa ⇒ já está (106,9 MiB).
2. A **busca híbrida** (BM25 + denso + grafo, fundida por RRF) ⇒ já está; ⚠️ o braço
   denso **não** (item 4 do §4).
3. A **consulta por Telegram**, **local**, com **citação ancorada** ⇒ já está e foi
   fechado hoje (20/20 com `caminho#secao`).
4. O **portão** que diz o que é verdade e **declara o seu limite** ⇒ já está
   (`athena gate --json` ⇒ `ok: true`, com o limite escrito).
5. O **artefacto** com a forma da árvore ⇒ já está (ADR-0042).

**Fica fora (e porquê):**

| O quê | Porquê fica fora do dia zero |
|---|---|
| o **cluster** | é **projetado, não construído** (ADR-0036) e o gatilho **ainda não está escrito** |
| a **escrita contínua** no vault | ⛔ **não há writer declarado** por via (§10, D-3) ⇒ construir escrita antes do writer é construir **dois** writers |
| o **auto-research** | é a **primeira** vez que estender o harness se justifica ⇒ tem de ser a primeira **justificável**, não a primeira por hábito |
| a **camada densa** de pesquisa | depende do **provider** e da **dimensão** (§10, D-1) ⇒ e o `eval` tem de medir antes |

⇒ **A linha entre o dia zero e o resto:** *"tudo o que precisa de um writer que não seja
o `pipeline` fica fora"* ⇒ ⇒ o cluster, a escrita contínua e o auto-research ficam
**fora por esta regra**, não por dificuldade.

---

## §7 · A perspectiva de evolução

| fase | o que desbloqueia | o que a fase entrega |
|---|---|---|
| **Dia zero** (já) | — | o corpus indexado · a busca híbrida · a resposta com citação · o portão · o artefacto |
| **Fase 1** — a **qualidade do retrieval** | o **provider** + a **dimensão** decide (§10, D-1) ⇒ e o `eval` mede | `recall_at_20` ≥ **0,80** ⇒ o `eval` deixa de barrar ⇒ o A-4 deixa de ser o único braço que trabalha |
| **Fase 2** — a **escrita contínua** pelas **vias declaradas** | o **writer** de cada via está nomeado (§10, D-3) | o vault deixa de ser só-leitura ⇒ e `/write` deixa de ser um rascunho órfão |
| **Ideal** — a **camada densa** de pesquisa, com o **gatilho do cluster ESCRITO** | o gatilho em texto (ADR-0036 D3) | o braço denso pesa a vizinhança; o `edge_type` distingue wikilink de fuzzy; o cluster tem **um** critério |

⇒ ⚠️ **A ordem justifica-se pelo que desbloqueia, não pela dificuldade** (L17): a Fase 1
depende de uma decisão do dono (o provider) ⇒ **não há passo técnico antes dela** ⇒ e
isso significa que a Fase 1 **começa com uma pergunta**, não com uma tarefa.

---

## §8 · Os passos

> Cada `PASS` é **falsificável numa execução** e tem de ser **vermelho** quando falha (L14).

| # | O passo | O `PASS` (vermelho quando falha) | Hoje |
|---|---|---|---|
| **1** | O **grounding semântico** | `judge()` tem ≥ **1** importador de produção **e** um turno real sai com `grounding.level == "semantic"` ⇒ **vermelho** enquanto `grounding.level` for `mechanical` | ⛔ |
| **2** | A **âncora com sítio** | 20 de 20 entradas de `evidence[]` com `caminho#secao` **e** a secção a resolver no ficheiro ⇒ **vermelho** se uma descer ao caminho cru | ✅ **2026-11-04** |
| **3** | O **artefacto** com a forma da árvore | `python -m build --wheel` ⇒ extrair ⇒ `validate_all() -> [True, True, True]` **e** `validate_turn_instance -> []` **e** 1 turno gravado **a partir do wheel** ⇒ **vermelho** em qualquer `False` | ✅ **2026-11-04** |
| **4** | O **guarda da dependência** | `pytest athena/tests/test_packaging.py` ⇒ **0** imports de `telegram_channel` fora de `athena/src/athena/channel.py` ⇒ **e** o `force-include` = a lista dos `_asset("...")` ⇒ **vermelho** em qualquer infração | ✅ **2026-11-04** |
| **5** | O **braço denso** | `vec_chunk_chunks` > **0** **e** um turno real sai **sem** `degraded: ["dense"]` ⇒ **vermelho** enquanto a linha for 0 | ⛔ |
| **6** | A **semântica do grafo** | **0** arestas com `dst_id` NULL (hoje: **2239**) **e** a coluna `edge_type` existe ⇒ **vermelho** enquanto houver arestas mortas | ⛔ |
| **7** | O **H-1** (o snapshot verificado) | o `eval` corre contra um snapshot com sha256 verificado nas duas pontas **e** `recall_at_20` ≥ **0,80** ⇒ **vermelho** enquanto o `eval` barrar | ⛔ |
| **8** | O **A-5** (a memória que aprende) | `policy.json` é gravado em runtime por `PolicyStore.save` (**1** chamador de produção) **e** o turno 2 muda o plano do turno 1 ⇒ **vermelho** enquanto `degraded: []` e `policy.json` não existir | ⛔ |
| **9** | A **auto-cura** | `health.detect()` devolve `SH-1..SH-4` **e** um turno real sai com `healing` **não vazio** ⇒ **vermelho** enquanto `athena/src/athena/health.py:44` levantar | ⛔ |
| **10** | O **portão num ambiente limpo** | `pip install` do wheel numa venv vazia ⇒ `athena doctor --json` ⇒ `ok: true` **sem** a árvore ao lado ⇒ **vermelho** se algo resolver para a árvore | ⛔ |

⚠️ **A ordem**: os passos **2, 3 e 4 estão fechados** ⇒ os **7** que faltam estão
**todos** por um de três portões: o **grounding** (1), o **dado** (5, 6, 7) e a
**memória** (8, 9) ⇒ ⇒ ⇒ **três** alavancas, não sete.

---

## §9 · Fora de escopo

| O quê | Porquê |
|---|---|
| o **cluster** | **projetado, não construído** (ADR-0036); o gatilho não está escrito |
| a **escrita contínua** no vault | não há **writer** declarado por via (§10, D-3) ⇒ e `/write` hoje cria um rascunho aprovado pelo dono |
| o **auto-research** | a primeira extensão do harness tem de ser a primeira **justificável** |
| a **camada de serviço** (a "FASE 10 · DELIVERY") | é **cross-scope** (ADR-0034) ⇒ a disciplina é do repo, não da Athena |
| o **conteúdo servido** pela rota pública | o dono adiou explicitamente (*"don't know… need to deep inspect"*) ⇒ a **ADR-0035** fica 🟡 |
| o **`bridge/`** e o **`devbox/`** | são **outras verticais** (V1 e V0) ⇒ anti-contaminação |
| o **`knowledge/`** | é um **serviço** (V1.1), não um produto ⇒ e o servidor é um **bundle externo** que o repo não pode patchar |
| a **enforcement** do read-only | a **casa** do gateway é uma decisão de outro repo (ADR-0038 D4) ⇒ a Athena **exige**, não **cura** |

---

## §10 · As decisões do dono

> Cada uma com **default provisório** (ADR-0027) e **★ recomendação**.

### D-1 · A dimensão e o provider de embeddings

| | |
|---|---|
| **A pergunta** | **1536 ou 1024**? (e quem paga a chave do provider semântico?) |
| **O medido** | o índice tem `EMBED_DIM = 1536` (`athena/retrieval/vaultsearch.py:20`); a decisão D-3 (bge-m3) diz **1024**; **nenhuma das duas foi executada**; e `meta` tem **0** linhas ⇒ a divergência não é resolvível pelo índice |
| **O default** | **1024** (bge-m3) — é a decisão escrita e o provider é local ⇒ o custo da chave é **zero** |
| **★ recomendação** | **1024**, e **local** (o `Ollama` no PC): a chave é uma dependência externa que o repo não pode assumir; e a divergência **tem de desaparecer** ⇒ `meta` passa a gravar modelo + dimensão no re-index, e `EMBED_DIM` passa a **ler de `meta`** (⇒ a fonte única) |
| **O que destrava** | o `eval` a medir com um provider real ⇒ e o passo 5 (§8) |

### D-2 · A ontologia do corpus

| | |
|---|---|
| **A pergunta** | os **10 kinds** chegam, ou há formas que não cabem em nenhum kind? |
| **O medido** | o `NoteMeta` **já** filtra por `status` e por prefixo de path (`athena/src/athena/applicability.py`) ⇒ a **segunda dimensão** do dado já existe; e o vault tem **2206** `.md` (o `doctor`, 2026-11-04) dos quais **1321** indexados — e **815** são o vault a repetir-se a si mesmo |
| **O default** | os 10 kinds **servem** — porque **ninguém** mediu uma forma que não caiba ⇒ e o filtro é por `status`/prefixo, não por kind |
| **★ recomendação** | **não** se mexe na ontologia antes do `eval` medir: o gap mais barato é o **filtro por frontmatter** (o dado **já está** indexado — 1007 de 1321 notas com frontmatter) ⇒ ⇒ a ontologia só se revê **depois** do provider, com números |
| **O que destrava** | o passo 7 (§8) |

### D-3 · A escrita contínua: quais vias, e quem é o writer

| | |
|---|---|
| **A pergunta** | **quais** vias, e **quem** é o writer de cada uma? (uma só, ou uma por via?) |
| **O medido** | hoje **não há** escrita contínua: o vault é a fonte, o índice é derivado e **read-only** (`athena/src/athena/retrieve.py:191`); a única escrita é o `/write` → rascunho → aprovação do dono (`athena/src/athena/channel.py:173-187`, medido 2026-10-30) |
| **O default** | **um** writer por via, e o `pipeline` **não** é writer do vault ⇒ ⇒ cada via nova entra com o seu writer nomeado **antes** do código |
| **★ recomendação** | **uma** via primeiro, **com** o writer nomeado: o `sync` (o índice é derivado ⇒ quem escreve o índice é o `vaultsearch.py --build`, **já é**); a via do dono (`/write` → rascunho → aprovação) **já é** a segunda ⇒ ⇒ **o dia zero não precisa de uma via nova** — precisa de **declarar** as duas que já existem |
| **O que destrava** | a Fase 2 (§7) |

### D-4 · O auto-research: skill, harness ou pipeline

| | |
|---|---|
| **A pergunta** | *skill*, *harness*, ou *pipeline* próprio? |
| **O default** | **nenhum** — o gatilho do cluster não está escrito ⇒ e o `omo`/`pi` já são o harness (ADR-0030) ⇒ um pipeline próprio seria **um segundo orquestrador** |
| **★ recomendação** | **skill** (dentro do harness que já existe), e **só** quando o gatilho estiver escrito ⇒ ⇒ é a **primeira** extensão do harness que se justifica ⇒ tem de ser a primeira **justificável** |
| **O que destrava** | o gatilho em texto (ADR-0036 D3) |

### D-5 · O gate de divergência entre as duas cópias do cliente do modelo

| | |
|---|---|
| **A pergunta** | as duas cópias (`athena/src/athena/llm.py` e `telegram/src/telegram_channel/llm.py`) — **qual é a fonte**? |
| **O medido** | ⛔ **não existe** gate nenhum ⇒ as duas podem divergir em silêncio (modelo · timeout · formato do erro); e **as duas são necessárias** (o canal usa a sua no health: `telegram/ops/telegram_channel.service.py:90`) |
| **O default** | **nenhuma** correcção ao cliente do canal é assumida válida na Athena ⇒ ⇒ a Athena tem a sua, e o canal tem a dele |
| **★ recomendação** | **escrever o gate** (comparar os dois, falhar em `rc != 0`) — porque o ADR-0040 D-5 promete a herança pelo **método**, e **o método sem gate é só uma promessa**; ⇒ e a alternativa (esperar pela separação dos repos e ficar com **um** cliente) **depende** de uma execução que ainda não aconteceu |
| **O que destrava** | a decisão do dono |

### D-6 · A citação: secção ou ficheiro? (e o `origin`/`device`)

| | |
|---|---|
| **A pergunta** | a citação passa a apontar para a **secção** ou fica no ficheiro? E, com **dois** eixos nomeados (dono = `chat_id`, aparelho = `origin`/`device`), **o que** se filtra por cada um? |
| **O medido** | ✅ **a secção está feita** (2026-11-04): `retrieve._resolve_sections` (`athena/src/athena/retrieve.py:100`) ⇒ 20/20 com `caminho#secao`, **sem re-index** ⇒ o custo do anchor determinístico foi **zero** (frontmatter ⇒ `"frontmatter"`; preâmbulo ⇒ o primeiro heading abaixo; nota sem headings ⇒ o título) ⇒ ⇒ **a pergunta da secção está respondida** |
| **O default (o que falta)** | o `origin`/`device` **não tem dono**: o `NoteMeta` filtra por `status` e por **prefixo de path** — e o prefixo **é** a dimensão do aparelho ⇒ ⇒ o eixo do aparelho **já existe**, mas não está **nomeado** como tal |
| **★ recomendação** | `chat_id` = **tenancy** (quem pergunta) · `origin`/`device` = **a segunda dimensão do dado** (que notas este aparelho vê) ⇒ ⇒ nomear as duas e **não** confundi-las: a tenancy filtra **quem**, o `origin` filtra **o quê** |
| **O que destrava** | a ADR-0038 (a enforcement do gateway, que precisa de saber as duas) |

---

## §11 · As camadas de falha

| Camada | Apanha o quê | Custo | Quando |
|---|---|---|---|
| **L0 · o H-1 (snapshot verificado do corpus)** | o índice **parcial** · o truncamento · o `embed_hash` divergente | segundos | a cada re-index |
| **L0' · o gate da citação** (A-1) | a citação inventada · a âncora sem sítio | segundos | a cada turno |
| **L0'' · o gate da dependência** (`athena/tests/test_packaging.py`) | o núcleo a importar o transporte · o `force-include` a divergir do runtime | segundos | a cada commit |
| **L1 · a suite** | a regressão de comportamento | minutos | a cada commit |
| **L2 · o `doctor`** | o MCP responde · o índice existe · o estado é gravável · o segredo não vaza | segundos | a cada arranque |
| **L2' · o `gate` da memória** | as propriedades do que foi gravado · a **ausência** (zero turnos ⇒ `ok=None`) | segundos | a cada turno |
| **L3 · o `eval`** | a qualidade do retrieval (`recall_at_20` = 0,3810 contra o alvo 0,80) | minutos | a cada medição |
| **L3' · a métrica viva** | *o `grounding_rate` que o dono vê* (A-7) — ⛔ **não exposto** | — | — |

⚠️ **A regra da grelha:** *a falha tem de ser apanhada pela **camada mais barata** que a
consegue ver.* ⇒ ⇒ **não é a soma das camadas — é a ausência de lacunas.**

⇒ **A lacuna (L13) — o que NÃO tem ninguém que o apanhe:** **6** lacunas (a lente **L13**
do molde) ⇒ das quais **4** (1, 3, 4, 5) fecham com **um re-index** e **um** ficheiro novo.
⇒ a tabela, o `PASS` de cada uma e as **3 alavancas** que as fecham estão em
[`ARCHITECTURE-anexo.md`](./ARCHITECTURE-anexo.md) ⇒ ⇒ **as 6 lacunas são o próximo ciclo.**

---

## §12 · Referências

**O molde e o guião**
- [`../../docs/TEMPLATE-stack-map.md`](../../docs/TEMPLATE-stack-map.md) — o molde (as 12 secções · a escada · a matriz · as costuras · as 19 lentes)
- [`../../docs/PROMPTS-agentes-isolados.md`](../../docs/PROMPTS-agentes-isolados.md) §2 — o prompt desta peça · §2bis — o guião de 8 perguntas
- [`../../docs/DESIGN-SYSTEM.html`](../../docs/DESIGN-SYSTEM.html) — o mapa vivo (10 camadas · 12 costuras · 9 escopos)
- [`../../docs/DESIGN-ATHENA.html`](../../docs/DESIGN-ATHENA.html) — a anatomia visual (do Telegram ao vault)

**As decisões (o registo)**
- [`./adr/ADR-0039-o-caminho-do-produto.md`](./adr/ADR-0039-o-caminho-do-produto.md) — o caminho do produto (D1–D7)
- [`./adr/ADR-0041-o-portao-da-memoria-com-limite-declarado.md`](./adr/ADR-0041-o-portao-da-memoria-com-limite-declarado.md) — o portão (D8–D10)
- [`./adr/ADR-0042-o-artefacto-com-a-forma-da-arvore.md`](./adr/ADR-0042-o-artefacto-com-a-forma-da-arvore.md) — o artefacto (D1–D6)
- [`./adr/ADR-0035-a-postura-de-exposicao.md`](./adr/ADR-0035-a-postura-de-exposicao.md) · [`./adr/ADR-0038-o-read-only-e-enforcement-do-gateway.md`](./adr/ADR-0038-o-read-only-e-enforcement-do-gateway.md) — a exposição e a enforcement
- [`../../docs/adr/ADR-0017-um-registro-canonico-de-decisoes.md`](../../docs/adr/ADR-0017-um-registro-canonico-de-decisoes.md) · [`../../docs/adr/ADR-0018-as-tags-vertical-tipo-e-fase.md`](../../docs/adr/ADR-0018-as-tags-vertical-tipo-e-fase.md) — o registo e os três eixos
- [`../../docs/adr/00_INDEX.md`](../../docs/adr/00_INDEX.md) — o registo canónico (e a ADR-0027, o **default provisório**)

**O registo de execução e o de arbitragem**
- [`./PLAN-phases.md`](./PLAN-phases.md) — os 62 REQs, as 10 fases, os 7 portões
- [`./requirements/00_INDEX.md`](./requirements/00_INDEX.md) · [`./requirements/09-decisoes-abertas.md`](./requirements/09-decisoes-abertas.md) — o pacote de requisitos e a folha de assinatura
- [`../../docs/CORRECTION-LOG.md`](../../docs/CORRECTION-LOG.md) — a fonte de arbitragem (**265** entradas, 2026-11-04)
- [`./DESIGN-drilldown.md`](./DESIGN-drilldown.md) · [`./TECH.md`](./TECH.md) — o desenho das 7 camadas contra o código · a técnica-ponte

**O código (as medições desta peça)**
- `athena/src/athena/pipeline.py:181,184,227,239,256` — a pipeline · o journal · a auto-cura · as degradações
- `athena/src/athena/answer.py:128,137,142` — o cliente do modelo · as degradações `llm` e `grounding`
- `athena/src/athena/retrieve.py:100,176,180,191` — a secção · as degradações `motor` e `indice` · o `mode=ro`
- `athena/src/athena/grounding.py:52` · `athena/src/athena/health.py:44` · `athena/src/athena/bot.py:31` — o juiz semântico · os detectores · o stub do bot
- `athena/src/athena/core/paths.py:37,41` · `athena/pyproject.toml:44-47` · `athena/src/athena/llm.py` — a resolução · o `force-include` · o cliente
- `athena/src/athena/core/contracts.py:83` · `athena/src/athena/core/memory.py:144,159` · `athena/src/athena/channel.py:23-26` — a validação da instância · os stubs M3/M4 · o seam do canal
- `athena/src/athena/core/doctor.py:157,168,182,228,254` — o motor · o índice · o estado · o MCP · o segredo
- `athena/tests/test_packaging.py` · `athena/tests/fixtures/turns.sample.jsonl` — o gate do artefacto · a regressão versionada

**Os instrumentos (como reproduzir cada número)**
⇒ a tabela completa, com a data de cada medição, está em
[`ARCHITECTURE-anexo.md`](./ARCHITECTURE-anexo.md) §C.
