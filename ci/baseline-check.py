#!/usr/bin/env python3
"""O portão de **dívida**: nenhum erro NOVO — não zero erros.

**O problema que este script resolve.** O lint e o type-check deste repo
**não estão verdes** (medido 2026-11-08: `ruff` ⇒ 9 erros no hefesto e 40 na
athena; `mypy` ⇒ 21 e 7). Uma CI que exige "zero" está **vermelha desde o
primeiro dia** ⇒ e uma CI vermelha desde o primeiro dia não é um portão: é
ruído, e o ruído treina o dono a ignorar o vermelho. ⇒ a regra do próprio
repo: *"o baseline honesto é 'nenhum erro novo', não 'zero'"*.

⇒ Este script corre a ferramenta, **identifica cada erro** e compara-o com o
que o baseline **conhece**:

- com `known` no baseline ⇒ ⇒ a comparação é **por erro**, não por
  contagem: uma chave `ficheiro#código` que apareça **mais vezes** do que o
  baseline conhece ⇒ ⇒ **vermelho**, e o portão imprime **só os novos**;
  uma chave que apareça **menos** vezes ⇒ ⇒ **verde**, e imprime o que
  melhorou;
- sem `known` no baseline ⇒ ⇒ o portão cai no **teto** (`max_errors`) e
  imprime **todos** os erros — é assim que o baseline é **medido**.

⚠️ **Contagem não é baseline.** Um teto de contagem deixa passar *"arrumei
um erro e introduzi dois"* — o número não mexe, a dívida cresce. O
**conjunto** de erros é o que não mente: ele é a unidade que o gate
compara, e é o que imprime quando falha.

⚠️ **A dívida tem de ser paga, não reiniciada.** Por isso o ficheiro de
baseline guarda a **data**, as **versões das ferramentas** e o **conjunto**
de erros conhecidos: mudar a versão do `ruff` ou do `mypy` muda o conjunto
⇒ mudar a versão **obriga** a re-medir e a escrever a data nova. Uma porta
que se move com o dia não é uma porta.

⚠️ **O que a CI mede é o canónico.** A CI corre em Python **3.11** em Linux
e o PC em **3.14** em Windows: o conjunto de erros **não é o mesmo**
(medido 2026-11-08: **22** na CI, **21** no PC, com o mesmo `mypy 2.3.1`).
⇒ o baseline é o **da CI**; e o portão é verde **nos dois** — onde o
conjunto atual é um **subconjunto** do conhecido, o que falta é uma
**melhoria**, não uma dívida nova.

⚠️ **O portão tem de dizer o que falhou.** A versão anterior aceitava só o
formato `ficheiro:linha:coluna:` (o do ruff) ⇒ ⇒ o `mypy`, que escreve
`ficheiro:linha:`, era contado pelo *resumo* e, ao falhar, **não imprimia
erro nenhum** ⇒ ⇒ um portão que falha sem dizer o que falhou. Medido
2026-11-08 na CI de `matheusmendes720/hefesto`.

**Uso:**
```bash
python ci/baseline-check.py ruff --paths src tests
python ci/baseline-check.py mypy --paths src --config pyproject.toml
```
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

#: Onde vive o baseline (relativo à raiz do repo).
BASELINE_RELPATH = "ci/baseline.json"

#: O codigo de saida com que a ferramenta **falhou** (ou seja: **nao
#: mediu**). O `ruff` e o `mypy` saem `0` quando nao ha erros e `1` quando
#: ha; o que mede e `>= 2` (config invalida, ferramenta em falta,
#: argumento errado).
TOOL_FAILURE_EXIT = 2

#: A raiz que o portao mede: **o repo em que o portao vive** — e nao o
#: directorio de quem o chama. Assim o portao mede a mesma arvore de
#: qualquer lado, e deixa de falhar com um "nao ha baseline" a apontar
#: para uma arvore que nao e a dele.
DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]

#: As linhas de resumo que as ferramentas imprimem.
#:
#:   ruff  → "Found 9 errors."
#:   mypy  → "Found 21 errors in 8 files (checked 41 source files)"
_SUMMARY = re.compile(r"Found (\d+) errors?", re.IGNORECASE)

#: O formato do **mypy**: `ficheiro:linha: error: mensagem  [codigo]`.
#:
#: ⚠️ O mypy **não** escreve a coluna ⇒ o formato e `ficheiro:linha:` e nao
#: `ficheiro:linha:coluna:`. O `.*?` antes do codigo e nao-guloso para o
#: codigo opcional ser capturado quando existe.
_MYPY_ERROR = re.compile(
    r"^(?P<file>.+):(?P<line>\d+): error: (?P<message>.*?)(?:\s+\[(?P<code>[^\]]+)\])?$"
)


def _norm(path: str, repo_root: Path | None = None) -> str:
    """Normaliza o caminho de um erro.

    O mesmo erro no Windows e no Linux tem de ter a **mesma** chave ⇒ ⇒
    barras normais e **sem o prefixo do repo**: o `ruff` devolve o caminho
    **absoluto** (medido 2026-11-08) e o `mypy` devolve-o relativo ⇒ ⇒ sem
    isto, a chave do `ruff` continha `C:/Users/mathe/...` e nunca casaria
    com a da CI (Linux).
    """
    normalized = path.replace("\\", "/")
    if repo_root is not None:
        root = str(repo_root).replace("\\", "/").rstrip("/")
        if normalized.startswith(root + "/"):
            normalized = normalized[len(root) + 1 :]
    return normalized.lstrip("./")


def ruff_errors(output: str, repo_root: Path | None = None) -> list[tuple[str, str]]:
    """`(chave, linha)` de cada erro do ruff, a partir do `--output-format=json`.

    O JSON é o caminho fiável: o texto pode ter variantes ("Found 9 errors"
    vs "All checks passed!"), e um gate que depende do formato da mensagem
    é um gate que falha por causa da mensagem.
    """
    try:
        payload = json.loads(output)
    except json.JSONDecodeError:
        return []
    if not isinstance(payload, list):
        return []
    out: list[tuple[str, str]] = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        path = _norm(str(item.get("filename", "?")), repo_root)
        code = str(item.get("code", "-"))
        location = item.get("location") or {}
        row = location.get("row", "?") if isinstance(location, dict) else "?"
        message = str(item.get("message", "")).strip()
        out.append((f"{path}#{code}", f"{path}:{row}: {code} {message}"))
    return out


def mypy_errors(output: str, repo_root: Path | None = None) -> list[tuple[str, str]]:
    """`(chave, linha)` de cada erro do mypy, a partir do texto."""
    out: list[tuple[str, str]] = []
    for raw in output.splitlines():
        match = _MYPY_ERROR.match(raw.strip())
        if not match:
            continue
        path = _norm(match.group("file"), repo_root)
        code = match.group("code") or "-"
        out.append((f"{path}#{code}", raw.strip()))
    return out


def compare(current: Counter, known: dict) -> tuple[list[str], list[str]]:
    """Compara o conjunto atual com o conhecido ⇒ `(novos, melhorias)`.

    A comparação é **por chave** (`ficheiro#código`) ⇒ ⇒ o gate apanha
    *"arrumei um e introduzi dois"* (que uma contagem total deixava
    passar) e não acusa dívida nova quando o ambiente **tem menos** erros
    do que o baseline (que e uma melhoria, nao uma divida).
    """
    new: list[str] = []
    improved: list[str] = []
    for key, count in current.items():
        base = int(known.get(key, 0))
        if count > base:
            new.append(f"{key} (+{count - base})")
    for key, base in known.items():
        current_count = int(current.get(key, 0))
        if current_count < base:
            improved.append(f"{key} (-{base - current_count})")
    return new, improved


def run_tool(
    tool: str, paths: list[str], config: str | None, repo_root: Path
) -> tuple[str, int]:
    """Corre a ferramenta e devolve a saida (stdout + stderr).

    ⚠️ A ferramenta é invocada **pelo interpretador que corre este script**
    (`sys.executable -m ...`), e nao pelo `PATH`: o `PATH` pode ter OUTRO
    `ruff`/`mypy` (o do PC, o de um venv antigo) ⇒ ⇒ o portão mediria uma
    versao diferente da que o baseline mediu. Medido 2026-11-08: com o
    `PATH` a resolver para o `ruff` global, o gate media 0.15.16 enquanto o
    venv tinha outra coisa.
    """
    if tool == "ruff":
        command = [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--output-format=json",
            *paths,
        ]
    else:
        # ⚠️ `--no-incremental`: o portão **não** pode depender de um
        # `.mypy_cache` (que **não** é versionado). Medido 2026-11-08: com o
        # cache de uma corrida anterior (em que o `telegram_channel` estava
        # instalado), o mypy reportava `import-untyped` — "module is
        # installed" — num ambiente onde o módulo **não** estava ⇒ ⇒ o
        # veredicto dependia de um ficheiro que ninguém versiona ⇒ ⇒ o
        # gate tem de ler o ambiente **real**, não o que ficou em cache.
        command = [
            sys.executable,
            "-m",
            "mypy",
            "--no-incremental",
            *(["--config-file", config] if config else []),
            *paths,
        ]
    # ⚠️ `subprocess.run` com uma lista de argumentos (sem shell) é
    # deliberado: o portão chama a ferramenta com `sys.executable -m`.
    completed = subprocess.run(
        command, cwd=repo_root, capture_output=True, text=True, check=False
    )
    # O **codigo de saida** viaja com a saida: e ele que diz se a
    # ferramenta **mediu** ou se **falhou**. Sem ele, uma ferramenta que
    # nao corre produz "zero erros" — que o portao leria como "a divida
    # desceu".
    return (completed.stdout or "") + (completed.stderr or ""), completed.returncode


# --------------------------------------------------------------------------
# o auto-teste do portão
# --------------------------------------------------------------------------

#: Uma saida de mypy **real** (medida 2026-11-08, `mypy 2.3.1` em 3.11).
#: ⇒ ⚠️ o mypy escreve `ficheiro:linha:` e **nao** `ficheiro:linha:coluna:`
#: ⇒ ⇒ e `note:` nao e erro.
_MYPY_SAMPLE = (
    "src\\hefesto\\roles.py:172: error: Dict entry 4 has incompatible type "
    '"str": "bool"; expected "str": "str"  [dict-item]\n'
    "src\\hefesto\\channel.py:45: error: Cannot find implementation or library "
    'stub for module named "telegram_channel.apps"  [import-not-found]\n'
    'src\\hefesto\\core\\contracts.py:57: note: Hint: "python3 -m pip install '
    'types-jsonschema"\n'
    "Found 2 errors in 2 files (checked 41 source files)\n"
)


def self_test() -> int:
    """Prova que o portão **reprova** quando deve — e **nao** quando nao deve.

    Um instrumento nao testado contra o caso que vai encontrar e um
    instrumento que so funciona na configuracao em que nasceu. Os casos aqui
    sao os que a CI ja encontrou, um a um:

    - o **formato do mypy** (`ficheiro:linha:`) ⇒ ⇒ o defeito de 2026-11-08
      em que o gate falhava **sem imprimir o erro**;
    - a **chave** tem de ser a mesma em Windows e em Linux;
    - um erro **NOVO** ⇒ ⇒ vermelho, e **nomeado**;
    - **menos** erros do que o baseline ⇒ ⇒ verde (e nao "dívida nova");
    - *"arrumei um e introduzi dois"* ⇒ ⇒ vermelho ⇒ ⇒ e o que uma
      contagem total deixava passar;
    - o **teto** como rede de segurança quando o fingerprint nao acusa nada.
    """
    failures: list[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        if condition:
            print(f"[self-test] ✅ {name}")
        else:
            failures.append(f"{name} — {detail}")
            print(f"[self-test] ❌ {name} — {detail}")

    # 1. O formato do mypy e lido (e a `note:` nao e erro)
    errors = mypy_errors(_MYPY_SAMPLE)
    check(
        "o mypy e lido no formato dele (ficheiro:linha:)",
        len(errors) == 2,
        f"esperava 2 erros, leu {len(errors)}",
    )
    check(
        "a `note:` do mypy nao e contada como erro",
        all(not key.endswith("#-") for key, _ in errors),
        "uma nota entrou no fingerprint",
    )

    # 2. A chave e a mesma em Windows e em Linux
    windows = mypy_errors("src\\hefesto\\roles.py:1: error: x  [arg-type]\n")
    linux = mypy_errors("src/hefesto/roles.py:1: error: x  [arg-type]\n")
    check(
        "a chave e a mesma em Windows e em Linux",
        windows[0][0] == linux[0][0] == "src/hefesto/roles.py#arg-type",
        f"{windows[0][0]} != {linux[0][0]}",
    )

    # 3. O codigo entra na chave (e o que distingue dois erros do mesmo ficheiro)
    check(
        "o codigo do erro entra na chave",
        windows[0][0].endswith("#arg-type"),
        windows[0][0],
    )

    # 3b. O caminho **absoluto** do ruff e o relativo do mypy dao a mesma chave
    #     (o `ruff` devolve absoluto; sem a normalizacao a chave da CI nunca
    #     casaria com a do PC — medido 2026-11-08)
    absolute = _norm("/repo/src/hefesto/roles.py", Path("/repo"))
    relative = _norm("src/hefesto/roles.py", Path("/repo"))
    check(
        "o caminho absoluto e o relativo dao a mesma chave",
        absolute == relative == "src/hefesto/roles.py",
        f"{absolute} != {relative}",
    )

    # 4. Um erro NOVO e nomeado
    known = {"src/hefesto/roles.py#dict-item": 1}
    current = Counter({"src/hefesto/roles.py#dict-item": 2})
    new, improved = compare(current, known)
    check("um erro novo e reprovado", bool(new), f"new={new}")
    check("e a melhoria nao e accused", not improved, f"improved={improved}")

    # 5. Menos erros do que o baseline ⇒ verde (nao "dívida nova")
    current = Counter()
    new, improved = compare(current, known)
    check("menos erros que o baseline ⇒ nao ha erro novo", not new, f"new={new}")
    check("e a melhoria e reportada", len(improved) == 1, f"improved={improved}")

    # 6. "Arranjei um e introduzi dois" ⇒ vermelho (o que a contagem deixava passar)
    current = Counter(
        {"src/hefesto/roles.py#dict-item": 1, "src/hefesto/roles.py#arg-type": 2}
    )
    new, _ = compare(current, known)
    check('"arrumei um e introduzi dois" ⇒ reprovado', bool(new), f"new={new}")

    # 7. Uma chave que o baseline nao conhece ⇒ reprovada
    current = Counter({"src/hefesto/novo.py#arg-type": 1})
    new, _ = compare(current, known)
    check("uma chave desconhecida e reprovada", bool(new), f"new={new}")

    # 8. O fim-a-fim: o portão verde com o conjunto certo, vermelho com um a mais
    global run_tool
    original = run_tool
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        baseline_path = tmp_path / "baseline.json"
        baseline_path.write_text(
            json.dumps(
                {
                    "measured_at": "2026-11-08",
                    "max_errors": {"mypy": 10},
                    "known": {
                        "mypy": {
                            "src/hefesto/roles.py#dict-item": 1,
                            "src/hefesto/channel.py#import-not-found": 1,
                        }
                    },
                }
            ),
            encoding="utf-8",
        )

        def fake_same(*_args: object, **_kwargs: object) -> tuple[str, int]:
            return _MYPY_SAMPLE, 0

        run_tool = fake_same
        try:
            rc = main(
                [
                    "mypy",
                    "--baseline",
                    str(baseline_path),
                    "--repo-root",
                    str(tmp_path),
                ]
            )
        finally:
            run_tool = original
        check(
            "fim-a-fim: o portão verde quando o conjunto bate certo",
            rc == 0,
            f"rc={rc}",
        )

        def fake_extra(*_args: object, **_kwargs: object) -> tuple[str, int]:
            # ⇒ ⚠️ **um** so resumo: o `mypy` real imprime um; dois resumos
            # ⇒ ⇒ fariam o portão ler o primeiro e acusar o fingerprint de
            # ⇒ ⇒ perder erros (foi assim que o self-test o apanhou).
            return (
                'src\\hefesto\\roles.py:172: error: a  [dict-item]\n'
                'src\\hefesto\\roles.py:200: error: b  [dict-item]\n'
                'src\\hefesto\\channel.py:45: error: c  [import-not-found]\n'
                "Found 3 errors in 2 files (checked 41 source files)\n"
            ), 0

        run_tool = fake_extra
        try:
            rc = main(
                [
                    "mypy",
                    "--baseline",
                    str(baseline_path),
                    "--repo-root",
                    str(tmp_path),
                ]
            )
        finally:
            run_tool = original
        check(
            "fim-a-fim: o portão vermelho quando ha um erro a mais",
            rc == 1,
            f"rc={rc}",
        )

        # **O caso que o portão vai encontrar**: a ferramenta que nao
        # mediu. A saida nao tem nenhum erro — e o portao que leria
        # "zero erros" como "a divida desceu".
        def fake_broken(*_args: object, **_kwargs: object) -> tuple[str, int]:
            return ("mypy: error: Cannot find config file\n", 2)

        run_tool = fake_broken
        try:
            rc = main(
                [
                    "mypy",
                    "--baseline",
                    str(baseline_path),
                    "--repo-root",
                    str(tmp_path),
                ]
            )
        finally:
            run_tool = original
        check(
            "a ferramenta que nao mede ⇒ o portão falha fechado",
            rc == 2,
            f"rc={rc}",
        )

    if failures:
        print(f"[self-test] ❌ {len(failures)} caso(s) falharam", file=sys.stderr)
        return 1
    print("[self-test] ✅ o portão reprova o erro novo e aceita a melhoria")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="baseline-check")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="prova que o portão reprova o erro novo e aceita a melhoria",
    )
    parser.add_argument("tool", choices=("ruff", "mypy"), nargs="?")
    parser.add_argument("--paths", nargs="+", default=["src"], help="os alvos")
    parser.add_argument("--config", default=None, help="o ficheiro de config")
    parser.add_argument("--baseline", default=BASELINE_RELPATH)
    parser.add_argument("--repo-root", default=str(DEFAULT_REPO_ROOT))
    parser.add_argument(
        "--emit-fingerprint",
        action="store_true",
        help="imprime o conjunto de erros medido, em JSON, para o baseline",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()
    if not args.tool:
        parser.error("falta a ferramenta (ruff ou mypy) — ou usa --self-test")

    repo_root = Path(args.repo_root).resolve()
    baseline_path = Path(args.baseline)
    if not baseline_path.is_absolute():
        baseline_path = repo_root / baseline_path

    if args.emit_fingerprint:
        # ⇒ ⇒ Medir **antes** de ter baseline e o caminho normal: o
        # ⇒ ⇒ baseline nasce de uma medicao, nao de uma digitacao.
        baseline: dict = {}
    else:
        if not baseline_path.exists():
            print(f"[baseline] ⛔ não há baseline: {baseline_path}", file=sys.stderr)
            return 2
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))

    max_errors = baseline.get("max_errors", {}).get(args.tool)
    if max_errors is None and not args.emit_fingerprint:
        print(f"[baseline] ⛔ o baseline não declara {args.tool}", file=sys.stderr)
        return 2

    #: O conjunto de erros que o baseline **conhece** (vazio ⇒ ainda não medido).
    known: dict = baseline.get("known", {}).get(args.tool) or {}

    # ⇒ ⚠️ A ferramenta é invocada **pelo interpretador que corre este
    # ⇒ ⇒ script** (`sys.executable -m ...`), e nao pelo `PATH`: o `PATH`
    # ⇒ ⇒ pode ter OUTRO `ruff`/`mypy` (o do PC, o de um venv antigo) ⇒ ⇒ o
    # ⇒ ⇒ portão mediria uma versao diferente da que o baseline mediu.
    # ⇒ ⇒ Medido 2026-11-08: com o `PATH` a resolver para o `ruff` global,
    # ⇒ ⇒ o gate media 0.15.16 enquanto o venv tinha outra coisa.
    output, tool_code = run_tool(args.tool, args.paths, args.config, repo_root)

    # A ferramenta tem de ter MEDIDO. O `ruff` e o `mypy` saem `0` quando
    # nao ha erros e `1` quando ha: um codigo >= 2 e a ferramenta a FALHAR
    # (config invalida, ferramenta em falta, argumento errado). Nesse caso
    # a medicao e "zero erros" — e o portao leria isso como "a divida
    # desceu". Medido 2026-11-08: com o `--config` a apontar para um
    # ficheiro que nao existe, o `mypy` saiu 2 e o portao declarava 21
    # melhorias, em VERDE. Um verde assente numa medicao que nunca existiu
    # e pior do que um vermelho: e um verde que ninguem pode reproduzir.
    if tool_code >= TOOL_FAILURE_EXIT:
        print(
            f"[baseline] ⛔ {args.tool} nao mediu: saiu {tool_code} — isto nao "
            f"e a divida a descer, e a ferramenta a falhar — o portao falha "
            f"fechado (nao ha medicao para comparar)",
            file=sys.stderr,
        )
        for line in output.strip().splitlines()[-20:]:
            print(f"  · {line}", file=sys.stderr)
        return 2

    collect = ruff_errors if args.tool == "ruff" else mypy_errors

    errors = collect(output, repo_root)
    current = Counter(key for key, _ in errors)

    #: O total e o **resumo da propria ferramenta** (a contagem dela, nao a
    #: nossa) ⇒ ⇒ se ela e a nossa nao concordarem, o fingerprint esta a
    #: perder erros ⇒ ⇒ o gate **nao pode passar**: e melhor falhar com um
    #: "nao sei" honesto do que passar com um verde assente numa medicao
    #: errada. ⇒ ⇒ falha fechada.
    summary = _SUMMARY.search(output)
    total = int(summary.group(1)) if summary else len(errors)
    if summary and total != len(errors):
        print(
            f"[baseline] ❌ {args.tool}: o resumo da ferramenta diz {total} e o "
            f"fingerprint vê {len(errors)} ⇒ ⇒ o fingerprint está a perder erros "
            f"⇒ ⇒ o portão não pode passar com uma medição errada",
            file=sys.stderr,
        )
        for _key, line in errors:
            print(f"  · {line}", file=sys.stderr)
        return 1

    lines_by_key: dict[str, list[str]] = {}
    for key, line in errors:
        lines_by_key.setdefault(key, []).append(line)

    if args.emit_fingerprint:
        # ⇒ ⇒ O que o baseline passa a **conhecer**: o conjunto medido,
        # ⇒ ⇒ pronto a colar no `ci/baseline.json`.
        payload = {
            args.tool: {
                "total": total,
                "known": {key: count for key, count in sorted(current.items())},
            }
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    if known:
        new, improved = compare(current, known)
        if new:
            print(
                f"[baseline] ❌ {args.tool}: {len(new)} erro(s) NOVO(S) que o "
                f"baseline ({len(known)} chave(s)) nao conhece",
                file=sys.stderr,
            )
            for item in new:
                key = item.rsplit(" (+", 1)[0]
                print(f"  · {item}", file=sys.stderr)
                for line in lines_by_key.get(key, [])[:1]:
                    print(f"      {line}", file=sys.stderr)
            return 1
        # ⇒ ⇒ Com `known`, o veredicto e o do **fingerprint** (por chave) e
        # ⇒ ⇒ nao o do teto: o teto foi medido noutro ambiente e nao pode
        # ⇒ ⇒ reprovar o que o fingerprint aceitou (o PC tem **menos** erros
        # ⇒ ⇒ que a CI ⇒ ⇒ o teto reprovaria uma **melhoria**).
        print(
            f"[baseline] ✅ {args.tool}: nenhum erro NOVO · {total} erro(s) no "
            f"total · o baseline conhece {len(known)} chave(s)"
        )
        for item in improved:
            print(f"  · melhorou: {item}")
        return 0

    # ⇒ Sem `known`: o portão esta a **medir** o baseline ⇒ ⇒ imprime tudo.
    if total <= int(max_errors):
        print(f"[baseline] ✅ {args.tool}: {total} erro(s) · máximo {max_errors}")
        return 0

    print(
        f"[baseline] ❌ {args.tool}: {total} erro(s) > máximo {max_errors} "
        f"(+{total - int(max_errors)})",
        file=sys.stderr,
    )
    for _key, line in errors:
        print(f"  · {line}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
