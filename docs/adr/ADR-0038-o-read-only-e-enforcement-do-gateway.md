# ADR-0038 — O read-only é enforcement do gateway, provado por gate

> **Status:** 🟡 **proposto** — ⚠️ **derivado da medição**, precisa de assinatura · **Data:** 2026-11-02 · **Decisor:** dono
> **Escopo:** onde vive a enforcement do que é alcançável, e como se prova que funciona.
> ⚠️ Esta ADR **não** decide o *conteúdo* da rota pública (é a
> [ADR-0035](./ADR-0035-a-postura-de-exposicao.md) D2) — decide **quem pode chamar o quê**.
> **Marca de evidência:** `✅ verificado` · `⚠️ crido, não provado` · `❌ falsificado` · `⛔ ausente`

---

## Contexto

⚠️ **O repo declara um read-only que não executa.** Duas políticas, **zero** consumidores:

| a política | onde | o que a medição mostra |
|---|---|---|
| a allowlist da Athena | [`../../contracts/tool-allowlist.json`](../../contracts/tool-allowlist.json) — 3 tiers (`read` 24 · `guarded` 5 · `write` 22) | ✅ a **forma** e a **semântica** são validadas (5 regras, 5 testes) · ❌ **sem consumidor** — *"o read-only vale por **ausência de chamador**"* ([`../DESIGN-drilldown.md`](../DESIGN-drilldown.md):121) |
| o `read_only_tools` do `knowledge` | [`../../../knowledge/config/index-policy.json`](../../../knowledge/config/index-policy.json):105 | ❌ **zero** consumidores — grep de `read_only\|readOnly\|index-policy` em `knowledge/scripts/` ⇒ **0 ocorrências** |
| o **cliente MCP da Athena** | — | ❌ **não existe** ⇒ *"a allowlist (22 tools de escrita) é verificada e **não obedecida por ninguém**"* (risco **alto**, [`../specs/SPEC-07-telegram-surface.md`](../specs/SPEC-07-telegram-surface.md):399) |

### E a rota do tailnet **não passa por nenhum cliente**

```
tailscale serve --set-path /knowledge http://127.0.0.1:27201     ← o servidor MCP CRU
```

⇒ ⚠️ **A rota é um proxy reverso puro** ([`../../../bridge/scripts/site-route.ps1`](../../../bridge/scripts/site-route.ps1):50)
⇒ **quem chega à rota com o bearer chega às 51 tools**, das quais **22 mutam o acervo**.

⇒ E o `knowledge/README.md` diz que a exclusão das tools de escrita acontece *"por padrão **no
cliente**"* — **o cliente que não está no caminho de rede.**

---

## Decisões

### D1 · A enforcement vive **à frente** do MCP — nunca dentro dele

⚠️ **Três condições medidas, que fecham a discussão:**

| condição | medição | consequência |
|---|---|---|
| o servidor **não tem** modo read-only | o `--help` medido só tem `--no-semantic`, `--http`, `--port`, `--data`, `--print-token` | **não se pode configurar** |
| é um **artefacto de release** | 2 387 704 bytes · sha256 `807e8b89…` | **não se pode patchear** |
| a rota é um **proxy reverso puro** | `tailscale serve --set-path` | **não há cliente pelo qual filtrar** |

⇒ **Logo: um gateway** entre a rota e o servidor:

```
   telefone  ──HTTPS──▶  /knowledge   ──▶  GATEWAY  ──▶  127.0.0.1:27201  (MCP)
                                 ▲           │
                                 │           ├─ tier `read`    → passa
                                 │           ├─ tier `guarded` → exige G0
                                 │           └─ tier `write`   → 403, SEMPRE
```

### D2 · O gateway **é** a política — a allowlist passa a ter consumidor

⇒ Os 3 tiers da allowlist deixam de ser uma **descrição** e passam a ser a **entrada do
gateway**. ⇒ o `REQ-AT-BASE-03` (⛔ hoje: *"sem consumidor"*) fecha **quando** o gateway
existir.

⇒ E ⚠️ **o gateway tem de ser testado contra o caso que vai encontrar**: *"uma tool nova
destrutiva sem ninguém a ter revisto"*. ⇒ `default_action: deny` e
`unknown_tool_action: deny` são a armadilha que o `tool-allowlist.json` já avisa — *"um
`delete_*` curinga captura uma tool nova destrutiva sem ninguém revisar"*.

### D3 · O read-only **prova-se por gate negativo**

⚠️ **Um gate que só verifica o que *passa* não prova nada** — passa tanto com o gateway presente
como com ele ausente. ⇒ o gate **tenta violar** e exige recusa:

| o gate faz | o que exige |
|---|---|
| **G-1** · **tenta** uma tool do tier `write` pela rota | **recusa** (403), e o corpo diz *qual* tier e *porquê* |
| **G-2** · **tenta** uma tool do tier `guarded` **sem** aprovação | **recusa**, e o registo mostra que a aprovação é o que a desbloqueia |

