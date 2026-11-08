# 09 — As decisões abertas: a folha de assinatura

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`../../docs/REPORT-decisoes-e-perguntas-abertas.md`](../../../docs/REPORT-decisoes-e-perguntas-abertas.md)
> · [`../PLAN-phases.md`](../PLAN-phases.md) §14 (as OQ-1..OQ-12) ·
> [`../../../docs/adr/SEQUENCIA.md`](../../../docs/adr/SEQUENCIA.md) (a fila de assinatura do PMO)

---

## 0. Como se lê esta folha

Cada decisão tem: **a pergunta** · **as opções** · a **★ recomendação** · **o que destrava** ·
o **default enquanto não vem**.

> **Regra do repo:** *nenhuma decisão grande tomada sem o checklist acordado.* E:
> **uma decisão fechada por um agente é uma decisão roubada.** ⇒ tudo aqui sai `🟡 proposta`.

⚠️ **As decisões D-A a D-F já foram decididas pelo dono em 2026-11-02** e estão marcadas
**✅ decidida** — o que falta é **a redacção em ADR** (a folha de assinatura do PMO), não a
decisão. As **D-1 a D-10** abaixo são as que **ainda** esperam assinatura.

---

## 1. As decisões já tomadas (2026-11-02) — a redigir

| # | a decisão | quem | o que a redacção tem de dizer |
|---|---|---|---|
| **D-A** | os turnos 20–33 do transcript **entram no corpus** como **camada de cluster**, **não bloqueiam** o single-player | dono | reclassifica [`../../docs/SOURCES.md`](../../../docs/SOURCES.md) §1, que os classificava como *"Q&A genérico de infraestrutura"* — uma decisão de escopo **sem assinatura** |
| **D-B** | a Athena ganha a **FASE 10 · DELIVERY** (`REQ-AT-DEL-NN`); a disciplina CI/CD·TDD·SRE é **cross-scope** | dono | nenhum id existente é renomeado; a regra anti-contaminação fica intacta |
| **D-C** | a **postura de exposição**: tailnet privilegiado + leitor público read-only | dono | ⚠️ **o conteúdo servido fica explicitamente OPEN** — ver **D-1** |
| **D-D** | o **cluster é projetado, não construído**, com gatilho escrito | dono | ⚠️ **o texto do gatilho falta** — ver **D-5** |
| **D-E** | **ciclo completo fora do tailnet** — ler, perguntar e escrever; degradação **explícita** | dono | 4 caminhos: P0 tailnet · P1 Telegram · P2 pública · P3 snapshot |
| **D-F** | o **read-only passa a ser enforcement do gateway, provado por gate** | ⚠️ **derivado da medição** | **precisa de assinatura** — ver **D-2** |

### As 5 decisões do *grill* do caminho do produto (2026-11-02) — 🟡 **por redigir**

> Decididas pelo dono durante a **análise de sistemas** do código escrito (≈ 55 000 linhas, 8
> escopos) + sondas ao vivo. **Nenhuma delas depende das 8 decisões adiadas** ⇒ são executáveis
> já. A redacção é a [ADR-0039](../adr/ADR-0039-o-caminho-do-produto.md).

| # | a decisão | o que desbloqueia |
|---|---|---|
| **D-11** | **Uma pipeline só** — intake → plan → retrieve → síntese → grounding → **journal** numa função partilhada; o Telegram e o HTTP adaptam o formato | o `turns.jsonl` tem **um** formato e **um** escritor ⇒ o G2 e o G3 não voltam |
| **D-12** | **O runtime sobe ao schema** — o `turn.schema.json` **é** o desenho do produto final | **A-1 · A-2 · A-4** (e **A-5**, com o `plan` e o `subgraph`) |
| **D-13** | **A degradação tem 3 níveis** — `degraded` = **componente** · `healing` = **auto-cura** (SH-1..SH-4) · o envelope = **serviço** | ⇒ **zero** mudança cross-app; uma **excepção** ao D-12 (o enum do `degraded`) |
| **D-14** | **O intent classifica-se sem chamar modelo na maioria** — heurística local primeiro, modelo **só na dúvida** | o `intake` sai de órfão e ganha emprego (escolhe o plano) ⇒ **o bot não cala** |
| **D-15** | **O grounding: o mecânico é o piso, o semântico é o veredicto** | o **A-3 fecha literal** e o `product.md` §8 deixa de ser promessa vazia |

