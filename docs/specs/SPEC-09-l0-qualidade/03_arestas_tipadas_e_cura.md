# FASE 03 — `edge_type` persistido, as 2239 arestas mortas, e o rebuild atómico

> **Fase:** 3 de 4 · **Spec-mãe:** [`../00_INDEX.md`](../00_INDEX.md) (SPEC-09)
> **Status:** ⛔ rascunho · **Escopo:** `athena/` (V2.2) · **Owner:** dono
> **Depende de:** fase 1 (linha de base) · fase 2 (o filtro também filtra o grafo)
> **Bloqueia:** o Mini App (que desenha a inferência como linha pontilhada) · o `R4`
> **⛔ assinatura necessária:** **nenhuma** — mas ⚠️ **exige um *rebuild* do índice** ⇒ ⇒ **custo medido: 120 s** (1.321 notas / 13.509 chunks, 2026-10-26)

---

## 1 · Escopo

**Entra:**

- a coluna **`edge_type`** na tabela `edges`, com os valores `wikilink` · `fuzzy_m4` ·
  `dataview`;
- a **resolução** das 2239 arestas mortas (35,9%), pelo M4 (aliases + trigramas);
- o **rebuild atómico**: construir para um ficheiro temporário e **promover** com
  `os.replace` — para que um rebuild falhado **não cega** o serviço;
- a **integridade** do grafo como portão (arestas mortas < 5%).

**Não entra:**

- ⚠️ **o `graph_nodes` / `graph_edges` novos** — o grafo **já existe** em `notes` ·
  `edges` · `chunks` (`athena/retrieval/vaultsearch.py:114`); falta a **coluna**, não a
  tabela;
- ⚠️ **o Mini App** — é a fase 4, e é a **última**;
- ⚠️ **as comunidades (Leiden/Louvain) / RAPTOR** — são a **fronteira seguinte**
  (a "Causa B" da pesquisa), e exigem um `rebuild` por cima disto ⇒ ⇒ **fora** até o
  L0 estar verde.

---

## 2 · Contrato

| Artefato | Onde | Regra |
|---|---|---|
| a tabela `edges` | `athena/retrieval/vaultsearch.py:114` | hoje: `src_id` · `dst_raw` · `dst_id` · `dst_norm` ⇒ ⇒ **falta `edge_type`** |
| as arestas mortas | o mesmo índice | `dst_id IS NULL` ⇒ **2239** de 6231 (**35,9%**) |
| a resolução M4 | `athena/src/athena/core/paths.py:189` (`entities.sqlite`) | alias exacto primeiro, trigrama depois |
| o `fail-open` da aresta | o grafo | uma aresta por resolver **não se perde**: fica `dst_id NULL` ⇒ ⇒ **e conta como morta** |
| o rebuild | `athena/retrieval/vaultsearch.py:366` | ⚠️ hoje **apaga** o índice **antes** de construir ⇒ ⇒ um rebuild falhado **deixa o serviço sem índice** |

---

## 3 · Decisão

> **O grafo já está pago; o que falta é tipá-lo, curá-lo e reconstruí-lo sem ficar
> cego.** E o rebuild atómico não é um extra: é a condição para poder reindexar
> numa VPS sem indisponibilidade.

---

## 4 · Critérios de aceitação

- [ ] **AC-3.1** — a tabela `edges` tem a coluna `edge_type`, **não nula**, com os
  **3** valores.
      *Como se prova:* `PRAGMA table_info(edges)` ⇒ a coluna existe; e
      `SELECT edge_type, count(*) FROM edges GROUP BY 1` ⇒ **3** linhas, nenhuma `NULL`.
- [ ] **AC-3.2** — as **2239** arestas mortas desceram **abaixo de 5%** (isto é,
  < 312 de 6231).
      *Como se prova:* `SELECT count(*) FROM edges WHERE dst_id IS NULL` ⇒ < 312 ⇒ ⇒
      **é o critério numérico que a R4 pede** (`docs/ROADMAP-PRODUTO.md:103`).
- [ ] **AC-3.3** — a **aresta fuzzy é distinguível** da exacta.
      *Como se prova:* `SELECT edge_type, count(*) FROM edges WHERE dst_id IS NOT NULL
      AND edge_type = 'fuzzy_m4'` ⇒ **> 0** ⇒ ⇒ ⇒ a inferência é **auditável** (é o
      que permite ao Mini App desenhar a linha pontilhada).
- [ ] **AC-3.4** — o **rebuild é atómico**: um rebuild falhado **deixa** o índice
  anterior a servir.
      *Como se prova:* injectar uma falha a meio do build ⇒ o `index.sqlite` **anterior**
      continua **íntegro** e a versão **não** sobe ⇒ ⇒ **zero downtime por reindexação**.
