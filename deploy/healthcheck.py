#!/usr/bin/env python3
"""O healthcheck do contentor — mede o **plano de dados**, não a superfície.

**O que este script pergunta:** o serviço responde **e** tem o que precisa
para responder? Não: "o processo existe" nem "o socket devolveu bytes".

**Por que não `curl localhost:27210/health` e pronto:** porque `/health`
responde **200 mesmo degradado** — e o contentor que diz "saudável" sem índice
é uma mentira em cima de outra mentira. O corpo tem `ok` e `degraded`; este
script lê os dois.

**As degradações que são aceitáveis** vêm de `HEALTHCHECK_ALLOW_DEGRADED`
(lista separada por vírgulas). A regra: uma degradação que o produto **declara**
e que é **esperada** nesta topologia não é saúde; uma degradação inesperada é.

- `athena`: nada é aceitável. O índice **é** o serviço (ADR-0040 D-1: a base
  é SQLite) ⇒ sem índice, o produto não responde a uma pergunta.
- `hefesto`: `artefatos` é aceitável — a `ArtifactStore` vive no `telegram/`
  (transporte partilhado, fora deste repo) e a sua ausência degrada o
  `/v1/artifacts` sem tumbling o serviço. A degradação é **dita**, não escondida.

**Códigos de saída:** `0` saudável (ou degradado dentro do aceitável) ·
`1` não saudável.

**Uso:**
```bash
python deploy/healthcheck.py http://127.0.0.1:27210/health
HEALTHCHECK_ALLOW_DEGRADED=artefatos python deploy/healthcheck.py
```
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request


def main(argv: list[str]) -> int:
    url = argv[1] if len(argv) > 1 else os.environ.get(
        "HEALTHCHECK_URL", "http://127.0.0.1:27210/health"
    )
    allowed = {
        item.strip()
        for item in os.environ.get("HEALTHCHECK_ALLOW_DEGRADED", "").split(",")
        if item.strip()
    }

    try:
        # ⚠️ `urlopen` com timeout e sobre um URL do proprio servico
        # (loopback por omissao) — deliberado, e o `S310` esta nas
        # `per-file-ignores` do ruff (as regras `S` nao estao em `select`).
        with urllib.request.urlopen(url, timeout=5) as response:
            body = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"healthcheck: nao respondeu — {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    if not isinstance(body, dict):
        print("healthcheck: o corpo nao e um envelope", file=sys.stderr)
        return 1

    degraded = set(body.get("degraded") or [])
    unexpected = degraded - allowed

    if body.get("ok") is True:
        print("healthcheck: ok")
        return 0
    if degraded and not unexpected:
        print(f"healthcheck: degradado (aceite: {sorted(degraded)}) — o serviço responde")
        return 0

    print(
        f"healthcheck: NOT ok · degraded={sorted(degraded)} "
        f"(aceites={sorted(allowed)}, inesperados={sorted(unexpected)})",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
