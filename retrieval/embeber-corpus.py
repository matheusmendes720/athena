#!/usr/bin/env python3
"""Embeve o corpus pela NUVEM (MiniMax `embo-01`) e escreve o `vec_chunk`.

⚠️ **Porque este ficheiro existe.** O `vec_chunk` está vazio desde sempre: o
índice nunca recebeu um vector real ⇒ ⇒ o braço denso nunca contribuiu para
nada. E a via que o repo tinha (um modelo local, `bge-m3` via llama.cpp) foi
**medida** e é cara: na caixa, ~96,8 horas por corpus, ~1,4 MB de RAM por token
(build CUDA) e 438 MB de modelo.

⇒ ⇒ **A decisão do dono (2026-11-10)**: o provider é a nuvem da MiniMax
(`embo-01`, **1536 dims**) — o mesmo `EMBED_MODEL`/`EMBED_DIM` que o ficheiro de
credenciais já declara e que o motor (`vaultsearch.py`) já espera.

⚠️ **O que este ficheiro garante:**
  * o vector do **índice** é `type="db"` e o da **consulta** é `type="query"` —
    a MiniMax usa espaços vectoriais **diferentes** para os dois ⇒ ⇒ trocar
    os dois piora o recall em vez de o melhorar;
  * os vectores são **normalizados** e serializados em float32 (o `vec0`
    compara contra um blob);
  * o trabalho **não se perde**: cada lote é gravado e confirmado ⇒ ⇒ um
    `1002` (rate limit) a meio não obriga a recomeçar;
  * a cota é respeitada: o job **para** quando o fornecedor diz `1002`, em vez
    de martelar o endpoint.

Uso:
  python retrieval/embeber-corpus.py --indice /state/index.sqlite [--lote 32]
  python retrieval/embeber-corpus.py --indice ... --consultas  # so o smoke test
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
import sys
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from athena import llm  # noqa: E402

#: Tecto de caracteres por chunk (o `embo-01` recusa textos muito longos; o
#: chunk mais comprido do corpus tem 185.939 caracteres ⇒ ⇒ truncar e CONTAR).
MAX_CHARS = 8000


def _chunks(con: sqlite3.Connection) -> list[tuple[int, str]]:
    return [
        (int(cid), text or "")
        for cid, text in con.execute(
            "SELECT id, embed_text FROM chunks WHERE embed_text IS NOT NULL ORDER BY id"
        )
    ]


def _normaliza(vec: list[float]) -> list[float]:
    norma = sum(x * x for x in vec) ** 0.5
    if norma <= 0:
        return vec
    return [x / norma for x in vec]


def _assinatura(con: sqlite3.Connection, modelo: str, dim: int, tipo: str) -> None:
    """Grava **quem** embebeu o índice, na tabela `meta`.

    ⚠️ **Porque isto importa.** A tabela `meta` do índice implantado estava
    **vazia** (medido a 2026-11-10 em `athena-api-1`) ⇒ ⇒ o índice **não
    sabia** com que modelo — e com que dimensão — tinha sido feito ⇒ ⇒ dois
    índices embebidos com modelos diferentes eram **indistinguíveis**, e a
    única pista que sobrava era o DDL (`FLOAT[1536]`).

    ⇒ ⇒ o job grava a assinatura. ⇒ ⇒ e a **troca de provider** passa a ser
    um facto legível no índice, e não uma hipótese.

    ⚠️ **A assinatura não pode depender de haver credencial**: o job corre
    numa caixa com a chave, mas o mesmo código corre na CI (nos testes), onde
    não há chave nenhuma ⇒ ⇒ o host cai para o endpoint por omissão.
    """
    try:
        _chave, url = llm.load_embed_credentials()
    except llm.LLMError:
        url = llm.DEFAULT_EMBED_BASE
    host = urlparse(url).hostname or "desconhecido"
    con.executemany(
        "INSERT OR REPLACE INTO meta(key, value) VALUES(?,?)",
        [
            ("embed_provider", host),
            ("embed_model", modelo),
            ("embed_dim", str(dim)),
            ("embed_type", tipo),
            ("embed_at", datetime.now(timezone.utc).isoformat(timespec="seconds")),
        ],
    )
    con.commit()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="embeber-corpus")
    ap.add_argument("--indice", required=True, help="o indice (o vivo, ou uma copia)")
    ap.add_argument("--lote", type=int, default=32, help="textos por pedido")
    ap.add_argument("--consultas", action="store_true", help="so o smoke test (1 texto)")
    ap.add_argument("--espera", type=float, default=20.0, help="pausa depois de um 1002")
    args = ap.parse_args(argv)

    indice = pathlib.Path(args.indice)
    if not indice.exists():
        raise SystemExit(f"o indice nao existe: {indice}")

    # ---- o smoke test: uma chamada, para provar que a cota abriu ----
    try:
        smoke = llm.embed(["uma pergunta de teste"], kind="query")
    except llm.LLMError as exc:
        print(f"  ⛔ o fornecedor nao respondeu: {exc}")
        return 2
    print(
        f"  ✅ o fornecedor respondeu: {smoke.model} · dim {smoke.dim} · "
        f"{smoke.ms:.0f} ms"
    )
    if args.consultas:
        return 0

    con = sqlite3.connect(str(indice))
    try:
        import sqlite_vec

        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)

        linhas = _chunks(con)
        ja_feitos = {
            int(cid)
            for (cid,) in con.execute("SELECT chunk_id FROM vec_chunk")
        }

        #: ⚠️ **O guard de mistura** (o mesmo que o job local do substrato
        #: tem): se o indice ja estiver assinado com **outro** modelo, o job
        #: **recusa** ⇒ ⇒ porque o `INSERT OR REPLACE` aceita qualquer vector
        #: da dimensao certa, a mistura de dois modelos seria **silenciosa** e
        #: o indice **indecifravel**.
        try:
            assinatura = {k: v for k, v in con.execute("SELECT key, value FROM meta")}
        except sqlite3.Error:
            assinatura = {}
        modelo_do_indice = assinatura.get("embed_model", "")
        if modelo_do_indice and modelo_do_indice != llm.EMBED_MODEL:
            print(f"  ⛔ o indice foi embebido por {modelo_do_indice!r} e este job usa {llm.EMBED_MODEL!r}")
            print("     dois modelos no mesmo indice sao indecifraveis — apaga o indice, ou usa o mesmo modelo")
            return 3

        por_fazer = [(cid, t) for cid, t in linhas if cid not in ja_feitos]
        print(f"  chunks: {len(linhas)} · ja embebidos: {len(ja_feitos)} · a fazer: {len(por_fazer)}")

        truncados = 0
        inicio = time.perf_counter()
        feitos = 0
        modelo = ""
        dim = 0
        for i in range(0, len(por_fazer), args.lote):
            bloco = por_fazer[i : i + args.lote]
            textos = []
            for _cid, texto in bloco:
                if len(texto) > MAX_CHARS:
                    truncados += 1
                textos.append(texto[:MAX_CHARS])
            try:
                resultado = llm.embed(textos, kind="db")
            except llm.LLMError as exc:
                print(f"  ⛔ {exc}")
                print(f"  ⇒ {feitos} vectores gravados; o job pode ser retomado (o que ja esta esta gravado)")
                return 3
            modelo, dim = resultado.model, resultado.dim
            vecs = [_normaliza(v) for v in resultado.vectors]
            con.executemany(
                "INSERT OR REPLACE INTO vec_chunk(chunk_id, embedding) VALUES(?,?)",
                [
                    (cid, sqlite_vec.serialize_float32(vecs[j]))
                    for j, (cid, _t) in enumerate(bloco)
                ],
            )
            con.commit()
            feitos += len(vecs)
            decorrido = time.perf_counter() - inicio
            if (i // args.lote) % 10 == 0:
                print(
                    f"  {feitos}/{len(por_fazer)} · {feitos / max(decorrido, 1):.1f} chunks/s",
                    flush=True,
                )

        #: ⚠️ **A assinatura só é gravada se o job embebeu alguma coisa.** Com o
        #: índice já completo, a assinatura que lá está é a verdadeira — e
        #: reescrevê-la com o modelo de hoje seria mentir sobre o índice.
        if feitos:
            _assinatura(con, modelo, dim, "db")

        total = con.execute("SELECT COUNT(*) FROM vec_chunk").fetchone()[0]
        decorrido = time.perf_counter() - inicio
        print(
            f"  ✅ {feitos} vectores gravados · vec_chunk tem {total} · "
            f"{decorrido:.0f} s · {truncados} chunks truncados a {MAX_CHARS} chars"
        )
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
