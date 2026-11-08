# FASE 01 — A linha de base e os portões que não podem regredir

> **Fase:** 1 de 4 · **Spec-mãe:** [`../00_INDEX.md`](../00_INDEX.md) (SPEC-09)
> **Status:** ⛔ rascunho · **Escopo:** `athena/` (V2.2) · **Owner:** dono
> **Depende de:** nada — é a **primeira** fase
> **Bloqueia:** fase 2 (a varredura precisa de uma linha de base para comparar)
> **⛔ assinatura necessária:** **nenhuma** ⇒ pode começar já

---

## 1 · Escopo

**Entra:**

- um **ficheiro de linha de base versionado** com os números medidos e o *fingerprint*
  do perfil que os produziu;
- o **portão de não-regressão**: uma métrica que baja faz o comando sair ≠ 0;
- a **regra de data**: nenhuma linha de base sem a data e o comando que a produz.

**Não entra:**

- ⚠️ **nenhuma alteração ao motor** — a fase 1 é de *medição*, e o motor já está
  promovido (`athena/retrieval/vaultsearch.py:366`);
- ⚠️ **nenhum schema novo** — o `index.sqlite` já tem `notes` · `edges` · `chunks`;
- ⚠️ **nenhum serviço novo** — nada de Redis, nada de broker.

---

## 2 · Contrato

| Artefato | Onde | Regra |
|---|---|---|
| a linha de base | `athena/eval/baseline.json` (versionado) | o número **com** a data, o comando e o `fingerprint` |
| o portão | `athena eval gate-baseline` | sai **≠ 0** se qualquer métrica regredir |
| o ledger de experimentos | `athena/src/athena/eval/log.py` (já existe) | append-only; **já** é o registo das medições |
| o caminho do ledger | `athena/src/athena/core/paths.py:198` | `config_dir()/logs/experiments.jsonl` — fora do git |

---

## 3 · Decisão

> **A linha de base é um artefacto versionado com data e comando — não um número
> colado num documento.** E o portão compara com ela, para que uma fase seguinte
> possa *melhorar* e não só *mudar*.

---

## 4 · Critérios de aceitação

- [ ] **AC-1.1** — existe `athena/eval/baseline.json` com, no mínimo:
  `recall_at_20` · `mrr` · `hit_rate_at_20` · `precision_at_20` · `p95_latency_ms` ·
  `bracos` · `filters` · `notes` · `fingerprint` · `medido_em` · `comando`.
      *Como se prova:* `athena eval gate-baseline` ⇒ imprime o baseline e sai **0**.
- [ ] **AC-1.2** — o baseline foi produzido por um **comando real**, não escrito à mão.
      *Como se prova:* o campo `comando` existe **e** o `fingerprint` bate com o que o
      `eval` imprime ⇒ ⇒ `athena eval measure --fingerprint` ⇒ o mesmo valor.
- [ ] **AC-1.3** — **o portão falha quando regredir.**
      *Como se prova:* alterar `recall_at_20` no baseline para `0,9999` ⇒ o comando
      sai **≠ 0** ⇒ ⇒ *é vermelho quando falha* (o portão de docs que "sai 0" é a
      classe de defeito que o repo já registou).
- [ ] **AC-1.4** — a linha de base **tem data**.
      *Como se prova:* `medido_em` é uma data ISO; e um baseline com data mais antiga
      que **7 dias** ⇒ o portão **avisa** (não bloqueia) que está velho.

---

## 5 · Casos que não podem acontecer

| Caso | Por que importa |
|---|---|
| o baseline ser actualizado **sem** o número melhorar | é a mesma classe do "gate reprova e sai 0" — o portão deixa de proteger |
| o baseline ser escrito à mão | o `fingerprint` passa a ser decorativo ⇒ ⇒ o portão mede o que está no ficheiro, não o que o motor faz |
| o portão **bloquear** uma melhoria | o gate tem de reprovar a **regressão**, não a mudança |
| a linha de base ser **gitignored** | então ninguém a revê ⇒ ⇒ é um artefacto versionado, como os contratos |

---

## 6 · Perguntas abertas

| # | Pergunta | Impacto se errar | Decisão de |
|---|---|---|---|
| **Q-1.1** | A linha de base vive no `athena/` ou no `docs/`? | se viver no `docs/`, o portão tem de a ler de lá ⇒ acopla a spec ao documento | dono — **default**: no `athena/eval/`, ao lado do harness que a produz |
| **Q-1.2** | O baseline decai ao fim de 7 dias? | um baseline velho deixa de proteger | dono — **default**: **avisa**, não bloqueia (a_decay é do `REGISTRY`) |

---

## 7 · História

- **2026-11-08** — criada. A medição que a origina (2026-11-08, `athena eval measure`):
  `recall_at_20` **0,3810** · `mrr` **0,2857** · `hit_rate_at_20` **0,3810** ·
  `precision_at_20` **0,0500** · `p95_latency_ms` **56,2481** · latência **fria**
  p50 **175,2 ms** / p95 **311,2 ms** · `bracos` = **bm25, graph** ⇒ `degraded: dense` ·
  `notes` **40** · `filters` **[sem filtro]** · `fingerprint` **03be1e940b00caf0** ·
  **exit 1**.

---

## 8 · Pseudocode — o módulo `baseline`

> 📌 **Contrato do módulo:** `capture()` devolve o dicionário da linha de base;
> `check()` compara um resultado medido com o baseline gravado e devolve a lista de
> **regressões**. O módulo **não** escreve ficheiros de config nem segredos, e
> **não** altera o motor.

