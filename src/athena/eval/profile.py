"""O perfil de recuperacao e o ESPACO DE ACAO do auto-research.

O espaco de acao e ordenado por **camada** (L1..L7), na ordem da fonte
`01_master_index.md` §1:

    L1 Embedding -> L2 Chunking -> L3 Indexing -> L4 Retrieval
    -> L5 Fusion -> L6 Reranking -> L7 Generation

e a regra da fonte e explicita: *"never tune a higher layer before
exhausting the lower one. A bad chunking strategy (L2) cannot be fixed by
a better reranker (L6)."* ⇒ O loop caminha a lista **nesta ordem** e, por
construcao, nao consegue tocar uma camada alta antes de esgotar a baixa.

Cada Eixo carrega os tres numeros da "tuning rule of three"
(`01_master_index.md` §6): default, recomendado e a faixa a varrer.

Eixo bloqueado nao e Eixo ausente: ele fica na lista com o **motivo
exato**, porque um Eixo que sumiu do espaco de acao e um Eixo que ninguem
relembrou.

**Spec:** docs/PLAN-phases.md FASE 2 (REQ-AT-EVAL-02, REQ-AT-EVAL-05)
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from athena.applicability import ApplicabilityPolicy

#: as camadas do bolo de recuperacao, na ordem da regra do corpus
LAYERS = ("L1", "L2", "L3", "L4", "L5", "L6", "L7")

#: politicas de aplicabilidade candidatas — o Eixo "filters" da camada L4
POLICIES: tuple[ApplicabilityPolicy, ...] = (
    ApplicabilityPolicy(),
    ApplicabilityPolicy(exclude_status=("archived",)),
    ApplicabilityPolicy(exclude_status=("archived", "wip")),
    ApplicabilityPolicy(exclude_status=("archived", "wip"), exclude_daily=True),
)


@dataclass(frozen=True)
class Knob:
    """Um Eixo do espaco de acao."""
    name: str
    layer: str
    default: Any
    recommended: Any
    low: Any
    high: Any
    candidates: tuple[Any, ...] = ()
    tunable: bool = True
    expensive: bool = False
    reason: str = ""

    def grid(self) -> tuple[Any, ...]:
        """Os pontos a varrer. O default entra sempre."""
        if self.candidates:
            pts = list(self.candidates)
        else:
            pts = [self.low, self.recommended, self.high]
        if self.default not in pts:
            pts.insert(0, self.default)
        return tuple(pts)


@dataclass(frozen=True)
class TuningProfile:
    """Os valores dos Eixos. O que o motor roda com eles."""
    bm25_weights: tuple[float, float] = (5.0, 1.0)
    filters: ApplicabilityPolicy = field(default_factory=ApplicabilityPolicy)
    top_k: int = 20
    graph_max_seeds: int = 12
    graph_max_notes: int = 40
    graph_weight: float = 0.5
    rrf_k: int = 15
    candidate_k: int = 50

    def get(self, name: str) -> Any:
        return getattr(self, name)

    def with_(self, name: str, value: Any) -> "TuningProfile":
        """Uma copia com um Eixo trocado. O perfil original nao muda."""
        return replace(self, **{name: value})

    def as_dict(self) -> dict[str, Any]:
        return {
            "bm25_weights": list(self.bm25_weights),
            "filters": {
                "exclude_status": list(self.filters.exclude_status),
                "include_prefix": list(self.filters.include_prefix),
                "exclude_prefix": list(self.filters.exclude_prefix),
                "exclude_daily": self.filters.exclude_daily,
                "require_keys": list(self.filters.require_keys),
                "exclude_keys": list(self.filters.exclude_keys),
            },
            "top_k": self.top_k,
            "graph_max_seeds": self.graph_max_seeds,
            "graph_max_notes": self.graph_max_notes,
            "graph_weight": self.graph_weight,
            "rrf_k": self.rrf_k,
            "candidate_k": self.candidate_k,
        }

    def describe(self) -> str:
        return (
            f"bm25_weights={self.bm25_weights} top_k={self.top_k} "
            f"graph_weight={self.graph_weight} seeds={self.graph_max_seeds} "
            f"notes={self.graph_max_notes} rrf_k={self.rrf_k} "
            f"candidate_k={self.candidate_k} filters=[{self.filters.describe()}]"
        )


#: O ESPACO DE ACAO, na ordem da camada. A ordem NAO e decorativa.
ACTION_SPACE: tuple[Knob, ...] = (
    Knob(
        name="embedding_model",
        layer="L1",
        default="bge-m3",
        recommended="bge-m3",
        low="bge-m3",
        high="bge-m3",
        tunable=False,
        reason=(
            "D-3 / ADR-0004: nao ha provider. O indice nunca recebeu embedding "
            "real (o `EMBED_DIM=1536` veio de um javadoc, nao de uma medicao) "
            "e a camada L1 e a primeira da regra do corpus."
        ),
    ),
    Knob(
        name="chunking",
        layer="L2",
        default="sentence+overlap",
        recommended="sentence+overlap",
        low="sentence",
        high="semantic",
        tunable=False,
        expensive=True,
        reason=(
            "exige reindex (120 s aqui, 341 s a frio) e invalida qualquer "
            "rotulo por chunk_id; o rotulo do conjunto dourado e por caminho."
        ),
    ),
    Knob(
        name="bm25_weights",
        layer="L3",
        default=(5.0, 1.0),
        recommended=(5.0, 1.0),
        low=(1.0, 0.0),
        high=(12.0, 5.0),
        candidates=(
            (1.0, 1.0), (2.0, 1.0), (5.0, 1.0), (8.0, 1.0), (12.0, 1.0),
            (5.0, 0.0), (5.0, 2.0), (5.0, 5.0),
        ),
        reason=(
            "peso de campo do FTS5 (`bm25(fts_chunk, w0, w1)`). O k1/b do BM25 "
            "do FTS5 sao fixos (1,2 / 0,75 — os mesmos recomendados pela fonte) "
            "e nao sao expostos; o unico Eixo e o peso por campo."
        ),
    ),
    Knob(
        name="candidate_k",
        layer="L3",
        default=50,
        recommended=50,
        low=50,
        high=200,
        candidates=(50, 100, 150, 200),
        reason=(
            "candidatos por braco (bm25 e denso). O contrato "
            "(`athena/contracts/policy.schema.json` -> `globals.candidate_k`, "
            "max 200) JA o declarava e NINGUEM o lia — o motor tinha o 50 "
            "escrito a mao. Agora e' uma constante do motor lida em tempo de "
            "CHAMADA. MEDIDO (2026-11-09): 50 -> 150 recupera os casos cuja "
            "nota esperada estava fora do top-50 dos dois bracos (q007, "
            "q010, q011, q012, q015, q018, q020 sao INVISIVEIS ao bm25 com 50 "
            "candidatos, porque o corpus e' em ingles e a pergunta em "
            "portugues). Com o `rrf_k=15` o 50 chega para os alvos — por "
            "isso o default continua 50 e o 150 fica como alavanca do Eixo, "
            "nao como default."
        ),
    ),
    Knob(
        name="filters",
        layer="L4",
        default=POLICIES[0],
        recommended=POLICIES[2],
        low=POLICIES[0],
        high=POLICIES[3],
        candidates=POLICIES,
        reason=(
            "portao de aplicabilidade: o indice ja carrega `notes.fm_keys` / "
            "`notes.fm_values` e ninguem le. A fonte lista 'filters' como Eixo "
            "de L4 e lista 'sem filtro de status' como modo de falha."
        ),
    ),
    Knob(
        name="top_k",
        layer="L4",
        default=20,
        recommended=20,
        low=20,
        high=60,
        candidates=(20, 30, 40, 60),
        reason="profundidade da hidratacao; a metrica continua medida @20.",
    ),
    Knob(
        name="graph_max_seeds",
        layer="L4",
        default=12,
        recommended=12,
        low=4,
        high=24,
        candidates=(4, 8, 12, 16, 24),
        reason="sementes do grafo tiradas do topo fundido (guardiao de hub).",
    ),
    Knob(
        name="graph_max_notes",
        layer="L4",
        default=40,
        recommended=40,
        low=10,
        high=80,
        candidates=(10, 20, 40, 60, 80),
        reason="teto de notas expandidas por consulta (guardiao de hub).",
    ),
    Knob(
        name="graph_weight",
        layer="L5",
        default=0.5,
        recommended=0.5,
        low=0.0,
        high=1.5,
        candidates=(0.0, 0.25, 0.5, 0.75, 1.0, 1.5),
        reason=(
            "peso do braco de grafo na fusao RRF. O grafo entra DEPOIS da "
            "primeira fusao e ELEVACAO: nunca introduz um documento."
        ),
    ),
    Knob(
        name="rrf_k",
        layer="L5",
        default=15,
        recommended=15,
        low=5,
        high=60,
        candidates=(10, 15, 30, 60),
        reason=(
            "DESBLOQUEADO 2026-11-09. Era `rrf(rank_lists, k: int = RRF_K)` — "
            "o default ligado em TEMPO DE DEFINICAO, por isso mudar o global "
            "do modulo nao mudava nada. Agora o `k` e' lido em tempo de "
            "CHAMADA (`k=None` => global `RRF_K`), como o `GRAPH_WEIGHT`. "
            "O `DESIGN.md` §5.1 previa a condicao exacta: 'Keep 60 unless "
            "you have a labelled set to tune against' — e o conjunto "
            "dourado ja existe. "
            "MEDIDO (2026-11-09, indice vivo): 21 casos => k=60: mrr 0,4852 "
            "· hit_rate 0,9048; k=15: mrr 0,6791 · hit_rate 1,0000. "
            "35 casos (2026-11-10) => k=15: recall 0,9943 · mrr 0,7203 "
            "· hit_rate 1,0000 · precision 0,2286 ⇒ o portao fecha (rc=0). "
            "Com k=60 o rank quase nao distingue posicoes (rank 1 = 1/61, "
            "rank 50 = 1/110: spread de 1,8x) e o braco denso — o unico "
            "multilingue — nao consegue levantar a nota que o braco lexical "
            "(cego ao portugues) nao alcanca."
        ),
    ),
    Knob(
        name="reranker",
        layer="L6",
        default="ninguem",
        recommended="ninguem",
        low="ninguem",
        high="cross-encoder",
        tunable=False,
        reason=(
            "a fonte recomenda PULAR o reranker neste tamanho de corpus "
            "(50 candidatos x 100-500 ms = 5-25 s contra 4,4 ms de recuperacao) "
            "e a FASE 9 do plano e condicional a avaliacao pedir."
        ),
    ),
    Knob(
        name="generation",
        layer="L7",
        default="minimax",
        recommended="minimax",
        low="minimax",
        high="minimax",
        tunable=False,
        reason=(
            "fora do escopo do harness de recuperacao: as metricas de geracao "
            "(RAGAS) exigem LLM e o REQ-AT-EVAL-04 exige que o harness rode "
            "offline."
        ),
    ),
)


def knob(name: str) -> Knob:
    """O Eixo pelo nome. Levanta se o nome nao existir."""
    for k in ACTION_SPACE:
        if k.name == name:
            return k
    raise KeyError(f"eixo desconhecido: {name}")


def blocked_knobs() -> tuple[Knob, ...]:
    """Os Eixos que existem mas nao podem ser tocados — e por que."""
    return tuple(k for k in ACTION_SPACE if not k.tunable)
