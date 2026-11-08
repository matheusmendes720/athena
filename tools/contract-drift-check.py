#!/usr/bin/env python3
"""O gate de drift entre o canónico e a cópia — a dependência versionada que a
D-5 da ADR-0040 mandou e que nunca existiu.

**O problema que este script fecha.** A ADR-0040 D-5 diz que o que se herda
para os repos de produto — os contratos C-1..C-6, o envelope, o template — viaja
como **dependência versionada**, e que um gate **determinístico e sem LLM**
compara cada cópia com o canónico e **sai ≠ 0 se divergir**. A Medido
2026-11-08, esse gate era ⛔ **inexistente**: `docs/app-foundation/CONTRACT.md`
diz *"⛔ o gate de drift determinístico entre a cópia e o canonical ainda não
existe"* e o desenho da VPS (`DESIGN-prod-vps-3-servicos-2-volumes.md`, L4)
põe o gate na camada de falha **L0** — a primeira.

**O que este script NÃO é.** Não é um verificador de estilo, nem um linter, nem
um judge. Ele responde a **uma** pergunta, de forma mecânica:

    a cópia do contrato neste repo ainda é **a mesma coisa** que o canónico?

**As três verificações** (todas mecânicas, todas sem modelo):

1. **C1 · integridade local** — o sha256 da cópia local é o que o manifesto
   declara? ⇒ detecta a cópia alterada à mão (o modo de falha mais comum).
2. **C2 · proveniência** — o sha256 do canónico **no ref declarado** é o mesmo?
   ⇒ detecta um manifesto que mente sobre de onde veio.
3. **C3 ·(actualização)** — o canónico **no topo do ramo** ainda é o mesmo?
   ⇒ detecta a cópia **velha**: o canónico avançou e a cópia ficou para trás.
   ⇒ **é esta a divergência que importa** — e é a que obriga a re-vendar.

**O hash é sobre o conteúdo normalizado em LF.** O `.gitattributes` do repo
manda LF para os `.md`; o Windows checked-out pode trazer CRLF. CRLF **não** é
divergência de contrato — é diferença de plataforma. Sem esta normalização o
gate daria vermelho num contentor Windows e verde num contentor Linux, e um
gate que muda de veredicto com a plataforma não é um gate.

**Porque não `git submodule`** (a alternativa rejeitada na ADR-0040 D-5): um
submodule é um gate de estado da working tree — o clone do produto fica
incompleto até alguém correr `git submodule update --init`, e **um produto que
não arranca é pior do que um produto que nem existe**. Aqui a cópia é um
ficheiro normal, versionado, com hash declarado: o clone chega **completo**.

**Uso:**
```bash
# 1. re-vendar (a partir de um checkout do canónico) — escreve a cópia + o manifesto
python bridge/scripts/contract-drift-check.py --vendor \
    --canonical-root . --target <repo-do-produto> --source-ref <sha>

# 2. verificar (num repo de produto) — a rede é o canónico
python tools/contract-drift-check.py --manifest contracts/MANIFEST.json

# 3. verificar sem rede (só a integridade local)
python tools/contract-drift-check.py --manifest contracts/MANIFEST.json --offline

# 4. o auto-teste do portão (o PASS do passo 8 do desenho da VPS)
python tools/contract-drift-check.py --self-test
```

**Códigos de saída:** `0` sem drift · `1` drift (ou auto-teste reprovado) ·
`2` erro de uso ou de I/O.

**Spec:** `docs/adr/ADR-0040-produtos-cloud-native-em-repos-proprios.md` D-5 ·
`docs/app-foundation/DESIGN-prod-vps-3-servicos-2-volumes.md` L0 e passo 8 ·
`docs/app-foundation/CONTRACT.md` §1.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

#: A versão do portão. Vai no manifesto ⇒ **a cópia do portão também é
#: governada** (e por isso uma actualização do portão obriga a re-vendar).
GATE_NAME = "contract-drift-check"
GATE_VERSION = "1.0.0"

#: O ficheiro do manifesto, relativo à raiz do repo de produto.
MANIFEST_RELPATH = "contracts/MANIFEST.json"

#: Onde a cópia vive no repo de produto, e o que é copiado do canónico.
#:
#: `local`        — onde a cópia fica no repo de produto
#: `source_path`  — de onde vem no canónico (relativo à raiz do canónico)
VENDORED_FILES: tuple[tuple[str, str], ...] = (
    ("contracts/vendor/CONTRACT.md", "docs/app-foundation/CONTRACT.md"),
    ("contracts/vendor/product.md", "product.md"),
)

#: A raiz de rede. `raw.githubusercontent.com` serve o blob **exacto** do ref, que
#: é o que o hash quer — e não o "latest" (que não é pinável).
RAW_BASE = "https://raw.githubusercontent.com"


# --------------------------------------------------------------------------
# hashing
# --------------------------------------------------------------------------


def normalize(data: bytes) -> bytes:
    """Normaliza CRLF → LF. O resto é binário.

    A rationale está no cabeçalho: CRLF é uma diferença de **plataforma**, não
    de contrato. Um gate que muda de veredicto entre um contentor Windows e um
    Linux não é um gate — é um alarme sensível ao relógio.
    """
    return data.replace(b"\r\n", b"\n")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(normalize(data)).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


# --------------------------------------------------------------------------
# leitura do manifesto
# --------------------------------------------------------------------------


def load_manifest(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"manifesto ausente: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != 1:
        raise ValueError(f"manifesto com schema desconhecido: {data.get('schema')!r}")
    if not data.get("files"):
        raise ValueError("manifesto sem ficheiros")
    return data


def token() -> str:
    """O token de leitura do canónico.

    Ordem: `DRIFT_CHECK_TOKEN` (o nome próprio) · `GITHUB_TOKEN` · `GH_TOKEN`.
    ⇒ na CI de um repo de produto o token tem de ser um **PAT de leitura** do
    repo canónico: o `GITHUB_TOKEN` da própria CI não lê um repo privado
    alheio.
    """
    for name in ("DRIFT_CHECK_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return ""


def fetch_canonical(repo: str, ref: str, path: str) -> bytes:
    """Descarrega o blob do canónico **no ref exacto**.

    Falha fechada: um 404 ou uma rede morta **não** é "sem drift" — é erro.
    """
    url = f"{RAW_BASE}/{repo}/{ref}/{path}"
    request = urllib.request.Request(url, headers={"User-Agent": GATE_NAME})
    auth = token()
    if auth:
        request.add_header("Authorization", f"Bearer {auth}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            return response.read()
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"o canónico não respondeu: HTTP {exc.code} para {url} "
            f"(o repo é privado e falta o token de leitura? repo={repo} ref={ref})"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"rede indisponível para {url}: {exc.reason}") from exc


# --------------------------------------------------------------------------
# o verificador
# --------------------------------------------------------------------------


def check(
    manifest_path: Path,
    repo_root: Path,
    canonical_root: Path | None,
    offline: bool,
    check_latest: bool,
) -> tuple[int, list[dict[str, Any]]]:
    """Corre as verificações. Devolve `(rc, findings)`.

    `findings` é uma lista de dicts — um por problema — com `code`, `file`,
    `expected`, `actual` e `message`. Cada `message` **nomeia o ficheiro e o
    hash**: um portão que diz "algo divergiu" obriga o leitor a ir procurar;
    um portão que nomeia o ficheiro e os dois hashes é uma acção.
    """
    manifest = load_manifest(manifest_path)
    source = manifest["source"]
    repo_name = source["repo"]
    ref = source["ref"]
    findings: list[dict[str, Any]] = []

    for entry in manifest["files"]:
        local_rel = entry["local"]
        expected = entry["sha256"]
        local_path = repo_root / local_rel

        # --- C1 · integridade local -------------------------------------
        if not local_path.exists():
            findings.append(
                {
                    "code": "C1-MISSING",
                    "file": local_rel,
                    "expected": expected,
                    "actual": None,
                    "message": (
                        f"a cópia não existe: {local_rel} "
                        f"(o manifesto espera sha256 {expected[:12]}…)"
                    ),
                }
            )
            continue

        actual_local = sha256_file(local_path)
        if actual_local != expected:
            findings.append(
                {
                    "code": "C1-EDITED",
                    "file": local_rel,
                    "expected": expected,
                    "actual": actual_local,
                    "message": (
                        f"a cópia foi alterada: {local_rel} "
                        f"esperado {expected[:12]}… · obtido {actual_local[:12]}… "
                        f"(o contrato mudou de propósito? ⇒ re-vendar com --vendor)"
                    ),
                }
            )
            continue  # sem a cópia correcta, comparar com o canónico é ruído

        # --- C2 · proveniência (o canónico no ref declarado) --------------
        if canonical_root is not None:
            canonical_path = canonical_root / entry["source_path"]
            if not canonical_path.exists():
                findings.append(
                    {
                        "code": "C2-MISSING",
                        "file": entry["source_path"],
                        "expected": expected,
                        "actual": None,
                        "message": f"o canónico não tem {entry['source_path']}",
                    }
                )
                continue
            actual_ref = sha256_file(canonical_path)
        elif offline:
            actual_ref = None  # sem rede, C2 e C3 não se medem
        else:
            try:
                actual_ref = sha256_bytes(
                    fetch_canonical(repo_name, ref, entry["source_path"])
                )
            except RuntimeError as exc:
                findings.append(
                    {
                        "code": "C2-UNREACHABLE",
                        "file": entry["source_path"],
                        "expected": expected,
                        "actual": None,
                        "message": str(exc),
                    }
                )
                continue

        if actual_ref is not None and actual_ref != expected:
            findings.append(
                {
                    "code": "C2-REF-MISMATCH",
                    "file": entry["source_path"],
                    "expected": expected,
                    "actual": actual_ref,
                    "message": (
                        f"o canónico no ref {ref[:12]}… não é o que o manifesto declara: "
                        f"{entry['source_path']} · esperado {expected[:12]}… · "
                        f"obtido {actual_ref[:12]}…"
                    ),
                }
            )

        # --- C3 · o canónico avançou? (a cópia está velha) ----------------
        if check_latest and canonical_root is None and not offline:
            try:
                actual_tip = sha256_bytes(
                    fetch_canonical(repo_name, source.get("branch", "main"), entry["source_path"])
                )
            except RuntimeError as exc:
                findings.append(
                    {
                        "code": "C3-UNREACHABLE",
                        "file": entry["source_path"],
                        "expected": expected,
                        "actual": None,
                        "message": str(exc),
                    }
                )
                continue
            if actual_tip != expected:
                findings.append(
                    {
                        "code": "C3-STALE",
                        "file": entry["source_path"],
                        "expected": expected,
                        "actual": actual_tip,
                        "message": (
                            f"a cópia está velha: o canónico avançou em "
                            f"{source.get('branch', 'main')} — {entry['source_path']} · "
                            f"copiado {expected[:12]}… · canónico agora {actual_tip[:12]}… "
                            f"(⇒ re-vendar: --vendor --source-ref <sha novo>)"
                        ),
                    }
                )

    return (1 if findings else 0), findings


# --------------------------------------------------------------------------
# o re-vendor
# --------------------------------------------------------------------------


def vendor(canonical_root: Path, target: Path, source_ref: str, repo_name: str) -> int:
    """Escreve a cópia + o manifesto no repo de produto. Devolve um rc.

    É idempotente: correr duas vezes dá o mesmo resultado. A **proveniência**
    fica no manifesto (`source.ref` = o commit de que a cópia foi tirada).
    """
    entries: list[dict[str, Any]] = []
    for local_rel, source_rel in VENDORED_FILES:
        src = canonical_root / source_rel
        if not src.exists():
            print(f"[vendor] ⛔ o canónico não tem {source_rel}", file=sys.stderr)
            return 2
        dest = target / local_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        data = src.read_bytes()
        entries.append(
            {
                "local": local_rel,
                "source_path": source_rel,
                "sha256": sha256_bytes(data),
                "bytes": len(data),
                "lines": data.count(b"\n"),
            }
        )

    manifest = {
        "schema": 1,
        "gate": {
            "name": GATE_NAME,
            "version": GATE_VERSION,
            "sha256": sha256_bytes(Path(__file__).read_bytes()),
        },
        "source": {
            "repo": repo_name,
            "ref": source_ref,
            "branch": "main",
        },
        "files": entries,
    }
    manifest_path = target / MANIFEST_RELPATH
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(f"[vendor] ✅ {len(entries)} ficheiros · manifesto em {MANIFEST_RELPATH}")
    for entry in entries:
        print(f"  · {entry['local']:<38} {entry['sha256'][:12]}…  ← {entry['source_path']}")
    print(f"[vendor] proveniência: {repo_name}@{source_ref[:12]}…")
    return 0


# --------------------------------------------------------------------------
# o auto-teste do portão
# --------------------------------------------------------------------------


def self_test() -> int:
    """Prova que o portão **reprova** quando deve.

    O PASS do passo 8 do desenho da VPS: *"alterar a cópia sem alterar o
    canónico ⇒ o gate sai ≠ 0 e nomeia o ficheiro e o hash; sem alterações ⇒
    sai 0; e o `--self-test` reprova"*.

    ⇒ o auto-teste não testa o portão contra o mundo — testa-o contra **o caso
    que ele vai encontrar**. Um instrumento que nunca foi testado contra o
    defeito que reporta é meio instrumento.
    """
    failures: list[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        canonical = tmp_path / "canonical"
        product = tmp_path / "product"
        (canonical / "docs" / "app-foundation").mkdir(parents=True)
        (canonical / "docs" / "app-foundation" / "CONTRACT.md").write_text(
            "# contrato\nlinha 2\n", encoding="utf-8"
        )
        (canonical / "product.md").write_text("# producto\n", encoding="utf-8")

        # 1. re-vendar
        rc = vendor(canonical, product, "deadbeef" * 5, "org/canonico")
        if rc != 0:
            failures.append("o --vendor devolveu rc != 0")
        manifest_path = product / MANIFEST_RELPATH
        if not manifest_path.exists():
            failures.append("o --vendor não escreveu o manifesto")
            return _report(failures)

        # 2. limpo ⇒ rc 0
        rc, findings = check(manifest_path, product, canonical, offline=False, check_latest=False)
        if rc != 0:
            failures.append(f"o caso limpo devolveu rc={rc}: {findings}")

        # 3. cópia alterada ⇒ rc ≠ 0 e o achado nomeia o ficheiro e o hash
        target = product / "contracts" / "vendor" / "CONTRACT.md"
        original = target.read_text(encoding="utf-8")
        target.write_text(original + "linha adulterada\n", encoding="utf-8")
        rc, findings = check(manifest_path, product, canonical, offline=False, check_latest=False)
        if rc == 0:
            failures.append("a cópia adulterada passou (o portão não reprova)")
        if not any(f["code"] == "C1-EDITED" for f in findings):
            failures.append("a cópia adulterada não deu C1-EDITED")
        for finding in findings:
            if finding["code"] == "C1-EDITED":
                if finding["file"] != "contracts/vendor/CONTRACT.md":
                    failures.append("o achado não nomeia o ficheiro")
                if not finding["actual"] or not finding["expected"]:
                    failures.append("o achado não traz os dois hashes")
        target.write_text(original, encoding="utf-8")

        # 4. canónico alterado, cópia intacta ⇒ rc ≠ 0 (a cópia está velha)
        (canonical / "docs" / "app-foundation" / "CONTRACT.md").write_text(
            "# contrato\nlinha 2\nlinha nova\n", encoding="utf-8"
        )
        rc, findings = check(manifest_path, product, canonical, offline=False, check_latest=False)
        if rc == 0:
            failures.append("o canónico alterado passou (a cópia velha não foi vista)")
        if not any(f["code"] == "C2-REF-MISMATCH" for f in findings):
            failures.append("o canónico alterado não deu C2-REF-MISMATCH")

        # 5. CRLF não é divergência
        (canonical / "docs" / "app-foundation" / "CONTRACT.md").write_text(
            "# contrato\nlinha 2\n", encoding="utf-8"
        )
        with tempfile.NamedTemporaryFile("wb", delete=False, suffix=".md") as handle:
            handle.write(b"# contrato\r\nlinha 2\r\n")
            crlf_path = Path(handle.name)
        if sha256_bytes(crlf_path.read_bytes()) != sha256_bytes(
            (canonical / "docs" / "app-foundation" / "CONTRACT.md").read_bytes()
        ):
            failures.append("CRLF conta como divergência (não devia)")
        crlf_path.unlink(missing_ok=True)

    return _report(failures)


def _report(failures: list[str]) -> int:
    if failures:
        print("[self-test] ❌ FALHOU")
        for failure in failures:
            print(f"  · {failure}")
        return 1
    print("[self-test] ✅ o portão reprova a cópia alterada, a cópia velha e o canónico movido")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="contract-drift-check",
        description=(
            "O gate de drift entre o canónico (mobile-harness) e a cópia "
            "(repo de produto). Determinístico, sem LLM, falha fechado."
        ),
    )
    parser.add_argument(
        "--manifest",
        default=MANIFEST_RELPATH,
        help=f"o manifesto do repo de produto (default: {MANIFEST_RELPATH})",
    )
    parser.add_argument("--repo-root", default=".", help="a raiz do repo de produto")
    parser.add_argument(
        "--canonical-root",
        default=None,
        help="um checkout local do canónico — em vez de ir à rede",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="não usar a rede: verifica só a integridade local (C1)",
    )
    parser.add_argument(
        "--check-latest",
        action="store_true",
        help="comparar também com o topo do ramo (C3): a cópia está velha?",
    )
    parser.add_argument(
        "--vendor",
        action="store_true",
        help="re-vendar: escrever a cópia + o manifesto no repo de produto",
    )
    parser.add_argument(
        "--target",
        default=".",
        help="o repo de produto a re-vendar (com --vendor)",
    )
    parser.add_argument(
        "--source-ref",
        default="main",
        help="o commit de que a cópia foi tirada (com --vendor)",
    )
    parser.add_argument(
        "--source-repo",
        default="matheusmendes720/mobile-harness",
        help="o repo canónico (com --vendor)",
    )
    parser.add_argument("--json", action="store_true", help="envelope para máquina")
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="provar que o portão reprova o que tem de reprovar",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    if args.vendor:
        canonical_root = Path(args.canonical_root) if args.canonical_root else Path.cwd()
        return vendor(Path(canonical_root), Path(args.target), args.source_ref, args.source_repo)

    repo_root = Path(args.repo_root).resolve()
    manifest_path = Path(args.manifest)
    if not manifest_path.is_absolute():
        manifest_path = repo_root / manifest_path

    canonical_root = Path(args.canonical_root).resolve() if args.canonical_root else None
    try:
        rc, findings = check(
            manifest_path,
            repo_root,
            canonical_root,
            offline=args.offline,
            check_latest=args.check_latest,
        )
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"[drift] ⛔ {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(
            json.dumps(
                {
                    "ok": rc == 0,
                    "rc": rc,
                    "manifest": str(manifest_path),
                    "findings": findings,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return rc

    if rc == 0:
        scope = "offline" if args.offline else ("local" if canonical_root else "remoto")
        print(f"[drift] ✅ sem drift ({scope}) · {manifest_path}")
        return 0

    print(f"[drift] ❌ DRIFT — {len(findings)} problema(s):")
    for finding in findings:
        print(f"  · [{finding['code']}] {finding['message']}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
