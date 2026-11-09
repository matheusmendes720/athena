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

**As cinco verificações** (todas mecânicas, todas sem modelo):

1. **C1 · integridade local** — o sha256 da cópia local é o que o manifesto
   declara? ⇒ detecta a cópia alterada à mão (o modo de falha mais comum).
2. **C2 · proveniência** — o sha256 do canónico **no ref declarado** é o mesmo?
   ⇒ detecta um manifesto que mente sobre de onde veio.
3. **C3 ·(actualização)** — o canónico **no topo do ramo** ainda é o mesmo?
   ⇒ detecta a cópia **velha**: o canónico avançou e a cópia ficou para trás.
   ⇒ **é esta a divergência que importa** — e é a que obriga a re-vendar.
4. **C4 · rotas** (modo `--code`) — a tabela de rotas do `CONTRACT.md` contra
   os decoradores do FastAPI do produto. Três defeitos distintos: a rota que o
   contrato promete (✅) e o código não tem · a que o código serve e o contrato
   nega (❌) · a que o contrato dá como lacuna (⛔) e já existe.
5. **C5 · citações** (modo `--code`) — o **símbolo** que o documento nomeia ao
   lado de um `ficheiro:linha` ainda está nessa linha? Se mudou de sítio, o
   portão diz para onde; se desapareceu, diz que foi renomeado.

⚠️ **Porque o C4 e o C5 existem.** O C1..C3 comparam **dois textos**. Isso
deixa de fora a divergência que custa mais caro, e que este repo já pagou:
*medido 2026-11-09*, o contrato declarava 10 rotas e os dois produtos
registavam 6 e 5 — **coincidiam por sorte de quem leu**, porque nada as
comparava; e o portão de docs (que mede «a linha não está vazia») tinha dado
verde a uma citação que apontava para o **símbolo errado**.

⚠️ **O alcance do C5, dito sem eufemismo:** só julga a citação quando o
documento **nomeia o símbolo ao lado dela** (`` `path:12` (`NOME`) `` ou
`` `NOME` (`path:12`) ``). Uma citação nua continua a ser do portão de docs.
E a âncora exige que o token **pareça um símbolo** (`_`, TODO-MAIÚSCULO, ou
CamelCase com maiúscula interna): a primeira versão ancorava no backtick mais
próximo e devolveu **229** findings no substrato, quase todos prosa — `guest`,
`workers`, `hefesto`. Um portão com 229 avisos falsos não é um portão: é ruído
que se aprende a ignorar. Com a âncora apertada, os mesmos documentos dão
**23** — e os 23 são reais.

**A baseline (`--baseline`)** existe pela regra do repo: *"o baseline honesto é
«nenhum erro novo», não «zero»"*. Um portão que exige zero no dia em que nasce
obriga a desligá-lo no dia seguinte. A baseline é JSON versionado, e o que ela
aceita **continua a aparecer** no log de cada corrida, como «conhecido».
`--emit-baseline` escreve-a — é o acto de **declarar** a dívida, não de a
esconder.

⚠️ **E o limite que se aprendeu a 2026-11-09: em documento DATADO, a citação é
um snapshot.** O `docs/deep-dive/D4-athena.md` diz *"Medido em: 2026-11-02"* e
cita `athena/src/athena/health.py:44` + `NotImplementedError`. A 2026-11-09
outra sessão implementou o detector, o símbolo saiu do ficheiro, e o C5 acusou
— **correctamente**, porque a citação já não aponta para o que apontava. Mas a
regra do repo é que um documento datado **não se reescreve**: re-apontar a
citação seria reescrever a medicação de 02/11 para parecer certa hoje. ⇒ para
documentos datados, a baseline **é** o mecanismo certo: regista que alguém
olhou e decidiu manter a histórica. O portão não sabe o que é um documento
datado; a baseline sabe, porque é escrita por uma pessoa.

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
import base64
import hashlib
import json
import os
import re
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
GATE_VERSION = "1.1.1"

#: O ficheiro do manifesto, relativo à raiz do repo de produto.
MANIFEST_RELPATH = "contracts/MANIFEST.json"

#: Onde a cópia vive no repo de produto, e o que é copiado do canónico.
#:
#: `local`        — onde a cópia fica no repo de produto
#: `source_path`  — de onde vem no canónico (relativo à raiz do canónico)
VENDORED_FILES: tuple[tuple[str, str], ...] = (
    ("contracts/vendor/CONTRACT.md", "docs/app-foundation/CONTRACT.md"),
    ("contracts/vendor/product.md", "product.md"),
    #: ⚠️ **O PROTOCOLO WS** — o artefacto versionado do `ws.v1` (a D-5 da
    #: ADR-0044). A raiz do schema valida o que um produto **emite**; o
    #: `#/$defs/frame` valida o que um cliente **aceita**. Vai para **os dois**
    #: produtos ⇒ ⇒ uma entrada na lista, dois destinos — e o portao passa a
    #: medir a **forma** (o schema) e o **hash** (a copia) do mesmo ficheiro.
    ("contracts/vendor/ws-protocol.schema.json", "ws-protocol.schema.json"),
)

