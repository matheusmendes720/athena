# 00_INDEX — o pacote de requisitos da Athena

> **Escopo:** `athena/docs/requirements/` · **Medido em:** 2026-11-02, PC `FLYTWIST`
> **Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`
> **Complementa (não substitui):** [`../PLAN-phases.md`](../PLAN-phases.md) (os 62 REQs) ·
> [`../DESIGN-drilldown.md`](../DESIGN-drilldown.md) (o desenho de 7 camadas) ·
> [`../TECH.md`](../TECH.md) (a técnica-ponte) ·
> [`../../product.md`](../../product.md) (o problema e os 7 portões) ·
> [`../GAP-requirements.md`](../GAP-requirements.md) (a vista anterior do corpus)
> **Fonte primária:** [`../../../docs/SOURCES.md`](../../../docs/SOURCES.md) — os 2 transcripts do dono

---

## 0. O que este pacote é — e o que ele **não** é

Este é o **marco de análise de requisitos**. Ele nasce antes da research de specs (SDD) e
serve-lhe de insumo: é a lista do que **tem de ser verdadeiro**, medida e rastreada.

> **A regra anti-duplicação — o ponto que decide este marco.**
> O pacote novo é a **vista de requisito**. `product.md` · `DESIGN-drilldown.md` · `TECH.md` ·
> `retrieval/DESIGN.md` · `PLAN-phases.md` continuam a ser a **vista de desenho**.
> O pacote **aponta** para lá e **nunca copia**. Onde um documento novo repetir conteúdo
> existente, a linha diz *"→ ver `<ficheiro>`"* e não reescreve.
>
> **Porque:** os ficheiros de desenho estão perto do limite de 500 linhas da casa e já são a
> fonte canônica. Um segundo lugar com o mesmo conteúdo é **duas verdades** — e duas verdades
> divergem.

| o pacote **é** | o pacote **não** é |
|---|---|
| o **corpus** do que o dono pediu, com origem datada | uma spec — specs são o passo seguinte |
| a **cadeia de rastreabilidade**, com a métrica | o **desenho** — esse já existe e está medido |
| a **folha de assinatura** das decisões que faltam | um plano de execução — quem executa é o PMO |
| o **dossiê** de uma decisão que o dono adiou | uma decisão tomada — cada uma sai `🟡` |

---

## 1. A cadeia — o que este marco tem de fechar

```
   corpus         o que o dono pediu, com origem (file:linha)      → 01-corpus.md
      ↓
   REQ            o requisito que precisa ser verdade              → ../PLAN-phases.md
      ↓
   spec           a spec que descreve o que DEVE acontecer        → ../specs/
      ↓
   portão         o que fecha, e qual arquivo é a prova           → ../PLAN-phases.md §13.1
      ↓
   prova          o comando que mostra que roda                    → scripts/count-requirements.py
