# FASE 04 — O seam do braço denso (⛔ provider) e a superfície Mini App (por último)

> **Fase:** 4 de 4 · **Spec-mãe:** [`../00_INDEX.md`](../00_INDEX.md) (SPEC-09)
> **Status:** ⛔ rascunho · **Escopo:** `athena/` (V2.2) · **Owner:** dono
> **Depende de:** fases 1–3 (o L0 lexical e o grafo verdes) · [`../../../../docs/adr/ADR-0004-braco-denso-e-provider.md`](../../../../docs/adr/ADR-0004-braco-denso-e-provider.md)
> **Bloqueia:** nada — é a fase que **depende** de uma assinatura
> **⛔ assinatura necessária:** **a Q-1 — o provider do embedding** (ADR-0004 D-2)

---

## 1 · Escopo

**Entra:**

- o **seam** do braço denso: a interface que o provider vai implementar, com o
  `content_hash` como guarda de re-embedding;
- a **instalação** da extensão `sqlite-vec` (é um pacote, **não** uma decisão);
- a **superfície Mini App** — a ordem, o escopo, o subgrafo — **depois** de o L0 estar
  verde.

**Não entra:**

- ⚠️ **a escolha do provider** — é a **Q-1**, e esta spec só escreve a **interface**;
- ⚠️ **reimplementar a validação do `initData`** — ela vive no escopo `telegram/` e
  valida contra o **token deste bot** (ADR-0012 D4) ⇒ ⇒ duplicá-la aqui viola a
  anti-contaminação **e** criaria duas verdades sobre a assinatura;
- ⚠️ **Redis** — o repo não tem Redis e decidiu o volume 2 em SQLite (ADR-0045 D-2);
- ⚠️ **as comunidades (Leiden/Louvain) e o HyDE** — são a fronteira **seguinte**, e
  exigem um provider que ainda não existe.

---

## 2 · Contrato

| Artefato | Onde | Regra |
|---|---|---|
| a extensão `sqlite-vec` | o ambiente Python | ⚠️ **ausente**: `sqlite3 index.sqlite` ⇒ `OperationalError: no such module: vec0` ⇒ ⇒ a tabela `vec_chunk` **não existe** |
| a guarda de re-embedding | `notes.content_hash` · `chunks.content_hash` | ⚠️ medido: **1786** de **13.509** chunks têm `embed_hash == content_hash` ⇒ **~87% têm** o embedding **calculado** e **0 gravados** |
| o `degraded` do envelope | `athena/src/athena/service.py:81` | **lista livre** ⇒ ⇒ `degraded:["dense"]` cabe **sem** schema novo |
| a validação do `initData` | escopo `telegram/` | **não** reimplementar aqui |
| o proxy TLS | ADR-0045 | prefixo `/athena` e `/hefesto` ⇒ ⇒ o Mini App não conhece a porta |

---

## 3 · Decisão

> **O braço denso escreve-se como seam — a interface, o `content_hash` e a degradação
> explícita — para que a assinatura do provider seja o único que falta, e a superfície
> Mini App fica para o fim porque superfície nunca é o gargalo.**

---

## 4 · Critérios de aceitação

- [ ] **AC-4.1** — a extensão `sqlite-vec` carrega no ambiente do produto.
      *Como se prova:* `python -c "import sqlite_vec; c=sqlite3.connect(':memory:');
      c.enable_load_extension(True); sqlite_vec.load(c)"` ⇒ **sem excepção** ⇒ ⇒ e
      `SELECT count(*) FROM vec_chunk` deixa de dar `no such module: vec0`.
- [ ] **AC-4.2** — a **tabela `vec_chunk` existe** depois do *rebuild*.
      *Como se prova:* `PRAGMA table_info(vec_chunk)` ⇒ **não vazia** ⇒ ⇒ e o `build`
      deixa de imprimir `WARNING: sqlite-vec unavailable`.
- [ ] **AC-4.3** — o **seam** é implementável por **qualquer** provider.
      *Como se prova:* existe um `Protocol` (ou equivalente) com
      `embed(texts) -> vectors` **e** `dimension` ⇒ ⇒ e um provider de **teste**
      determinístico (dimensão fixa, sem rede) **passa o mesmo portão**.
- [ ] **AC-4.4** — o re-embedding é **guardado** pelo `content_hash`.
      *Como se prova:* após o *rebuild* com o provider de teste,
      `SELECT count(*) FROM vec_chunk_chunks` > 0 ⇒ ⇒ e um segundo *rebuild* **sem**
      mexer no conteúdo **não** recalcula nada (o `embed_hash` bate com o
      `content_hash`) ⇒ ⇒ **zero trabalho repetido**.
- [ ] **AC-4.5** — sem o provider, o serviço **degrada em vez de morrer**.
      *Como se prova:* com o `sqlite-vec` **ausente**, `/v1/ask` devolve **200** com
      `ok:true` e `degraded:["dense"]` ⇒ ⇒ **é o `degraded` do envelope** (lista
      livre) ⇒ ⇒ **sem schema novo**.