#: ⚠️ **O CÓDIGO herdado como dependência versionada** — a promessa da
#: [ADR-0040 D-5], que **não tinha instrumento**.
#:
#: A D-5 é explícita sobre **o quê** se herda:
#:
#: > *"Os contratos **C-1..C-6**, o template de ADR, o template de SKILL.md e a
#: > pipeline *use case → REQ → spec → código → gate → prova* **não** são lidos
#: > por URL nem por caminho de outro repo. São **copiados como dependência
#: > versionada**, com a versão declarada, e um gate prova que a cópia não
#: > divergiu."* — e o título da decisão é *"O que se herda é o **método**, não
#: > o código"*.
#:
#: ⇒ ⚠️ **A primeira versão deste gate errou o enunciado**, e o erro só apareceu
#: quando se foi ler a D-5 (2026-11-09): punha na lista o **motor de retrieval**
#: (`athena/retrieval/vaultsearch.py`). O motor é **código de produto** — a
#: D-5 não o herda, e a D-4 manda o substrato não carregar código de produto
#: cloud-native. Pô-lo aqui seria o **contrário** da decisão.
#:
#: ⇒ O que entra é o **método**, medido como o que já é copiado para o produto:
#:
#: | artefacto | canónico | cópia no produto | medido 2026-11-09 |
#: |---|---|---|---|
#: | o portão | `bridge/scripts/contract-drift-check.py` | `tools/contract-drift-check.py` | ❌ divergente (1138 vs 1409 linhas) |
#: | o template de SPEC | `<produto>/docs/specs/TEMPLATE.md` | `docs/specs/TEMPLATE.md` | ✅ idêntico — **fora do manifesto** |
#: | a skill do loop | `hefesto/skills/ralph-loop/*` | `skills/ralph-loop/*` | ✅ idêntico — **fora do manifesto** |
#:
#: ⇒ e o que **não** entra, com a razão:
#:
#: * **o motor de retrieval** — é código de produto (D-5 herda o método);
#: * **o molde `docs/TEMPLATE-stack-map.md`** — tem **8 ligações relativas**
#:   para ficheiros do substrato (`./adr/ADR-0017…`, `./GLOSSARY.md`,
#:   `./DESIGN-SYSTEM.html`) ⇒ copiá-lo sozinho para o produto criaria 8
#:   ligações partidas. Fica como **lacuna declarada**, não como cópia
#:   quebrada.
#:
#: ⇒ **Por produto.** A spec é do seu produto e a skill do loop é do Hefesto ⇒
#: vendorizar a spec da Athena para o Hefesto seria meter um ficheiro alheio no
#: repo. ⇒ a lista é por produto, e o portão do Hefesto mede-se a si próprio e
#: o código que ele próprio herdou.
#:
#: ⚠️ **O portão mede-se a si próprio** — a cópia do portão é ela própria uma
#: dependência versionada. Sem isto, o instrumento que guarda as cópias
#: apodrece sem ninguém medir: foi exactamente o que se mediu (a cópia tinha
#: 1138 linhas contra as 1409 do canónico).
VENDORED_CODE: dict[str, tuple[tuple[str, str], ...]] = {
    "athena": (
        ("tools/contract-drift-check.py", "bridge/scripts/contract-drift-check.py"),
        ("docs/specs/TEMPLATE.md", "athena/docs/specs/TEMPLATE.md"),
    ),
    "hefesto": (
        ("tools/contract-drift-check.py", "bridge/scripts/contract-drift-check.py"),
        ("docs/specs/TEMPLATE.md", "hefesto/docs/specs/TEMPLATE.md"),
        ("skills/ralph-loop/SKILL.md", "hefesto/skills/ralph-loop/SKILL.md"),
        (
            "skills/ralph-loop/references/PROTOCOL.md",
            "hefesto/skills/ralph-loop/references/PROTOCOL.md",
        ),
        (
            "skills/ralph-loop/scripts/pi-mode.sh",
            "hefesto/skills/ralph-loop/scripts/pi-mode.sh",
        ),
    ),
}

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


def fetch_canonical(repo: str, ref: str, path: str, fresh: bool = False) -> bytes:
    """Descarrega o blob do canónico **no ref exacto**.

    Falha fechada: um 404 ou uma rede morta **não** é "sem drift" — é erro.

    ⚠️ **`fresh=True` muda de fonte: o topo do ramo vai pela API.**

    Medido a 2026-11-09, e foi o pior defeito medido neste portão: o
    `raw.githubusercontent.com` **serve uma cópia em cache do ramo**, e o
    cache não é invalidado pelo push. Três leituras da mesma hora, com o
    `main` já em `e2a75e8`:

    | leitura | sha | quem está certo |
    |---|---|---|
    | `raw` + `Authorization: Bearer` | `8db1b1de8c86` | ❌ 3 commits atrasada |
    | `raw` + `Authorization: token` | `43fc055f8662` | ❌ 1 commit atrasada |
    | `raw` **@sha exacto** | `3ee76e2499bb` | ✅ |
    | **`api` `contents?ref=main`** | `3ee76e2499bb` | ✅ |

    ⇒ o nonce na query **não resolve** (o cache ignora a query) e o esquema
    do `Authorization` só muda *quanto* o cache está atrasado. ⇒ o C3 — que
    é o alarme que tem de tocar quando o método muda — podia dizer "sem
    drift" com o canónico já advancementado. **Um alarme mudo é pior do que
    um alarme irritante.**

    ⇒ por isso: o **ref exacto** (um sha) continua pelo `raw` — o conteúdo é
    endereçado pelo próprio sha e nunca envelhece — e o **topo do ramo** vai
    pela **API**, que lê o repositório e não um cache.
    """
    if fresh:
        return _fetch_via_api(repo, ref, path)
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


#: A raiz da API do GitHub — usada para o **topo do ramo**, que o `raw`
#: serve de cache.
API_BASE = "https://api.github.com"


def _fetch_via_api(repo: str, ref: str, path: str) -> bytes:
    """Lê o ficheiro na API do GitHub — o caminho **sem cache**.

    ⚠️ A API devolve o conteúdo em base64 e **só até 1 MiB**; acima disso
    vem `content: ""` e um `download_url`. O portão tem de **falhar fechado**
    nesse caso (um ficheiro grande que não se lê é um alarme que não toca) —
    mas pode-se descer pelo `download_url`, que é o mesmo objecto do `raw`
    (e por isso **com cache**) ⇒ nesse caso o hash é o do **ref exacto**,
    que não envelhece.
    """
    url = f"{API_BASE}/repos/{repo}/contents/{path}?ref={ref}"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": GATE_NAME,
            "Accept": "application/vnd.github+json",
        },
    )
    auth = token()
    if auth:
        request.add_header("Authorization", f"Bearer {auth}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"a API do canónico não respondeu: HTTP {exc.code} para {url} "
            f"(o token de leitura está no limite? repo={repo} ref={ref})"
        ) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"rede indisponível para {url}: {exc.reason}") from exc

    if isinstance(data, dict) and data.get("encoding") == "base64" and data.get("content"):
        return base64.b64decode(data["content"])
    #: ⚠️ **Ficheiro grande (>1 MiB): a API não devolve o conteúdo.** O
    #: `download_url` é o mesmo objecto do `raw` ⇒ **com cache** ⇒ não serve
    #: para um ramo. ⇒ desce pelo **blob** (`git/blobs/{sha}`), que é
    #: endereçado pelo conteúdo e não envelhece.
    blob_sha = data.get("sha") if isinstance(data, dict) else None
    if blob_sha:
        blob_url = f"{API_BASE}/repos/{repo}/git/blobs/{blob_sha}"
        request = urllib.request.Request(
            blob_url,
            headers={
                "User-Agent": GATE_NAME,
                "Accept": "application/vnd.github+json",
            },
        )
        if auth:
            request.add_header("Authorization", f"Bearer {auth}")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
                blob = json.loads(response.read().decode("utf-8"))
            return base64.b64decode(blob.get("content", ""))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"o blob do canónico não respondeu: HTTP {exc.code} para {blob_url}"
            ) from exc
    raise RuntimeError(
        f"a API devolveu o ficheiro sem conteúdo: {path} @ {ref} "
        f"(tipo={type(data).__name__})"
    )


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

    #: ⚠️ **O CÓDIGO entra na MESMA volta** — as mesmas três verificações
    #: (C1 integridade local · C2 proveniência no ref declarado · C3 o canónico
    #: moveu), com o mesmo formato de entrada. A ADR-0040 D-5 prometeu *"um
    #: gate prova que a cópia não divergiu"* ⇒ o gate passa a prová-lo também
    #: para o **código** e não só para os documentos.
    entradas = list(manifest.get("files") or []) + list(manifest.get("code") or [])
    for entry in entradas:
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
                    fetch_canonical(
                        repo_name,
                        source.get("branch", "main"),
                        entry["source_path"],
                        fresh=True,
                    )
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
# C4 · rotas  e  C5 · citações — o drift entre o CONTRATO e o CÓDIGO
# --------------------------------------------------------------------------
#
# O C1/C2/C3 comparam **dois textos**: a cópia e o canónico. Isso deixa de fora
# a divergência que custa mais caro, e que este repo já pagou duas vezes:
#
#   * a **tabela de rotas** do `CONTRACT.md` diz que cada produto serve uma
#     lista de endpoints — e ninguém compara essa lista com o que o código
#     registra. Medido 2026-11-09: o contrato declarava 10 rotas, o Hefesto
#     registrava 6 e a Athena 5, e **coincidiam por sorte de quem leu**;
#   * as **citações `ficheiro:linha`** dos documentos apontam para código que
#     se move. Medido 2026-11-09: o `ADR-0002` citava `config.py:52-53` como
#     `MINIAPP_BASE_ENV` e a linha era `ARTIFACT_DIR_ENV` — **o símbolo errado,
#     com a linha certa**, e o portão de docs (que só mede "a linha não está
#     vazia") passou verde a apontar para outra coisa.
#
# ⇒ estas duas verificações fecham essa metade. São **mecânicas**: não há
# modelo, não há julgamento — há uma tabela, há um registo de rotas, e há um
# símbolo ao lado de cada citação.
#
# ⚠️ **O limite, dito:** o C5 só consegue julgar uma citação quando o documento
# **nomeia o símbolo** ao lado dela (`` `path:linha` (`NOME`) `` ou o inverso).
# Uma citação nua continua a ser responsabilidade do portão de docs, que mede a
# existência da linha. Um portão que finge julgar o que não consegue é pior do
# que um portão que declara o seu alcance.

