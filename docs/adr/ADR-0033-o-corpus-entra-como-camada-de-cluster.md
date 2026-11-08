# ADR-0033 — O corpus dos chats entra como camada de cluster

> **Status:** 🟡 **proposto** — decisão do dono em **2026-11-02** (por redigir) · **Data:** 2026-11-02 · **Decisor:** dono
> **Escopo:** o que é um *requisito* e onde entra o material que o dono produziu fora do repo ·
> ⚠️ Esta ADR **não** decide eixo de tag (é a [ADR-0018](../../../docs/adr/ADR-0018-as-tags-vertical-tipo-e-fase.md)),
> nem a família de ids (é a [ADR-0038](./ADR-0038-o-read-only-e-enforcement-do-gateway.md) D4).
> **Marca de evidência:** `✅ verificado` · `⚠️ crido, não provado` · `❌ falsificado` · `⛔ ausente`

---

## Contexto

O transcript do dono tem **33 turnos `### USER`** (medido 2026-11-02, `grep -n "^### USER"`),
em `chat-telegram orchestration_.txt` (6 811 linhas) e `chat-branch·Meta Vibe Coding Mobile.txt`
(439 linhas).

O [`../../../docs/SOURCES.md`](../../../docs/SOURCES.md) §1 **classifica-os**:

> *"os turnos 1–19 (L1–L1047) são requisitos de produto; os turnos 20–33 (L1048–L6811, ~84% do
> arquivo) são **Q&A genérico de infraestrutura** (Redis, Postgres, Pydantic, FastAPI, circuit
> breaker, `pg_stat_statements`)"*

⚠️ **Essa classificação é uma decisão de escopo — e o dono nunca a assinou.** Ela é datada de
31/10 e não tem assinatura; o índice da ADR não a refere; e ninguém a pode contestar porque
**ninguém sabe que é uma decisão**.

Em 2026-11-02 o dono pediu *"toda a documentação completa … de todo o design systems,
arquitectura e transporte de dados, engenharia de serviços e pipeline …"* — e ao ser-lhe
apresentada a classificação, respondeu: **entram no corpus, marcados como camada de cluster.**

### ⚠️ A classificação de 31/10 é **grosseira**, e o repo provou-o

Os turnos **20–23** (L1048–L1584) **não** são infra genérica:

| turno | linha | o que o dono perguntou |
|---|---|---|
| 20 | `:1049` | *"Como implementar um visualizador local de grafos (graph viewer) para as notas, integrando com a arquitetura de agentes?"* |
| 21 | `:1108`–`:1112` | o fluxo **H.I.L.** com subpastas · bibliotecas JS de grafos · **como estruturar os dados das notas e conexões** · integração com FastAPI |
| 22 | `:1243`–`:1247` | persistência **SQLite** do visualizador · segurança ao integrar FastAPI com renderização JS · desempenho do H.I.L. |
| 23 | `:1585`–`:1589` | schema **SQLite** de versionamento · cache para acelerar o H.I.L. · validação e sanitização de inputs |

⇒ Esses turnos são **escopo da própria Athena** — e o `GAP-requirements.md` já os tinha
inserido na onda 1 (**A-05**, **A-06**, **A-08**, **A-10**). ⇒ **a classificação de 31/10 corta
um tópico ao meio:** separa *"o grafo"* (onda 1) de *"o SQLite do grafo"* (onda 2) como se
fossem coisas diferentes.

---

## Decisões

### D1 · Os turnos 20–33 **entram** no corpus

O corpus da Athena passa a ter **três ondas**, e não duas:

| onda | turnos | itens | natureza |
|---|---|---|---|
| **1 · produto** | 1–19 | 16 (`RQ-01..16`) | requisitos de produto |
| **2 · cluster** | 20–33 | 9 (`RQ-17..25`) | **perguntas de research** |
| **3 · dono** | 2026-11-02 | 11 (`RQ-26..36`) | a mensagem de hoje |

⇒ **A classificação de 31/10 fica datada como superada** — e a data é o que a torna
inofensiva: o [`../../../docs/SOURCES.md`](../../../docs/SOURCES.md) §1 passa a dizer que a
classificação original *foi* a de 31/10, e que em **2026-11-02** o dono a reclassificou.

### D2 · A onda 2 é **camada de cluster** e **não bloqueia** o single-player

Os 9 temas da onda 2 (visibilizador de grafo · H.I.L. · SQLite · segurança · cache Redis ·
Pydantic v2 · PostgreSQL · alta disponibilidade · observabilidade) são **perguntas de
implementação** — não pedidos de feature.

