"""A memoria e append-only e round-trips sem perder campo."""

from __future__ import annotations

from pathlib import Path

from athena.core.memory import Turn, TurnsJournal


def test_journal_roundtrip(tmp_path: Path) -> None:
    j = TurnsJournal(tmp_path / "turns.jsonl")
    j.append(
        Turn(
            turn_id="t-000001",
            raw_query="o que o KG diz sobre X?",
            intent="explain_with_citations",
            keyphrases=["kg", "x"],
            plan={"arms": ["bm25"], "k": 20, "weights": [1.0], "hops": 1},
            grounding={"verdict": "grounded", "coverage": 0.9},
        )
    )
    turns = j.read_all()
    assert len(turns) == 1
    t = turns[0]
    assert t.turn_id == "t-000001"
    assert t.intent == "explain_with_citations"
    assert t.grounding["verdict"] == "grounded"


def test_journal_never_rewrites(tmp_path: Path) -> None:
    path = tmp_path / "turns.jsonl"
    j = TurnsJournal(path)
    j.append(Turn(turn_id="t-000001", raw_query="a"))
    first = path.read_text(encoding="utf-8")
    j.append(Turn(turn_id="t-000002", raw_query="b"))
    second = path.read_text(encoding="utf-8")
    assert second.startswith(first)
    assert len(second.strip().splitlines()) == 2


def test_journal_of_missing_file_is_empty(tmp_path: Path) -> None:
    assert TurnsJournal(tmp_path / "nope.jsonl").read_all() == []


def test_policy_store_roundtrip(tmp_path: Path) -> None:
    from athena.core.memory import PolicyStore

    store = PolicyStore(tmp_path / "policy.json")
    assert store.load()["classes"] == {}
    store.save({"version": "v1", "default_plan": {"arms": ["bm25"]}, "classes": {"x": {}}})
    assert store.load()["version"] == "v1"
