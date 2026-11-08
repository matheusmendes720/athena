# FASE 02 — A varredura do Eixo `filters` (L4): medir antes de promover

> **Fase:** 2 de 4 · **Spec-mãe:** [`../00_INDEX.md`](../00_INDEX.md) (SPEC-09)
> **Status:** ⛔ rascunho · **Escopo:** `athena/` (V2.2) · **Owner:** dono
> **Depende de:** fase 1 (a linha de base) · [`../../../../docs/adr/ADR-0007-filtro-de-aplicabilidade-frontmatter.md`](../../../../docs/adr/ADR-0007-filtro-de-aplicabilidade-frontmatter.md)
> **Bloqueia:** a promoção do filtro (Q-2) · o `edge_type` (fase 3, porque o grafo também é filtrado)
> **⛔ assinatura necessária:** **nenhuma** ⇒ o instrumento já existe

---

## 1 · Escopo

**Entra:**

- a **varredura** das **4** políticas candidatas do Eixo `filters` (camada L4);
- o registo de **cada** medição no ledger de experimentos;
- a escolha da política **por número**, com a regra de dominância;
- o relatório que **inclui o tamanho do corpus** de cada política.

**Não entra:**

- ⚠️ **promover o filtro a coluna tipada + `WHERE`** (ADR-0007 D1) — isso é o **Q-2** e
  exige um *rebuild* do índice; esta fase só **mede o efeito**;
- ⚠️ **mudar o motor** — o filtro já é aplicado (`athena/src/athena/applicability.py:88`);
- ⚠️ **o `require_keys`** como política vencedora sem medir o denominador (§5).

---

## 2 · Contrato

| Artefato | Onde | Regra |
|---|---|---|
| as políticas candidatas | `athena/src/athena/eval/profile.py:34` | **4**, em ordem: sem filtro → `archived` → `archived+wip` → `archived+wip+daily` |
| a política **recomendada** | `athena/src/athena/eval/profile.py:161` | `POLICIES[2]` — **escrita, nunca medida** |
| a regra do filtro | `athena/src/athena/applicability.py:72` | `exclude_status` · `exclude_daily` · `require_keys` · `fail-open` |
| o `fail-open` | ADR-0007 D3 | a **ausência** de metadado **não** é inaplicabilidade ⇒ ⇒ uma nota sem `status` **entra** |
| o ledger | `athena/src/athena/eval/log.py` | append-only; uma linha por medição |

---

## 3 · Decisão

> **O Eixo `filters` é o primeiro lever que se move sem nenhuma assinatura — porque
> o instrumento, as políticas e o `climb` já existem. A única coisa que falta é
> **medir**, e o número decide o resto da spec.**

⚠️ **E o aviso que faz esta fase valer mais do que um sweep:** um filtro **encurta**
o resultado ⇒ ⇒ **pode melhorar o `recall_at_20` simplesmente por reduzir o
corpus** ⇒ ⇒ **um sweep sem o denominador é uma métrica com batota** ⇒ ⇒ **o
`T-2.4` existe para fechar isso.**

---

## 4 · Critérios de aceitação

- [ ] **AC-2.1** — as **4** políticas foram medidas com o **mesmo** conjunto dourado e
  registadas no ledger.
      *Como se prova:* o ledger tem **4** linhas novas, com `policy`, `recall_at_20`,
      `fingerprint` e a data.
- [ ] **AC-2.2** — o relatório **inclui o tamanho do corpus** de cada política.
      *Como se prova:* cada linha tem `corpus_size` ⇒ ⇒ e o `corpus_size` da política
      sem filtro é o **mesmo** que o `notes` do conjunto dourado.
- [ ] **AC-2.3** — o perfil escolhido tem **`filters ≠ [sem filtro]`**.
      *Como se prova:* `athena eval measure --profile <escolhido>` ⇒ a linha do perfil
      imprime `filters=[...]` **≠** `[sem filtro]` ⇒ ⇒ **é o critério literal da R4**
      (`docs/ROADMAP-PRODUTO.md:103`).
- [ ] **AC-2.4** — a escolha é por **número**, e o número **está no ledger**.
      *Como se prova:* o comando de escolha imprime a tabela completa (4 linhas × as
      métricas) ⇒ ⇒ ninguém tem de acreditar no resumo.
- [ ] **AC-2.5** — **nenhuma métrica regrediu** face à linha de base da fase 1.
      *Como se prova:* `athena eval gate-baseline` ⇒ **0** ⇒ ⇒ o filtro não compra
      `recall` ao preço do `mrr`.
- [ ] **AC-2.6** — o `fingerprint` do perfil escolhido está **fixado** num artefacto
      versionado.
      *Como se prova:* `athena/eval/profile.chosen.json` ⇒ com `filters`, `fingerprint`
      e a data ⇒ ⇒ a escolha **sobrevive** a quem muda o `default` do código.

---

## 5 · Casos que não podem acontecer