- [ ] **AC-4.6** — o Mini App **não** é a prioridade: o seu portão é o L0 **verde**.
      *Como se prova:* a spec do Mini App **não** é iniciada enquanto
      `recall_at_20 ≥ 0,80` não for medido ⇒ ⇒ **a superfície espera pelo número**.

---

## 5 · Casos que não podem acontecer

| Caso | Por que importa |
|---|---|
| o provider ser **embutido** no motor | ⇒ ⇒ o provider deixa de ser uma decisão e passa a ser um facto ⇒ ⇒ **é o que a ADR-0004 D-2 proíbe** |
| o `vec_chunk` ser criado **sem** a extensão | ⇒ ⇒ a tabela existe mas está vazia ⇒ ⇒ e o `degraded` mente ⇒ ⇒ o `AC-4.2` |
| a validação do `initData` **duplicada** na Athena | ⇒ ⇒ duas verdades sobre a assinatura ⇒ ⇒ e a superfície do `telegram/` perde o dono do token |
| o Mini App começar **antes** do L0 verde | ⇒ ⇒ *"um bot bonito consumindo ranking errado devolve resposta errada com confiança alta"* (a regra do próprio repo) |
| o `degraded:["dense"]` **entrar** no `enum` do `Turn` | ⇒ ⇒ o `Turn` é contrato verificado em runtime ⇒ ⇒ e o transporte **não** é componente |
| **Redis** entrar como cache | ⇒ ⇒ o repo decidiu o volume 2 em SQLite (ADR-0045 D-2) ⇒ ⇒ um cache externo é um serviço novo |

---

## 6 · Perguntas abertas

| # | Pergunta | Impacto se errar | Decisão de |
|---|---|---|---|
| **Q-1** | **O provider** (ADR-0004 D-2): MiniMax cloud, local, ou híbrido? | sem provider, o braço denso não existe ⇒ ⇒ e `degraded: dense` fica | ⛔ **dono** — **sem default**: é a única decisão que a fase 4 espera, e o **seam** está escrito para a não travar |
| **Q-4.1** | A dimensão do embedding (1024 vs 1536) | ⚠️ `athena/retrieval/vaultsearch.py` tem `EMBED_DIM = 1536` e o `DESIGN.md` §11 marca 1536 como *"vendor-documented, not empirically confirmed"* ⇒ ⇒ um re-embedding errado é caro | dono — **default**: **a dimensão vem do provider** e decide-se **antes** do re-embedding (ADR-0004 D3) |
| **Q-4.2** | O `dense` entra no `Turn`? | ⛔ **não** — é degradação de **componente**, logo vive no `Turn`; a de **transporte** vive no envelope | dono — **default**: `dense` no `Turn` (já é o que o `enum` tem), transporte no envelope |

---

## 7 · História

- **2026-11-08** — criada. Medição de origem: `sqlite3 athena/retrieval/index.sqlite`
  ⇒ `OperationalError: no such module: vec0` ⇒ ⇒ `vec_chunk` **não existe** ⇒ ⇒ e o
  `eval` reporta `bracos: bm25, graph` com `degraded: dense` (2026-11-08).

---

## 8 · Pseudocode — o seam do provider

> 📌 **Contrato do módulo:** o seam define **o que o motor precisa**, não **quem
> serve**. O provider de teste é determinístico e sem rede — é o que permite
> testar o motor **antes** de o provider existir.

