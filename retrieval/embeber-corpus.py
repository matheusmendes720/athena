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
        por_fazer = [(cid, t) for cid, t in linhas if cid not in ja_feitos]
        print(f"  chunks: {len(linhas)} · ja embebidos: {len(ja_feitos)} · a fazer: {len(por_fazer)}")

        truncados = 0
        inicio = time.perf_counter()
        feitos = 0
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
            vecs = [_normaliza(v) for v in resultado.vectors]
            con.executemany(
                "INSERT OR REPLACE INTO vec_chunk(chunk_id, embedding) VALUES(?,?)",
                [
                    (cid, sqlite_vec.serialize_float32(vecs[j]))
                    for j, (cid, _t) in enumerate(blocko)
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
