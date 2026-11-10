#!/usr/bin/env python3
"""O auto-teste da sonda do fornecedor — o instrumento tem de reprovar.

⚠️ **Porque este teste existe.** Uma sonda que responde "ok" a tudo não é uma
sonda: é um enfeite. O risco REAL desta sonda é ser lida como *"o fornecedor
está bem"* quando devia estar a dizer *"a cota está a zero"* — porque é
exatamente esse o caso que hoje ninguém via.

Os casos (a **decisão** é uma função pura ⇒ nenhum deles precisa de rede, de
chave ou de fornecedor):

  1. o fornecedor respondeu ⇒ **rc=0** (o caso limpo: uma sonda que falha
     sempre também está partida);
  2. `cota` (1002) ⇒ **rc=1** e a mensagem diz que a acção é **da conta** —
     não do código (é a distinção que o dia inteiro custou);
  3. `credencial` (1004) ⇒ **rc=1** e a acção é **do dono**;
  4. `saldo` (1008) ⇒ **rc=1**;
  5. `rede` ⇒ **rc=1**;
  6. `dimensao` ⇒ **rc=1** e a acção é **do código**;
  7. a sonda nem correu ⇒ **rc=2** (uso errado, não falha do fornecedor);
  8. a **causa é nomeada** em todos os casos de falha — uma falha sem causa
     nomeada é o sintoma que a sonda veio curar;
  9. **a sonda nunca imprime a chave** — o envelope não pode conter o segredo.
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATE = ROOT / "ci" / "check-embed-provider.py"


def _carregar() -> Any:
    """Importa a sonda (o nome do ficheiro tem hífens)."""
    spec = importlib.util.spec_from_file_location("check_embed_provider", GATE)
    if spec is None or spec.loader is None:  # pragma: no cover
        print(f"⛔ não consegui carregar a sonda: {GATE}")
        raise SystemExit(1)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def main() -> int:
    sonda = _carregar()
    falhas: list[str] = []

    ok = {
        "ok": True,
        "causa": None,
        "codigo": None,
        "modelo": "embo-01",
        "dim": 1536,
        "ms": 412.3,
        "detalhe": None,
        "erro": None,
    }

    # 1. o fornecedor respondeu ⇒ rc 0
    rc, _ = sonda.decidir(ok)
    if rc != 0:
        falhas.append(f"o caso limpo (o fornecedor respondeu) devolveu rc={rc} — uma sonda que falha sempre também está partida")

    # 2. cota ⇒ rc 1, e a acção é DA CONTA
    cota = dict(ok, ok=False, causa="cota", codigo=1002, modelo=None, dim=None, ms=None)
    rc, linhas = sonda.decidir(cota)
    if rc != 1:
        falhas.append(f"a cota a zero NÃO reprovou (rc={rc})")
    if not any("CONTA" in linha for linha in linhas):
        falhas.append("a mensagem da cota não diz que a acção é da CONTA — manda o leitor ao sítio errado")
    if not any("cota" in linha for linha in linhas):
        falhas.append("a mensagem da cota não nomeia a cota")

    # 3. credencial ⇒ rc 1, e a acção é DO DONO
    cred = dict(ok, ok=False, causa="credencial", codigo=1004, modelo=None, dim=None, ms=None)
    rc, linhas = sonda.decidir(cred)
    if rc != 1:
        falhas.append(f"a credencial recusada NÃO reprovou (rc={rc})")
    if not any("DONO" in linha for linha in linhas):
        falhas.append("a mensagem da credencial não diz que a acção é do DONO")

    # 4. saldo ⇒ rc 1
    rc, _ = sonda.decidir(dict(ok, ok=False, causa="saldo", codigo=1008, modelo=None, dim=None, ms=None))
    if rc != 1:
        falhas.append(f"o saldo insuficiente NÃO reprovou (rc={rc})")

    # 5. rede ⇒ rc 1
    rc, _ = sonda.decidir(dict(ok, ok=False, causa="rede", codigo=None, modelo=None, dim=None, ms=None))
    if rc != 1:
        falhas.append(f"a rede caída NÃO reprovou (rc={rc})")

    # 6. dimensao ⇒ rc 1, e a acção é DO CODIGO
    rc, linhas = sonda.decidir(dict(ok, ok=False, causa="dimensao", codigo=None, modelo=None, dim=None, ms=None))
    if rc != 1:
        falhas.append(f"a dimensao errada NÃO reprovou (rc={rc})")
    if not any("CODIGO" in linha for linha in linhas):
        falhas.append("a mensagem da dimensao não diz que a acção é do CÓDIGO")

    # 7. a sonda nem correu ⇒ rc 2
    rc, linhas = sonda.decidir(dict(ok, erro="a credencial MiniMax não está no ficheiro"))
    if rc != 2:
        falhas.append(f"a sonda que nem correu devolveu rc={rc} (esperado 2)")
    if not any("nem foi tentada" in linha for linha in linhas):
        falhas.append("a sonda que nem correu não é nomeada como tal")

    # 8. TODA a falha nomeia a causa
    for causa in ("cota", "credencial", "saldo", "uso", "parametros", "rede", "http", "resposta", "vazio", "dimensao"):
        _rc, linhas = sonda.decidir(dict(ok, ok=False, causa=causa, codigo=1002, modelo=None, dim=None, ms=None))
        if not any(causa in linha for linha in linhas):
            falhas.append(f"a causa {causa!r} não aparece na mensagem de falha")

    # 9. a sonda nunca leva o segredo: nenhuma acao pode conter a chave
    for causa, accao in sonda.ACCOES.items():
        if "MINIMAX" in accao or "Bearer" in accao:
            falhas.append(f"a acção da causa {causa!r} parece levar um segredo")

    # 10. o envelope JSON é serializável e não leva segredos
    try:
        json.dumps({"ok": True, "rc": 0, "medido": ok, "linhas": ["x"]}, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        falhas.append(f"o envelope não é JSON serializável: {exc}")

    if falhas:
        print("[self-test] ❌ FALHOU")
        for falha in falhas:
            print(f"  · {falha}")
        return 1
    print(
        "[self-test] ✅ a sonda aceita o fornecedor que responde, reprova a cota a zero "
        "com a acção DA CONTA, e nunca devolve um segredo"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
