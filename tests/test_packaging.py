"""O artefacto: a mesma forma que a arvore, e nenhuma dependencia cross-scope.

⚠️ **O que este teste segura** (medido 2026-11-04):

1. O **nucleo** da Athena nao pode importar o **escopo do canal**. Antes
   importava (`answer.py` fazia `from telegram_channel.llm import chat`) ⇒
   uma seta que aponta para cima, uma dependencia que o `wheel` nao levava,
   e **tres remendos de `PYTHONPATH`** a manuten-los.
2. A **superficie Telegram** do produto (`channel.py`) **pode** (e deve)
   importar os tipos do canal — e o seam documentado (ADR-0039 D1).
3. O **estado** (journal, policy, indice) tem de ser **gravavel** ⇒ a env
   `ATHENA_STATE_DIR` diz onde vive em modo artefacto.
"""

from __future__ import annotations

import ast
import os
import re
from pathlib import Path

from athena.core import paths

#: o pacote da Athena
PKG = Path(__file__).resolve().parents[1] / "src" / "athena"

#: o escopo do canal (o unico que a superficie Telegram pode tocar)
CANAL = "telegram_channel"


def _importa_o_canal(ficheiro: Path) -> list[str]:
    """Os `import` que tocam o escopo do canal (por AST, nao por texto)."""
    arvore = ast.parse(ficheiro.read_text(encoding="utf-8"), filename=str(ficheiro))
    toca: list[str] = []
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            toca += [a.name for a in no.names if a.name.split(".")[0] == CANAL]
        elif (
            isinstance(no, ast.ImportFrom)
            and no.module
            and no.module.split(".")[0] == CANAL
        ):
            toca.append(no.module)
    return toca


def test_o_nucleo_nao_importa_o_escopo_do_canal() -> None:
    """So a superficie Telegram pode tocar o canal — o resto e o produto.

    ⚠️ A razao: uma dependencia cross-scope no nucleo obriga a **remendar o
    `PYTHONPATH`** em cada sitio que arranca o processo (3 sítios, medido) e
    **nao viaja no wheel** ⇒ no artefacto a sintese saia vazia.
    """
    infratores: dict[str, list[str]] = {}
    for ficheiro in sorted(PKG.rglob("*.py")):
        if ficheiro.name == "channel.py":
            continue  # a superficie Telegram — o seam documentado
        toca = _importa_o_canal(ficheiro)
        if toca:
            infratores[str(ficheiro.relative_to(PKG))] = toca
    assert not infratores, f"o nucleo importa o escopo do canal: {infratores}"


def test_a_superficie_telegram_e_o_unico_que_o_faz() -> None:
    """O teste acima nao e vaazio: o `channel.py` importa mesmo o canal."""
    toca = _importa_o_canal(PKG / "channel.py")
    assert toca, "o channel.py deixou de importar o canal — o seam mudou?"


def test_o_estado_vive_no_env_quando_definido(monkeypatch) -> None:
    """O estado tem de ser gravavel ⇒ em modo artefacto a env diz onde."""
    monkeypatch.setenv(paths.STATE_ENV, str(Path("C:/tmp/athena-state")))
    assert paths.memory_dir() == Path("C:/tmp/athena-state")
    assert paths.turns_path() == Path("C:/tmp/athena-state/turns.jsonl")
    assert paths.policy_path() == Path("C:/tmp/athena-state/policy.json")
    assert paths.config_dir() == Path("C:/tmp/athena-state/config")


def test_o_indice_vive_no_env_quando_definido(monkeypatch) -> None:
    monkeypatch.setenv(paths.INDEX_ENV, "C:/dados/index.sqlite")
    assert paths.index_path() == Path("C:/dados/index.sqlite")


def test_em_modo_fonte_o_contrato_e_o_motor_existem() -> None:
    """No modo fonte (o repo) o contrato e o motor estao ao lado do codigo."""
    assert paths.contracts_dir().exists(), paths.contracts_dir()
    assert paths.turn_schema_path().exists()
    assert paths.motor_path().exists(), paths.motor_path()
    assert paths.eval_cases_path().exists(), paths.eval_cases_path()


def _rels_declarados() -> set[str]:
    """Os recursos que o runtime pede ao pacote (`_asset("...")`)."""
    fonte = (PKG / "core" / "paths.py").read_text(encoding="utf-8")
    return set(re.findall(r'_asset\(\s*"([^"]+)"', fonte))


def _force_include() -> dict[str, str]:
    """O que o `pyproject.toml` mete dentro do pacote."""
    import tomllib

    pyproject = PKG.parent.parent / "pyproject.toml"
    dados = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    return dados["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]


def test_o_wheel_le_exatamente_o_que_o_runtime_le() -> None:
    """O `force-include` **e** a lista do que o runtime le — nem mais nem menos.

    ⚠️ **A razao** (medido 2026-11-04): o wheel sem o `force-include` nao
    levava o contrato ⇒ `validate_all()` devolvia `[False, False, False]` e
    **nenhum turno era gravado**. ⇒ o gate tem de apanhar as **duas**
    direccoes: um recurso novo que o runtime le e o wheel nao leva, e um
    recurso que o wheel leva e ninguem le (peso morto).
    """
    rels = _rels_declarados()
    chaves = _force_include()
    assert rels == set(chaves), (
        f"o runtime le {sorted(rels)} e o wheel empacota {sorted(chaves)} — "
        "as duas listas tem de ser a mesma"
    )


def test_o_force_include_aponta_para_dentro_do_pacote() -> None:
    """Cada recurso empacotado tem de cair **dentro** do `athena/` no wheel."""
    for origem, destino in _force_include().items():
        assert destino.startswith("athena/"), f"{origem} -> {destino}"
        assert not destino.startswith("athena/../"), destino


def test_o_motor_e_um_ficheiro_e_nao_um_directorio() -> None:
    """⚠️ A **forma** tem de ser a mesma na arvore e no artefacto (L8).

    `athena/retrieval/` tem **5** ficheiros e o `index.sqlite` (112 MB) na
    arvore, e **1** no wheel ⇒ um resolver de directorio daria ao artefacto
    uma forma diferente ⇒ o mesmo desalinhamento, outra vez.
    """
    assert paths.motor_path().name == "vaultsearch.py"
    assert paths.motor_path().is_file(), paths.motor_path()


def test_o_cliente_do_modelo_vive_no_pacote() -> None:
    """O `athena.llm` e **dentro** do pacote ⇒ o wheel leva-o.

    O `telegram_channel.llm` continua a existir (o canal usa-o no health) ⇒
    sao **duas copias** ⇒ o gate de divergencia (ADR-0040 D-5) e uma
    **pendencia** — nao um esquecimento.
    """
    import athena.llm as llm

    assert Path(llm.__file__).parent == PKG, llm.__file__
    assert callable(llm.chat)
    assert llm.available() in (True, False)


def test_o_env_do_estado_nao_e_herdado_por_acaso(monkeypatch) -> None:
    """Sem a env, o estado vive no escopo (o modo fonte)."""
    monkeypatch.delenv(paths.STATE_ENV, raising=False)
    assert paths.memory_dir() == paths.repo_root() / "memory"
    assert os.environ.get(paths.STATE_ENV) is None
