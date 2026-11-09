#!/usr/bin/env python3
"""O auto-teste do portão do braço denso — o instrumento tem de reprovar.

⚠️ **Porque este teste existe.** O portão mede o estado do braço denso e
compara-o com uma **declaração** versionada. O risco dele é ser um
portão que *passa*: um instrumento que aceita tudo não vigia nada, e um
`degraded: ["dense"]` que ninguém questiona é o defeito que o portão veio
curar.

Os casos (a **decisão** é uma função pura ⇒ nenhum deles precisa de
contentor, rede, índice ou modelo):

  1. `desligado` + medição igual à declarada ⇒ **rc=0** (o caso limpo: um
     portão que falha sempre também está partido);
  2. `desligado` + o índice passou a ter vectores ⇒ **rc=1** e a mensagem
     diz *"declara o estado novo"* — a declaração desatualizada reprova;
  3. `ligado` + índice sem vectores ⇒ **rc=1** (alguém declarou o braço
     ligado e ele não está — é o caso que o portão existe para apanhar);
  4. `ligado` + a extensão não carrega ⇒ **rc=1**;
  5. `ligado` + a dimensão do motor não bate com a do índice ⇒ **rc=1**;
  6. `ligado` + tudo em ordem ⇒ **rc=0**;
  7. declaração com um estado inválido ⇒ **rc=2** (uso errado, não drift).

E uma verificação que impede o par de divergir: as chaves que definem o
estado (`CHAVES_DE_ESTADO`) têm de ser as mesmas que a declaração usa —
se o portão começar a vigiar uma chave que a declaração não declara, o
portão passa a reprovar por uma coisa que ninguém declarou.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "ci" / "check-dense-arm.py"
DECLARACAO = ROOT / "ci" / "dense-arm.json"


def _carregar() -> Any:
    """Importa o portão (o nome do ficheiro tem hífens)."""
    spec = importlib.util.spec_from_file_location("check_dense_arm", GATE)
    if spec is None or spec.loader is None:  # pragma: no cover
        print(f"⛔ não consegui carregar o portão: {GATE}")
        raise SystemExit(1)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def main() -> int:
    portao = _carregar()
    falhas: list[str] = []

    #: O estado medido hoje na caixa (a "fotografia" que a declaração descreve).
    medido = {
        "extensao_ok": True,
        "extensao_versao": "v0.1.9",
        "dimensao_motor": 1536,
        "dimensao_indice": 1536,
        "chunks": 13109,
        "vectores": 0,
    }
    desligado = {
        "estado": "desligado",
        "medido": {
            "extensao_versao": "v0.1.9",
            "dimensao_motor": 1536,
            "dimensao_indice": 1536,
            "vectores": 0,
        },
    }
    ligado = {
        "estado": "ligado",
        "medido": {
            "extensao_versao": "v0.1.9",
            "dimensao_motor": 1536,
            "dimensao_indice": 1536,
            "vectores": 16449,
        },
    }

    # 1. o caso limpo: desligado e igual ⇒ rc 0
    rc, _ = portao.decidir(desligado, medido)
    if rc != 0:
        falhas.append(f"o caso limpo (desligado, igual) devolveu rc={rc} — um portão que falha sempre também está partido")

    # 2. desligado mas o indice passou a ter vectores ⇒ rc 1
    mudou = dict(medido, vectores=16449)
    rc, linhas = portao.decidir(desligado, mudou)
    if rc != 1:
        falhas.append("a declaração desatualizada (o índice passou a ter vectores) NÃO reprovou")
    if not any("desatualizada" in linha for linha in linhas):
        falhas.append("a mensagem da declaração desatualizada não diz o que fazer")

    # 3. ligado mas sem vectores ⇒ rc 1
    sem = dict(medido, vectores=0)
    rc, linhas = portao.decidir(ligado, sem)
    if rc != 1:
        falhas.append("o braço declarado ligado e sem vectores NÃO reprovou")
    if not any("vectores" in linha for linha in linhas):
        falhas.append("a mensagem do caso 'sem vectores' não nomeia os vectores")

    # 4. ligado mas a extensão não carrega ⇒ rc 1
    sem_ext = dict(medido, extensao_ok=False, extensao_versao="OperationalError: vec0.so")
    rc, linhas = portao.decidir(ligado, sem_ext)
    if rc != 1:
        falhas.append("o braço declarado ligado e sem a extensão NÃO reprovou")
    if not any("extensão" in linha for linha in linhas):
        falhas.append("a mensagem do caso 'sem extensão' não nomeia a extensão")

    # 5. ligado mas as dimensões não batem ⇒ rc 1
    dim = dict(medido, dimensao_motor=1536, dimensao_indice=1024, vectores=16449)
    rc, linhas = portao.decidir(ligado, dim)
    if rc != 1:
        falhas.append("a divergência de dimensão (1536 contra 1024) NÃO reprovou")
    if not any("dimensão" in linha for linha in linhas):
        falhas.append("a mensagem da divergência de dimensão não nomeia a dimensão")

    # 6. ligado e tudo em ordem ⇒ rc 0
    rc, _ = portao.decidir(ligado, medido | {"vectores": 16449})
    if rc != 0:
        falhas.append(f"o braço ligado e completo devolveu rc={rc}")

    # 7. estado invalido ⇒ rc 2
    rc, _ = portao.decidir({"estado": "talvez", "medido": {}}, medido)
    if rc != 2:
        falhas.append(f"uma declaração inválida devolveu rc={rc} (esperado 2)")

    # 8. o par não diverge: as chaves que o portão vigia são as declaradas
    try:
        declaracao_real = json.loads(DECLARACAO.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        falhas.append(f"a declaração não se lê: {exc}")
        declaracao_real = {}
    if declaracao_real:
        declaradas = set((declaracao_real.get("medido") or {}).keys())
        vigiadas = set(portao.CHAVES_DE_ESTADO)
        if not declaradas <= vigiadas:
            falhas.append(
                f"a declaração usa chaves que o portão não vigia: {sorted(declaradas - vigiadas)}"
            )
        if declaracao_real.get("estado") not in ("desligado", "ligado"):
            falhas.append(f"a declaração versionada tem um estado inválido: {declaracao_real.get('estado')!r}")

    # 8. a medição falhou ⇒ o portão diz ESSA razão (e não "a declaração
    #    está desatualizada", que apontaria para o sítio errado)
    rc, linhas = portao.decidir(desligado, dict(medido, erro="o índice não existe: /state/index.sqlite"))
    if rc != 1:
        falhas.append("a medição impossível NÃO reprovou")
    if not any("medição não foi possível" in linha for linha in linhas):
        falhas.append("a medição impossível não foi nomeada (o portão aponta para o sítio errado)")
    if any("desatualizada" in linha for linha in linhas):
        falhas.append("a medição impossível foi reportada como 'declaração desatualizada' — o sítio errado")

    if falhas:
        print("[self-test] ❌ FALHOU")
        for falha in falhas:
            print(f"  · {falha}")
        return 1
    print(
        "[self-test] ✅ o portão aceita o estado declarado, reprova a declaração "
        "desatualizada, e reprova o braço declarado ligado que não está"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