- [ ] **AC-3.5** — o rebuild **não** deixa lixo.
      *Como se prova:* depois de um rebuild bem-sucedido, não existe `index.sqlite.tmp`
      nem `-wal`/`-shm` órfãos ⇒ ⇒ e o `mtime` do `index.sqlite` **mudou** (a promoção
      aconteceu).

---

## 5 · Casos que não podem acontecer

| Caso | Por que importa |
|---|---|
| o `build()` continuar a **apagar** o índice antes de construir | um rebuild falhado **deixa o serviço cego** ⇒ ⇒ **é o defeito mais caro desta fase** |
| a aresta fuzzy ser gravada **sem** `edge_type` (ou com o mesmo tipo da exacta) | a inferência deixa de ser auditável ⇒ ⇒ e o `AC-3.3` deixa de ter meaning |
| a resolução fuzzy **apagar** a aresta por não resolver | ⇒ ⇒ perde-se a evidência de que a nota **citava** algo ⇒ ⇒ o `fail-open` é: **fica morta**, não desaparece |
| o `edge_type` ser decidido **no consumidor** (em vez de persistido) | ⇒ ⇒ o Mini App e o `eval` teriam de adivinhar ⇒ ⇒ **e o `R4` pede persistido** |
| as comunidades (Leiden/Louvain) entrarem **agora** | ⇒ ⇒ é um `rebuild` por cima, com o L0 ainda vermelho ⇒ ⇒ **a regra das camadas proíbe** |

---

## 6 · Perguntas abertas

| # | Pergunta | Impacto se errar | Decisão de |
|---|---|---|---|
| **Q-3.1** | O valor do tipo da aresta resolvida por fuzzy é `fuzzy_m4`? | o Mini App desenha a linha **pontilhada** ⇒ ⇒ precisa de um tipo próprio | dono — **default**: `fuzzy_m4` |
| **Q-3.2** | O limiar do trigrama é **0,75**? | mais baixo ⇒ mais arestas "curadas", mas **mais inferências** | dono — **default**: **medir** o limiar na varredura (0,70 · 0,75 · 0,80) e escolher pelo número de arestas mortas |
| **Q-3.3** | O `edge_type` entra **no `Turn`** (o `enum` verificado em runtime)? | o `Turn` **não** transporta estados de transporte ⇒ ⇒ o `edge_type` é **dado**, não degradação | dono — **default**: **fora** do `Turn`; vive no índice e no `Turn` como citação |

---

## 7 · História

- **2026-11-08** — criada. Medição de origem: `PRAGMA table_info(edges)` ⇒ **sem
  `edge_type`**; `SELECT count(*) FROM edges WHERE dst_id IS NULL` ⇒ **2239** (**35,9%**
  de 6231) — a mesma linha de `docs/ROADMAP-PRODUTO.md:86`.

---

## 8 · Pseudocode — o módulo `edges`

> 📌 **Contrato do módulo:** `typed_edge()` classifica uma aresta na altura do build;
> `resolve_edge()` decide se ela morre ou é curada; `build_atomic()` garante que um
> build falhado **não** substitui o índice vivo. O módulo **não** decide o limiar
> (é o Q-3.2) e **não** inventa um tipo novo.

