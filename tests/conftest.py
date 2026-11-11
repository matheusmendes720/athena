"""Fixtures do escopo athena."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# ⚠️ **A suite da Athena nao depende do escopo do canal** (medido 2026-11-04).
# Antes o `conftest` metia `telegram/src` no `sys.path` porque o cliente do
# modelo vivia la ⇒ uma **dependencia cross-scope** remendada a mao, e o
# `wheel` nao a levava ⇒ no artefacto a resposta saia vazia. ⇒ o cliente
# passou para dentro do pacote (`athena/llm.py`) ⇒ **esta linha desapareceu**.

from athena.core import paths  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _journal_isolado(tmp_path_factory):
    """A suite nao escreve no journal **real**.

    O registo do dono (`athena/memory/turns.jsonl`) nao e um destino de teste:
    um turno de teste ("embedding vector dimensions") no registo real seria
    ruido que ninguem consegue distinguir de um turno de verdade.
    """
    p = tmp_path_factory.mktemp("journal") / "turns.jsonl"
    os.environ["ATHENA_TURN_JOURNAL"] = str(p)
    yield p


@pytest.fixture(scope="session", autouse=True)
def _alias_isolado(tmp_path_factory):
    """A suite nao le nem ensina na memoria de **alias** do dono (M4).

    A mesma licao do journal, e por um motivo mais afiado: um teste de
    `pipeline.run` consulta o M4, e sem esta valvula o resultado dependeria do
    que o dono aprendeu (2026-11-09, quando o M4 deixou de ser um stub).
    """
    p = tmp_path_factory.mktemp("aliases") / "entities.sqlite"
    os.environ["ATHENA_ENTITY_DB"] = str(p)
    yield p



@pytest.fixture(scope="session", autouse=True)
def _streak_isolado(tmp_path_factory):
    """A suite nao le nem escreve no **streak da qualidade** do dono (SH-4).

    ⚠️ Medido a 2026-11-09: o streak vive em `athena/memory/health-quality.json`
    e e' lido por `answer.answer` para rotular `degraded: ["grounding"]`. Um
    streak de 3 deixado por uma prova ao viva deixou DOIS testes a falhar
    (`test_ask_sintetiza_com_grounding`, `test_llm_que_cita_um_id_valido_grounded`)
    sem que nada do codigo de recuperacao tivesse mudado — a suite passou a
    depender do historico do dono. A mesma valvula do journal e do M4.
    """
    p = tmp_path_factory.mktemp("quality") / "health-quality.json"
    os.environ["ATHENA_QUALITY_STATE"] = str(p)
    yield p


@pytest.fixture(autouse=True)
def _streak_limpo():
    """O streak do SH-4 comeca a zero em CADA teste.

    ⚠️ O streak e' global **de proposito** — e' o que faz a SPEC-06 dizer
    "degrada e, persistindo, admite". Mas a suite nao pode acumular: um
    `pipeline.run` num teste usa um indice falso, a janela de qualidade fica
    abaixo do piso, o streak sobe, e um teste posterior passa a ver
    `degraded: ["grounding"]" sem ter nada a ver com o que testa. Medido a
    2026-11-09: `test_ask_sintetiza_com_grounding` passava isolado e falhava
    na suite completa. A persistencia e' testada a serio em
    `test_health.py::test_quality_admission_precisa_de_persistencia`, que tem
    o seu proprio estado.
    """
    import contextlib

    import athena.core.paths as _paths

    alvo = _paths.quality_state_path()
    with contextlib.suppress(OSError):
        alvo.unlink()
    yield


@pytest.fixture(scope="session")
def repo() -> Path:
    return paths.repo_root()

@pytest.fixture(scope="session", autouse=True)
def _sem_embedder_na_suite() -> None:
    """A suite nao carrega o bge-m3 (2,2 GB) para testar logica.

    ⚠️ Medido a 2026-11-09: depois de ligar o `qvec`, cada teste que chama
    `retrieve()` passou a carregar o modelo (~22 s) e um teste que fixava o
    defeito antigo (`assert "dense" in r.degraded`) falhou — o que era o
    teste a estar errado, nao o codigo. O caminho real e' coberto pelo
    `athena eval measure` e pelo `health.detect(SH-2)`.
    """
    os.environ["ATHENA_DENSE_QUERY"] = "0"