```python
# athena/src/athena/retrieval/embeddings.py
"""
O SEAM do embedding.

Este modulo NAO decide o provider (a ADR-0004 D-2 e do dono). Ele define:

  1. o CONTRATO que qualquer provider tem de cumprir;
  2. a GUARDA do re-embedding (o `content_hash` decide o que se recalcula);
  3. a DEGRADACAO explicita quando nao ha provider (o servico degrada, nao morre).

O provider de teste e deterministico e sem rede: e o que permite fechar o
GATE do motor antes de o provider existir.
"""
from __future__ import annotations

import hashlib
import sqlite3
from dataclasses import dataclass
from typing import Protocol, Sequence, runtime_checkable


@runtime_checkable
class EmbeddingProvider(Protocol):
    """O que o motor precisa de um provider. Nada mais."""

    #: a dimensao do vector (decidida ANTES do re-embedding — ADR-0004 D3)
    dimension: int

    def embed(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        """Devolve um vector por texto, na MESMA ordem."""
        ...


class UnavailableProvider:
    """O provider que NAO existe. O motor nao distingue 'sem provider' de
    'provider quebrado': nos dois casos o resultado e a MESMA degradacao."""

    dimension = 0

    def embed(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        raise RuntimeError("sem provider de embedding")


@dataclass(frozen=True)
class EmbedPlan:
    """O que recalcular, e o que nao."""
    to_embed: tuple[str, ...]     # os content_hash que mudaram
    skipped: int                  # quantos ja estavam em dia


def plan_reembedding(
    chunks: Sequence[tuple[int, str, str]],   # (chunk_id, content_hash, embed_hash)
) -> EmbedPlan:
    """O `content_hash` e a guarda: se o embed_hash == content_hash, nao recalcula.

    ⚠️ MEDIDO 2026-11-08: 1786 de 13.509 chunks tem `embed_hash == content_hash`
    (o embedding foi CALCULADO) e 0 gravados (o `vec_chunk` nem existe). Ou seja:
    o trabalho de calculo ja foi feito uma vez — e o que falta e GRAVAR.
    """
    a_calcular = tuple(
        str(chunk_id)
        for chunk_id, content_hash, embed_hash in chunks
        if embed_hash != content_hash
    )
    return EmbedPlan(to_embed=a_calcular, skipped=len(chunks) - len(a_calcular))


def store_embeddings(
    db: sqlite3.Connection,
    provider: EmbeddingProvider,
    texts_by_hash: dict[str, str],
) -> int:
    """Grava os vectors. A extensao `sqlite-vec` tem de estar carregada.

    Se nao estiver, o motor NAO CRASHA: devolve 0 e o servoico degrada.
    """
    try:
        db.enable_load_extension(True)
        sqlite_vec.load(db)
        db.enable_load_extension(False)
    except Exception:
        return 0            # degradacao explicita; o `degraded` leva "dense"
    gravados = 0
    for content_hash, texto in texts_by_hash.items():
        vector = provider.embed([texto])[0]
        db.execute(
            "INSERT OR REPLACE INTO vec_chunk(chunks_hash, embedding) VALUES (?, ?)",
            (content_hash, sqlite_vec.serialize_float32(vector)),
        )
        gravados += 1
    db.commit()
    return gravados


class DeterministicTestProvider:
    """Um provider de TESTE: sem rede, sem chave, sempre igual.

    ⚠️ Serve para fechar o GATE do motor (a gravacao, a guarda, a degradacao).
    Nao serve para medir a QUALIDADE — um provider de teste embute um vector
    sem semantica, e o `recall_at_20` medido com ele nao significa nada.
    """

    def __init__(self, dimension: int = 8) -> None:
        self.dimension = dimension

    def embed(self, texts: Sequence[str]) -> Sequence[Sequence[float]]:
        saida = []
        for texto in texts:
            digest = hashlib.sha256(texto.encode("utf-8")).digest()
            saida.append([b / 255.0 for b in digest[: self.dimension]])
        return saida
```

---

## 9 · TDD anchors (os testes que fecham a fase)

| # | teste | o que prova | onde |
|---|---|---|---|
| **T-4.1** | `test_provider_indisponivel_degrada_e_nao_crasha` | sem provider ⇒ `embed` levanta ⇒ ⇒ o chamador **não** propaga a excepção ⇒ ⇒ o serviço degrada | `athena/tests/test_retrieve_embeddings.py` |
| **T-4.2** | `test_guard_nao_recalcula` | `embed_hash == content_hash` ⇒ **não** recalcula ⇒ ⇒ zero trabalho repetido | idem |
| **T-4.3** | `test_plan_reembedding_calcula_e_skipa` | o plano diz o que calcular **e** quantos saltou ⇒ ⇒ o número é visível | idem |
| **T-4.4** | `test_store_sem_extensao_devolve_zero` | sem `sqlite-vec` ⇒ devolve **0**, não levanta ⇒ ⇒ o `degraded` leva "dense" | idem |
| **T-4.5** | `test_provider_de_teste_e_deterministico` | o mesmo texto ⇒ o mesmo vector ⇒ ⇒ o gate é reprodutível | idem |
| **T-4.6** | `test_dimensao_vem_do_provider` | o `EMBED_DIM` **não** está codificado no motor ⇒ ⇒ a dimensão decide-se **antes** do re-embedding | idem |
| **T-4.7** | `test_o_turn_nao_cresce_com_dense` | `dense` já está no `enum` de `degraded` do `Turn` **e** não entra nenhum estado de transporte ⇒ ⇒ **sem schema novo** | idem |
| **T-4.8** | `test_a_superficie_espera_pelo_l0` | a spec do Mini App **não** arranca sem `recall_at_20 ≥ 0,80` medido ⇒ ⇒ **a superfície espera pelo número** | idem |

⚠️ **O `T-4.5` tem um limite explícito:** o provider de teste fecha o **portão**, não a
**qualidade**. ⇒ ⇒ **medir o `recall_at_20` com ele é medição sem significado** ⇒ ⇒
**o `recall_at_20` só conta com o provider real (a Q-1)** ⇒ ⇒ e **é por isso que a
fase 4 espera pela assinatura**, e as fases 1–3 não.