```python
# athena/src/athena/eval/baseline.py
"""
A LINHA DE BASE da Athena — o numero que a fase seguinte tem de bater.

Por que um artefacto e nao um numero no documento: um numero colado num .md
envelhece sem ninguem o reavaliar. Aqui o numero vem do motor, com o comando
que o produziu e o fingerprint do perfil que o produziu — e o portao sabe
REPROVAR quando um numero baixa.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

#: as metricas que o gate da R4/R5 mede, e o sinal de cada uma.
#: +1 = maior e melhor ; -1 = menor e melhor.
METRIC_SIGNS: Mapping[str, int] = {
    "recall_at_20": +1,
    "mrr": +1,
    "hit_rate_at_20": +1,
    "precision_at_20": +1,
    "p95_latency_ms": -1,
}

#: onde o baseline versionado vive (relativo a raiz do escopo)
BASELINE_REL = Path("eval") / "baseline.json"

#: o comando que produz o baseline — vai no ficheiro, para que a linha de base
#: carregue o seu proprio reprodutor.
BASELINE_COMMAND = "python -m athena eval measure"


@dataclass(frozen=True)
class Baseline:
    """A linha de base: os numeros, a data, o comando e o fingerprint."""
    metrics: Mapping[str, float]
    measured_at: str            # ISO-8601, com a data da medicao
    command: str
    fingerprint: str
    extras: Mapping[str, Any]  # bracos, filters, notes, latencias

    @classmethod
    def load(cls, path: Path) -> "Baseline":
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            metrics=dict(raw.get("metrics", {})),
            measured_at=str(raw.get("measured_at", "")),
            command=str(raw.get("command", "")),
            fingerprint=str(raw.get("fingerprint", "")),
            extras=dict(raw.get("extras", {})),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "measured_at": self.measured_at,
                    "command": self.command,
                    "fingerprint": self.fingerprint,
                    "metrics": dict(self.metrics),
                    "extras": dict(self.extras),
                },
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            ) + "\n",
            encoding="utf-8",
        )


def capture(result: Mapping[str, Any], measured_at: str, fingerprint: str) -> Baseline:
    """Constroi a linha de base a partir de um resultado medido do eval.

    `result` e o dicionario que o `measure` devolve. Nao ha default embutido
    para nenhuma metrica: se a metrica nao existe no resultado, ela nao entra
    na linha de base — uma metrica inventada protege nada.
    """
    metrics = {k: float(result[k]) for k in METRIC_SIGNS if k in result}
    extras = {
        k: result[k]
        for k in ("bracos", "degraded", "filters", "notes", "latency_cold")
        if k in result
    }
    return Baseline(
        metrics=metrics,
        measured_at=measured_at,
        command=BASELINE_COMMAND,
        fingerprint=fingerprint,
        extras=extras,
    )


def regressions(baseline: Baseline, result: Mapping[str, Any]) -> list[str]:
    """As metricas que BAIXARAM face a linha de base.

    O sinal importa: `p95_latency_ms` e menor-e-melhor, logo uma subida e uma
    regressao. Uma metrica ausente no resultado NAO conta como regressao
    (pode ser que o perfil nao a mede) — mas tambem nao conta como melhoria.
    """
    found: list[str] = []
    for name, sign in METRIC_SIGNS.items():
        if name not in result or name not in baseline.metrics:
            continue
        novo = float(result[name])
        velho = float(baseline.metrics[name])
        piorou = (novo < velho) if sign > 0 else (novo > velho)
        if piorou:
            found.append(f"{name}: {velho} -> {novo}")
    return found


def check(baseline: Baseline, result: Mapping[str, Any]) -> list[str]:
    """O portao. Devolve a lista de problemas (vazia = verde)."""
    problemas: list[str] = []
    for linha in regressions(baseline, result):
        problemas.append(f"REGRESSAO {linha}")
    if baseline.fingerprint and result.get("fingerprint"):
        if str(result["fingerprint"]) != baseline.fingerprint:
            problemas.append(
                "FINGERPRINT diferente: a medicao nao e comparável com a linha de base "
                f"({baseline.fingerprint} -> {result['fingerprint']})"
            )
    return problemas
```

---

## 9 · TDD anchors (os testes que fecham a fase)

| # | teste | o que prova | onde |
|---|---|---|---|
| **T-1.1** | `test_capture_nao_inventa_metrica` | `capture()` **ignora** uma métrica que o resultado não tem ⇒ ⇒ a linha de base nunca protege uma métrica que ninguém mediu | `athena/tests/test_eval_baseline.py` |
| **T-1.2** | `test_regressao_detectada` | baixar `recall_at_20` ⇒ `regressions()` lista ⇒ ⇒ **o portão sabe falhar** | idem |
| **T-1.3** | `test_regressao_de_latencia` | **subir** `p95_latency_ms` ⇒ é regressão ⇒ ⇒ o sinal está certo | idem |
| **T-1.4** | `test_fingerprint_divergente_e_problema` | fingerprint diferente ⇒ problema ⇒ ⇒ duas medições incomparáveis não se comparam | idem |
| **T-1.5** | `test_baseline_roundtrip` | gravar e ler devolve o mesmo ⇒ ⇒ o formato é estável | idem |
| **T-1.6** | `test_cli_sai_1_quando_regressa` | o `eval gate-baseline` **sai 1** com uma baseline adulterada ⇒ ⇒ *o PASS é vermelho quando falha* | idem |
| **T-1.7** | `test_baseline_tem_data_e_comando` | o ficheiro tem `measured_at` **e** `command` ⇒ ⇒ a linha de base é datada e reproduzível | idem |

⚠️ **O `T-1.6` é o mais importante**: um portão que reprova e **sai 0** é a classe de
defeito que este repo já registou no `ROADMAP-PRODUTO.md:87` (e que em 2026-11-08 já
está **corrigido** — o `eval` sai 1 ⇒ ⇒ **o novo portão não pode herdar o defeito**).