```

⚠️ **A cadeia está partida em três pontos, medidos 2026-11-02** (o detalhe em
[`08-rastreabilidade.md`](./08-rastreabilidade.md)):

| ponto da cadeia | medido | onde |
|---|---|---|
| REQ **sem** spec | **19 de 62** — `BASE-01…07` · `EVAL-01…05` · `SURF-08…11` · `RERANK-01…03` | [`../specs/00_INDEX.md`](../specs/00_INDEX.md) §"Como as specs se ligam aos requisitos" |
| critérios de aceitação **sem** id `REQ-AT` | **34** critérios nas 8 specs · **0** com id ⇒ a regra *"o que está na spec e não está no PLAN não está requerido"* é **inaplicável** | [`../specs/`](../specs/) |
| portões **sem** ficheiro de prova | ver [`08-rastreabilidade.md`](./08-rastreabilidade.md) §3 — medido, não estimado | [`../PLAN-phases.md`](../PLAN-phases.md) §13.1 |

---

## 2. O mapa — que documento responde a que pergunta

| documento | a pergunta que responde |
|---|---|
| [`00_INDEX.md`](./00_INDEX.md) | *como isto se lê e se reconta* |
| [`01-corpus.md`](./01-corpus.md) | *o que o dono pediu, e onde cada coisa vive* |
| [`02-design-system-e-camadas.md`](./02-design-system-e-camadas.md) | *quais são os contratos da aplicação, e qual é a camada de cada superfície* |
| [`03-arquitetura-e-transporte.md`](./03-arquitetura-e-transporte.md) | *como o dado chega ao telefone, e o que acontece quando a rede não deixa* |
| [`04-exposicao-e-enforcement.md`](./04-exposicao-e-enforcement.md) | *quanto do acervo é alcançável, por quem, e como se prova que é read-only* |
| [`05-engenharia-de-servicos.md`](./05-engenharia-de-servicos.md) | *persistência, cache, resiliência, validação, observabilidade, o caminho de cluster* |
| [`06-busca-e-rag.md`](./06-busca-e-rag.md) | *as armas de busca, as fronteiras do RAG, o serviço de embedding* |
| [`07-ui-e-clientes.md`](./07-ui-e-clientes.md) | *Telegram, Mini App e TUI: o contrato de cada superfície* |
| [`08-rastreabilidade.md`](./08-rastreabilidade.md) | *o que está ligado a quê, e o que está órfão* |
| [`09-decisoes-abertas.md`](./09-decisoes-abertas.md) | *o que falta a assinatura do dono, e o default enquanto não vem* |

---

## 3. A família de ids — `RQ-<NN>`

O corpus usa uma família **nova**, distinta da dos requisitos implementáveis:

| família | o que é | quem a usa |
|---|---|---|
| `RQ-<NN>` | um **item do corpus** — um pedido, uma pergunta, uma restrição | este pacote ([`01-corpus.md`](./01-corpus.md)) |
| `REQ-AT-<FASE>-<NN>` | um **requisito implementável**, com fase, prova e portão | [`../PLAN-phases.md`](../PLAN-phases.md) |

**Um item do corpus pode dar 0, 1 ou n REQs** — é isso que a cadeia `corpus → REQ → spec →
portão → prova` tem de tornar explícito. E pode dar **nenhum**: uma pergunta de research que a
fase seguinte responde sem gerar código.

⚠️ **A família `RQ-<NN>` é do dono**, como todas as famílias de id
([`../../../docs/REPORT-tags-e-nomenclatura.md`](../../../docs/REPORT-tags-e-nomenclatura.md) §9).
Ela nasce `🟡 proposta` e entra na assinatura em
[`09-decisoes-abertas.md`](./09-decisoes-abertas.md) **D-9**.

---

## 4. Como se reconta

```powershell
# o contador único: lê os registos canônicos, nunca os escreve
C:/Python314/python.exe scripts/count-requirements.py
```

⚠️ **Não use `logs/count-reqs.py`.** Ele só conta as 3 marcas duras e conta marcas **fora** da
tabela — foi ele que produziu o *"58 marcas"* e o *"✅ 24"* que dois documentos publicavam. É a
[ADR-0025](../../../pmo/docs/adr/ADR-0025-a-iteracao-do-backlog.md) **D3** que substitui esse
contador para o escopo dos requisitos; o antigo fica apontado como *"o contador do backlog,
ainda git-ignored"*.

```powershell
# o gate determinístico de docs (links e citações file:linha)
C:/Python314/python.exe bridge/scripts/docs-check.py athena/docs/requirements/
```

> **Nenhum número deste pacote é escrito à mão.** Se um número mudar, o número muda aqui
> **e** no comando que o produz — no mesmo commit.

---

## 5. As regras do pacote

1. **Toda origem é um `file:linha`** que resolve. Uma afirmação sem origem é uma opinião.
2. **Todo número leva data e comando.** Um número sem data envelhece e ninguém sabe quando mediu.
3. **Todo item do corpus tem estado** — `✅ · ⚠️ · ❌ · ⛔` — e origem. Um item sem estado é
   um item que ninguém olhou.
4. **Toda decisão sai `🟡 proposta`** até o dono assinar. Uma decisão fechada por um agente é
   uma decisão roubada.
5. **Uma transcrição de chat é fonte primária do *desenho*, não da *decisão*.** Quatro das
   cinco decisões do `product.md` §2.4 envelheceram porque um documento se apoiou no
   transcript ([`../../../docs/SOURCES.md`](../../../docs/SOURCES.md) §2).
6. **Um gate que reprova e sai 0 é pior do que um gate ausente** — dá confiança falsa ao CI e
   ao dono.
7. **O pacote não abre o portão de outra vertical.** Ele **lê** e **reconcilia**.