⇒ ⚠️ **E há um defect de deploy que NÃO é requisito** (medido 2026-11-02): o `@HefestoX540bot`
tem **12 comandos publicados** e **nenhum processo** ⇒ `/task` não responde. A cura é **subir o
`--surface bot`** — e é operação (PMO), não produto.

---

## 2. As decisões que esperam assinatura

### D-1 · O que a rota pública serve

> **A pergunta que o dono adiou:** *"don't know how at this point.. need to deep inspect"* — e a
> inspeção está feita ([`04-exposicao-e-enforcement.md`](./04-exposicao-e-enforcement.md)).

| opção | o que serve | o custo | o risco |
|---|---|---|---|
| **A · a projeção** | respostas, citações, títulos | **≈ 0** — já existe (`/v1/ask`) | o acervo fica atrás do tailnet |
| **B · corpo cifrado no cliente** | as notas, em ciphertext | um protocolo de sincronização inteiro | a chave vive no telefone |
| **C · corpo em claro** | as notas | ≈ 0 | ⚠️ **menor** que o risco já existente (o MCP já lê **e escreve**) |

**★ Recomendação: A** — e **B** para o "ler tudo offline", mas **como snapshot local
sincronizado pelo tailnet**, não como rota pública. ⇒ **C fica fora.**

**Destrava:** o desenho da rota pública · o ciclo de leitura do **RQ-28**.
**Default enquanto não vem:** **nenhuma rota pública existe** — e o default seguro é esse.

---

### D-2 · Onde vive a enforcement — e se a disciplina CI/CD·TDD·SRE é cross-scope

**★ Recomendação: um gateway à frente do MCP** (o servidor **não tem** modo read-only e é um
artefacto de release com sha256 fixo ⇒ não se pode patchear), **e** a disciplina de
CI/CD·TDD·SRE é **cross-scope** (decisão D-B), com a FASE 10 · DELIVERY a guardar só o que é
da Athena.

**Destrava:** o `REQ-AT-BASE-03` deixa de ser *"read-only por ausência de chamador"* e passa a
ser uma **propriedade verificada por gate** (o gate **tem de ser negativo** — R4 §4).
**Default enquanto não vem:** o single-player continua, **sem** rota pública.

---

### D-3 · O arbitrador dos portões A-1…A-7 e os defaults P-1…P-4

⚠️ **O mesmo conjunto de ids significa três coisas** (R8 §4.2). O
[`../../athena/product.md`](../../product.md) §8 e o [`../PLAN-phases.md`](../PLAN-phases.md)
§13.1 **concordam**; o [`../00_INDEX.md`](../00_INDEX.md) §1 é o desviante.

**★ Recomendação: o `product.md` §8 manda**, e o `00_INDEX.md` §1 passa a remissão.
E os defaults **P-1…P-4** (R8 §2) — que fecham a cadeia sem escrever 19 specs.

**Destrava:** a cadeia `corpus → REQ → spec → portão → prova` fica legível por 1 pessoa.
**Default enquanto não vem:** o `product.md` §8 (que é o mais antigo e o mais citado).

---

### D-4 · A colisão dos orquestradores

⚠️ A ADR-0030 da outra sessão diz *"O orquestrador é o Hefesto"*; o ADR-0019/0020 (assinados em
2026-11-01) criam o **PMO** como **V3**. **Não há remissão cruzada** — e as duas ADRs são do
**mesmo dia**.

