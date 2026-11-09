#!/usr/bin/env python3
"""O portão do **braço denso** — porque `degraded: ["dense"]` é um rótulo, e um
rótulo não se mede.

⚠️ **O problema que este portão resolve.** O `Turn` da Athena devolve
`degraded: ["dense"]` em **todos** os turnos, e ninguém sabe se isso é o
provider que falta, a dimensão que não bate, a extensão que não carrega ou o
índice que está **vazio**. São quatro causas com o **mesmo** sintoma, e o
produto não distingue uma da outra. ⇒ ⇒ *um produto que degrada tem de dizer
porquê — senão a degradação é indistinguível de um resultado.*

**Medido na caixa em 2026-11-09** (contentor `athena-api-1`, imagem
`sha-640bcd718af9`):

| fato | medido |
|---|---|
| a extensão `vec0` carrega? | ✅ **sim** (`vec_version()` ⇒ `v0.1.9`) |
| o motor implantado diz `EMBED_DIM` | **1536** (`embo-01`) |
| o DDL do índice implantado | `vec_chunk … embedding FLOAT[1536]` ⇒ **bate com o motor** |
| chunks no índice | **13.109** |
| **vectores** no índice | **0** ⇒ ⛔ **o braço denso não tem nada para procurar** |

⚠️ **Duas correções a afirmações anteriores** (medidas, e a segunda é a que
importa):

1. *"o índice na VPS tem `FLOAT[1024]` e o motor tem 1536 ⇒ a dimensão não
   bata"* — **FALSO**. Na caixa o índice é `FLOAT[1536]` e o motor é 1536:
   **batem**. O `FLOAT[1024]` é o índice **do substrato** (o `bge-m3` do
   `athena/AGENTS.md`), não o implantado.
2. *"a extensão `vec0.so` não está na imagem"* — **FALSO**, e foi a minha
   própria sonda que mentiu: `sqlite_vec.load(con)` **funciona**. O
   `vec0.so` está lá (159.816 bytes, ELF x86-64, `ldd` resolve tudo) e
   `load_extension` com o caminho do pacote carrega. O erro veio de uma
   sonda minha que chamou `load_extension("vec0")` **sem caminho** ⇒ o
   SQLite procurou na library path ⇒ ENOENT ⇒ *"vec0.so: cannot open shared
   object file"*. ⇒ **um instrumento tem de ser testado contra o caso que o
   código vai encontrar** — a minha sonda testou um caso que o motor nunca
   encontra.

⇒ ⇒ **o que fica, e é uma só coisa:** o índice implantado tem **0 vectores**.
Nenhum provider, nenhuma dimensão e nenhum `.so` faltam. O que falta são os
**vectores** — e eles dependem de um embedder na caixa (a decisão do dono:
`bge-m3` local, quantizado).

**O contrato do portão.** O estado do braço denso é **declarado** num
ficheiro versionado (`ci/dense-arm.json`) e o portão compara a declaração com
a medição:

* `estado: "desligado"` ⇒ a medição tem de bater com o declarado; se mudou
  (ex.: o índice passou a ter vectores) ⇒ **rc=1** e a mensagem diz *"declara
  o estado novo"* — a declaração nunca mente em silêncio;
* `estado: "ligado"` ⇒ o portão **exige** as três condições: a extensão
  carrega, o índice tem vectores, e a dimensão do motor bate com a do
  índice ⇒ se alguém declara o braço ligado e ele não está, o portão
  **reprova**.

⇒ ⇒ **falha fechada**, e sem rede e sem segredos: corre dentro do contentor,
contra o índice em disco.

**Uso:**
```bash
python ci/check-dense-arm.py                      # dentro do contentor
python ci/check-dense-arm.py --json               # envelope para máquina
python ci/check-dense-arm.py --index /caminho.sqlite --declaracao ci/dense-arm.json
```
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
from pathlib import Path
from typing import Any

#: Onde vive o motor (o ficheiro que diz `EMBED_DIM`).
MOTOR_PADRAO = "/app/retrieval/vaultsearch.py"
#: Onde vive o índice (o volume gravável, V2).
INDICE_PADRAO = "/state/index.sqlite"
#: Onde vive a declaração (versionada no repo, copiada para a imagem).
DECLARACAO_PADRAO = "/app/ci/dense-arm.json"


# --------------------------------------------------------------------------
# a medição
# --------------------------------------------------------------------------


def _dimensao_do_motor(caminho: Path) -> int | None:
    """O `EMBED_DIM` que o motor declara.

    ⚠️ Lê-se o **texto**, não se importa o motor: o portão tem de correr
    dentro do contentor sem meter o pacote em execução (o motor abre o índice
    ao importar).
    """
    if not caminho.exists():
        return None
    padrao = re.compile(r"^\s*EMBED_DIM\s*=\s*(\d+)", re.MULTILINE)
    achado = padrao.search(caminho.read_text(encoding="utf-8", errors="replace"))
    return int(achado.group(1)) if achado else None


def _dimensao_do_indice(con: sqlite3.Connection) -> int | None:
    """A dimensão do DDL `vec_chunk` (`FLOAT[N]`).

    ⇒ o `sqlite_master` é uma tabela normal ⇒ lê-se **sem** a extensão. É o
    que permite dizer *"o índice declara 1536"* mesmo com o `vec0` ausente.
    """
    try:
        linha = con.execute(
            "select sql from sqlite_master where type='table' "
            "and name='vec_chunk'"
        ).fetchone()
    except sqlite3.Error:
        return None
    if not linha or not linha[0]:
        return None
    achado = re.search(r"FLOAT\[(\d+)\]", linha[0])
    return int(achado.group(1)) if achado else None


def _carregar_extensao(con: sqlite3.Connection) -> tuple[bool, str]:
    """Carrega a extensão `vec0` na **mesma** conexão. Devolve `(ok, versão)`.

    ⚠️ A via é `sqlite_vec.load(con)` — a do motor. Carregar por nome
    (`load_extension("vec0")`) faz o SQLite procurar na library path e falha
    com ENOENT **mesmo com a extensão presente** ⇒ é a sonda que mente, não a
    extensão.
    """
    try:
        import sqlite_vec  # type: ignore[import-untyped]
    except ImportError:
        return False, "o módulo `sqlite_vec` não está instalado"
    try:
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)
        versao = con.execute("select vec_version()").fetchone()
        return True, str(versao[0]) if versao else "desconhecida"
    except sqlite3.Error as exc:
        return False, f"{type(exc).__name__}: {exc}"


def medir(
    indice: Path, motor: Path
) -> dict[str, Any]:
    """Mede o estado real do braço denso. **Nunca** imprime segredos."""
    medido: dict[str, Any] = {
        "indice": str(indice),
        "indice_existe": indice.exists(),
        "motor": str(motor),
        "dimensao_motor": _dimensao_do_motor(motor),
        "dimensao_indice": None,
        "extensao_ok": False,
        "extensao_versao": None,
        "chunks": None,
        "vectores": None,
        "erro": None,
    }
    if not indice.exists():
        medido["erro"] = f"o índice não existe: {indice}"
        return medido

    try:
        con = sqlite3.connect(f"file:{indice.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        medido["erro"] = f"{type(exc).__name__}: {exc}"
        return medido

    try:
        medido["dimensao_indice"] = _dimensao_do_indice(con)
        ok, versao = _carregar_extensao(con)
        medido["extensao_ok"] = ok
        medido["extensao_versao"] = versao
        try:
            medido["chunks"] = con.execute("select count(*) from chunks").fetchone()[0]
        except sqlite3.Error as exc:
            medido["chunks"] = None
            medido.setdefault("avisos", []).append(f"chunks: {exc}")
        if ok:
            try:
                medido["vectores"] = con.execute(
                    "select count(*) from vec_chunk"
                ).fetchone()[0]
            except sqlite3.Error as exc:
                medido["vectores"] = None
                medido.setdefault("avisos", []).append(f"vec_chunk: {exc}")
        else:
            medido.setdefault("avisos", []).append(
                "sem a extensão, o número de vectores não é legível"
            )
    finally:
        con.close()
    return medido


# --------------------------------------------------------------------------
# a decisão (pura — testável sem contentor, sem rede, sem índice)
# --------------------------------------------------------------------------

#: As chaves que definem o estado do braço denso. ⚠️ O número de **chunks**
#: **não** está: ele muda com o corpus e não diz nada sobre o braço denso.
CHAVES_DE_ESTADO = ("extensao_versao", "dimensao_motor", "dimensao_indice", "vectores")


def decidir(declaracao: dict[str, Any], medido: dict[str, Any]) -> tuple[int, list[str]]:
    """Compara a **declaração** com a **medição**. Devolve `(rc, linhas)`.

    ⇒ A decisão é uma função pura: o auto-teste prova-a contra os quatro
    casos sem contentor nenhum.
    """
    linhas: list[str] = []
    estado = declaracao.get("estado")
    declarado = declaracao.get("medido") or {}

    if estado not in ("desligado", "ligado"):
        return 2, [f"a declaração tem um estado inválido: {estado!r} (esperado 'desligado' ou 'ligado')"]

    #: ⚠️ **A medição falhou ⇒ o portão diz ESSA razão, e não outra.**
    #: Um portão que reporta a causa errada é pior do que um portão calado:
    #: ocupa o tempo de quem lê e aponta para o sítio errado. ⇒ se o índice
    #: não existe ou não se lê, a mensagem é essa — não *"a declaração está
    #: desatualizada"*, que mandaria o leitor à declaração quando o problema
    #: é o índice.
    if medido.get("erro"):
        return 1, [f"a medição não foi possível: {medido['erro']}"]

    if estado == "desligado":
        #: A declaração é um **snapshot**: se o mundo mudou, a declaração
        #: mentiu ⇒ o portão reprova e manda declarar o estado novo.
        for chave in CHAVES_DE_ESTADO:
            if chave not in declarado:
                continue
            obtido = medido.get(chave)
            if obtido != declarado[chave]:
                linhas.append(
                    f"a declaração está desatualizada: {chave} medido {obtido!r} "
                    f"declarado {declarado[chave]!r} ⇒ declara o estado novo"
                )
        if linhas:
            return 1, linhas
        return 0, [
            f"o braço denso está desligado, como declarado "
            f"(vectores={medido.get('vectores')}, "
            f"dimensão={medido.get('dimensao_indice')}, "
            f"extensão={medido.get('extensao_versao')})"
        ]

    # estado == "ligado" ⇒ as três condições têm de ser verdade
    if not medido.get("extensao_ok"):
        linhas.append(
            f"o braço denso foi declarado ligado e a extensão não carrega: "
            f"{medido.get('extensao_versao')}"
        )
    if not medido.get("vectores"):
        linhas.append(
            "o braço denso foi declarado ligado e o índice não tem vectores "
            f"(chunks={medido.get('chunks')})"
        )
    dim_motor = medido.get("dimensao_motor")
    dim_indice = medido.get("dimensao_indice")
    if dim_motor is None or dim_indice is None:
        linhas.append(
            f"o braço denso foi declarado ligado e a dimensão é ilegível "
            f"(motor={dim_motor}, índice={dim_indice})"
        )
    elif dim_motor != dim_indice:
        linhas.append(
            f"o braço denso foi declarado ligado e a dimensão não bate: "
            f"motor={dim_motor} contra índice={dim_indice}"
        )
    if linhas:
        return 1, linhas
    return 0, [
        f"o braço denso está ligado, como declarado "
        f"(vectores={medido.get('vectores')}, dimensão={dim_indice})"
    ]


# --------------------------------------------------------------------------
# a CLI
# --------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="portão do braço denso da Athena")
    ap.add_argument("--index", default=os.environ.get("ATHENA_INDEX_PATH", INDICE_PADRAO))
    ap.add_argument("--motor", default=MOTOR_PADRAO)
    ap.add_argument("--declaracao", default=DECLARACAO_PADRAO)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    indice = Path(args.index)
    motor = Path(args.motor)
    declaracao_path = Path(args.declaracao)

    try:
        declaracao = json.loads(declaracao_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[dense] ⛔ a declaração não se lê: {declaracao_path} ({exc})", file=sys.stderr)
        return 2

    medido = medir(indice, motor)
    rc, linhas = decidir(declaracao, medido)

    if args.json:
        print(
            json.dumps(
                {
                    "ok": rc == 0,
                    "rc": rc,
                    "estado_declarado": declaracao.get("estado"),
                    "medido": medido,
                    "linhas": linhas,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return rc

    print(f"[dense] motor={medido.get('dimensao_motor')} "
          f"indice={medido.get('dimensao_indice')} "
          f"extensão={medido.get('extensao_versao')} "
          f"chunks={medido.get('chunks')} vectores={medido.get('vectores')}")
    for aviso in medido.get("avisos", []):
        print(f"[dense]   aviso: {aviso}")
    if medido.get("erro"):
        print(f"[dense] ⛔ {medido['erro']}", file=sys.stderr)
    for linha in linhas:
        print(f"[dense] {'✅' if rc == 0 else '⛔'} {linha}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
