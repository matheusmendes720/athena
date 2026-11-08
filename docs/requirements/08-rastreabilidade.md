# 08 — Rastreabilidade: o que está ligado a quê, e o que está órfão

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`../PLAN-phases.md`](../PLAN-phases.md) · [`../specs/00_INDEX.md`](../specs/00_INDEX.md) ·
> [`../00_INDEX.md`](../00_INDEX.md) (a espinha do escopo)
> **O contador:** [`../../../../scripts/count-requirements.py`](../../../scripts/count-requirements.py)

---

## 0. O que este documento responde

*"Tudo rastreado e metricificado"* (RQ-35) tem uma resposta operacional: **um número, uma data,
um comando**. Se um número muda sem o comando mudar, é opinião.

⚠️ **O contador não escreve.** Ele lê os registos canônicos e imprime. Um contador que escreve
é um **segundo registo**, e dois registos são duas verdades — é a [ADR-0025](../../../pmo/docs/adr/ADR-0025-a-iteracao-do-backlog.md) **D3**.

---

## 1. A medição — 2026-11-02

```powershell
C:/Python314/python.exe scripts/count-requirements.py
```

| secção | medido | onde |
|---|---|---|
| **itens do corpus** | **41** · onda 1 = **16** · onda 2 = **9** · onda 3 = **11** · **onda 4 = 5** (o caminho do produto) | [`01-corpus.md`](./01-corpus.md) |
| **itens do corpus sem estado** | **0** | o contador barra se ≠ 0 |
| **itens do corpus sem origem** | **0** | o contador barra se ≠ 0 |
| **linhas de REQ** | **62** · **62** ids únicos | [`../PLAN-phases.md`](../PLAN-phases.md) |
| **marcas dos REQs** | ✅ **23** · ❌ **20** · ⛔ **13** · ◐ **5** · ⚠️ **1** = **62 marcas em 62 linhas** | idem |
| **REQs sem spec** | **19** de 62 | §2 |
| **critérios de aceitação** | **34** nas 8 specs · **0** com id `REQ-AT` | §3 |
| **portões** | **7** (A-1…A-7) · **0** sem ficheiro de prova versionado · **1** sem artefacto de runtime (só o **A-5**) · **0** com a rota ausente · ✅ **A-1 · A-2 · A-4 verdes no journal real** (medido 2026-11-02) | §4 |

---

## 2. Os 19 REQs sem spec — e por que **não** são 19 specs

⚠️ **O número é assustador e a lista é curta.** Os 19 dividem-se em **quatro** grupos com
**defaults diferentes** — e só **um** deles exige mesmo escrever spec nova.

| grupo | REQs | default provisório | spec nova? |
|---|---|---|---|
| **BASE-01…07** | 7 | **P-1** — a FASE 0 é *"o que já existe"*; a prova é o próprio código e o `doctor`. **A spec é redundante por definição** | ❌ não — registar a **exceção** na espinha |
| **EVAL-01…05** | 5 | **P-2** — o harness é o **instrumento**; sem spec, *"mediu"* não é um contrato | ✅ **sim** — 1 spec nova |
| **SURF-08…11** | 4 | **P-3** — a `SPEC-07` **já cobre** estes 4 por conteúdo (reescrita de 30/10, 21 gaps medidos) e **não os nomeia** ⇒ o defeito é a **ausência do id**, não a ausência da spec | ⚠️ **o inverso do que se pensava** — corrigir a spec, não escrever outra |
| **RERANK-01…03** | 3 | **P-4** — a FASE 9 é *"que a avaliação pode abrir"* ⇒ spec **condicional**, escrita só se o `eval` a pedir | ⛔ **adiada com gatilho** |

⇒ **Trabalho real: 1 spec nova (EVAL) + 1 correcção de ids (SPEC-07) + 1 excepção a registar
(BASE) + 3 adiadas com gatilho (RERANK).** O resto da cadeia fecha-se com **edições**, não com
escrita.

⚠️ **P-1 a P-4 são defaults provisórios**, não decisões fechadas — a assinatura está em
[`09-decisoes-abertas.md`](./09-decisoes-abertas.md) **D-3**.

---

## 3. Os 34 critérios sem id — a regra que não se aplica

A regra do [`../specs/00_INDEX.md`](../specs/00_INDEX.md):

> *"Cada critério de uma spec tem um **ID de requisito** em [`../PLAN-phases.md`](../PLAN-phases.md)
> (`REQ-AT-<FASE>-<NN>`) […] **O que está em uma spec e não está no PLAN não está requerido.**"*

⚠️ **Medido: os 34 critérios das 8 specs têm ZERO ids `REQ-AT`.**

