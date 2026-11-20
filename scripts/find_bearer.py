"""Encontra a chave do bearer no state.json do silo — sem NUNCA imprimir o valor.

2026-10-26. Imprime so os NOMES das chaves e o tipo de cada valor.
"""

from __future__ import annotations

import json
from pathlib import Path

CANDIDATES = [
    Path(r"C:\Users\mathe\code_space\moblie_harness\knowledge\logs\state.json"),
    Path(r"C:\Users\mathe\code_space\moblie_harness\knowledge\state.json"),
]

SENSITIVE = ("token", "bearer", "secret", "key", "password", "auth")


def walk(obj, prefix: str = "") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{prefix}.{k}" if prefix else k
            if isinstance(v, (dict, list)):
                print(f"  {p}  <{type(v).__name__}>")
                walk(v, p)
            else:
                low = k.lower()
                if any(s in low for s in SENSITIVE):
                    print(f"  {p}  <{type(v).__name__}> len={len(str(v))}  [SENSIVEL]")
                else:
                    print(f"  {p}  <{type(v).__name__}> = {str(v)[:60]}")
    elif isinstance(obj, list):
        print(f"  {prefix}[]  itens={len(obj)}")
        if obj and isinstance(obj[0], dict):
            walk(obj[0], f"{prefix}[0]")


for path in CANDIDATES:
    print(f"\n=== {path} ===")
    if not path.exists():
        print("  (nao existe)")
        continue
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        print(f"  erro: {type(exc).__name__}: {exc}")
        continue
    walk(data)
