"""Auto-cura: os detectores medem o PLANO DE DADOS (contrato C-2).

O `AGENTS.md` registava *"0 testes para doctor.py (o portao do escopo)"* — e o
`health.py` estava no mesmo estado. Cada teste aqui fixa uma das armadilhas que
a SPEC-06 lista.

⚠️ O teste que aqui vivia (`test_detect_is_not_implemented_yet`) fixava o
**stub**: `detect()` levantava `NotImplementedError`. Os detectores foram
implementados em 2026-11-09, por isso esse teste deixou de descrever o codigo.
O espirito dele sobrevive em `test_detect_never_raises`: um detector que falha
devolve `healed=False`, **nunca** "saudavel".
"""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path
from typing import ClassVar

import pytest

from athena import health
from athena.core import mcp


@pytest.fixture(autouse=True)
def _reset_cache() -> None:
    """O SH-1 tem cache de modulo: sem isto os testes contaminam-se."""
    health._sh1_cache = None


@pytest.fixture(autouse=True)
def _reset_state(tmp_path: Path, monkeypatch) -> None:
    """O estado da Fase 2b e' global: o streak e o flag do denso.

    Sem isto, um teste que desliga o denso contamina o seguinte — e o streak
    do SH-4 vive num ficheiro que sobrevive ao processo.
    """
    from athena import retrieve

    monkeypatch.setenv("ATHENA_STATE_DIR", str(tmp_path / "state"))
    monkeypatch.delenv("ATHENA_HEAL_REINDEX_BUDGET_S", raising=False)
    monkeypatch.delenv("ATHENA_REPAIR_MCP_CMD", raising=False)
    retrieve.enable_dense()


def test_surfaces_are_the_four_known() -> None:
    assert {s.value for s in health.Surface} == {"SH-1", "SH-2", "SH-3", "SH-4"}


# ------------------------------------------------------------------- SH-1


def _touch(path: Path, mtime: float, content: str = "# nota\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    os.utime(path, (mtime, mtime))


def test_sh1_healthy_when_index_is_newer(tmp_path: Path, monkeypatch) -> None:
    vault = tmp_path / "vault"
    _touch(vault / "a.md", 1000.0)
    index = tmp_path / "index.sqlite"
    _touch(index, 2000.0, "")

    monkeypatch.setenv("ATHENA_VAULT_ROOT", str(vault))
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(index))

    result = health.detect_index()
    assert result.healed is True
    assert result.evidence["notes_seen"] == 1


def test_sh1_detects_stale_index(tmp_path: Path, monkeypatch) -> None:
    vault = tmp_path / "vault"
    _touch(vault / "a.md", 1000.0)
    index = tmp_path / "index.sqlite"
    _touch(index, 100.0, "")

    monkeypatch.setenv("ATHENA_VAULT_ROOT", str(vault))
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(index))

    result = health.detect_index()
    assert result.healed is False
    assert result.evidence["lag_seconds"] >= 900
    assert "atras" in result.detail


def test_sh1_tolerates_a_recent_note(tmp_path: Path, monkeypatch) -> None:
    """Uma nota gravada agora mesmo nao acusa falha: o reindex pode estar a correr."""
    vault = tmp_path / "vault"
    index = tmp_path / "index.sqlite"
    now = time.time()
    _touch(index, now - 60, "")
    _touch(vault / "a.md", now)

    monkeypatch.setenv("ATHENA_VAULT_ROOT", str(vault))
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(index))
    assert health.detect_index().healed is True


def test_sh1_missing_index_is_a_failure(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ATHENA_VAULT_ROOT", str(tmp_path))
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(tmp_path / "nada.sqlite"))
    result = health.detect_index()
    assert result.healed is False
    assert "nao existe" in result.detail


def test_sh1_ignores_tool_state_directories(tmp_path: Path, monkeypatch) -> None:
    """O estado das ferramentas nao e' conhecimento (o equivalente ao .stignore)."""
    vault = tmp_path / "vault"
    index = tmp_path / "index.sqlite"
    _touch(index, 5000.0, "")
    _touch(vault / "real.md", 1000.0)
    _touch(vault / ".obsidian" / "plugin.md", 9000.0)
    _touch(vault / "node_modules" / "x.md", 9000.0)

    monkeypatch.setenv("ATHENA_VAULT_ROOT", str(vault))
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(index))

    result = health.detect_index()
    assert result.evidence["notes_seen"] == 1, "so a nota real conta"
    assert result.healed is True, "o mtime do .obsidian nao pode acusar o indice"


# ------------------------------------------------------------------- SH-2


