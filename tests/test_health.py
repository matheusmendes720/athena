"""Auto-cura: os detectores medem o PLANO DE DADOS (contrato C-2)."""

from __future__ import annotations

from athena import health


def test_surfaces_are_the_four_known() -> None:
    assert {s.value for s in health.Surface} == {"SH-1", "SH-2", "SH-3", "SH-4"}


def test_detect_is_not_implemented_yet() -> None:
    """Enquanto nao ha detector, ele LEVANTA — nao devolve 'saudavel'."""
    try:
        health.detect(health.Surface.SH3_TRANSPORT)
    except NotImplementedError:
        return
    raise AssertionError("um detector ausente nao pode devolver 'saudavel'")