#: `| \`/rota\` | MÉTODO | Athena | Hefesto | …` — a tabela do `CONTRACT.md`.
_ROUTE_ROW = re.compile(
    r"^\|\s*`(?P<route>/[^`]*)`\s*\|\s*(?P<method>[^|]+?)\s*\|"
    r"\s*(?P<athena>[^|]*?)\s*\|\s*(?P<hefesto>[^|]*?)\s*\|"
)

#: `@app.get("/x")` · `@router.post("/y")` · `@app.websocket("/z")`.
#: ⚠️ O **verbo** é capturado aqui, e não procurado depois com `rfind(".")`:
#: a primeira versão fazia `texto.rfind(".", 0, match.start()+1)` — que procura
#: **antes** do `@` e devolve `-1` quando a linha do decorador é a primeira do
#: ficheiro ⇒ `registered_routes` ficava vazio e o C4 acusava todas as rotas
#: como ausentes. O auto-teste apanhou-o.
_ROUTE_DECORATOR = re.compile(
    r"@\w+\.(?P<verb>get|post|put|delete|patch|head|options|websocket)"
    r"\(\s*[\"'](?P<path>[^\"']+)[\"']"
)

#: `path/para/ficheiro.py:12` ou `:12-20`.
_CITATION = re.compile(
    r"`(?P<path>[A-Za-z0-9_./\\-]+\.(?:py|sh|ps1|js|mjs|ts|tsx|lua|html|json|ya?ml|cmd|bat))"
    r":(?P<start>\d+)(?:-(?P<end>\d+))?`"
)

#: `` `NOME` `` — um símbolo candidato a âncora.
_SYMBOL = re.compile(r"`(?P<sym>[A-Za-z_][A-Za-z0-9_.]{2,})`")


def _looks_like_symbol(token: str) -> bool:
    """Um token parece um **símbolo de código**, ou é prosa?

    ⚠️ **Medido 2026-11-09:** a primeira versão ancorava no backtick mais
    próximo e a varredura do substrato devolveu **229** findings — quase todos
    falsos: `guest`, `workers`, `hefesto`, `edges`, `Turn`, `Authorization`.
    São palavras em prosa dentro de backticks, não símbolos. Um portão com 229
    avisos falsos não é um portão: é ruído que se aprende a ignorar.

    A regra: um **símbolo** tem `_`, é TODO-EM-MAIÚSCULAS, ou é CamelCase com
    maiúscula **interna** (`dp.startPolling`). O que não tem nada disso é prosa.
    """
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{2,}", token):
        return False
    if "_" in token:
        return True
    if token.isupper():
        return True
    return any(caractere.isupper() for caractere in token[1:])


def _symbol_for(line: str, match: re.Match[str]) -> str | None:
    """O símbolo que a citação nomeia **ao lado dela** — ou `None`.

    ⚠️ **Adjacência, não proximidade.** A versão anterior pegava no backtick
    mais próximo na linha, e isso apanha prosa. As duas formas que este repo
    usa são:
      * `` `path:12` (`NOME`) `` — o símbolo **depois**, dentro dos parênteses;
      * `` `NOME` (`path:12`) `` — o símbolo **antes**, e a citação entre
        parênteses.
    Fora destas duas, o C5 **não julga** — e diz que não julgou.
    """
    # ---- forma 1: o símbolo depois, dentro dos parênteses ----------------
    depois = line[match.end() :]
    parentese = re.match(r"\s*\((?P<dentro>[^()]{0,80})\)", depois)
    if parentese is not None:
        for achado in _SYMBOL.finditer(parentese.group("dentro")):
            candidato = achado.group("sym")
            if _looks_like_symbol(candidato):
                return candidato

    # ---- forma 2: o símbolo antes, com a citação entre parênteses --------
    antes = line[: match.start()].rstrip()
    if antes.endswith("("):
        anterior = antes[:-1].rstrip()
        achado = re.search(r"`(?P<sym>[A-Za-z_][A-Za-z0-9_]{2,})`$", anterior)
        if achado is not None and _looks_like_symbol(achado.group("sym")):
            return achado.group("sym")
    return None

#: As marcas da tabela, e o que cada uma promete sobre o **código**.
_MARK_YES = "\u2705"   # ✅ implementada
_MARK_NO = "\u274c"    # ❌ não existe neste produto, por desenho
_MARK_GAP = "\u26d4"   # ⛔ não implementada (lacuna declarada)

#: Um símbolo que aparece mais do que isto no ficheiro não é âncora: é palavra.
_MAX_SYMBOL_HITS = 60


def parse_routes_table(contract_text: str) -> list[dict[str, Any]]:
    """As rotas que o `CONTRACT.md` declara, com a marca de cada produto.

    A tabela é a **fonte**: `| Rota | Método | Athena | Hefesto | … |`. Uma
    linha sem marca conhecida é ignorada (o cabeçalho, o separador).
    """
    routes: list[dict[str, Any]] = []
    for line in contract_text.splitlines():
        achado = _ROUTE_ROW.match(line)
        if achado is None:
            continue
        method_raw = achado.group("method").strip()
        #: `GET (SSE)` e `WS (upgrade)` — a primeira palavra é o método.
        method = method_raw.split()[0].upper() if method_raw else ""
        if not method:
            continue
        routes.append(
            {
                "route": achado.group("route").strip(),
                "method": method,
                "athena": achado.group("athena").strip(),
                "hefesto": achado.group("hefesto").strip(),
            }
        )
    return routes