**★ Recomendação: o PMO compõe *acima* do loop Ralph** (a resposta já está no ADR-0023 — *"o
DAG compõe acima do loop Ralph"*), e **ambos** os lados ganham a remissão explícita.

⚠️ **Não é uma edição à carta da outra sessão** — é uma remissão mútua, e **o dono arbitra**.

**Destrava:** a quem pertence o "roteador de harness" — e, com isso, a **FASE 10 · DELIVERY**.
**Default enquanto não vem:** cada ADR vale por si — e a ambiguidade fica.

---

### D-5 · O gatilho do cluster

⚠️ **Um gatilho sem texto é uma intenção** (R5 §6.2). Falta: **a condição mensurável** · **o que
destrava** · **o default enquanto não vem**.

**★ Recomendação:** gatilho = *"uma 2.ª instância a servir o mesmo acervo, em produção, durante
≥ 7 dias"* ⇒ destrava a camada de cluster (Postgres, cache distribuído, o `pg_stat_statements`
da RQ-23) e **não** antes.

**Destrava:** a **RQ-23** (PostgreSQL) e a **RQ-25** (observabilidade de BD) ficam
explicitamente adiadas — que é o que a decisão D-A já queria.
**Default enquanto não vem:** o single-player; a onda 2 fica como **agenda de research**.

---

### D-6 · O `edge_type` — e o valor exacto

⚠️ **O transcript discorda consigo mesmo:** `:1170` escreve `'dataview_tag'`, `:4544` escreve
`'dataview'`. E o próprio chat advertiu que **3 valores têm baixa cardinalidade**.

**★ Recomendação:** `wikilink` · `fuzzy_m4` · `dataview` (a variante da advertência, `:4544`),
**mais** a `weight` que o chat já propôs (`:1171`) ⇒ o RRF passa a poder pesar.

**Destrava:** a causa **B** (community summaries) e o `dataview` do **RQ-01** · e as **2 239
arestas mortas (35,9%)** ganham peso.
**Default enquanto não vem:** **nenhuma aresta é distinguível** ⇒ o RRF pesa tudo igual.

---

### D-7 · O provider de embedding e a dimensão

> **ADR-0004 D2 — ⛔ continua aberta.** E ⚠️ o código está em **1536-d** (`embo-01`) e o D-3
> decidiu **1024-d** (`bge-m3`) ⇒ **a contradição é viva e invisível** (o `meta` tem 0 linhas).

**★ Recomendação: `bge-m3` 1024-d**, como o D-3 já decidiu — e **gravar `embed_model` e
`embed_dim` no `meta`** no mesmo gesto, para que a troca **deixe de ser silenciosa**.

⚠️ **A pré-condição já está cumprida:** o `eval` **barra** desde 2026-11-01 (`recall_at_20`
0,3810 contra o alvo 0,80) ⇒ *falhou* é o resultado que a decisão esperava.

**Destrava:** o **braço denso** ⇒ o RRF funde **três** fontes ⇒ o recall.
**Default enquanto não vem:** o índice fica em 1536-d **sem vetores gravados** — o estado
medido.

---

### D-8 · A autenticação da rota pública e a chave do snapshot

⚠️ **O acervo é pessoal** e **22 das 51 tools mutam-no**.

| o que | as opções | ★ |
|---|---|---|
| a **rota pública** | bearer longo · mTLS · *device binding* | **bearer + rate limit + `initData`-derivado** — e ⚠️ **a rota serve só a projeção**, o que reduz o pior caso |
| o **snapshot** | chave no keystore do telefone · derivada do `initData` | **derivada do `initData`** (a ADR-0012 D3 já dá a chave do Mini App) — e o snapshot é **do utilizador**, não do acervo inteiro |

**Destrava:** o desenho de segurança da rota (D-1) e a cifragem do snapshot.
**Default enquanto não vem:** **nenhuma rota pública** e **nenhum snapshot**.

---