```python
# athena/src/athena/retrieval/edges.py   (promovido ao lado do motor)
"""
A TIPAGEM das arestas e a CURA das mortas.

O grafo ja existe (notes, edges, chunks). O que falta e:
  1. o TIPO da aresta — exacto, inferida, ou derivada de tag;
  2. a CURA — resolver o `dst_raw` para o `dst_id` pelas aliases do M4;
  3. o REBUILD ATOMICO — nunca substituir um indice vivo por um meio construido.

⚠️ A regra do fail-open: uma aresta que nao resolve NAO se apaga. Fica morta
(dst_id NULL) — porque "esta nota citava X e nos nao achamos X" e informacao
distinta de "esta nota nao cita nada".
"""
from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping, Sequence

#: os tipos de aresta. O valor e PARTE DO CONTRATO (o Mini App desenha a
#: inferida como linha pontilhada) — logo, nunca se inventa um quarto aqui.
EDGE_WIKILINK = "wikilink"
EDGE_FUZZY = "fuzzy_m4"
EDGE_DATAVIEW = "dataview"
EDGE_TYPES: tuple[str, ...] = (EDGE_WIKILINK, EDGE_FUZZY, EDGE_DATAVIEW)


@dataclass(frozen=True)
class EdgeResolution:
    """O destino de uma aresta, e como se chegou lá."""
    dst_id: str | None      # None = continua morta (fail-open)
    dst_norm: str
    edge_type: str
    similarity: float = 1.0


def resolve_edge(
    dst_raw: str,
    aliases: Mapping[str, str],
    trigram_candidates: Callable[[str], Sequence[tuple[str, float]]],
    threshold: float,
) -> EdgeResolution:
    """Resolve o destino de uma aresta. Devolve SEMPRE um veredito nomeado.

    1. alias exacto  -> `wikilink`, similaridade 1.0
    2. melhor trigrama acima do limiar -> `fuzzy_m4`, com a similaridade
    3. nada          -> fica MORTA (dst_id None), `edge_type` = `wikilink`
       (o tipo original e preservado: a aresta existia, so nao resolveu)
    """
    alvo = dst_raw.strip()
    if not alvo:
        return EdgeResolution(None, "", EDGE_WIKILINK, 1.0)

    exacto = aliases.get(alvo) or aliases.get(alvo.lower())
    if exacto:
        return EdgeResolution(exacto, exacto, EDGE_WIKILINK, 1.0)

    melhor: tuple[str, float] | None = None
    for candidato, similaridade in trigram_candidates(alvo):
        if similaridade > threshold:
            if melhor is None or similaridade > melhor[1]:
                melhor = (candidato, similaridade)
    if melhor is not None:
        return EdgeResolution(melhor[0], melhor[0], EDGE_FUZZY, melhor[1])

    # fail-open: a aresta SOBREVIVE, morta. Nao se apaga.
    return EdgeResolution(None, alvo.lower(), EDGE_WIKILINK, 0.0)


def build_atomic(
    build_into: Callable[[Path], None],
    target: Path,
    tmp_suffix: str = ".tmp",
) -> Path:
    """Constroi para um ficheiro TEMPORARIO e promove com os.replace.

    Se o build falhar, o indice vivo NAO e tocado — e o servico continua a
    servir a ultima versao boa. O `os.replace` e atomico no mesmo volume.
    """
    temporario = target.with_name(target.name + tmp_suffix)
    for extra in (target.with_name(target.name + "-wal"), target.with_name(target.name + "-shm")):
        if extra.exists():
            extra.unlink()
    if temporario.exists():
        temporario.unlink()
    try:
        build_into(temporario)
    except Exception:
        if temporario.exists():
            temporario.unlink()
        raise                      # o indice vivo fica intacto
    os.replace(temporario, target) # a promocao e atomica
    return target
```

---

## 9 · TDD anchors (os testes que fecham a fase)

| # | teste | o que prova | onde |
|---|---|---|---|
| **T-3.1** | `test_alias_exacto_da_edge_wikilink` | alias exacto ⇒ `dst_id` preenchido, `edge_type='wikilink'`, similaridade 1.0 | `athena/tests/test_retrieve_edges.py` |
| **T-3.2** | `test_trigrama_acima_do_limiar_da_edge_fuzzy` | similaridade > limiar ⇒ `edge_type='fuzzy_m4'` **e** a similaridade é registada ⇒ ⇒ a inferência é auditável | idem |
| **T-3.3** | `test_aresta_nao_resolvida_sobrevive_morta` | sem alias e sem candidato ⇒ `dst_id is None` **e a aresta continua na tabela** ⇒ ⇒ o fail-open | idem |
| **T-3.4** | `test_nenhum_tipo_fora_do_contrato` | `EDGE_TYPES` tem **3** valores e o `edge_type` gravado está sempre neles ⇒ ⇒ o Mini App pode confiar no contrato | idem |
| **T-3.5** | `test_build_falho_deixa_o_indice_vivo` | o build **lança** a meio ⇒ o `index.sqlite` **anterior** continua **com o mesmo sha256** ⇒ ⇒ **zero downtime** | idem |
| **T-3.6** | `test_build_promove_e_nao_deixa_lixo` | build com sucesso ⇒ o `.tmp` **não existe** e o `-wal`/`-shm` foram removidos ⇒ ⇒ o AC-3.5 | idem |
| **T-3.7** | `test_arestas_mortas_abaixo_de_5pct` | sobre o índice real ⇒ `dst_id IS NULL` < 5% ⇒ ⇒ **é o AC-3.2, em código** — ⚠️ este teste só passa depois do *rebuild* ⇒ ⇒ é o **portão** da fase | idem |
| **T-3.8** | `test_o_enum_do_turn_nao_cresce` | o `edge_type` **não** entra no `enum` de `degraded` do `Turn` ⇒ ⇒ o dado não vira degradação | idem |
