"""O plano e a degradacao: tira um braco sem quebrar o resto."""

from __future__ import annotations

from athena import planner


def test_default_plan_has_three_arms() -> None:
    p = planner.Plan()
    assert p.arms == ("bm25", "dense", "graph")
    assert len(p.weights) == 3


def test_without_removes_the_arm_and_its_weight() -> None:
    p = planner.Plan().without("dense")
    assert "dense" not in p.arms
    assert len(p.weights) == 2
    assert "bm25" in p.arms
    assert "graph" in p.arms


def test_without_missing_arm_is_a_noop() -> None:
    p = planner.Plan()
    q = p.without("bm25")
    assert "bm25" not in q.arms
    assert len(q.weights) == 2


def test_hops_never_exceeds_one_by_default() -> None:
    assert planner.Plan().hops == 1