def _index_with(chunks: int, vectors: int | None) -> Path:
    """Um indice minimo: `chunks` linhas e, se `vectors` nao for None, vec_chunk."""
    path = Path(os.environ["ATHENA_INDEX_PATH"])
    con = sqlite3.connect(path)
    try:
        con.execute("CREATE TABLE chunks(id INTEGER PRIMARY KEY)")
        con.executemany("INSERT INTO chunks(id) VALUES(?)", [(i,) for i in range(chunks)])
        if vectors is not None:
            import sqlite_vec

            con.enable_load_extension(True)
            sqlite_vec.load(con)
            con.enable_load_extension(False)
            con.execute(
                "CREATE VIRTUAL TABLE vec_chunk USING vec0("
                "chunk_id INTEGER PRIMARY KEY, embedding FLOAT[4])"
            )
            for i in range(vectors):
                con.execute(
                    "INSERT INTO vec_chunk(chunk_id, embedding) VALUES(?, ?)",
                    (i + 1, sqlite_vec.serialize_float32([0.1, 0.2, 0.3, 0.4])),
                )
        con.commit()
    finally:
        con.close()
    return path


def test_sh2_zero_vectors_is_a_failure(tmp_path: Path, monkeypatch) -> None:
    """O estado medido em 2026-11-09: a tabela existe e nunca recebeu nada."""
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(tmp_path / "i.sqlite"))
    _index_with(chunks=10, vectors=0)

    result = health.detect_dense()
    assert result.healed is False
    assert result.evidence["vectors"] == 0
    assert result.evidence["chunks"] == 10
    assert "0 linhas" in result.detail


def test_sh2_full_coverage_is_healthy(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(tmp_path / "i.sqlite"))
    _index_with(chunks=4, vectors=4)

    result = health.detect_dense()
    assert result.healed is True
    assert result.evidence["coverage"] == 1.0


def test_sh2_partial_coverage_below_floor_is_a_failure(tmp_path: Path, monkeypatch) -> None:
    """Um denso com 10% dos vectores devolve vizinhos enviesados: pior que nao ter."""
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(tmp_path / "i.sqlite"))
    _index_with(chunks=10, vectors=1)

    result = health.detect_dense()
    assert result.healed is False
    assert result.evidence["coverage"] == pytest.approx(0.1)
    assert "amostra" in result.detail