def registered_routes(source_root: Path) -> set[tuple[str, str]]:
    """As rotas que o código **regista** — `{(MÉTODO, /rota)}`.

    Lê os decoradores do FastAPI. `websocket` conta como `WS`, que é como a
    tabela do contrato o escreve.
    """
    rotas: set[tuple[str, str]] = set()
    if not source_root.exists():
        return rotas
    for path in sorted(source_root.rglob("*.py")):
        try:
            texto = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in _ROUTE_DECORATOR.finditer(texto):
            verbo = match.group("verb").lower()
            metodo = "WS" if verbo == "websocket" else verbo.upper()
            rotas.add((metodo, match.group("path")))
    return rotas


def check_routes(
    contract_path: Path, repo_root: Path, product: str, source_root: Path
) -> list[dict[str, Any]]:
    """C4 — a tabela do contrato contra o que o código registra.

    Três defeitos, e não um: **falta** (o contrato promete e o código não tem),
    **não declarada** (o código serve e o contrato não sabe) e **velha** (o
    contrato diz «não implementada» e ela está lá). Cada um pede uma acção
    diferente, e por isso cada um tem o seu código.
    """
    findings: list[dict[str, Any]] = []
    if not contract_path.exists():
        return [
            {
                "code": "C4-NO-CONTRACT",
                "file": str(contract_path),
                "expected": None,
                "actual": None,
                "message": f"o contrato não está em {contract_path} — não há tabela de rotas para medir",
            }
        ]

    declaradas = parse_routes_table(contract_path.read_text(encoding="utf-8", errors="replace"))
    if not declaradas:
        return [
            {
                "code": "C4-NO-TABLE",
                "file": str(contract_path),
                "expected": None,
                "actual": None,
                "message": (
                    "o contrato não tem tabela de rotas legível "
                    "(esperava `| Rota | Método | Athena | Hefesto |`)"
                ),
            }
        ]

    no_codigo = registered_routes(source_root)
    por_metodo = {metodo for metodo, _ in no_codigo}
    _ = por_metodo  # documenta a intenção; o par (método, rota) é a chave

    vistas: set[tuple[str, str]] = set()
    for entrada in declaradas:
        rota = entrada["route"]
        metodo = entrada["method"]
        marca = entrada[product]
        par = (metodo, rota)
        vistas.add(par)
        presente = par in no_codigo

        quer = _MARK_YES in marca
        proibida = _MARK_NO in marca
        lacuna = _MARK_GAP in marca

        if quer and not presente:
            findings.append(
                {
                    "code": "C4-ROUTE-MISSING",
                    "file": f"{contract_path.name}:{rota}",
                    "expected": f"{metodo} {rota}",
                    "actual": None,
                    "message": (
                        f"o contrato diz que o {product} serve `{metodo} {rota}` "
                        f"e o código não a regista (procurei um decorador FastAPI em "
                        f"{source_root})"
                    ),
                }
            )
        elif (proibida or lacuna) and presente:
            code = "C4-ROUTE-STALE" if lacuna else "C4-ROUTE-UNDECLARED"
            motivo = (
                "o contrato marca ⛔ (não implementada) e ela existe no código "
                "⇒ o contrato está velho: promova a marca e diga desde quando"
                if lacuna
                else "o contrato diz ❌ (este produto não a tem) e o código serve-a"
            )
            findings.append(
                {
                    "code": code,
                    "file": f"{contract_path.name}:{rota}",
                    "expected": f"ausente ({'⛔' if lacuna else '❌'})",
                    "actual": f"{metodo} {rota}",
                    "message": f"`{metodo} {rota}` — {motivo}",
                }
            )

    for metodo, rota in sorted(no_codigo - vistas):
        findings.append(
            {
                "code": "C4-ROUTE-UMDECLARED",
                "file": f"codigo:{rota}",
                "expected": None,
                "actual": f"{metodo} {rota}",
                "message": (
                    f"o código serve `{metodo} {rota}` e a tabela do contrato não a "
                    f"tem ⇒ uma rota que o contrato não declara é uma rota que "
                    f"ninguém sabe que existe"
                ),
            }
        )
    return findings


def check_citations(md_path: Path, repo_root: Path) -> list[dict[str, Any]]:
    """C5 — a citação aponta para o **símbolo**, ou só para a linha?

    Um `ficheiro:linha` que perdeu o símbolo por baixo é o pior tipo de
    referência: está bem formada, aponta para uma linha que existe e que diz
    outra coisa. Só se detecta se o documento **nomear** o símbolo.
    """
    findings: list[dict[str, Any]] = []
    try:
        texto = md_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return findings

    for numero, linha in enumerate(texto.splitlines(), start=1):
        for match in _CITATION.finditer(linha):
            rel = match.group("path")
            simbolo = _symbol_for(linha, match)
            if simbolo is None:
                continue  # citação nua: o portão de docs é que manda

            alvo = repo_root / rel
            if not alvo.exists():
                continue  # a existência é do portão de docs, não deste

            try:
                linhas = alvo.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue

            start = int(match.group("start"))
            end = int(match.group("end") or start)
            if start > len(linhas):
                continue  # linha fora do ficheiro: também é do portão de docs

            janela = linhas[max(0, start - 1) : min(len(linhas), end)]
            if any(simbolo in alvo_linha for alvo_linha in janela):
                continue  # a citação está certa

            ocorrencias = [i + 1 for i, alvo_linha in enumerate(linhas) if simbolo in alvo_linha]
            if not ocorrencias:
                findings.append(
                    {
                        "code": "C5-CITATION-SYMBOL",
                        "file": f"{md_path.name}:{numero}",
                        "symbol": simbolo,
                        "expected": simbolo,
                        "actual": None,
                        "message": (
                            f"`{rel}:{start}` cita o símbolo `{simbolo}`, que não existe "
                            f"em {rel} ⇒ o símbolo foi renomeado ou removido"
                        ),
                    }
                )
            elif len(ocorrencias) > _MAX_SYMBOL_HITS:
                continue  # comum demais para ancorar: medir seria ruído
            else:
                perto = min(ocorrencias, key=lambda n: abs(n - start))
                findings.append(
                    {
                        "code": "C5-CITATION-MOVED",
                        "file": f"{md_path.name}:{numero}",
                        "symbol": simbolo,
                        "expected": f"{rel}:{start}",
                        "actual": f"{rel}:{perto}",
                        "message": (
                            f"`{rel}:{start}` não tem `{simbolo}` — ele está em "
                            f"`{rel}:{perto}` ⇒ a linha envelheceu, o símbolo não"
                        ),
                    }
                )
    return findings