| Caso | Por que importa |
|---|---|
| **o filtro melhorar o `recall` encolhendo o corpus, e ninguém reportar o corpus** | é a batota da métrica ⇒ ⇒ o `AC-2.2` é o que a impede |
| uma política com `require_keys` **vencer** sem medir o denominador | ⚠️ **1321** notas indexadas, **1007** com frontmatter (**76,2%**) ⇒ ⇒ **314** notas **não** têm frontmatter ⇒ ⇒ um `require_keys` **exclui 23,8%** do corpus ⇒ ⇒ e o `fail-open` (ADR-0007 D3) diz que a **ausência** de metadado **não** é inaplicabilidade ⇒ ⇒ **`require_keys` e um filtro, não um filtro de aplicabilidade** |
| a política recomendada ser escolhida **sem** ser medida | ela está escrita desde sempre (`athena/src/athena/eval/profile.py:161`) ⇒ ⇒ *escrita não é provada* |
| o `climb` escolher por **domínio** e o resultado ficar **fora** do `fingerprint` fixado | ⇒ ⇒ o `AC-2.6` |
| a varredura correr com um **conjunto dourado diferente** entre políticas | ⇒ ⇒ as políticas ficam incomparáveis ⇒ ⇒ o `fingerprint` tem de ser o mesmo |

---

## 6 · Perguntas abertas

| # | Pergunta | Impacto se errar | Decisão de |
|---|---|---|---|
| **Q-2.1** | O filtro vira **coluna tipada + `WHERE`** (ADR-0007 D1) ou fica heurística? | a heurística **encurta** o top-k; o `WHERE` devolve o top-k cheio ⇒ ⇒ medem coisas diferentes | dono — **default**: heurística agora, promoção **só** com o número na mão |
| **Q-2.2** | O `corpus_size` entra no **relatório** ou só no ledger? | se só no ledger, o relatório mente por omissão | dono — **default**: nos **dois** |
| **Q-2.3** | O perfil escolhido é o **default do código** ou um **perfil nomeado**? | mudar o `default` muda o comportamento de quem não sabe o que houve | dono — **default**: um **perfil nomeado** (`L4-filters-v2`), e o `default` só muda quando a decisão for assinada |

---

## 7 · História

- **2026-11-08** — criada. A medição que a origina: `athena eval measure` (2026-11-08)
  ⇒ `filters=[sem filtro]` ⇒ ⇒ e o Eixo `filters` **recomenda** `POLICIES[2]`
  (`exclude archived` + `exclude wip`) desde `athena/src/athena/eval/profile.py:161`
  ⇒ ⇒ **nunca foi medida**.

---

## 8 · Pseudocode — o módulo `sweep`

> 📌 **Contrato do módulo:** `sweep()` mede as políticas candidatas do Eixo, uma a
> uma, e devolve a tabela. `choose()` aplica a regra de dominância. O módulo
> **não** escreve no baseline (é a fase 1 que o faz) e **não** muda o motor.