def test_sh2_without_index_is_a_failure(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("ATHENA_INDEX_PATH", str(tmp_path / "nao.sqlite"))
    assert health.detect_dense().healed is False


# ------------------------------------------------------------------- SH-3


@pytest.mark.parametrize(
    ("probe", "expected_healed", "expected_hint"),
    [
        (mcp.McpProbe(mcp.ALIVE, "HTTP 200", 200), True, None),
        (mcp.McpProbe(mcp.TOKEN, "HTTP 401", 401), False, "renovar o bearer"),
        (mcp.McpProbe(mcp.STALE_ROUTE, "HTTP 502", 502), False, "reaplicar a rota"),
        (mcp.McpProbe(mcp.WRONG_METHOD, "HTTP 405", 405), False, "endpoint e' POST"),
        (mcp.McpProbe(mcp.DOWN, "sem resposta", None), False, "relancar"),
        (mcp.McpProbe(mcp.UNKNOWN, "HTTP 418", 418), False, "classificar"),
    ],
)
def test_sh3_each_verdict_has_its_own_repair(
    monkeypatch, probe: mcp.McpProbe, expected_healed: bool, expected_hint: str | None
) -> None:
    # ⚠️ **O bearer e' arranjado AQUI, e nao herdado da maquina** (medido
    # 2026-11-11 na CI do repo de produto: run `42963468828`, 1 failed).
    # O `detect_transport` distingue "401 com um bearer que foi recusado"
    # ("renovar o bearer") de "401 **sem** bearer nenhum" ("nao ha bearer
    # para enviar") — e o **produto nao tem o silo** (`knowledge/`), logo o
    # `doctor.load_mcp_token()` nao encontra nada ⇒ ⇒ o 401 caia no ramo
    # errado e o veredicto do portao dependia da maquina.
    # ⇒ este teste mede o que diz medir: o reparo de cada veredicto, com um
    # bearer presente. O caso sem bearer tem o seu teste
    # (`test_sh3_without_any_token_is_not_the_same_as_a_bad_token`).
    monkeypatch.setattr(health.doctor, "load_mcp_token", lambda: "bearer-de-prova")
    monkeypatch.setattr(mcp, "probe_mcp", lambda *a, **k: probe)
    result = health.detect_transport("http://127.0.0.1:27201/mcp")
    assert result.healed is expected_healed
    assert result.evidence["verdict"] == probe.verdict
    if expected_hint:
        assert expected_hint in result.detail


def test_sh3_token_error_is_not_reported_as_down(monkeypatch) -> None:
    """O erro que a spec lista: 401 nao e' 'servico fora'."""
    monkeypatch.setattr(
        mcp, "probe_mcp", lambda *a, **k: mcp.McpProbe(mcp.TOKEN, "HTTP 401", 401)
    )
    result = health.detect_transport()
    assert result.healed is False
    assert result.evidence["ok"] is True, "o canal responde — so nao autentica"
    assert "caido" not in result.detail.lower()


def test_sh3_sends_the_canonical_token(monkeypatch) -> None:
    """A sonda TEM de levar o bearer (correcao de 2026-11-09).

    Sem `Authorization`, um servidor sao responde 401 ⇒ o detector dizia
    "token-errado" e mandava renovar um bearer que nunca tinha enviado.
    Medido: com o token do `state.json`, a mesma URL responde **200**.
    """
    seen: dict[str, object] = {}

    def fake_probe(url, token=None, **kwargs):
        seen["token"] = token
        return mcp.McpProbe(mcp.ALIVE, "HTTP 200", 200)

    monkeypatch.setattr(mcp, "probe_mcp", fake_probe)
    monkeypatch.setattr(health.doctor, "load_mcp_token", lambda: "bearer-canonico")

    result = health.detect_transport()

    assert seen["token"] == "bearer-canonico", "a sonda foi sem token"
    assert result.healed is True
    assert result.evidence["com_token"] is True


def test_sh3_explicit_token_wins_over_the_canonical_one(monkeypatch) -> None:
    seen: dict[str, object] = {}

    def fake_probe(url, token=None, **kwargs):
        seen["token"] = token
        return mcp.McpProbe(mcp.ALIVE, "HTTP 200", 200)

    monkeypatch.setattr(mcp, "probe_mcp", fake_probe)
    monkeypatch.setattr(health.doctor, "load_mcp_token", lambda: "do-sil%C3%B3")

    health.detect_transport(token="explicito")
    assert seen["token"] == "explicito"


def test_sh3_without_any_token_is_not_the_same_as_a_bad_token(monkeypatch) -> None:
    """401 SEM token e' 'nao ha bearer'; nao e' 'o bearer esta' errado'."""
    monkeypatch.setattr(
        mcp, "probe_mcp", lambda *a, **k: mcp.McpProbe(mcp.TOKEN, "HTTP 401", 401)
    )
    monkeypatch.setattr(health.doctor, "load_mcp_token", lambda: None)

    result = health.detect_transport()

    assert result.healed is False
    assert result.evidence["com_token"] is False
    assert "nao ha bearer" in result.detail
    assert "renovar o bearer" not in result.detail, (
        "mandar renovar um bearer que existe e' caçar o problema errado"
    )


# ------------------------------------------------------------------- SH-4


class _FakeJournal:
    turns: ClassVar[list] = []

    def __init__(self, *a, **k) -> None:
        pass

    def read_all(self):
        return list(self.turns)


def test_sh4_low_rate_is_a_failure(monkeypatch) -> None:
    from athena.core import memory

    monkeypatch.setattr(memory, "TurnsJournal", _FakeJournal)
    import athena.grounding as grounding_mod

    monkeypatch.setattr(
        grounding_mod, "rate",
        lambda turns, *, window=50: {"judged": 10, "rate": 0.10, "level": "lexical"},
    )
    result = health.detect_quality()
    assert result.healed is False
    assert "abaixo do piso" in result.detail


def test_sh4_healthy_rate(monkeypatch) -> None:
    from athena.core import memory

    monkeypatch.setattr(memory, "TurnsJournal", _FakeJournal)
    import athena.grounding as grounding_mod

    monkeypatch.setattr(
        grounding_mod, "rate",
        lambda turns, *, window=50: {"judged": 10, "rate": 0.90, "level": "lexical"},
    )
    assert health.detect_quality().healed is True


def test_sh4_no_judged_turns_is_not_a_failure(monkeypatch) -> None:
    """'Ninguem julgou ainda' e' um facto, nao uma doenca."""
    from athena.core import memory

    monkeypatch.setattr(memory, "TurnsJournal", _FakeJournal)
    import athena.grounding as grounding_mod

    monkeypatch.setattr(
        grounding_mod, "rate", lambda turns, *, window=50: {"judged": 0, "rate": 0.0}
    )
    result = health.detect_quality()
    assert result.healed is True
    assert "nada a avaliar" in result.detail


def test_sh4_unreadable_journal_is_a_failure_not_a_zero_rate(monkeypatch) -> None:
    """Devolver 0% seria dizer 'o gate reprovou tudo' quando nao se leu nada."""
    from athena.core import memory

    def boom(*a, **k):
        raise OSError("disco ilegivel")

    monkeypatch.setattr(memory, "TurnsJournal", boom)
    result = health.detect_quality()
    assert result.healed is False
    assert "ilegivel" in result.detail


# --------------------------------------------------------------- porta e rotulos

def test_detect_never_raises(monkeypatch) -> None:
    """Uma excepcao num detector nao pode derrubar o turno — e nunca vira 'saudavel'."""

    def boom(*a, **k):
        raise RuntimeError("falha injectada")

    for name in ("detect_index", "detect_dense", "detect_transport", "detect_quality"):
        monkeypatch.setattr(health, name, boom)
    for surface in health.Surface:
        result = health.detect(surface)
        assert result.healed is False
        assert "falhou" in result.detail


def test_healing_labels_lists_only_the_sick_surfaces() -> None:
    results = [
        health.HealResult(health.Surface.SH1_INDEX, True, "ok"),
        health.HealResult(health.Surface.SH2_DENSE, False, "doente"),
        health.HealResult(health.Surface.SH3_TRANSPORT, True, "ok"),
        health.HealResult(health.Surface.SH4_QUALITY, False, "doente"),
    ]
    assert health.healing_labels(results) == ["SH-2", "SH-4"]


# ------------------------------------------------------------------ os reparos
#
# **A Fase 2b.** O que se prova aqui nao e' que o reparo "faz o que devia" —
# e' que a **re-medicao** depois do reparo diz a verdade.


def _sick(surface: health.Surface, detail: str = "doente") -> health.HealResult:
    return health.HealResult(surface, False, detail, {"lag_seconds": 10000})


def test_repair_index_without_budget_does_not_rebuild(monkeypatch) -> None:
    """Sem orcamento, o reparo diz o custo — e nao reconstroi.

    Um rebuild dentro de um turno e' uma recusa de servico (138 s medidos).
    """
    called: list[int] = []
    monkeypatch.setattr(health, "detect_index", lambda: _sick(health.Surface.SH1_INDEX))

    result = health.repair_index(
        _sick(health.Surface.SH1_INDEX), builder=lambda: called.append(1)
    )

    assert called == [], "o reparo reconstruiu sem orcamento"
    assert result.healed is False
    assert "watcher" in result.detail
    assert result.evidence["custo_estimado_s"] == health.REINDEX_COST_S


def test_repair_index_with_budget_re_measures(monkeypatch) -> None:
    """A prova de um reparo e' a **re-medicao**, nao a promessa."""
    monkeypatch.setenv("ATHENA_HEAL_REINDEX_BUDGET_S", str(health.REINDEX_COST_S + 1))
    state = {"sick": True}

    def fake_detect():
        if state["sick"]:
            return _sick(health.Surface.SH1_INDEX)
        return health.HealResult(
            health.Surface.SH1_INDEX, True, "indice em dia", {"lag_seconds": 0}
        )

    monkeypatch.setattr(health, "detect_index", fake_detect)

    def builder() -> None:
        state["sick"] = False

    result = health.repair_index(_sick(health.Surface.SH1_INDEX), builder=builder)

    assert result.healed is True, "a re-medicao prova o reparo"
    assert "reindex feito" in result.detail
    assert result.evidence["apos_lag_seconds"] == 0


def test_repair_dense_disables_the_dense_arm(monkeypatch) -> None:
    """O denso nao se cura: o reparo **contem** o sintoma e diz isso."""
    from athena import retrieve

    monkeypatch.setattr(
        health, "detect_dense", lambda: _sick(health.Surface.SH2_DENSE, "0 vectores")
    )

    result = health.repair_dense(_sick(health.Surface.SH2_DENSE, "0 vectores"))

    assert retrieve.dense_enabled() is False
    assert result.healed is False, "contem o sintoma nao e' curar"
    assert "degraded: dense" in result.detail
    assert retrieve._query_vector("qualquer consulta") is None


def test_heal_religa_o_denso_quando_ele_volta_a_sao(monkeypatch) -> None:
    """Um desligamento e' um estado do detector, nao uma sentenca."""
    from athena import retrieve

    retrieve.disable_dense("motivo")
    monkeypatch.setattr(
        health,
        "detect_dense",
        lambda: health.HealResult(health.Surface.SH2_DENSE, True, "ok", {"coverage": 1.0}),
    )

    health.heal(health.Surface.SH2_DENSE)
    assert retrieve.dense_enabled() is True


def test_repair_transport_without_hook_names_the_action(monkeypatch) -> None:
    """Sem gancho, o reparo do transporte e' do dono — e diz isso."""
    monkeypatch.delenv("ATHENA_REPAIR_MCP_CMD", raising=False)

    result = health.repair_transport(
        _sick(health.Surface.SH3_TRANSPORT, "HTTP 401 — token recusado")
    )

    assert result.healed is False
    assert "gancho" in result.detail
    assert "dono" in result.detail


def test_repair_transport_with_hook_re_measures(monkeypatch) -> None:
    """Com gancho, a prova e' a re-sonda."""
    import sys

    monkeypatch.setattr(
        health,
        "detect_transport",
        lambda: health.HealResult(
            health.Surface.SH3_TRANSPORT, True, "canal vivo", {"verdict": "alive"}
        ),
    )

    result = health.repair_transport(
        _sick(health.Surface.SH3_TRANSPORT, "caido"),
        hook=f"{sys.executable} -c pass",
    )

    assert result.healed is True
    assert result.evidence["gancho_rc"] == 0
    assert result.evidence["apos_verdict"] == "alive"


def test_quality_admission_precisa_de_persistencia() -> None:
    """A SPEC-06: "degrada e, persistindo, admite"."""
    assert health.quality_admission() == "", "sem persistencia nao ha admissao"

    for _ in range(health.QUALITY_ADMIT_AFTER):
        health._note_quality(_sick(health.Surface.SH4_QUALITY, "grounding 10%"))

    adm = health.quality_admission()
    assert adm, "a admissao devia existir depois de persistir"
    assert "grounding" in adm


def test_o_streak_vive_no_estado_e_o_estado_manda(tmp_path, monkeypatch) -> None:
    """O streak do SH-4 e' estado, e o override do estado manda.

    ⚠️ `ATHENA_STATE_DIR` (o override geral) tem de ganhar ao
    `ATHENA_QUALITY_STATE` (o especifico): quem aponta o estado para outro
    sitio espera que o streak va com ele. Sem esta precedencia, a suite
    escrevia no streak uns dos outros e o resultado de um teste passava a
    depender da ordem (medido a 2026-11-09).
    """
    from athena.core import paths

    monkeypatch.setenv("ATHENA_STATE_DIR", str(tmp_path / "geral"))
    monkeypatch.setenv("ATHENA_QUALITY_STATE", str(tmp_path / "especifico"))

    p = paths.quality_state_path()
    assert p.parent == tmp_path / "geral", f"o override geral nao mandou: {p}"

    # e sem nenhum dos dois, cai no directorio de memoria
    monkeypatch.delenv("ATHENA_STATE_DIR", raising=False)
    monkeypatch.delenv("ATHENA_QUALITY_STATE", raising=False)
    assert paths.quality_state_path().name == "health-quality.json"


def test_quality_admission_desaparece_quando_a_saude_volta() -> None:
    for _ in range(health.QUALITY_ADMIT_AFTER):
        health._note_quality(_sick(health.Surface.SH4_QUALITY))

    health._note_quality(
        health.HealResult(health.Surface.SH4_QUALITY, True, "ok", {"rate": 0.9})
    )

    assert health.quality_admission() == ""


def test_heal_never_raises_when_the_repair_explodes(monkeypatch) -> None:
    """Um reparo que rebenta nao pode derrubar o turno."""

    def boom(*a, **k):
        raise RuntimeError("reparo injectado")

    monkeypatch.setattr(health, "detect_index", lambda: _sick(health.Surface.SH1_INDEX))
    monkeypatch.setitem(health._REPAIRS, health.Surface.SH1_INDEX, boom)

    result = health.heal(health.Surface.SH1_INDEX)

    assert result.healed is False
    assert "falhou" in result.detail


def test_heal_all_covers_the_four_surfaces(monkeypatch) -> None:
    for name in ("detect_index", "detect_dense", "detect_transport", "detect_quality"):
        monkeypatch.setattr(
            health, name, (lambda n: lambda: _sick(getattr(health.Surface, n)))(name)
        )

    results = health.heal_all()

    assert len(results) == 4
    assert {r.surface.value for r in results} == {"SH-1", "SH-2", "SH-3", "SH-4"}