| spec | critérios |
|---|---|
| SPEC-01 intake | 3 |
| SPEC-02 planner + memória | 5 |
| SPEC-03 retrieve | 4 |
| SPEC-04 grounding | 4 |
| SPEC-05 resolve fuzzy | 4 |
| SPEC-06 health | 4 |
| SPEC-07 telegram | 6 |
| SPEC-08 ops | 4 |
| **total** | **34** |

⇒ **A regra é inaplicável nos dois sentidos.** Não se pode dizer *"o que está na spec está
requerido"* (nenhum critério tem id), **nem** *"o que não está no PLAN não está requerido"* (os
critérios estão lá, sem id). O `SPEC-07` é o caso mais claro: ele **cobre** `SURF-08…11` por
conteúdo e **não nomeia** nenhum deles ⇒ a rastreabilidade **existe sem ser escrita**.

⇒ **A correcção é uma só e é mecânica:** pôr o `REQ-AT-<FASE>-<NN>` em cada critério. É o que
transforma a spec num **contrato verificável** em vez de uma lista de desejos.

> ⚠️ **Este número é uma correcção.** A medição anterior publicava **30** critérios; hoje são
> **34** — porque a `SPEC-07` foi reescrita em 30/10 e ganhou 6. A contagem viva está aqui; o
> número antigo envelheceu.

---

## 4. Os portões — a prova, e a colisão das definições

### 4.1 Onde está a prova

| gate | critério | **ficheiro da prova** | existe? |
|---|---|---|---|
| **A-1** | pergunta real sai com citação de arquivo **e de sítio** (`caminho#secao`) | `athena/memory/turns.jsonl` | ✅ **existe** — runtime, **verificado** 2026-11-02 · ⚠️ **2026-11-04**: o portão passou a exigir a **secção** (o `turn.schema.json` já a declarava) |
| **A-2** | a ordem **não** é a ordem do FTS por path | `athena/memory/turns.jsonl` | ✅ **existe** — runtime, **verificado** 2026-11-02 |
| **A-3** | resposta **sem** chunk que a sustente **não sai** | `athena/tests/test_grounding.py` | ✅ **existe** — ⚠️ mas o **juiz semântico** não está no caminho (o `grounding.level` dos turnos é `mechanical`) |
| **A-4** | o grafo **adiciona** contexto que o lexical não tinha | `athena/memory/turns.jsonl` | ✅ **existe** — runtime, **verificado** 2026-11-02 |
| **A-5** | o turno 2 usa o que o turno 1 aprendeu | `athena/memory/policy.json` + `turns.jsonl` | ⛔ **`policy.json` não existe** — o `turns.jsonl` agora existe |
| **A-6** | derrubar o MCP ⇒ o bot **degrada e diz** | `athena/tests/test_health.py` | ✅ **existe** |
| **A-7** | `/stats` mostra `grounding_rate` e latência | `GET /v1/status` (o corpo) | ✅ **a rota existe** — ⚠️ mas `grounding_rate` **não** (`REQ-AT-GND-05` ⛔) |

### 4.1.1 Como se corre o portão — e o que ele **não** prova

```bash
athena gate --json          # a VERDADE: o registo real (o journal M1)
athena gate --json --ledger <f>   # com um contra-ponto (uma linha por turno esperado)
```

⇒ ✅ **medido 2026-11-02**: `{"ok": true}` · **2 turnos** · A-1 ✔ · A-2 ✔ · A-4 ✔
(*2 candidatos promovidos pelo grafo, fora do top-k lexical: `rank_bm25` 32 e 45 com
`k=20`*) ⇒ ⇒ **A-1, A-2 e A-4 fecham** — pela primeira vez com prova viva.

✅ **A leitura de 2026-11-04 (a âncora passou a ter sítio):** o A-1 passou a exigir o formato
`caminho#secao` — o que o `turn.schema.json` **já declarava** e o runtime **não cumpria**.
Medido no índice vivo: **767 de 13 509 chunks (5,7%)** nasciam sem `heading` — **613** de
frontmatter e **153** de preâmbulo ⇒ a âncora degradava para o caminho cru. ⇒ a secção passa a
ser **resolvida em tempo de consulta** (`retrieve._resolve_sections`, **sem re-index**) ⇒ medido
ao vivo: **20 de 20 candidatos** com secção, **20 de 20** entradas de `evidence[]` com `caminho#secao`,
e o **envelope não mudou de forma** (`passages[0]` com as mesmas 7 chaves).

⚠️ **O limite, declarado** ([ADR-0041](../adr/ADR-0041-o-portao-da-memoria-com-limite-declarado.md)):
o portão prova as **propriedades** do que foi gravado; **não prova que nada se perdeu** — um
turno que nunca chegou ao disco é invisível. ⇒ a ausência só é detetável contra um
**contra-ponto**; sem ele, o portão **diz que não pode detetar** (e sai rc=1).

