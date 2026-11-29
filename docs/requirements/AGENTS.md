# AGENTS.md — `docs/requirements/`

**Escopo:** o **pacote de requisitos** da Athena — o *corpus* do que o dono pediu, a cadeia de rastreabilidade com a métrica, e a folha de assinatura. **11** ficheiros, **1.828** linhas (git ls-files + wc -l, 2026-11-29).
**Pai:** [`../AGENTS.md`](../AGENTS.md) — as regras do escopo; este arquivo **não** as repete.
**Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`).
**Medido em:** 2026-11-02, PC `FLYTWIST`.
**Marca de evidência:** `✅ verificado · ⚠️ crido, não provado · ❌ falsificado · ⛔ ausente`

## OVERVIEW

A fase de **análise de requisitos** — **antes** da research de specs (SDD): o escopo exato do
problema da vida real que estamos resolvendo com software, respondido **medido**, não narrado.

| Fato | Valor | Medido em |
|---|---|---|
| itens do corpus | **41** em **4 ondas** — 1 produto **16** · 2 cluster **9** · 3 o dono hoje **11** · 4 o caminho do produto **5** | 2026-11-02 (ids `RQ-01..RQ-41` em [`01-corpus.md`](./01-corpus.md); ondas em [`08-rastreabilidade.md`](./08-rastreabilidade.md) §1) |
| itens **sem** estado ou **sem** origem | **0** (o contador barra se ≠ 0) | 2026-11-02 ([`08-rastreabilidade.md`](./08-rastreabilidade.md) §1) |
| REQs na tabela do plano | **62** · **62** ids únicos · ✅ **24** · ❌ **19** · ⛔ **13** · ◐ **5** · ⚠️ **1** | 2026-11-08 (`scripts/count-requirements.py` §2 no cockpit — marcas duras 56 · fechadas 24) |
| REQs **sem** spec | **19** de 62 — mas **1** spec nova + **1** correção de ids + **1** exceção + **3** adiadas | 2026-11-02 (contador §3 — cobertos 43 · sem spec 19; a decomposição em [`08-rastreabilidade.md`](./08-rastreabilidade.md) §2) |
| critérios de aceitação **sem** id `REQ-AT` | **34** de 34 ⇒ a regra *"o que está na spec e não está no PLAN não está requerido"* é **inaplicável** | 2026-11-02 (contador §4 — 34 critérios · com id `REQ-AT`: 0) |
| portões **sem** artefacto de runtime | **1** de 7 — só o **A-5** (`athena/memory/policy.json` não existe); **0** sem arquivo de prova; ✅ **A-1 · A-2 · A-4** verdes no journal real (**2 turnos**) | 2026-11-02 (contador §5 — sem artefacto de runtime: `['A-5']`; registro em [`08-rastreabilidade.md`](./08-rastreabilidade.md) §4.1) |

## TOPOLOGIA (standalone, 2026-11-29)

Repo **standalone** desde a migração **ADR-0046** — ❌ "a separação não foi executada / um único `.git`" está **falsificado**. O `corpus` (`RQ-01..RQ-41`) nasce aqui; a pipeline `use case → REQ → spec → código → gate → prova` nasce na Athena (ADR-0040, no cockpit). O contador canônico e as ADRs transversais vivem no **cockpit** `mobile-harness`.

## WHERE TO LOOK

| Pergunta | Arquivo |
|---|---|
| *como isto se lê e se reconta* | [`00_INDEX.md`](./00_INDEX.md) |
| *o que o dono pediu, e onde cada coisa vive* | [`01-corpus.md`](./01-corpus.md) |
| *quais são os contratos e qual é a camada de cada superfície* | [`02-design-system-e-camadas.md`](./02-design-system-e-camadas.md) |
| *como o dado chega ao telefone, e o que acontece quando a rede não deixa* | [`03-arquitetura-e-transporte.md`](./03-arquitetura-e-transporte.md) |
| *quanto do acervo é alcançável, por quem, e como se prova o read-only* | [`04-exposicao-e-enforcement.md`](./04-exposicao-e-enforcement.md) |
| *persistência, cache, resiliência, validação, observabilidade, o caminho de cluster* | [`05-engenharia-de-servicos.md`](./05-engenharia-de-servicos.md) |
| *as armas de busca, as fronteiras do RAG, o serviço de embedding* | [`06-busca-e-rag.md`](./06-busca-e-rag.md) |
| *Telegram, Mini App e TUI: o contrato de cada superfície* | [`07-ui-e-clientes.md`](./07-ui-e-clientes.md) |
| *o que está ligado a quê, e o que está órfão* | [`08-rastreabilidade.md`](./08-rastreabilidade.md) |
| *o que falta a assinatura do dono* | [`09-decisoes-abertas.md`](./09-decisoes-abertas.md) |

## CONVENTIONS

- **A vista de requisito vs a vista de desenho.** O pacote **aponta** para
  `athena/product.md` · `athena/docs/DESIGN-drilldown.md` · `athena/docs/TECH.md` ·
  `athena/retrieval/DESIGN.md` e **nunca copia**; onde repete conteúdo, a linha diz
  *"→ ver `<ficheiro>`"*. ⚠️ **Dois registros são duas truths** — e divergem.
- **`RQ-<NN>` ≠ `REQ-AT-<FASE>-<NN>`.** O `RQ` é um **item do corpus** (pode dar 0, 1 ou n
  REQs); o `REQ-AT` é um **requisito implementável**, com fase, prova e portão.
- **Toda origem é um `file:linha`** que resolve. A marca é **`P`** (o dono pediu), **`R`** (o
  assistente propôs e o dono aceitou ao continuar) ou **`S`** (sessão datada, sem arquivo citável).
- **Nenhum número é escrito à mão** — sai do registro canônico, com a data e o comando que o reproduz.

## ANTI-PATTERNS

- **Não declares read-only por uma allowlist.** A `athena/contracts/tool-allowlist.json` é *validada* e **não tem
  consumidor** ⇒ o read-only vale por **ausência de chamador**; o MCP que **muta** o acervo **já está na rota do tailnet** ⇒ a enforcement vive **à frente** dele.
- **Não faças uma porta de leitura pública antes do gateway** — isso publica uma superfície de escrita.
- **Não feches um portão por ausência de implementação** — é o **falso-verde** do A-3.
- **Não decidas por transcript.** Uma transcrição é fonte de **desenho**, não de **decisão** (`docs/SOURCES.md` §2 no cockpit).
- **Não cures o telemóvel a partir da Athena.** O grant do Shizuku e o Tailscale do aparelho são da **vertical V0** (`devbox/`) — contaminá-los viola a regra anti-contaminação.

## COMMANDS

⚠️ O contador canônico (`scripts/count-requirements.py`) e o gate de docs (`bridge/scripts/docs-check.py`) vivem no **cockpit** `mobile-harness`, não neste repo standalone. A partir do cockpit:
```bash
C:/Python314/python.exe scripts/count-requirements.py   # "veredicto: cadeia: OK" (medido 2026-11-08); lê, nunca escreve; rc=1 se lacuna
C:/Python314/python.exe bridge/scripts/docs-check.py <ficheiros AGENTS.md>   # links + citações file:linha
```
⚠️ **Não use `logs/count-reqs.py`** — só conta as 3 marcas duras e marcas **fora** da tabela (58 vs 62); substituído pela ADR-0025 D3. O canônico imprime ✅24 · ❌19 · ⛔13 · ◐5 · ⚠️1 = **62** (56 duras).