# --------------------------------------------------------------------------
# o orquestrador do drift de código, com baseline
# --------------------------------------------------------------------------


def _finding_key(finding: dict[str, Any]) -> str:
    """A chave estável de um finding — é o que a baseline aceita.

    ⚠️ **A chave não pode conter nada que se mova.** A primeira versão era
    `code|expected|actual`, e o `actual` de um `C5-CITATION-MOVED` é a linha
    onde o símbolo está **hoje** ⇒ cada vez que alguém insere uma linha no
    ficheiro citado, o *mesmo* drift ganha uma chave **nova** e a baseline
    deixa de o reconhecer. Medido 2026-11-09: dois achados que estavam
    aceites voltaram como "novos" só porque a árvore de trabalho tinha 32
    ficheiros por commitar e as linhas tinham andado.

    ⇒ a identidade é a **citação** (`path:start`) e o **símbolo**; o destino
    (`actual`) é o diagnóstico, não a identidade.
    ⇒ e a linha do documento (`md:12`) também não entra: ela muda com qualquer
    parágrafo escrito acima.
    """
    simbolo = finding.get("symbol")
    if simbolo:
        return f"{finding['code']}|{finding.get('expected')}|{simbolo}"
    return f"{finding['code']}|{finding.get('expected')}|{finding.get('actual')}"


def load_baseline(path: Path | None) -> set[str]:
    """A lista de findings **conhecidos e aceites**, por chave.

    ⚠️ **Porque isto existe.** A regra do repo é *"o baseline honesto é «nenhum
    erro novo», não «zero»"*: um portão que exige zero no dia em que nasce
    obriga a desligá-lo no dia seguinte. A baseline é **declarada, em JSON,
    versionada** — e um finding que sai da baseline (porque foi corrigido)
    **não** faz mal: só os novos reprovam.
    """
    if path is None or not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    aceites = data.get("accepted") or []
    return {str(item) for item in aceites}


def _check_com_baseline(
    manifest_path: Path,
    repo_root: Path,
    canonical_root: Path | None,
    offline: bool,
    check_latest: bool,
    baseline_path: Path | None,
) -> tuple[int, list[dict[str, Any]], list[dict[str, Any]]]:
    """Corre o portão e separa o que é **novo** do que está **declarado**.

    Devolve `(rc, novos, conhecidos)`. `rc` é 1 **só** se houver findings
    novos — os conhecidos são impressos e **não** reprovam, porque um baseline
    que esconde não é um baseline: é uma promessa de que alguém já olhou.
    """
    _rc, findings = check(
        manifest_path,
        repo_root,
        canonical_root,
        offline=offline,
        check_latest=check_latest,
    )
    aceites = load_baseline(baseline_path)
    novos = [f for f in findings if _finding_key(f) not in aceites]
    conhecidos = [f for f in findings if _finding_key(f) in aceites]
    return (1 if novos else 0), novos, conhecidos


