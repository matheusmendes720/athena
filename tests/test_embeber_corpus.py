"""O job de embebimento do corpus — provado **sem** a nuvem.

⚠️ **Porque este teste existe.** O job (`retrieval/embeber-corpus.py`) só pode
ser exercitado contra o `embo-01` real — e o `embo-01` está com a **cota a
zero** (medido a 2026-11-10: HTTP 200 com `base_resp.status_code=1002` ⇒ a
conta não tem quota de embeddings). ⇒ ⇒ um job que só é provado pelo
fornecedor real é um job **não provado** durante toda a espera.

⇒ ⇒ aqui o fornecedor é um **duplo determinístico**: devolve vectores de 1536
dimensões com uma semente derivada do texto ⇒ o teste mede o **encadeamento**
(ler os chunks · agrupar em lotes · serializar em float32 · gravar no
`vec_chunk` · confirmar · recomeçar), que é o que pode estar errado; o
fornecedor, não.

⚠️ **O que fica provado aqui, e o que não.**

| fica provado | não fica provado (precisa da cota) |
|---|---|
| o job grava `N` vectores no `vec_chunk` | que o `embo-01` devolve 1536 dims |
| o vector gravado é float32 e tem 1536 floats | que o recall com `embo-01` é o medido |
| o job **retoma** (não re-embebe o que já está) | que a quota aguenta o ritmo |
| o job **para** num `1002` e **mantém** o que gravou | que a conta tem quota |
| o índice usa `type="db"` e a consulta `type="query"` | — |

⚠️ **O `vec0` é uma extensão ⇒ o teste precisa dela.** O `sqlite-vec` é uma
dependência **declarada** do produto (`pyproject.toml`) ⇒ ⇒ se faltar, o
teste **reprova** (não salta): um teste que salta quando o instrumento falta é
um teste que não vigia nada.
"""

from __future__ import annotations

import importlib.util
import math
import pathlib
import sqlite3
import sys
from typing import Any

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
JOB = ROOT / "retrieval" / "embeber-corpus.py"

sys.path.insert(0, str(ROOT / "src"))

from athena import llm  # noqa: E402

try:
    import sqlite_vec
except ImportError as _exc:  # pragma: no cover
    pytest.fail(
        f"o `sqlite-vec` não está instalado e é uma dependência declarada do produto: {_exc}",
        pytrace=False,
    )


def _carregar_job() -> Any:
    """Importa o job (o nome do ficheiro tem hífens)."""
    spec = importlib.util.spec_from_file_location("embeber_corpus", JOB)
    if spec is None or spec.loader is None:  # pragma: no cover
        pytest.fail(f"não consegui carregar o job: {JOB}")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _indice(tmp_path: pathlib.Path, chunks: int = 5) -> pathlib.Path:
    """Um índice mínimo com o schema que o job espera — `chunks` e `vec_chunk`."""
    db = tmp_path / "index.sqlite"
    con = sqlite3.connect(str(db))
    try:
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)
        con.execute("CREATE TABLE chunks (id INTEGER PRIMARY KEY, embed_text TEXT)")
        con.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
        con.executemany(
            "INSERT INTO chunks(id, embed_text) VALUES (?,?)",
            [(i, f"o texto do chunk {i}") for i in range(1, chunks + 1)],
        )
        con.execute(
            "CREATE VIRTUAL TABLE vec_chunk USING vec0("
            "chunk_id INTEGER PRIMARY KEY, embedding FLOAT[1536])"
        )
        con.commit()
    finally:
        con.close()
    return db


def _vecores(db: pathlib.Path) -> list[tuple[int, bytes]]:
    """Os vectores gravados — ⚠️ `vec_chunk` é virtual ⇒ a extensão tem de estar carregada."""
    con = sqlite3.connect(str(db))
    try:
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)
        return [
            (int(cid), blob)
            for cid, blob in con.execute("SELECT chunk_id, embedding FROM vec_chunk")
        ]
    finally:
        con.close()