✅ **A leitura de 2026-11-02 (o registo passou a existir):** `athena/memory/turns.jsonl` é o
journal M1 (append-only, `fsync`), gitignored — e **já não está vazio**. O writer da
pipeline grava-o, e o portão (`athena gate`) lê-o. ⇒ **A-1, A-2 e A-4 fecham** (§4.1.1).
⇒ ⚠️ **o que fica aberto é o A-5** — o `policy.json` **não existe** e as `ADAPT_RULES` são
**prosa, não código** (`athena/src/athena/planner.py:46-51`) ⇒ o turno 2 ainda **não** usa o
que o turno 1 aprendeu.

⇒ E o **A-3 é o falso-verde**: o ficheiro de prova existe, o teste passa, e o gate *"passa"
porque o grounding **não existe*** — nunca aprovou nada, logo recusa tudo por acidente.
Um gate que fecha por ausência de implementação é **falso-verde**.
⇒ ⚠️ o `grounding.level` dos turnos gravados diz `mechanical` ⇒ o registo **nunca** finge que
a frase foi sustentada (a [ADR-0039](../adr/ADR-0039-o-caminho-do-produto.md) D6).

### 4.2 A colisão — A-1…A-7 significam **três** coisas

⚠️ **O mesmo conjunto de ids, três definições, num escopo.** Isto é o defeito que mais
confunde um leitor (e um agente) a ler a espinha.

| fonte | A-1 | A-2 | A-3 | A-4 | A-5 | A-6 | A-7 |
|---|---|---|---|---|---|---|---|
| [`../../product.md`](../../product.md) §8 | citação + âncora | ordem ≠ FTS | resposta sem chunk não sai | grafo adiciona | turno 2 usa turno 1 | derrubar MCP degrada | `/stats` |
| [`../PLAN-phases.md`](../PLAN-phases.md) §13.1 | **igual** | **igual** | **igual** | **igual** | **igual** | **igual** | **igual** |
| [`../00_INDEX.md`](../00_INDEX.md) §1 | intake + intent | o motor | **o harness que mede** | as 4 camadas de memória | **grounding por chunk** | resolução fuzzy | auto-cura |

⇒ **O [`../../product.md`](../../product.md) §8 e o [`../PLAN-phases.md`](../PLAN-phases.md)
§13.1 concordam.** O [`../00_INDEX.md`](../00_INDEX.md) §1 é o **desviante** — renumerou em
silêncio.

⇒ **★ Arbitragem recomendada:** o **`product.md` §8 manda** (é a definição de *"pronto"* da
Athena), e o `PLAN-phases.md` §13.1 já o segue ⇒ **o `00_INDEX.md` §1 passa a remissão**, não
tabela. A assinatura está em [`09-decisoes-abertas.md`](./09-decisoes-abertas.md) **D-4**.

---

## 5. Como o corpus cresce sem divergir

O ciclo que o dono pediu — *"expandindo esse mesmo processo de discovery, e reqs analysis"* — é
este, e cada passo tem uma verificação:

```
  1 · o dono pede algo
        ↓  origem datada: file:linha (P ou R) ou sessão datada (S)
  2 · entra no CORPUS com um RQ-<NN>                 → verificado: sem estado = 0
        ↓  0, 1 ou n REQs (um corpus item pode dar vários)
  3 · vira REQ-AT-<FASE>-<NN>                        → verificado: 62 linhas, 62 ids
        ↓  a spec que o descreve
  4 · a spec leva o id no critério                   → verificado: 0 sem id hoje
        ↓  o portão que fecha
  5 · o portão aponta um ficheiro de prova           → verificado: existe / runtime
        ↓
  6 · o portão fecha                                → 0 de 7 fecham
```

⚠️ **A regra de ouro de todo o marco:** *nenhuma linha existe sem uma prova que a produza.* Um
item de corpus sem origem é uma hipótese; um REQ sem spec é uma intenção; um critério sem id é
um desejo; um portão sem ficheiro é uma promessa.

---

## 6. Como se reconta

```powershell
C:/Python314/python.exe scripts/count-requirements.py
```

O veredicto final é **`cadeia: OK`** ⇔ corpus sem estado e sem origem = 0, e o número de linhas
de REQ = o número de ids únicos. O script sai com **rc=1** se houver lacuna — porque um
contador que reprova e sai 0 é pior do que um contador ausente.

```powershell
C:/Python314/python.exe bridge/scripts/docs-check.py athena/docs/requirements/ athena/docs/adr/
```

⚠️ **Não use `logs/count-reqs.py`.** Ele só conta as 3 marcas duras e conta marcas **fora** da
tabela — foi ele que produziu o *"58 marcas"* e o *"✅ 24"* que dois documentos publicavam.