def _emit_baseline(destino: Path, findings: list[dict[str, Any]], product: str | None) -> None:
    """Escreve a baseline com o que este portão encontra **agora**.

    ⚠️ **Funde; não substitui.** A baseline é a **declaração acumulada** do
    que foi olhado e aceite: declarar o drift de hoje não pode apagar a
    declaração de ontem — e um ficheiro que se reescreve a cada corrida
    perde a história, que é a parte útil (o `AGENTS.md` diz o mesmo do
    `CORRECTION-LOG`: *a sequência de crenças erradas é a parte útil*).
    """
    destino.parent.mkdir(parents=True, exist_ok=True)
    ja_declarados: set[str] = set()
    if destino.exists():
        try:
            ja_declarados = load_baseline(destino)
        except (OSError, ValueError, json.JSONDecodeError):
            ja_declarados = set()
    chaves = sorted(ja_declarados | {_finding_key(f) for f in findings})
    destino.write_text(
        json.dumps(
            {
                "schema": 1,
                "gate": f"{GATE_NAME} {GATE_VERSION}",
                "product": product,
                "note": (
                    "os findings de drift aceites na data em que este ficheiro foi "
                    "gerado; o portão reprova só os NOVOS. As chaves de ficheiro "
                    "levam os dois hashes ⇒ mudar a cópia OU o canónico cria uma "
                    "chave nova ⇒ a declaração tem de ser refeita."
                ),
                "accepted": chaves,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def check_code(
    contract_path: Path,
    repo_root: Path,
    product: str,
    source_root: Path,
    doc_paths: list[Path],
    baseline_path: Path | None = None,
) -> tuple[int, list[dict[str, Any]], list[dict[str, Any]]]:
    """Corre o C4 e o C5. Devolve `(rc, novos, conhecidos)`.

    `novos` reprovam; `conhecidos` são impressos e **não** reprovam — mas
    aparecem, porque um baseline que esconde não é um baseline: é uma promessa
    de que alguém já olhou.
    """
    findings = check_routes(contract_path, repo_root, product, source_root)
    for doc in doc_paths:
        findings.extend(check_citations(doc, repo_root))

    baseline = load_baseline(baseline_path)
    novos = [f for f in findings if _finding_key(f) not in baseline]
    conhecidos = [f for f in findings if _finding_key(f) in baseline]
    return (1 if novos else 0), novos, conhecidos


# --------------------------------------------------------------------------
# o re-vendor
# --------------------------------------------------------------------------


def vendor(
    canonical_root: Path, target: Path, source_ref: str, repo_name: str, product: str | None = None
) -> int:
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

    #: ⚠️ **O CÓDIGO entra com a mesma forma** — e com a **mesma máquina** de
    #: verificação. A ADR-0040 D-5 diz que o código herdado é *"copiado como
    #: dependência versionada, com a versão declarada"* ⇒ a versão declarada é
    #: o sha256, e o gate que a verifica é o mesmo que verifica o contrato.
    code_entries: list[dict[str, Any]] = []
    for local_rel, source_rel in VENDORED_CODE.get(product or "", ()):
        src = canonical_root / source_rel
        if not src.exists():
            print(f"[vendor] ⛔ o canónico não tem {source_rel}", file=sys.stderr)
            return 2
        dest = target / local_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        data = src.read_bytes()
        code_entries.append(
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
        "code": code_entries,
    }
    manifest_path = target / MANIFEST_RELPATH
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    print(
        f"[vendor] ✅ {len(entries)} documentos · {len(code_entries)} ficheiros de CÓDIGO "
        f"· manifesto em {MANIFEST_RELPATH}"
    )
    for entry in entries:
        print(f"  · {entry['local']:<38} {entry['sha256'][:12]}…  ← {entry['source_path']}")
    for entry in code_entries:
        print(
            f"  · {entry['local']:<38} {entry['sha256'][:12]}…  ← {entry['source_path']}"
            f"   (código herdado, D-5)"
        )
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
        #: ⚠️ **O canónico de mentira tem de ter TUDO o que o `--vendor` exige.**
        #: A lista dos documentos cresceu (o schema do protocolo WS entrou em
        #: 2026-11-09) ⇒ um canónico de mentira incompleto faz o `--vendor`
        #: falhar por falta de ficheiro, e o auto-teste mede o *erro do teste*,
        #: não o portão. Foi o que aconteceu: o commit `0279375` deixou o
        #: auto-teste vermelho sem oauto-teste dar conta.
        (canonical / "ws-protocol.schema.json").write_text(
            '{"$schema":"x"}\n', encoding="utf-8"
        )
        #: ⚠️ O canónico de mentira tem de ter **todo** o que o `--vendor` exige
        #: — o gate de método (D-5) vendoriza o portão e o template de SPEC ⇒
        #: um canónico de mentira incompleto faz o `--vendor` falhar por falta
        #: de ficheiro e o auto-teste mede o *erro do teste*, não o portão.
        (canonical / "bridge" / "scripts").mkdir(parents=True)
        (canonical / "bridge" / "scripts" / "contract-drift-check.py").write_text(
            "PORTÃO ORIGINAL\n", encoding="utf-8"
        )
        (canonical / "athena" / "docs" / "specs").mkdir(parents=True)
        (canonical / "athena" / "docs" / "specs" / "TEMPLATE.md").write_text(
            "TEMPLATE ORIGINAL\n", encoding="utf-8"
        )

        # 1. re-vendar
        rc = vendor(canonical, product, "deadbeef" * 5, "org/canonico", product="athena")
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

    failures.extend(_self_test_code())
    return _report(failures)


def _self_test_code() -> list[str]:
    """Prova o C4 e o C5 contra os casos que eles vão encontrar.

    ⚠️ Cada caso é um **defeito medido** neste repo, não um caso inventado:
    a rota que o contrato promete e o código não tem, a rota que o código serve
    e o contrato ignora, a citação cujo símbolo mudou de linha, e a citação
    cujo símbolo foi renomeado. E o caso limpo tem de passar — um portão que
    falha sempre também está partido.
    """
    failures: list[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        (raiz / "src").mkdir()
        contrato = raiz / "CONTRACT.md"

        contrato.write_text(
            "| Rota | Método | Athena | Hefesto | Para que serve |\n"
            "|---|---|---|---|---|\n"
            "| `/health` | GET | ✅ | ✅ | vivo |\n"
            "| `/v1/ask` | POST | ✅ | ❌ | a pergunta |\n"
            "| `/v1/ghost` | GET | ❌ | ❌ | não existe |\n"
            "| `/v1/ws` | WS | ⛔ | ⛔ | lacuna |\n",
            encoding="utf-8",
        )
        (raiz / "src" / "service.py").write_text(
            'app = None\n\n\n@app.get("/health")\ndef health():\n    ...\n\n\n'
            '@app.get("/v1/ghost")\ndef ghost():\n    ...\n',
            encoding="utf-8",
        )

        achados = check_routes(contrato, raiz, "athena", raiz / "src")
        codigos = {f["code"] for f in achados}
        if "C4-ROUTE-MISSING" not in codigos:
            failures.append("C4 não apanhou a rota declarada ✅ e ausente do código")
        if "C4-ROUTE-UNDECLARED" not in codigos:
            failures.append("C4 não apanhou a rota que o contrato nega e o código serve")
        if [f for f in achados if "v1/ws" in f["file"]]:
            failures.append("C4 acusou uma rota ⛔ que está de facto ausente")

        (raiz / "src" / "ws.py").write_text(
            '@app.websocket("/v1/ws")\ndef ws():\n    ...\n', encoding="utf-8"
        )
        codigos_ws = {f["code"] for f in check_routes(contrato, raiz, "hefesto", raiz / "src")}
        if "C4-ROUTE-STALE" not in codigos_ws:
            failures.append("C4 não apanhou a rota ⛔ que passou a existir")

        alvo = raiz / "mod.py"
        alvo.write_text(
            "linha1\nlinha2\nRATE_PER_HOUR = 30\nlinha4\nlinha5\nlinha6\n",
            encoding="utf-8",
        )
        doc = raiz / "NOTA.md"
        doc.write_text(
            # certa, forma "símbolo antes": `SYM` (`path:linha`)
            "`RATE_PER_HOUR` (`mod.py:3`) é o default.\n"
            # certa, forma "símbolo depois": `path:linha` (`SYM`)
            "O default está em `mod.py:3` (`RATE_PER_HOUR`).\n"
            # moved: o símbolo existe, mas na linha 3, não na 5
            "`RATE_PER_HOUR` (`mod.py:5`) — a linha envelheceu.\n"
            # symbol: o símbolo não existe no ficheiro
            "`SUMO_DESAPARECIDO` (`mod.py:3`) — renomeado.\n"
            # nua: sem símbolo adjacente, o C5 não julga
            "Ver `mod.py:5` para o resto.\n",
            encoding="utf-8",
        )
        cit = check_citations(doc, raiz)
        codigos_cit = [f["code"] for f in cit]
        if "C5-CITATION-MOVED" not in codigos_cit:
            failures.append("C5 não apanhou a citação cujo símbolo mudou de linha")
        if "C5-CITATION-SYMBOL" not in codigos_cit:
            failures.append("C5 não apanhou a citação de um símbolo inexistente")
        if len(cit) != 2:
            failures.append(
                f"C5 deu {len(cit)} finding(s) em vez de 2 — a citação certa ou a nua "
                f"foram acusadas (falso positivo)"
            )

        base = raiz / "baseline.json"
        base.write_text(
            json.dumps({"accepted": [_finding_key(f) for f in cit]}, ensure_ascii=False),
            encoding="utf-8",
        )
        _rc, novos, conhecidos = check_code(
            contrato, raiz, "athena", raiz / "src", [doc], base
        )
        if [f for f in novos if f["code"].startswith("C5")]:
            failures.append("a baseline não absorveu os findings de citação aceites")
        if len(conhecidos) < 2:
            failures.append("a baseline não reportou os conhecidos (escondê-los é o defeito)")

        base.write_text(json.dumps({"accepted": []}), encoding="utf-8")
        rc2, novos2, _ = check_code(contrato, raiz, "athena", raiz / "src", [doc], base)
        if rc2 != 1 or not novos2:
            failures.append("sem baseline, o portão não reprovou o drift de código")

        # ────────────────────────────────────────────────────────────────────
        # O MÉTODO herdado: a cópia do template, e o portão a medir-se a si próprio
        # ────────────────────────────────────────────────────────────────────
        # ⚠️ **Este é o caso que o portão tinha de apanhar e não apanhava.**
        # Medido a 2026-11-09: o manifesto vendorizava só os dois documentos ⇒
        # o template de SPEC, a skill do loop e o **próprio portão** eram cópias
        # soltas. E o portão já divergia (cópia 1138 linhas, canónico 1409). O
        # instrumento que guardava as cópias estava a apodrecer sem ninguém
        # medir.
        canonico = raiz / "canonico"
        (canonico / "docs" / "app-foundation").mkdir(parents=True)
        (canonico / "docs" / "app-foundation" / "CONTRACT.md").write_text(
            "# contrato\nlinha 2\n", encoding="utf-8"
        )
        (canonico / "product.md").write_text("# producto\n", encoding="utf-8")
        (canonico / "ws-protocol.schema.json").write_text(
            '{"$schema":"x"}\n', encoding="utf-8"
        )
        (canonico / "bridge" / "scripts").mkdir(parents=True)
        (canonico / "bridge" / "scripts" / "contract-drift-check.py").write_text(
            "PORTÃO ORIGINAL\n", encoding="utf-8"
        )
        (canonico / "athena" / "docs" / "specs").mkdir(parents=True)
        (canonico / "athena" / "docs" / "specs" / "TEMPLATE.md").write_text(
            "TEMPLATE ORIGINAL\n", encoding="utf-8"
        )

        produto = raiz / "produto"
        rc_v = vendor(canonico, produto, "ref123", "org/canonico", product="athena")
        if rc_v != 0:
            failures.append("o --vendor falhou com o canónico completo")
        else:
            manifesto = produto / MANIFEST_RELPATH
            dados = json.loads(manifesto.read_text(encoding="utf-8"))
            if not dados.get("code"):
                failures.append("o manifesto não declara o MÉTODO herdado")
            if not (produto / "tools" / "contract-drift-check.py").exists():
                failures.append("o --vendor não copiou o portão para o produto")
            if not (produto / "docs" / "specs" / "TEMPLATE.md").exists():
                failures.append("o --vendor não copiou o template de SPEC para o produto")

            #: o portão tem de **medir o método**: alterar a cópia ⇒ C1
            (produto / "docs" / "specs" / "TEMPLATE.md").write_text(
                "TEMPLATE EDITADO\n", encoding="utf-8"
            )
            rc_c, achados_c = check(
                manifesto, produto, canonico, offline=False, check_latest=False
            )
            codigos_c = {f["code"] for f in achados_c}
            if "C1-EDITED" not in codigos_c:
                failures.append(
                    "o portão NÃO apanhou o template alterado — a cópia do método "
                    "não é vigiada (o caso que o D-5 promete vigiar)"
                )
            if not [f for f in achados_c if "TEMPLATE.md" in f["file"]]:
                failures.append("o portão acusou o template no ficheiro errado")

            #: a baseline **absorve** o estado declarado — e o que muda depois
            #: **reprova** (é a regra do repo: «nenhum erro novo», não «zero»)
            base_c = raiz / "baseline-copias.json"
            _emit_baseline(base_c, achados_c, None)
            rc_b, novos_b, conhecidos_b = _check_com_baseline(
                manifesto, produto, canonico, False, False, base_c
            )
            if rc_b != 0 or novos_b:
                failures.append("a baseline não absorveu o drift declarado das cópias")
            if not conhecidos_b:
                failures.append(
                    "a baseline das cópias não reportou os conhecidos (escondê-los "
                    "é o defeito)"
                )
            (produto / "docs" / "specs" / "TEMPLATE.md").write_text(
                "TEMPLATE EDITADO OUTRA VEZ\n", encoding="utf-8"
            )
            rc_d, novos_d, _ = _check_com_baseline(
                manifesto, produto, canonico, False, False, base_c
            )
            if rc_d != 1 or not novos_d:
                failures.append(
                    "depois de a cópia mudar, o portão NÃO reprovou — a baseline "
                    "virou um esconderijo em vez de uma declaração"
                )

    return failures


def _resolve_under(root: Path, value: str | Path) -> Path:
    """Resolve um caminho **relativo ao `--repo-root`**, nunca ao CWD.

    ⚠️ **Medido a 2026-11-09:** o `--source` era resolvido com
    `Path(args.source).resolve()` ⇒ contra o **directório de trabalho**, e não
    contra o `--repo-root`. Na CI funciona (o CWD *é* a raiz do repo), mas
    called from elsewhere the gate looked at the wrong tree and reported
    **five routes missing** that the product serves — a false red produced by
    the place the command was typed from, not by the code.

    ⇒ a rule of this repo: *"a gate that changes its verdict between a Windows
    contentor and a Linux one is not a gate — it's an alarm sensitive to the
    clock"*. The same applies to the directory the command was typed in: a
    portao que muda de veredicto conforme o sítio de onde se chama não é um
    portão.
    """
    path = Path(value)
    if not path.is_absolute():
        path = root / path
    return path.resolve()


def _run_code(args: argparse.Namespace) -> int:
    """O modo `--code`: o contrato contra o código, com baseline opcional."""
    if args.product is None:
        print("[code] ⛔ --code exige --product hefesto|athena", file=sys.stderr)
        print("        (a tabela de rotas tem uma coluna por produto)", file=sys.stderr)
        return 2

    repo_root = Path(args.repo_root).resolve()
    contract_path = Path(args.manifest)
    if not contract_path.is_absolute():
        contract_path = repo_root / contract_path
    #: No modo `--code` o "manifesto" que interessa é o **contrato vendorizado**;
    #: se o que foi passado é um `MANIFEST.json`, o contrato é o que ele lista.
    if contract_path.name == "MANIFEST.json" and contract_path.exists():
        try:
            data = json.loads(contract_path.read_text(encoding="utf-8"))
            for entry in data.get("files", []):
                if entry.get("local", "").endswith("CONTRACT.md"):
                    contract_path = repo_root / entry["local"]
                    break
        except (OSError, json.JSONDecodeError):
            pass

    source_root = _resolve_under(repo_root, args.source) if args.source else (
        repo_root / "src" / args.product
    )
    if args.docs:
        pedidos = [_resolve_under(repo_root, d) for d in args.docs]
    else:
        pedidos = [repo_root / "docs"] if (repo_root / "docs").is_dir() else [repo_root]
    #: ⚠️ **Um directório expande-se em `.md`.** A primeira versão passava o
    #: directório direto ao `read_text()`, que falhava com `OSError` — e o
    #: `except OSError: continue` de `check_citations` **engolia-o** ⇒ o portão
    #: dizia «✅ sem drift · 1 doc varrido» sem ter lido um único documento. Um
    #: instrumento calado não é um instrumento verde.
    doc_paths: list[Path] = []
    for pedido in pedidos:
        if pedido.is_dir():
            doc_paths.extend(sorted(pedido.rglob("*.md")))
        elif pedido.suffix.lower() == ".md":
            doc_paths.append(pedido)
    baseline_path = Path(args.baseline) if args.baseline else None
    if baseline_path is not None and not baseline_path.is_absolute():
        baseline_path = repo_root / baseline_path

    if args.emit_baseline:
        #: ⚠️ Emitir a baseline é o acto de **declarar** a dívida, não de a
        #: esconder: o JSON fica versionado, e o que ele aceita aparece no log
        #: de cada corrida como «conhecido». Um finding que sai da baseline
        #: porque foi corrigido não faz mal — só os novos reprovam.
        todos = check_routes(contract_path, repo_root, args.product, source_root)
        for doc in doc_paths:
            todos.extend(check_citations(doc, repo_root))
        destino = Path(args.emit_baseline)
        if not destino.is_absolute():
            destino = repo_root / destino
        _emit_baseline(destino, todos, args.product)
        print(f"[code] 📝 baseline escrita: {destino} · {len(todos)} finding(s) aceite(s)")
        return 0

    try:
        rc, novos, conhecidos = check_code(
            contract_path, repo_root, args.product, source_root, doc_paths, baseline_path
        )
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"[code] ⛔ {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(
            json.dumps(
                {
                    "ok": rc == 0,
                    "rc": rc,
                    "product": args.product,
                    "contract": str(contract_path),
                    "source": str(source_root),
                    "docs": len(doc_paths),
                    "new": novos,
                    "known": conhecidos,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return rc

    if conhecidos:
        print(f"[code] ℹ️  {len(conhecidos)} finding(s) conhecido(s) (baseline) — não reprovam:")
        for finding in conhecidos:
            print(f"  · [{finding['code']}] {finding['message']}")

    if rc == 0:
        print(
            f"[code] ✅ sem drift novo · {args.product} · contrato "
            f"{contract_path.name} · {len(doc_paths)} doc(s) varridos"
        )
        return 0

    print(f"[code] ❌ DRIFT DE CÓDIGO — {len(novos)} problema(s) novo(s):")
    for finding in novos:
        print(f"  · [{finding['code']}] {finding['message']}")
    return 1


def _report(failures: list[str]) -> int:
    if failures:
        print("[self-test] ❌ FALHOU")
        for failure in failures:
            print(f"  · {failure}")
        return 1
    print(
        "[self-test] ✅ o portão reprova a cópia alterada, a cópia velha e o canónico "
        "movido · a rota que falta, a que sobra e a ⛔ que existe · a citação cujo "
        "símbolo mudou de linha e a que perdeu o símbolo · e a baseline absorve "
        "sem esconder"
    )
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
        "--code",
        action="store_true",
        help=(
            "o drift entre o CONTRATO e o CÓDIGO: as rotas da tabela contra os "
            "decoradores (C4) e o símbolo de cada citação contra a linha citada (C5)"
        ),
    )
    parser.add_argument(
        "--product",
        choices=("hefesto", "athena"),
        default=None,
        help="qual coluna da tabela de rotas ler (com --code)",
    )
    parser.add_argument(
        "--source",
        default=None,
        help="a raiz do código do produto (com --code; default: src/<product>)",
    )
    parser.add_argument(
        "--docs",
        nargs="*",
        default=None,
        help="os .md a varrer para citações (com --code; default: os versionados)",
    )
    parser.add_argument(
        "--baseline",
        default=None,
        help=(
            "JSON com os findings aceites — só os NOVOS reprovam. Vale para o "
            "caminho das cópias (documentos **e** código) e para o `--code`"
        ),
    )
    parser.add_argument(
        "--emit-baseline",
        default=None,
        help=(
            "escreve o JSON da baseline com TUDO o que este portão encontra hoje "
            "— é o acto de declarar a dívida, não o de a esconder. Funde com o "
            "que já lá está: uma declaração nunca apaga outra"
        ),
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="provar que o portão reprova o que tem de reprovar",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        return self_test()

    if args.code:
        return _run_code(args)

    if args.vendor:
        canonical_root = Path(args.canonical_root) if args.canonical_root else Path.cwd()
        return vendor(
            Path(canonical_root),
            Path(args.target),
            args.source_ref,
            args.source_repo,
            args.product,
        )

    repo_root = Path(args.repo_root).resolve()
    manifest_path = Path(args.manifest)
    if not manifest_path.is_absolute():
        manifest_path = repo_root / manifest_path

    canonical_root = Path(args.canonical_root).resolve() if args.canonical_root else None
    if args.emit_baseline:
        #: A **declaração** das cópias: o que este portão encontra hoje nas
        #: entradas (documentos **e** código) fica aceite, e o que mudar depois
        #: reprova. Sem isto, o portão das cópias seria o único do repo que
        #: exige zero — e um portão que exige zero no dia em que nasce
        #: obriga a desligá-lo no dia seguinte.
        try:
            _rc, achados = check(
                manifest_path,
                repo_root,
                canonical_root,
                offline=args.offline,
                check_latest=args.check_latest,
            )
        except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
            print(f"[drift] ⛔ {exc}", file=sys.stderr)
            return 2
        destino = Path(args.emit_baseline)
        if not destino.is_absolute():
            destino = repo_root / destino
        _emit_baseline(destino, achados, None)
        print(f"[drift] 📝 baseline escrita: {destino} · {len(achados)} finding(s) aceite(s)")
        return 0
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

    #: ⚠️ **A baseline também vale para o caminho principal.** Sem ela, o portão
    #: que guarda as **cópias** seria o único do repo que exige **zero** — e um
    #: portão que exige zero no dia em que nasce obriga a desligá-lo no dia
    #: seguinte (a regra do repo: *"o baseline honesto é «nenhum erro novo», não
    #: «zero»"*).
    #:
    #: ⚠️ **E o que a baseline absorve aqui tem de ser o ESTADO, não o
    #: ficheiro.** A chave de um finding de ficheiro é `código|esperado|actual`
    #: ⇒ os dois hashes entram ⇒ quando o motor é re-vendored (ou o canónico
    #: mexe), a chave **muda** ⇒ o finding sai da baseline ⇒ **reprova**. ⇒
    #: a baseline não esconde a dívida: só a declara **enquanto ela não muda**.
    baseline_path = Path(args.baseline) if args.baseline else None
    if baseline_path is not None and not baseline_path.is_absolute():
        baseline_path = repo_root / baseline_path
    rc, novos, conhecidos = _check_com_baseline(
        manifest_path, repo_root, canonical_root, args.offline, args.check_latest, baseline_path
    )

    if args.json:
        print(
            json.dumps(
                {
                    "ok": rc == 0,
                    "rc": rc,
                    "manifest": str(manifest_path),
                    "findings": novos,
                    "known": conhecidos,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return rc

    if rc == 0:
        scope = "offline" if args.offline else ("local" if canonical_root else "remoto")
        print(f"[drift] ✅ sem drift ({scope}) · {manifest_path}")
        for finding in conhecidos:
            print(f"  · [aceito] [{finding['code']}] {finding['message']}")
        return 0

    print(f"[drift] ❌ DRIFT — {len(novos)} problema(s) novo(s):")
    for finding in novos:
        print(f"  · [{finding['code']}] {finding['message']}")
    if conhecidos:
        print(f"  ({len(conhecidos)} conhecido(s) e aceite(s) — declarados na baseline)")
        for finding in conhecidos:
            print(f"  · [aceito] [{finding['code']}] {finding['message']}")
    return 1

if __name__ == "__main__":
    raise SystemExit(main())