```python
# athena/src/athena/eval/sweep.py
"""
A VARREDURA do Eixo `filters` (camada L4).

O Eixo ja existe com 4 politicas candidatas e uma recomendada. O que falta e
a MEDIDA. E a medida tem uma armadilha: o filtro encurta o resultado, entao
um filtro pode melhorar o recall so por reduzir o corpus. Por isso cada linha
da tabela carrega o denominador (`corpus_size`) — sem ele, a tabela mente.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence

#: a metrica que decide a escolha, e o sinal (+1 = maior e melhor)
DECIDING_METRIC = "recall_at_20"

#: as metricas que nao podem regredir face a linha de base (a regra da fase 1)
GUARD_METRICS: tuple[str, ...] = ("mrr", "hit_rate_at_20")


@dataclass(frozen=True)
class SweepRow:
    """Uma politica medida."""
    policy_id: str
    policy: Any                 # a ApplicabilityPolicy
    corpus_size: int            # o DENOMINADOR — quantas notas o filtro deixou
    metrics: Mapping[str, float]
    fingerprint: str
    degraded: tuple[str, ...] = ()


def sweep(
    policies: Sequence[tuple[str, Any]],
    measure: Callable[[Any], Mapping[str, Any]],
    policy_id_of: Callable[[Any], str] = lambda p: p.describe(),
) -> list[SweepRow]:
    """Mede cada politica, na MESMA medida e com o MESMO conjunto.

    `measure` recebe a politica e devolve o resultado do eval. A implementacao
    real passa um perfil com `filters=policy` e chama o `measure` existente —
    nao ha uma segunda via de medicao (a duplicacao de instrumento e a classe
    de defeito que a R4 nao perdoa).
    """
    linhas: list[SweepRow] = []
    fingerprints: set[str] = set()
    for _pid, policy in policies:
        resultado = measure(policy)
        fingerprint = str(resultado.get("fingerprint", ""))
        fingerprints.add(fingerprint)
        linhas.append(
            SweepRow(
                policy_id=policy_id_of(policy),
                policy=policy,
                corpus_size=int(resultado.get("corpus_size", 0)),
                metrics={k: float(resultado[k]) for k in resultado.get("metrics", {})},
                fingerprint=fingerprint,
                degraded=tuple(resultado.get("degraded", ()) or ()),
            )
        )
    # Duas politicas medidas com instrumentos diferentes nao se comparam.
    if len(fingerprints) > 1:
        raise RuntimeError(
            "as politicas foram medidas com fingerprints diferentes: "
            f"{sorted(fingerprints)} — a varredura nao e comparavel"
        )
    return linhas


def choose(
    linhas: Sequence[SweepRow],
    baseline_metrics: Mapping[str, float],
) -> tuple[SweepRow | None, list[str]]:
    """A regra de dominancia: a melhor `recall_at_20` que nao regride as guardadas.

    Devolve (escolha, razoes). `escolha` e None quando nenhuma politica
    melhora — e isso e um RESULTADO, nao uma falha: significa que o lever
    do filtro nao e o lever, e o proximo lever (as arestas) passa a frente.
    """
    if not linhas:
        return None, ["a varredura nao devolveu nenhuma politica"]

    reasons: list[str] = []
    candidatos = []
    for linha in linhas:
        if linha.corpus_size <= 0:
            reasons.append(f"{linha.policy_id}: corpus vazio — excluido")
            continue
        if linha.degraded:
            reasons.append(
                f"{linha.policy_id}: degradado {list(linha.degraded)} — excluido"
            )
            continue
        if DECIDING_METRIC not in linha.metrics:
            reasons.append(f"{linha.policy_id}: sem {DECIDING_METRIC} — excluido")
            continue
        candidatos.append(linha)

    if not candidatos:
        return None, reasons or ["nenhuma politica elegivel"]

    def melhor(a: SweepRow, b: SweepRow) -> SweepRow:
        return a if a.metrics[DECIDING_METRIC] >= b.metrics[DECIDING_METRIC] else b

    vencedora = candidatos[0]
    for linha in candidatos[1:]:
        vencedora = melhor(vencedora, linha)

    # A guard: as metricas de qualidade nao podem baixar face a linha de base.
    for nome in GUARD_METRICS:
        if nome in baseline_metrics and nome in vencedora.metrics:
            if vencedora.metrics[nome] < baseline_metrics[nome]:
                reasons.append(
                    f"{nome} regrideu ({baseline_metrics[nome]} -> "
                    f"{vencedora.metrics[nome]}) — nenhuma politica aceite"
                )
                return None, reasons

    # O aviso de batota: o corpus encolheu? o ganho pode ser de reducao.
    base_corpus = linhas[0].corpus_size
    if base_corpus and vencedora.corpus_size < base_corpus:
        reasons.append(
            f"ATENCAO: o corpus encolheu de {base_corpus} para {vencedora.corpus_size} "
            f"({100 * (base_corpus - vencedora.corpus_size) / base_corpus:.1f}%) — "
            "o ganho tem de ser lido contra este denominador"
        )
    return vencedora, reasons
```

---

## 9 · TDD anchors (os testes que fecham a fase)

| # | teste | o que prova | onde |
|---|---|---|---|
| **T-2.1** | `test_sweep_mede_todas_as_politicas` | 4 políticas ⇒ 4 linhas ⇒ ⇒ nada é medido «à parte» | `athena/tests/test_eval_sweep.py` |
| **T-2.2** | `test_fingerprint_divergente_reprova` | 2 fingerprints na mesma varredura ⇒ **RuntimeError** ⇒ ⇒ duas medidas incomparáveis não se comparam | idem |
| **T-2.3** | `test_policy_degradada_e_excluida` | uma política com `degraded` ⇒ não é escolhida ⇒ ⇒ não se escolhe por um braço que não correu | idem |
| **T-2.4** | `test_corpus_size_e_reportado` | a linha carrega `corpus_size` ⇒ ⇒ **o denominador é visível** | idem |
| **T-2.5** | `test_encolher_o_corpus_avisa` | corpus menor ⇒ a escolha traz o **aviso** ⇒ ⇒ a batota da métrica é dita, não escondida | idem |
| **T-2.6** | `test_nenhuma_politica_melhora_nao_e_falha` | 0 melhorias ⇒ `choose()` devolve `(None, razões)` ⇒ ⇒ **e um resultado**, não uma excepção | idem |
| **T-2.7** | `test_guard_regride_bloqueia_a_escolha` | `mrr` abaixo da linha de base ⇒ **nenhuma** política aceite ⇒ ⇒ o filtro não compra recall ao preço do resto | idem |
| **T-2.8** | `test_escolha_vence_por_numero` | a política com o maior `recall_at_20` **elegível** é a escolhida ⇒ ⇒ a escolha é mecânica, não de gosto | idem |
| **T-2.9** | `test_perfil_escolhido_tem_fingerprint_fixado` | o `profile.chosen.json` existe, com `filters` ≠ `[sem filtro]` e o fingerprint ⇒ ⇒ **é o AC-2.6**, em código | idem |
