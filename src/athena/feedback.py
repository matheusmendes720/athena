"""A memoria de feedback (S6): o sinal do dono vira **peso**, nao veto.

O dono marca a resposta como **errada** ou **incompleta**. O sinal:

1. entra num **log append-only** (`athena/memory/feedback.jsonl`) — fora do
   git, fora do vault, fora do indice derivado;
2. vira um **arquivo de features** derivado (`athena/config/feedback-features.json`),
   com **decaimento** — sem decaimento, o feedback vira permanente;
3. age no **re-rank** (`athena/src/athena/retrieve.py`): "errado" **penaliza**
   (multiplicador limitado sobre o score fundido), "incompleto" **expande**
   (um segundo passo, com o proprio retrieve).

⚠️ **O indice derivado nunca e reescrito** — ele se reconstroi. E o **vault**
e read-only (F-035): o feedback nao escreve nele, nunca.

**Spec:** telegram/docs/specs/SPEC-10-orquestracao.md (S6)
"""

from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path
from typing import Any, Iterable

from athena.core import paths

#: os dois vereditos do dono
WRONG = "wrong"
INCOMPLETE = "incomplete"
VERDICTS = (WRONG, INCOMPLETE)

#: o teto da penalidade (o score nunca zera, e nunca vira negativo)
MAX_PENALTY = 0.6

#: a penalidade por sinal, antes do decaimento
PENALTY_PER_SIGNAL = 0.3

#: a meia-vida do sinal, em dias (o feedback esquece)
HALF_LIFE_DAYS = 14.0

#: onde o sinal e gravado (append-only) e onde o derivado mora
LEDGER_NAME = "feedback.jsonl"
FEATURES_NAME = "feedback-features.json"


def ledger_path() -> Path:
    return paths.memory_dir() / LEDGER_NAME


def features_path() -> Path:
    return paths.config_dir() / FEATURES_NAME


# --------------------------------------------------------------------- sinal
def record(verdict: str, notes: Iterable[str], query: str = "",
           source: str = "") -> dict[str, Any]:
    """Grava um sinal. Devolve a linha gravada."""
    if verdict not in VERDICTS:
        raise ValueError(f"veredito invalido: {verdict}")
    entry = {
        "verdict": verdict,
        "notes": [str(n) for n in notes if n],
        "query": query or "",
        "source": source or "",
        "ts": time.time(),
    }
    path = ledger_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    return entry


def entries() -> list[dict[str, Any]]:
    """O log inteiro (append-only). Lines malformadas sao ignoradas."""
    path = ledger_path()
    if not path.exists():
        return []
    out: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and data.get("verdict") in VERDICTS:
            out.append(data)
    return out


# ------------------------------------------------------------------ features
def decay(ts: float, now: float | None = None) -> float:
    """O peso do sinal no tempo: 1.0 agora, 0.5 em meia-vida."""
    now = now if now is not None else time.time()
    age_days = max(0.0, (now - float(ts or 0.0)) / 86400.0)
    return 0.5 ** (age_days / HALF_LIFE_DAYS)


def features(now: float | None = None) -> dict[str, Any]:
    """As features derivadas do log: a penalidade por nota e a expansao.

    O arquivo derivado e **cache**: se nao existir, ele e construido a partir
    do log (que e a fonte). Por isso o log nunca e reescrito.
    """
    now = now if now is not None else time.time()
    penalties: dict[str, dict[str, Any]] = {}
    expand: list[str] = []
    for entry in entries():
        weight = decay(entry.get("ts", 0.0), now)
        for note in entry.get("notes") or []:
            item = penalties.setdefault(note, {"penalty": 0.0, "count": 0, "last": 0.0})
            item["count"] += 1
            item["last"] = max(item["last"], float(entry.get("ts") or 0.0))
            if entry["verdict"] == WRONG:
                item["penalty"] = min(
                    MAX_PENALTY,
                    item["penalty"] + PENALTY_PER_SIGNAL * weight,
                )
            else:
                expand.append(note)
    return {
        "version": "feedback-features.v1",
        "notes": penalties,
        "expand": sorted(set(expand)),
        "updated": now,
    }


def write_features(now: float | None = None) -> dict[str, Any]:
    """Reescreve o arquivo derivado (o log nao e tocado)."""
    feats = features(now)
    path = features_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(feats, ensure_ascii=False, sort_keys=True, indent=2),
                    encoding="utf-8")
    return feats


# ------------------------------------------------------------------ re-rank
def penalty_for(note: str, feats: dict[str, Any] | None = None) -> float:
    feats = feats if feats is not None else features()
    return float((feats.get("notes") or {}).get(note, {}).get("penalty", 0.0))


def apply_penalty(candidates: list[Any], feats: dict[str, Any] | None = None) -> list[Any]:
    """Aplica a penalidade e **reordena** — sem reordenar, o sinal nao muda nada.

    A reordenacao e *estavel*: entre dois candidatos com o mesmo score, a
    ordem original do motor se mantem. O `Candidate` e *frozen*: a mudanca
    e uma **copia** nova, nunca uma mutacao.
    """
    import dataclasses

    feats = feats if feats is not None else features()
    out = list(candidates)
    for i, cand in enumerate(out):
        note = getattr(cand, "note", "") or ""
        p = penalty_for(note, feats)
        if p:
            out[i] = dataclasses.replace(cand, fused=float(cand.fused) * (1.0 - p))
    out.sort(key=lambda c: -float(getattr(c, "fused", 0.0)))
    return out


def expansion_terms(feats: dict[str, Any] | None = None) -> str:
    """Os termos da **expansao**: o nome das notas marcadas como incompletas.

    O segundo passo usa esses termos como consulta — o motor encontra o que
    o contexto deixou de fora, sem que ninguem precise do indice reescrito.
    """
    feats = feats if feats is not None else features()
    termos = []
    for note in feats.get("expand") or []:
        stem = Path(str(note)).stem
        if stem:
            termos.append(stem)
    return " ".join(sorted(set(termos)))
