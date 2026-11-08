"""O conjunto dourado — as perguntas com a resposta esperada.

O ROTULO e o CAMINHO DA NOTA, nao o `chunk_id`. A razao e dura: o
`chunk_id` muda quando o chunking muda, e o chunking (L2) e uma das
camadas que um loop de melhoria pode tocar. Um conjunto rotulado por
`chunk_id` invalida a si mesmo na primeira experimentacao — e o
experimento nao produziria numero, produzeria lixo. O caminho da nota e a
identidade estavel: o vault e read-only e o caminho e a chave primaria da
tabela `notes`.

O `chunk_id` e aceito como anotacao opcional, para medir finura — mas
nunca e a chave do conjunto.

Formato: JSONL, um caso por linha. Git-friendly, append-friendly e
revisavel linha a linha — que e o que um conjunto anotado a mao precisa.

    {"id": "q001", "query": "quando o tunnel cai, quem cura?",
     "relevant_paths": ["3_indice/phone-tailnet-access/00_INDEX.md"]}

**Spec:** docs/PLAN-phases.md FASE 2 (REQ-AT-EVAL-01)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator


@dataclass(frozen=True)
class EvalCase:
    """Uma pergunta com as notas que a respondem."""
    id: str
    query: str
    relevant_paths: tuple[str, ...]
    relevant_chunk_ids: tuple[int, ...] = ()
    tags: tuple[str, ...] = ()

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "EvalCase":
        return cls(
            id=str(raw.get("id", "")),
            query=str(raw.get("query", "")),
            relevant_paths=tuple(str(p) for p in (raw.get("relevant_paths") or ())),
            relevant_chunk_ids=tuple(int(c) for c in (raw.get("relevant_chunk_ids") or ())),
            tags=tuple(str(t) for t in (raw.get("tags") or ())),
        )

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.id,
            "query": self.query,
            "relevant_paths": list(self.relevant_paths),
        }
        if self.relevant_chunk_ids:
            out["relevant_chunk_ids"] = list(self.relevant_chunk_ids)
        if self.tags:
            out["tags"] = list(self.tags)
        return out


@dataclass(frozen=True)
class CaseSet:
    """O conjunto dourado."""
    cases: tuple[EvalCase, ...]
    name: str = ""

    def __len__(self) -> int:
        return len(self.cases)

    def __iter__(self) -> Iterator[EvalCase]:
        return iter(self.cases)

    @property
    def ids(self) -> tuple[str, ...]:
        return tuple(c.id for c in self.cases)

    # -- io ----------------------------------------------------------------
    @classmethod
    def load(cls, path: Path) -> "CaseSet":
        """Le JSONL. Uma linha quebrada e um erro — nao um caso pulado."""
        text = Path(path).read_text(encoding="utf-8")
        cases: list[EvalCase] = []
        for lineno, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{lineno}: JSON invalido: {exc}") from exc
            cases.append(EvalCase.from_dict(raw))
        return cls(cases=tuple(cases), name=Path(path).stem)

    def write(self, path: Path) -> None:
        """Grava JSONL. Uma linha por caso, ordem estavel."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        lines = [json.dumps(c.to_dict(), ensure_ascii=False, sort_keys=True) for c in self.cases]
        path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    # -- validacao ---------------------------------------------------------
    def validate(self) -> list[str]:
        """Os problemas do conjunto. Vazio = conjunto valido.

        Nao levanta: o dono precisa ver TODOS os problemas de uma vez, e
        um conjunto quebrado nao pode virar um conjunto "parcialmente
        aceito" em silencio.
        """
        problems: list[str] = []
        if not self.cases:
            problems.append("conjunto vazio — nenhuma pergunta")
        seen: set[str] = set()
        for case in self.cases:
            if not case.id:
                problems.append("caso sem id")
            elif case.id in seen:
                problems.append(f"id duplicado: {case.id}")
            else:
                seen.add(case.id)
            if not case.query.strip():
                problems.append(f"{case.id}: query vazia")
            if not case.relevant_paths:
                problems.append(f"{case.id}: sem relevant_paths")
            for p in case.relevant_paths:
                if p.startswith("/") or "\\" in p:
                    problems.append(f"{case.id}: caminho nao relativo/vault: {p}")
                if p.startswith("./"):
                    problems.append(f"{case.id}: caminho com './': {p}")
        return problems

    def ok(self) -> bool:
        return not self.validate()

    def content_hash(self) -> str:
        """A impressao digital do conjunto — o `eval_version` do ledger.

        Automatica de proposito: uma versao escrita a mao diverge do
        arquivo assim que alguem edita uma linha; o hash do conteudo nao.
        E e o que congela o set (ADR-0008 D2): duas medicoes com o mesmo
        hash medem o mesmo gabarito.
        """
        import hashlib

        payload = json.dumps(
            [c.to_dict() for c in self.cases], ensure_ascii=False, sort_keys=True
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]

    def render(self) -> str:
        """Resumo do conjunto: quantas perguntas, quantas tags."""
        lines = [f"conjunto {self.name or '(sem nome)'}: {len(self.cases)} perguntas"]
        tags: dict[str, int] = {}
        for c in self.cases:
            for t in c.tags:
                tags[t] = tags.get(t, 0) + 1
        if tags:
            lines.append("  tags: " + ", ".join(f"{k}={v}" for k, v in sorted(tags.items())))
        lines.append(f"  labels: {sum(len(c.relevant_paths) for c in self.cases)} caminhos")
        problems = self.validate()
        if problems:
            lines.append(f"  PROBLEMAS ({len(problems)}):")
            lines.extend(f"    - {p}" for p in problems)
        return "\n".join(lines)