class _FornecedorFalso:
    """Um `embo-01` determinístico: 1536 dims, a semente sai do texto."""

    def __init__(self, falhar_no: int | None = None) -> None:
        self.chamadas: list[tuple[list[str], str]] = []
        self.falhar_no = falhar_no

    def embed(self, texts: list[str], kind: str = "db", **_kwargs: Any) -> llm.EmbedResult:
        self.chamadas.append((list(texts), kind))
        if self.falhar_no is not None and len(self.chamadas) >= self.falhar_no:
            raise llm.EmbedError(
                "embeddings: base_resp 1002 (cota) rate limit exceeded(RPM)",
                code=1002,
                cause="cota",
            )
        vectors = []
        for texto in texts:
            semente = sum(ord(c) for c in texto) or 1
            vetor = [((semente + i) % 97) / 97.0 for i in range(1536)]
            norma = math.sqrt(sum(x * x for x in vetor))
            vectors.append([x / norma for x in vetor])
        return llm.EmbedResult(vectors=vectors, model="embo-01-falso", dim=1536, ms=1.0)


def test_o_job_grava_os_vectores(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """O caminho feliz: N chunks ⇒ N vectores no `vec_chunk`, float32, 1536 dims."""
    job = _carregar_job()
    db = _indice(tmp_path, chunks=5)
    falso = _FornecedorFalso()
    monkeypatch.setattr(job.llm, "embed", falso.embed)

    rc = job.main(["--indice", str(db)])
    assert rc == 0, f"o job devolveu rc={rc}"

    vectores = _vecores(db)
    assert len(vectores) == 5, f"o vec_chunk tem {len(vectores)} linhas (esperado 5)"
    for cid, blob in vectores:
        assert isinstance(blob, (bytes, bytearray)), f"o vector {cid} não é um blob: {type(blob)}"
        assert len(blob) == 1536 * 4, f"o vector {cid} tem {len(blob)} bytes (esperado 6144)"


def test_o_job_usa_db_para_o_indice_e_query_para_a_consulta(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """⚠️ A assimetria `db`/`query` — trocar os dois **piora** o recall.

    ⇒ o job tem de prove-la: o smoke test é `query`, o corpus é `db`.
    """
    job = _carregar_job()
    db = _indice(tmp_path, chunks=2)
    falso = _FornecedorFalso()
    monkeypatch.setattr(job.llm, "embed", falso.embed)

    assert job.main(["--indice", str(db), "--consultas"]) == 0
    tipos = [kind for _textos, kind in falso.chamadas]
    assert tipos == ["query"], f"o smoke test chamou {tipos} (esperado ['query'])"

    falso.chamadas.clear()
    assert job.main(["--indice", str(db)]) == 0
    tipos = [kind for _textos, kind in falso.chamadas]
    assert tipos[0] == "query", f"o smoke test do job chamou {tipos[0]} (esperado 'query')"
    assert tipos[-1] == "db", f"o corpus foi embebido com {tipos[-1]} (esperado 'db')"


def test_o_job_retoma_e_nao_re_embebe(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """⚠️ *"um 1002 a meio não obriga a recomeçar"* — a promessa, provada.

    ⇒ com 2 chunks já embebidos, o job só pede os 3 restantes.
    """
    job = _carregar_job()
    db = _indice(tmp_path, chunks=5)

    con = sqlite3.connect(str(db))
    try:
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)
        for cid in (1, 2):
            vetor = [0.01 * (i + 1) for i in range(1536)]
            con.execute(
                "INSERT OR REPLACE INTO vec_chunk(chunk_id, embedding) VALUES(?,?)",
                (cid, sqlite_vec.serialize_float32(vetor)),
            )
        con.commit()
    finally:
        con.close()

    falso = _FornecedorFalso()
    monkeypatch.setattr(job.llm, "embed", falso.embed)
    rc = job.main(["--indice", str(db)])
    assert rc == 0

    pedidos = [t for textos, _k in falso.chamadas for t in textos]
    assert "o texto do chunk 1" not in pedidos, "o job re-embebeu um chunk já embebido"
    assert "o texto do chunk 2" not in pedidos, "o job re-embebeu um chunk já embebido"
    assert "o texto do chunk 3" in pedidos, "o job não embebeu o chunk que faltava"

    assert len(_vecores(db)) == 5


def test_o_job_para_no_1002_e_mantem_o_que_gravou(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """⚠️ O caso que vai acontecer: a cota abre a meio.

    ⇒ o job **para** (rc=3), **não martela** o endpoint, e o que já gravou
    **fica** — porque o trabalho feito não se perde.
    """
    job = _carregar_job()
    db = _indice(tmp_path, chunks=6)
    falso = _FornecedorFalso(falhar_no=3)  # smoke test e 1º lote passam; o 2º lote falha
    monkeypatch.setattr(job.llm, "embed", falso.embed)

    rc = job.main(["--indice", str(db), "--lote", "2"])
    assert rc == 3, f"um 1002 devolveu rc={rc} (esperado 3: parar sem martelar)"

    vectores = _vecores(db)
    assert len(vectores) == 2, f"o job perdeu o que já tinha gravado (ficaram {len(vectores)})"

    #: E o que **não** pode acontecer: martelar. O job não fica em ciclo.
    assert len(falso.chamadas) == 3, f"o job chamou {len(falso.chamadas)} vezes (esperado 3)"


def test_o_job_avisa_quando_o_indice_nao_existe(tmp_path: pathlib.Path) -> None:
    """Um índice que não existe ⇒ recusa com uma mensagem, não com um traceback."""
    job = _carregar_job()
    with pytest.raises(SystemExit):
        job.main(["--indice", str(tmp_path / "nao-existe.sqlite")])


def test_o_job_recusa_um_indice_de_outro_modelo(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """⚠️ **O guard de mistura** — o mesmo que o job local do substrato tem.

    ⇒ um indice assinado com outro modelo faz o job **recusar** (rc=3) ⇒ ⇒
    porque o `INSERT OR REPLACE` aceita qualquer vector da dimensao certa, a
    mistura de dois modelos seria **silenciosa**.
    """
    job = _carregar_job()
    db = _indice(tmp_path, chunks=2)

    con = sqlite3.connect(str(db))
    try:
        con.execute(
            "INSERT OR REPLACE INTO meta(key, value) VALUES('embed_model', 'outro/modelo-999')"
        )
        con.commit()
    finally:
        con.close()

    falso = _FornecedorFalso()
    monkeypatch.setattr(job.llm, "embed", falso.embed)
    rc = job.main(["--indice", str(db)])
    assert rc == 3, f"um indice de outro modelo devolveu rc={rc} (esperado 3)"
    assert "outro/modelo-999" in capsys.readouterr().out, "a recusa nao diz que modelo o indice tem"
    assert len(_vecores(db)) == 0, "o job escreveu vectores num indice de outro modelo"


def test_o_job_assina_o_indice(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """⚠️ **A assinatura**: o índice tem de dizer **quem** o embebeu.

    ⇒ a tabela `meta` do índice implantado estava **vazia** ⇒ ⇒ o índice não
    sabia com que modelo (e com que dimensão) tinha sido feito ⇒ ⇒ um índice
    embebido com `bge-m3` (1024) e outro com `embo-01` (1536) eram
    indistinguíveis.
    """
    job = _carregar_job()
    db = _indice(tmp_path, chunks=2)
    falso = _FornecedorFalso()
    monkeypatch.setattr(job.llm, "embed", falso.embed)

    assert job.main(["--indice", str(db)]) == 0

    con = sqlite3.connect(str(db))
    try:
        meta = dict(con.execute("SELECT key, value FROM meta"))
    finally:
        con.close()
    assert meta.get("embed_model") == "embo-01-falso", f"a assinatura não diz o modelo: {meta}"
    assert meta.get("embed_dim") == "1536", f"a assinatura não diz a dimensão: {meta}"
    assert meta.get("embed_type") == "db", f"a assinatura não diz o tipo: {meta}"
    assert meta.get("embed_at"), f"a assinatura não tem data: {meta}"
    assert meta.get("embed_provider"), f"a assinatura não diz o fornecedor: {meta}"


def test_o_job_nao_assina_quando_nao_embebeu_nada(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """⚠️ **Um índice já completo não é re-assinado** — senão a assinatura mente.

    ⇒ o job não escreve nada no `meta` quando não embebe nada.
    """
    job = _carregar_job()
    db = _indice(tmp_path, chunks=2)

    con = sqlite3.connect(str(db))
    try:
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)
        for cid in (1, 2):
            vetor = [0.01 * (i + 1) for i in range(1536)]
            con.execute(
                "INSERT OR REPLACE INTO vec_chunk(chunk_id, embedding) VALUES(?,?)",
                (cid, sqlite_vec.serialize_float32(vetor)),
            )
        con.commit()
    finally:
        con.close()

    falso = _FornecedorFalso()
    monkeypatch.setattr(job.llm, "embed", falso.embed)
    assert job.main(["--indice", str(db)]) == 0

    con = sqlite3.connect(str(db))
    try:
        meta = dict(con.execute("SELECT key, value FROM meta"))
    finally:
        con.close()
    assert meta == {}, f"o job re-assinou um índice que não embebeu: {meta}"