⇒ É a **mesma lição** de dois casos que o repo já pagou:
- o **A-3** — *"passa" porque o grounding **não existe*** ⇒ falso-verde;
- o `eval` — media, reprovava e **saiia 0** ⇒ resolvido em 2026-11-01 (a barreira **não era de
  engenharia**: era uma omissão de uma linha).

### D4 · ⚠️ A casa do gateway é uma decisão **do repo**, não da Athena

⚠️ **O `knowledge` é outro escopo** (V1.1). Um gateway que mora na Athena mas serve o MCP do
`knowledge` é **contaminação** — pelo teste operacional: *"a decisão muda o estado de outra
vertical? Se muda, é contaminação."*

⇒ **As opções:** (a) o gateway vive no `knowledge` (é o dono do MCP) e a Athena **consome**;
(b) o gateway é **cross-scope** e vive no `bridge` (que já é a camada de transporte);
(c) a Athena tem o seu **próprio** cliente MCP — e ⚠️ **isso não fecha a rota `/knowledge`**.

⇒ **★ Recomendação: (b)** — o `bridge` já é a camada de transporte e já tem a sonda e o
`site-route.ps1`. ⚠️ **Mas a assinatura é do dono**, e é a decisão **D-2** de
[`../requirements/09-decisoes-abertas.md`](../requirements/09-decisoes-abertas.md).

### D5 · A ordem é parte da decisão

⇒ **O gateway vem ANTES de qualquer rota pública.** Uma rota pública publicada antes do gateway
**publica uma superfície de escrita** — e a [ADR-0035](./ADR-0035-a-postura-de-exposicao.md) D2
deixa o *conteúdo* aberto, o que torna a ordem **crítica**.

---

## Alternativas rejeitadas

| opção | por que foi rejeitada |
|---|---|
| **confiar na allowlist** | é *validada* e **não obedecida por ninguém** — 2 políticas, 0 consumidores |
| **um cliente MCP novo na Athena** | protegeria a Athena e **não** a rota `/knowledge` |
| **uma flag no servidor** | **não existe** (o `--help` é medido) |
| **patchear o bundle** | artefacto de release com sha256 fixo |
| **um gate que só verifica o que passa** | não prova nada — é o **A-3** de novo |

---

## Consequências

**Gains**

- O read-only deixa de ser uma **afirmação** e passa a ser uma **propriedade verificada por
  gate** ⇒ o `REQ-AT-BASE-03` fecha.
- As **2** políticas que existem no repo (allowlist + `read_only_tools`) **ganham consumidor** —
  e a duplicação resolve-se: **o gateway é o único** que decide.
- A [ADR-0035](./ADR-0035-a-postura-de-exposicao.md) D2 (o conteúdo aberto) fica **segura por
  omissão** enquanto o gateway não existe.

**Ruins**

- ⚠️ **O gateway é um processo novo** — e ele tem de ser **fail-closed**: se o gateway cai, a
  rota tem de responder **negativa**, nunca *pass-through*.
- ⚠️ **A casa do gateway é uma decisão de vertical** (D4) — e é a pendência mais delicada
  desta ADR.
- ⚠️ **O gate tem de ser *negativo*** ⇒ ele **tenta** escrever ⇒ **precisa de um ambiente onde
  essa escrita seja inofensiva** ⇒ o gate **não** pode correr contra o acervo real.

---

## O que faria esta decisão ser revista

| gatilho | o que dispara | o que muda |
|---|---|---|
| o `knowledge` ganhar um modo read-only | o gateway pode ser mais fino, ou dispensável | D1 |
| o dono assinar a casa do gateway | D4 fecha | D4 |
| o `O-14` fechar | o tier `write` pode deixar de ser `deny` | D2 · D3 |
| o `A-7` fechar | o `degraded` do leitor público fica informativo | D3 |

---

## Referências

- [`../requirements/04-exposicao-e-enforcement.md`](../requirements/04-exposicao-e-enforcement.md)
  — a investigação completa (o inventário medido, os 3 candidatos, o custo de cada)
- [`../../contracts/tool-allowlist.json`](../../contracts/tool-allowlist.json) — os 3 tiers e as
  5 regras
- [`../../../knowledge/config/index-policy.json`](../../../knowledge/config/index-policy.json) —
  o `read_only_tools` **sem consumidor**
- [`../../../knowledge/docs/REGISTRY.md`](../../../knowledge/docs/REGISTRY.md) **F-013** (o
  `--help` medido) · **F-037** (as 23 tools de escrita)
- [`../../../bridge/scripts/site-route.ps1`](../../../bridge/scripts/site-route.ps1):50 — o proxy
  reverso
- [`../specs/SPEC-07-telegram-surface.md`](../specs/SPEC-07-telegram-surface.md):399 — *"verificada
  e **não obedecida por ninguém**"*, risco **alto**
- [`../../../docs/adr/ADR-0018-as-tags-vertical-tipo-e-fase.md`](../../../docs/adr/ADR-0018-as-tags-vertical-tipo-e-fase.md)
  — o teste anti-contaminação (D4)
