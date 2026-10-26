"""Classificacao do probe MCP: o canal vivo e' distinguido do canal morto."""

from __future__ import annotations

from athena.core import mcp


def test_verdicts_are_distinct() -> None:
    assert mcp.ALIVE != mcp.TOKEN
    assert mcp.STALE_ROUTE != mcp.DOWN


def test_token_error_is_still_a_live_channel() -> None:
    p = mcp.McpProbe(mcp.TOKEN, "HTTP 401")
    assert p.ok
    assert not p.usable


def test_stale_route_is_not_live() -> None:
    p = mcp.McpProbe(mcp.STALE_ROUTE, "HTTP 502")
    assert not p.ok
    assert not p.usable


def test_down_is_not_live() -> None:
    p = mcp.McpProbe(mcp.DOWN, "sem resposta")
    assert not p.ok


def test_alive_is_usable() -> None:
    p = mcp.McpProbe(mcp.ALIVE, "HTTP 200")
    assert p.ok
    assert p.usable
