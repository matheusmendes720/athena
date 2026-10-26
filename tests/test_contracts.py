"""Os tres contratos da Athena, e a semantica que o schema nao expressa."""

from __future__ import annotations

import json

from athena.core import contracts, paths


def test_all_contracts_valid() -> None:
    for res in contracts.validate_all():
        assert res.ok, res.errors


def test_schemas_are_valid_schemas() -> None:
    import jsonschema

    for p in (paths.turn_schema_path(), paths.policy_schema_path()):
        jsonschema.Draft202012Validator.check_schema(contracts.load_json(p))


def test_allowlist_has_no_wildcard_in_write() -> None:
    data = contracts.load_json(paths.tool_allowlist_path())
    for pat in data["tiers"]["write"]["patterns"]:
        assert "*" not in pat, f"curinga no tier de escrita: {pat}"


def test_allowlist_tiers_are_disjoint() -> None:
    data = contracts.load_json(paths.tool_allowlist_path())
    tiers = data["tiers"]
    read = set(tiers["read"]["patterns"])
    guarded = set(tiers["guarded"]["patterns"])
    write = set(tiers["write"]["patterns"])
    assert not (read & guarded)
    assert not (read & write)
    assert not (guarded & write)


def test_allowlist_covers_exactly_51_tools() -> None:
    """24 + 5 + 22 = 51 — a contagem do tools/list ao vivo."""
    data = contracts.load_json(paths.tool_allowlist_path())
    total = sum(len(v["patterns"]) for v in data["tiers"].values())
    assert total == 51, f"o allowlist cobre {total} tools, nao 51"


def test_allowlist_matches_the_live_snapshot() -> None:
    """O allowlist nao pode divergir do snapshot do tools/list."""
    snap_path = paths.contracts_dir() / "mcp-tools.snapshot.json"
    if not snap_path.exists():
        return
    snapshot = json.loads(snap_path.read_text(encoding="utf-8"))
    live = set(snapshot["tools"])
    data = contracts.load_json(paths.tool_allowlist_path())
    covered = set()
    for tier in data["tiers"].values():
        covered |= set(tier["patterns"])
    assert covered == live, (
        f"divergencia: {sorted(live - covered)} no servidor e nao no allowlist; "
        f"{sorted(covered - live)} no allowlist e nao no servidor"
    )


def test_write_tier_excludes_reading_lookalikes() -> None:
    """`get_or_create_*` nao pode estar no tier de leitura."""
    data = contracts.load_json(paths.tool_allowlist_path())
    read = set(data["tiers"]["read"]["patterns"])
    assert "get_or_create_daily_note" not in read
    assert "get_or_create_periodic_note" not in read