⇒ **O que eles são:** a **agenda de research** da camada de cluster, que a fase de specs (SDD)
vai responder.

⇒ **O que eles não são:** trabalho a fazer agora. O single-player **não** espera por nenhum
deles — e o `RFC` está inteiro: 62 REQs, 10 fases, 7 portões, nenhum deles dependente de
Redis ou Postgres.

### D3 · As **perguntas** entram; as **respostas** do transcript não

A onda 2 tem **39 perguntas** (14 turnos, medido 2026-11-02). O que o transcript **responde**
é conhecimento genérico do assistente — e o [`../../../docs/SOURCES.md`](../../../docs/SOURCES.md)
§2 já diz a regra: *"uma transcrição de chat é fonte primária do **desenho**, não da
**decisão**"*.

⇒ **O corpus guarda a pergunta** (com a origem `file:linha`) e **não** guarda a resposta como
decisão. ⇒ a research da fase seguinte **re-responde** com fontes primárias (a documentação
da tecnologia, o caso medido no repo), não com a resposta do chat.

### D4 · As perguntas repetem-se, e o corpus **agrupa por tema**

⚠️ **11 das 39 perguntas são de cache** (TTL, invalidação, consistência, concorrência,
event-driven) e **8 são de Pydantic v2**. ⇒ o corpus tem **9 temas**, não 39 itens.

⇒ **Um item do corpus é um tema, e carrega todas as suas origens.** ⇒ o número de itens do
corpus mede **temas**, e um tema repetido 11 vezes **não** é 11 requisitos: é **uma** pergunta
— e é a que mais pesa.

---

## Alternativas rejeitadas

| opção | por que foi rejeitada |
|---|---|
| **manter a classificação de 31/10** | é uma decisão de escopo **não assinada**, e o dono pediu hoje a camada que ela deixou de fora |
| **tratar a onda 2 como FASE da Athena** | a onda 2 **depende** do single-player, não o contrário — invertê-las viola a regra do bolo RAF |
| **fazer do transcript a fonte da resposta** | a resposta do chat é conhecimento genérico do assistente, e o `SOURCES.md` §2 proíbe decidir por transcript |
| **descartar as respostas e manter só as perguntas** | ✅ **isto é a D3** — é o que se fez |
| **um `RQ` por pergunta** | 39 perguntas ⇒ 39 ids, e 11 deles seriam o mesmo requisito |

---

## Consequências

**Gains**

- O corpus deixa de estar **desligado** de 84% do material que o dono produziu.
- A research da fase de specs **já sabe o que procurar** — e o que **não** procurar (o corpus
  diz explicitamente o que já está coberto).
- A classificação falsa fica **datada**, não apagada ⇒ quem a ler sabe que houve um arbitrador.

**Ruins**

- ⚠️ **A onda 2 é um número grande que não é trabalho.** 39 perguntas na documentação podem
  ser lidas como 39 tarefas. ⇒ o pacote tem de dizer, em cada linha, que são **perguntas**.
- ⚠️ **O `SOURCES.md` §1 deixa de ser verdade** ⇒ e ele é a fonte primária de dois transcripts.
  A correcção é **datada**, não silenciosa.

---

## O que faria esta decisão ser revista

| gatilho | o que dispara | o que muda |
|---|---|---|
| a 2.ª instância entrar em produção | a onda 2 deixa de ser research e passa a ser FASE | D2 |
| a fase de specs research responder a uma pergunta da onda 2 | o item sai de `⛔` e vira REQ | D1 |
| o dono pedir a volta atrás | a onda 2 sai do corpus; a decisão é **datada** | D1 |

---

## Referências

- [`../../../docs/SOURCES.md`](../../../docs/SOURCES.md) §1 (a classificação de 31/10, **superada
  em 2026-11-02**) · §2 (a regra: o transcript é fonte de **desenho**, não de **decisão**)
- [`../requirements/01-corpus.md`](../requirements/01-corpus.md) — o corpus e as 3 ondas
- [`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md) — D-9 (a
  família `RQ-<NN>`)
- [`../GAP-requirements.md`](../GAP-requirements.md) §1 — a onda 1 na vista anterior (A-01..A-16)
- [`../../../docs/adr/ADR-0017-um-registro-canonico-de-decisoes.md`](../../../docs/adr/ADR-0017-um-registro-canonico-de-decisoes.md)
  D2 — *cada ADR mora no pacote que o decide* ⇒ esta mora em `athena/docs/adr/`
