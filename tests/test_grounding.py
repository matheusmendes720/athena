"""O gate de grounding: nunca aprova o que nao julguei."""

from __future__ import annotations

from athena import grounding


def test_unimplemented_grounding_never_passes() -> None:
    """Sem juiz, o veredito e UNGROUNDED — nunca GROUNDED."""
    rep = grounding.judge([], "uma resposta")
    assert rep.verdict is grounding.Verdict.UNGROUNDED
    assert not rep.may_answer()


def test_may_answer_only_for_grounded_verdicts() -> None:
    assert grounding.GroundingReport(verdict=grounding.Verdict.GROUNDED).may_answer()
    assert not grounding.GroundingReport(verdict=grounding.Verdict.STUCK).may_answer()
    assert not grounding.GroundingReport(verdict=grounding.Verdict.UNGROUNDED).may_answer()


def test_coverage_is_bounded() -> None:
    rep = grounding.GroundingReport(verdict=grounding.Verdict.GROUNDED, coverage=0.5)
    assert 0.0 <= rep.coverage <= 1.0