### D-9 · A família de ids `RQ-<NN>`

⚠️ **Toda família de id é do dono** ([`../../docs/REPORT-tags-e-nomenclatura.md`](../../../docs/REPORT-tags-e-nomenclatura.md) §9).

**★ Recomendação:** `RQ-<NN>`, numerado **por onda** (onda 1 = `RQ-01..16`, onda 2 = `RQ-17..25`,
onda 3 = `RQ-26..36`), **jamais reutilizado**, com o **`RQ-<NN>` ↔ `REQ-AT-<FASE>-<NN>`**
explícito no corpus (a coluna *"cobertura"*).

**Destrava:** o ciclo *discovery → reqs analysis* **expansível** (RQ-35).
**Default enquanto não vem:** o `RQ-<NN>` **existe** (36 itens, já numerados) — o risco é baixo,
mas a família **precisa** de assinatura para ser canônica.

---

### D-10 · Quando se mede a matriz de alcançabilidade

⚠️ A matriz de [`03-arquitetura-e-transporte.md`](./03-arquitetura-e-transporte.md) §4 tem **1
célula medida** (casa, 2026-10-26) e **10 desconhecidas**.

**★ Recomendação:** uma **sessão de medição dedicada**, com o `site-probe.py` a partir do
telefone, em **≥ 3 perfis** (casa · faculdade · dados móveis), gravando **data, comando e
saída** — e ⚠️ **separando F1 de F2** com `ifconfig` (nunca com `mh tailscale`, que mente).

**Destrava:** o diagnóstico da causa (⇒ a cura certa) e o desenho do fallback.
**Default enquanto não vem:** o tailnet é o único caminho — **e isso é um requisito não
satisfeito** (RQ-26).

---

## 3. O que já está resolvido e **não** precisa de assinatura

| a questão | o veredicto | quem |
|---|---|---|
| **O-9** · 1 bot × 2 namespaces ou 2 bots? | ✅ **1 bot por subprojeto** (ADR-0012, 30/10) — os 2 bots estão no ar (31/10) | dono, 30/10 |
| **O-8** · a porta da app | ✅ **27210**, resolvida de fato (a rota `/athena` está instalada e provada do celular) | medido, F-15 |
| **O-2** · a Athena escreve no vault? | ✅ **não no v0** — `/write` propõe rascunho | dono |
| **O-14** · o agente pode escrever? | ⚠️ **parcialmente** — o *modelo* está decidido (rascunho + G0); a **enforcement** não existe ⇒ **D-2** | — |
| o **gabarito dourado** | 🟡 **21 casos** numa pasta só (`3_indice`) ⇒ o recall medido é o de **um canto** do acervo | — |
| o **provider** | ⛔ **D-7** — a pré-condição (o `eval` que barra) está cumprida | dono |

---

## 4. A próxima assinatura, por ordem de bloqueio

```
  D-7 (provider)  ──▶  o braço denso  ──▶  o recall  ──▶  A-2 · A-4
      │
      └─▶  D-6 (edge_type)  ──▶  o RRF pesa a vizinhança  ──▶  a causa B

  D-2 (gateway)   ──▶  a superfície de escrita fecha  ──▶  D-1 (rota pública)
      │
      └─▶  o read-only passa a ser propriedade  ──▶  RQ-28 (escrever fora do tailnet)

  D-10 (medição)  ──▶  F1 ou F2?  ──▶  a cura certa  ──▶  RQ-26 (acesso total)

  D-3 (arbitrador) ──▶  a cadeia fica legível
  D-5 (gatilho)    ──▶  a camada de cluster fica adiada com nome
  D-9 (ids)        ──▶  o ciclo de discovery fica expansível
```

⚠️ **A ordem não é estética:** D-7 e D-6 bloqueiam o **recall**, que é a **qualidade**; D-2
bloqueia a **exposição**, que é a **segurança**; D-10 bloqueia o **fallback**, que é a
**disponibilidade**.
