"""Resolucao fuzzy: normalizar antes de aproximar."""

from __future__ import annotations

from athena import resolve


def test_normalize_strips_accents_and_spaces() -> None:
    assert resolve.normalize("Maturação de Conhecimento") == "maturacaodeconhecimento"
    assert resolve.normalize("Maturação") == resolve.normalize("maturacao")


def test_trigram_similarity_is_symmetric_and_bounded() -> None:
    a = resolve.trigram_similarity("maturacao", "maturacao")
    assert a == 1.0
    b = resolve.trigram_similarity("maturacao", "maturacaoxml")
    c = resolve.trigram_similarity("maturacao", "matematica")
    assert 0.0 <= b <= 1.0
    assert 0.0 <= c <= 1.0
    assert b == resolve.trigram_similarity("maturacao", "maturacaoxml")
    assert b > c


def test_trigram_of_disjoint_strings_is_zero() -> None:
    assert resolve.trigram_similarity("abc", "xyz") == 0.0


def test_unresolved_link_returns_none() -> None:
    from pathlib import Path

    res = resolve.resolve("Link Que Nao Existe", Path("."))
    assert res.target is None
    assert res.method == "unresolved"
