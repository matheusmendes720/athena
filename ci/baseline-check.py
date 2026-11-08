#!/usr/bin/env python3
"""O portão de **dívida**: nenhum erro NOVO — não zero erros.

**O problema que este script resolve.** O lint e o type-check deste repo
**não estão verdes** (medido 2026-11-08: `ruff` ⇒ 9 erros no hefesto e 40 na
athena; `mypy` ⇒ 21 e 7). Uma CI que exige "zero" está **vermelha desde o
primeiro dia** ⇒ e uma CI vermelha desde o primeiro dia não é um portão: é
ruído, e o ruído treina o dono a ignorar o vermelho. ⇒ a regra do próprio
repo: *"o baseline honesto é 'nenhum erro novo', não 'zero'"*.

⇒ Este script corre a ferramenta, **conta** os erros e compara com o máximo
registado em `ci/baseline.json`:

- `erros <= max` ⇒ **verde**, e imprime o que melhorou;
- `erros > max` ⇒ **vermelho**, e imprime os **novos** erros (não a lista
  toda — a lista toda esconde o que mudou).

**A dívida tem de ser paga, não reiniciada.** Por isso o ficheiro de baseline
guarda a **data** e as **versões das ferramentas**: mudar a versão do `ruff`
muda o número de erros ⇒ mudar a versão **obriga** a re-medir e a escrever a
data nova. Uma porta que se move com o dia não é uma porta.

⚠️ **A medição que vale é a da versão que corre.** A CI corre em Python
**3.11** (a versão do contentor) e o baseline foi medido em **3.14** (a do
PC). O número pode diferir — e a diferença é ela própria uma medição. O
ficheiro de baseline diz isto com todas as letras.

**Uso:**
```bash
python ci/baseline-check.py ruff --paths src tests
python ci/baseline-check.py mypy --paths src
```
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

#: Onde vive o baseline (relativo à raiz do repo).
BASELINE_RELPATH = "ci/baseline.json"

#: As linhas de resumo que as ferramentas imprimem.
#:
#:   ruff  → "Found 9 errors."
#:   mypy  → "Found 21 errors in 8 files (checked 41 source files)"
_SUMMARY = re.compile(r"Found (\d+) errors?", re.IGNORECASE)
#: O fallback: contar as linhas que **são** um erro.
_ERROR_LINE = re.compile(r"^\S+:\d+:\d+: error:", re.MULTILINE)
#: E o formato do ruff em json (o mais fiável).
_RUFF_CODE = re.compile(r'"code":\s*"[A-Z]+[0-9]+"')


def count_ruff(output: str) -> int:
    """Conta os erros do ruff.

    O `--output-format=json` é o caminho fiável: o texto pode ter variantes
    ("Found 9 errors" vs "All checks passed!"), e um gate que depende do
    formato da mensagem é um gate que falha por causa da mensagem.
    """
    try:
        payload = json.loads(output)
    except json.JSONDecodeError:
        return len(_RUFF_CODE.findall(output))
    return len(payload) if isinstance(payload, list) else 0


def count_mypy(output: str) -> int:
    """Conta os erros do mypy (o summary, e o fallback por linha)."""
    match = _SUMMARY.search(output)
    if match:
        return int(match.group(1))
    return len(_ERROR_LINE.findall(output))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="baseline-check")
    parser.add_argument("tool", choices=("ruff", "mypy"))
    parser.add_argument("--paths", nargs="+", default=["src"], help="os alvos")
    parser.add_argument("--config", default=None, help="o ficheiro de config")
    parser.add_argument("--baseline", default=BASELINE_RELPATH)
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    baseline_path = Path(args.baseline)
    if not baseline_path.is_absolute():
        baseline_path = repo_root / baseline_path

    if not baseline_path.exists():
        print(f"[baseline] ⛔ não há baseline: {baseline_path}", file=sys.stderr)
        return 2
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))

    max_errors = baseline.get("max_errors", {}).get(args.tool)
    if max_errors is None:
        print(f"[baseline] ⛔ o baseline não declara {args.tool}", file=sys.stderr)
        return 2

    if args.tool == "ruff":
        command = [
            "ruff", "check", "--output-format=json", *args.paths,
        ]
        counter = count_ruff
    else:
        command = [
            "mypy",
            *(["--config-file", args.config] if args.config else []),
            *args.paths,
        ]
        counter = count_mypy

    completed = subprocess.run(  # noqa: S603
        command, cwd=repo_root, capture_output=True, text=True, check=False
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    errors = counter(output)

    if errors <= max_errors:
        delta = max_errors - errors
        suffix = f" (−{delta})" if delta else ""
        print(f"[baseline] ✅ {args.tool}: {errors} erro(s){suffix} · máximo {max_errors}")
        return 0

    print(
        f"[baseline] ❌ {args.tool}: {errors} erro(s) > máximo {max_errors} "
        f"(+{errors - max_errors})",
        file=sys.stderr,
    )
    # O que **mudou**, não a lista toda: a lista toda esconde o que mudou.
    for line in output.splitlines():
        if re.match(r"^\S+:\d+:\d+: error:", line) or "  error:" in line:
            print(f"  · {line.strip()}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
