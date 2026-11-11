"""
Obsidian vault retrieval index - reference implementation.
Schema + chunking + hybrid fusion + graph traversal, built and measured on
the real 2172-note vault at G:\\Other computers\\My Laptop\\notas_estudo

Every number quoted in the design doc comes from a run of this code.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import time
import unicodedata
from collections import Counter, defaultdict
from typing import Iterable

# ---------------------------------------------------------------- constants
#: O vault a indexar. ⚠️ **Configuravel por env**, e tem de ser: no contentor o
#: V1 vive em `/vault` (volume nomeado) e o portatil tem o caminho do Windows.
#: A omissao mantem o caminho do portatil ⇒ o comportamento no PC nao muda.
#:
#: ⚠️ **Medido 2026-11-09 na VPS** (`athena-api-1`): esta copia do motor tinha
#: o caminho **fixo** e ignorava `ATHENA_VAULT_ROOT`/`ATHENA_INDEX_PATH`, que o
#: compose define ⇒ o rebuild dentro do contentor lia `G:\…` (que no Linux nao
#: existe) e gravava `index.sqlite` no CWD. A correccao ja existia no substrato
#: (`athena/retrieval/vaultsearch.py`, commitado) e **nunca** chegou ao repo de
#: produto — a mesma familia do `HEFESTO_LEDGER_DIR` (§4.10 do relatorio
#: multi-repo). ⛔ **divida declarada:** as duas copias divergem em 190/54
#: linhas e nao ha gate de drift para o motor; o portao C3 cobre o
#: `CONTRACT.md` e o `product.md`, nao o codigo.
VAULT = os.environ.get("ATHENA_VAULT_ROOT", r"G:\Other computers\My Laptop\notas_estudo")
#:
#: ser a **fusao** dos dois ramos — o provider e a infra deste lado (nuvem,
#: `SCHEMA_VEC`, caminho por env), as melhorias de motor do outro (ver a NOTA
#: no fim do ficheiro).
#: Onde o indice e escrito. No contentor e o V2 (`/state/index.sqlite`, rw).
INDEX_PATH = os.environ.get("ATHENA_INDEX_PATH", "index.sqlite")
EMBED_DIM = 1536          # MiniMax embo-01 (1536 dims, per Spring AI javadoc)
#: ⚠️ **O provider e' a NUVEM e nao se mexe aqui** (ADR-0048, 2026-11-10):
#: o substrato embebe local com `BAAI/bge-m3` (1024), o produto embebe na nuvem
#: com `embo-01` (1536). Quando os dois ramos divergem no provider, **o
#: produto ganha** — e o indice deste contentor (`FLOAT[1536]`, medido) e' o
#: que diz qual dos dois e' o certo.
EMBED_MODEL = "embo-01"
RRF_K = 15                # Cormack, Clarke & Buttcher, SIGIR 2009 — MEDIDO
                          # 2026-11-09 no ramo LOCAL (bge-m3, 1024). O `DESIGN.md`
                          # §5.1 manda "Keep 60 unless you have a labelled set to
                          # tune against" — o conjunto dourado ja existe, logo o k
                          # foi medido em vez de copiado do artigo.
                          #
                          # PORQUE 15: com k=60 o rank quase nao distingue
                          # posicoes (rank 1 = 1/61 = 0,01639; rank 50 =
                          # 1/110 = 0,00909 ⇒ spread de 1,8x) ⇒ a fusao premia
                          # a CONCORDANCIA entre bracos e quase nao o rank. O
                          # vault e bilingue (o dono pergunta em portugues, o
                          # corpus importado esta em ingles) ⇒ o braco lexical
                          # e estruturalmente cego a metade do corpus, e o
                          # denso so consegue levantar a nota que o lexical nao
                          # alcanca se o rank pesar. Com k=15 o spread e 4,1x
                          # (rank 1 = 0,0625).
                          #
                          # MEDIDO no ramo LOCAL (2026-11-09, indice vivo bge-m3):
                          #   21 casos: k=60 -> mrr 0,4852 - hit_rate 0,9048
                          #             k=15 -> mrr 0,6791 - hit_rate 1,0000
                          #   35 casos (2026-11-10): k=15 -> recall 0,9943
                          #             - mrr 0,7203 - hit_rate 1,0000
                          #             - precision 0,2286  => rc=0
                          # (o `k` sozinho nao fecha o gate: com o rotulo
                          # original do q014 o mrr fica em 0,6315 — a descida do
                          # k e a correccao da anotacao sao AMBAS necessarias.)
                          #
                          #: ⚠️ **A MEDICAO DO PRODUTO (nuvem, 1536) — e' a que vale**
                          # (medida 2026-11-11 DENTRO do contentor, contra o indice que o produto
                          # corre mesmo: `/state/index.sqlite`).
                          #
                          # O `k` e' o mesmo parametro, mas aqui o braco denso esta **DESLIGADO**
                          # (declarado em `ci/dense-arm.json`: `estado=desligado`, `vectores=0` — a
                          # causa e' a cota do fornecedor a zero, `base_resp.status_code=1002`) ⇒ o
                          # produto mede com **2 bracos** (bm25 + graph).
                          #
                          # MEDIDO no indice do produto (`/state/index.sqlite`: **1.336** notas,
                          # **13.109** chunks, **6.635** arestas, `chunking_fingerprint
                          # 033da0ba53dcb6bf`), conjunto dourado de **35 casos** (`eval/cases.jsonl`,
                          # `case_set_hash=860a357a1dfff0d1`):
                          #
                          #   | k | recall@20 |     mrr | hit@20 | prec@20 |
                          #   |---|-----------|---------|--------|---------|
                          #   |  5 |    0,5029 | 0,41008 | 0,5143 |  0,0786 |
                          #   | 10 |    0,5086 | 0,41048 | 0,5143 |  0,0886 |
                          #   | 15 |    0,5371 | 0,41218 | 0,5429 |  0,0929 |
                          #   | 20 |    0,5371 | 0,39798 | 0,5429 |  0,0957 |
                          #   | 30 |    0,5371 | 0,39798 | 0,5429 |  0,0957 |
                          #   | 60 |    0,5371 | 0,35873 | 0,5429 |  0,0943 |
                          #
                          # ⇒ **O 15 e' o ponto optimo medido**: o `mrr` e' maximo em 15 (0,41218) e
                          # cai a partir de 20 (0,39798) e muito a partir de 60 (0,35873). O recall
                          # sobe de 0,5029 (k=5) a 0,5371 (k=15) e **depois fica plano** ⇒ o `k`
                          # medido no ramo local **confirma-se** aqui, e nao se transpoe: confirma-se
                          # *como optimo*, nao com os mesmos numeros.
                          #
                          # ⚠️ **E ISTO NAO E' O CONTRATO RATIFICADO.** Os alvos que o dono
                          # ratificou a 2026-11-10 (recall@20 **0,9942857142857142** · mrr
                          # **0,7203327228327229** · hit@20 **1,0**, em
                          # `src/athena/eval/metrics.py`) foram medidos no **ramo local**, com os
                          # **3 bracos** e um indice maior. O produto, com o indice e os 2 bracos seus,
                          # fica em **0,5371 / 0,41218 / 0,5429** ⇒ a **distancia do contrato e' do
                          # produto**, e nao do `k`. Duas causas, ambas medidas:
                          #   - o braco denso esta **desligado** (a cota do fornecedor esta a zero);
                          #   - **3 dos 35 casos** (q023, q029, q030) tem alvos que **nao existem** no
                          #     indice do produto — 36 de 39 alvos presentes (92,3%) e 32 de 35 casos
                          #     com todos os alvos ⇒ **o conjunto dourado e' maior do que o corpus
                          #     implantado**.
                          # ⇒ **o numero e' do dono** (a curva esta medida acima; a escolha nao e'
                          # do motor).
                          #
                          # ⚠️ **A MEDICAO DESTA TABELA E' A DO INDICE DA CAIXA.** Uma medicao
                          # com a **copia local** do indice (o `retrieval/index.sqlite` do clone, que
                          # tem 1.321 notas — outra coisa) da recall@20 0,4171 e mrr 0,36762: **nao
                          # e' o produto**. Dois indices, dois numeros ⇒ mede-se sempre no indice
                          # que o produto corre.
CANDIDATE_K = 50          # candidatos por braco (bm25 e denso). O contrato
                          # (`contracts/policy.schema.json` ->
                          # `globals.candidate_k`, max 200) ja o declarava e
                          # ninguem o lia; agora e lido em tempo de chamada.
MAX_TOKENS = 512
OVERLAP_TOKENS = 64
MIN_TOKENS = 20
CHUNK_OVERLAP_SENTENCES = 1
GRAPH_HOPS = 1
GRAPH_MAX_SEEDS = 12
GRAPH_MAX_NOTES = 40     # total expanded notes per query (hub-blowup guard)
GRAPH_WEIGHT = 0.5        # graph arm weight in RRF (measured; see design doc)

# ------------------------------------------------------------------- regex
FRONTMATTER_RE = re.compile(r"^---\r?\n([\s\S]*?)\r?\n---\r?\n?", re.M)
WIKILINK_RE = re.compile(r"\[\[([^\]\|]+?)(?:\\?\|[^\]]*?)?\]\]")
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
YAML_KEY_RE = re.compile(r"^([A-Za-z_][\w\-]*):\s*(.*)$", re.M)

# =================================================================== SCHEMA
# One file: index.sqlite. FTS5 for lexical, sqlite-vec for dense,
# plain tables for the wikilink graph and per-note metadata.
SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA synchronous  = NORMAL;
PRAGMA page_size    = 4096;
PRAGMA mmap_size    = 268435456;   -- 256 MiB
PRAGMA temp_store   = MEMORY;

-- ---------------------------------------------------------------- notes
CREATE TABLE IF NOT EXISTS notes (
  id            INTEGER PRIMARY KEY,
  path          TEXT NOT NULL UNIQUE,   -- vault-relative, forward slashes
  title         TEXT NOT NULL,
  bytes         INTEGER,
  mtime         REAL,
  frontmatter   TEXT,                   -- raw YAML block
  fm_keys       TEXT,                   -- JSON array of keys
  fm_values     TEXT,                   -- JSON map key -> value
  n_chunks      INTEGER DEFAULT 0,
  content_hash  TEXT
);
CREATE INDEX IF NOT EXISTS ix_notes_title ON notes(title);

-- --------------------------------------------------------------- chunks
-- One row per retrievable unit. `heading` is the H1/H2 that owns the row;
-- `text` is the indexed body; `embed_text` is what actually got embedded
-- (text + 1 sentence of overlap). Keeping both is what lets the overlap
-- change without a re-embed of unchanged content.
CREATE TABLE IF NOT EXISTS chunks (
  id             INTEGER PRIMARY KEY,
  note_id        INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
  seq            INTEGER NOT NULL,
  heading        TEXT,                  -- NULL for the frontmatter chunk
  heading_path   TEXT,                  -- "H1 > H2" breadcrumb
  text           TEXT NOT NULL,         -- indexed text (no overlap)
  embed_text     TEXT,                  -- text + overlap sentence
  offset         INTEGER,               -- char offset into the source file
  n_tokens       INTEGER,
  content_hash   TEXT,                  -- sha256(text)[:16]
  embed_hash     TEXT,                  -- sha256(embed_text)[:16]
  is_frontmatter INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_chunks_note  ON chunks(note_id, seq);
CREATE INDEX IF NOT EXISTS ix_chunks_hash  ON chunks(content_hash);

-- ------------------------------------------------- lexical index (FTS5)
-- unicode61 + remove_diacritics=2 folds PT accents:
--   "maturação" == "maturacao"  (measured: 28 hits either way)
-- tokenchars '_' keeps snake_case identifiers (xp_points, tech_stack) whole.
-- Separate FTS tables so bm25() column weights are independent per field.
CREATE VIRTUAL TABLE IF NOT EXISTS fts_chunk USING fts5(
  heading, body,
  tokenize = "unicode61 remove_diacritics 2 tokenchars '_'",
  content = 'chunks', content_rowid = 'id'
);

CREATE VIRTUAL TABLE IF NOT EXISTS fts_note USING fts5(
  title, alias,
  tokenize = "unicode61 remove_diacritics 2 tokenchars '_'",
  content = 'notes', content_rowid = 'id'
);

-- ------------------------------------------------- CJK bigram shard
-- unicode61 treats a run of Han characters as ONE token, so a 2-char
-- query (学习) misses while a 3-char query (机器学习) hits. Measured on
-- the real vault: '学习' -> 0 hits on the raw index, 10 on the shard.
-- This column holds each Han run expanded to overlapping bigrams.
CREATE VIRTUAL TABLE IF NOT EXISTS fts_cjk USING fts5(
  cjk_shard,
  tokenize = "unicode61 remove_diacritics 2 tokenchars '_'",
  content = 'chunks', content_rowid = 'id'
);

-- ------------------------------------------------------- wikilink graph
-- `edge_type` e a coluna que faltava: **o motivo da promessa**.
-- Sem ela, "dst_id IS NULL" e so um booleano — e uma politica que leia
-- a tabela trata igual a promessa por reparar, a nota por escrever e a
-- decisao do dono. Medido no indice vivo (2026-11-08, HEAD 8a6109e):
-- 2239 de 6231 arestas nao resolvem, e cada uma delas e um caso
-- diferente. O nome e o que o repo ja pedia: `ARCHITECTURE.md:245`
-- ("o indice nao tem `edge_type`") e `logs/verify-index.py:128,131`.
CREATE TABLE IF NOT EXISTS edges (
  src_id   INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
  dst_raw  TEXT NOT NULL,      -- target exactly as written
  dst_id   INTEGER REFERENCES notes(id) ON DELETE SET NULL,  -- resolved
  dst_norm TEXT NOT NULL,      -- casefolded, .md stripped, '/' separated
  edge_type TEXT NOT NULL      -- porquê:
                               --   exacto         o link É o path/título da nota
                               --   basename       o último segmento casa com UM título
                               --   basename+pasta o último segmento casa com VÁRIOS e a pasta decide
                               --   caminho        o link tem forma de caminho e nada casa
                               --   entidade       nome simples que nunca foi escrito
                               --   generico       nome de placeholder (Project 1, wikilinks)
                               --   ambiguo        o nome casa com VÁRIAS notas — decide o dono
);
CREATE INDEX IF NOT EXISTS ix_edges_src  ON edges(src_id);
CREATE INDEX IF NOT EXISTS ix_edges_dst  ON edges(dst_norm);
CREATE INDEX IF NOT EXISTS ix_edges_dstid ON edges(dst_id);
CREATE INDEX IF NOT EXISTS ix_edges_type ON edges(edge_type);

-- ------------------------------------------------------ dense vectors
-- ⚠️ A tabela `vec0` **saiu** daqui em 2026-11-09: vive em `SCHEMA_VEC`, e só
-- é criada quando a extensão `sqlite-vec` carregou. Motivo medido: no
-- contentor da VPS (`athena-api-1`) o `sqlite_vec` não existe, o `except`
-- abaixo imprimia *"vec_chunk table skipped"* — e depois este `executescript`
-- rebentava com `sqlite3.OperationalError: no such module: vec0`. O aviso
-- mentia: saltava o **load**, não a DDL. Ver `SCHEMA_VEC`.
--
-- ✅ **A dimensao e' a deste repo: 1536** (`embo-01`, nuvem — ADR-0048).

-- ---------------------------------------------------------- bookkeeping
CREATE TABLE IF NOT EXISTS meta (
  key   TEXT PRIMARY KEY,
  value TEXT
);
"""

# --------------------------------------------------------------- SCHEMA_VEC
#: A parte do schema que **só** existe quando a extensão `sqlite-vec` carregou.
#:
#: ⚠️ Separada do `SCHEMA` em 2026-11-09 por um defeito medido no contentor:
#: sem a extensão, o `CREATE VIRTUAL TABLE … vec0` não compila e o
#: `executescript(SCHEMA)` abortava o build inteiro — depois de o código ter
#: anunciado *"vec_chunk table skipped"*. O build morria com
#: `no such module: vec0`, e o índice **não** era construído por causa de um
#: braço (o denso) que o próprio comentário do schema diz ser o dispensável
#: (*"prefer usearch/hnswlib … keep sqlite-vec only if a single-file
#: deployment is worth 40x query latency"*).
#:
#: ⇒ sem a extensão, o índice constrói-se **sem** o braço denso, e o build diz
#: isso. Com ela, é criado como antes.
#:
#: NOTE: measured 197 ms p50 for a 1536-dim KNN over 24337 rows on the
#: original machine — it is a linear scan with per-row decode.
SCHEMA_VEC = """
CREATE VIRTUAL TABLE IF NOT EXISTS vec_chunk USING vec0(
  chunk_id INTEGER PRIMARY KEY,
  embedding FLOAT[1536]
);
"""


# ================================================================ CHUNKING
def count_tokens(text: str) -> int:
    """Whitespace token count. Same approximation the MCP Connector uses:
    loading a real BPE tokenizer just to size windows costs an order of
    magnitude and is not worth it at 512/64 window sizes."""
    return len(text.split())


def hash16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def extract_frontmatter(content: str):
    m = FRONTMATTER_RE.match(content)
    if not m:
        return None, content, 0
    return m.group(1), content[m.end():], m.end()


def split_headings(body: str, base_offset: int):
    """Split on H1/H2. H3+ stay inside their parent section."""
    sections, cur_head, cur_txt, cur_off, cursor = [], None, "", base_offset, base_offset
    for line in body.splitlines(keepends=True):
        hm = re.match(r"^(#{1,2})\s+(.*)$", line.rstrip("\r\n"))
        if hm:
            if cur_txt:
                sections.append((cur_head, cur_txt, cur_off))
            cur_head, cur_txt, cur_off = hm.group(2).strip(), line, cursor
        else:
            cur_txt += line
        cursor += len(line)
    if cur_txt:
        sections.append((cur_head, cur_txt, cur_off))
    return sections


def split_h3(section):
    head, text, off = section
    parts = re.split(r"(?m)^(###\s+.*)$", text)
    if len(parts) < 3:
        return [section]
    out, cur_off, preamble = [], off, parts[0]
    if preamble:
        out.append((head, preamble, cur_off))
        cur_off += len(preamble)
    for i in range(1, len(parts), 2):
        hl, body = parts[i], (parts[i + 1] if i + 1 < len(parts) else "")
        out.append((hl[4:].strip(), hl + body, cur_off))
        cur_off += len(hl) + len(body)
    return out if len(out) > 1 else [section]


def has_oversized_fence(text: str, max_tokens: int) -> bool:
    """A code fence bigger than max_tokens keeps its whole section atomic."""
    lines, in_fence, start = text.split("\n"), False, 0
    for i, line in enumerate(lines):
        if line.startswith("```"):
            if not in_fence:
                in_fence, start = True, i
            else:
                if count_tokens("\n".join(lines[start:i + 1])) > max_tokens:
                    return True
                in_fence = False
    return False


def table_spans(text: str):
    """Char spans of markdown table blocks (contiguous pipe rows)."""
    lines = text.split("\n")
    offs, pos = [], 0
    for line in lines:
        offs.append(pos)
        pos += len(line) + 1
    spans, i = [], 0
    while i < len(lines):
        if lines[i].strip().startswith("|"):
            j = i
            while j < len(lines) and lines[j].strip().startswith("|"):
                j += 1
            if j - i >= 2:
                last = min(j, len(lines)) - 1
                spans.append((offs[i], offs[last] + len(lines[last])))
            i = j
        else:
            i += 1
    return spans


def split_tables(text: str):
    spans = table_spans(text)
    if not spans:
        return [(text, False)]
    out, cursor = [], 0
    for s, e in spans:
        if s > cursor:
            out.append((text[cursor:s], False))
        out.append((text[s:e], True))
        cursor = e
    if cursor < len(text):
        out.append((text[cursor:], False))
    return out


def sliding_windows(text: str, heading, max_tokens: int, overlap: int):
    """Token-stride windows; the heading line repeats at the head of each
    window so every chunk carries its context."""
    prefix, body = "", text
    if heading is not None:
        nl = text.find("\n")
        if nl != -1:
            prefix, body = text[:nl + 1], text[nl + 1:]
    toks = body.split()
    if len(toks) <= max_tokens:
        return [(prefix + body, 0)]
    step = max(1, max_tokens - overlap)
    out = []
    for start in range(0, len(toks), step):
        window = toks[start:start + max_tokens]
        if not window:
            break
        out.append((prefix + " ".join(window), len(" ".join(toks[:start])) + (1 if prefix else 0)))
        if start + max_tokens >= len(toks):
            break
    return out


def emit(section, max_tokens, overlap, min_tokens, out):
    head, text, off = section
    text = text.rstrip()
    n = count_tokens(text)
    if n < min_tokens:
        return
    if n <= max_tokens:
        out.append({"heading": head, "text": text, "offset": off})
        return
    if has_oversized_fence(text, max_tokens):
        out.append({"heading": head, "text": text, "offset": off})   # code fence atomic
        return
    subs = split_h3(section)
    if len(subs) > 1:                        # H3 sub-split first
        for sub in subs:
            emit(sub, max_tokens, overlap, min_tokens, out)
        return
    parts = split_tables(text)
    if any(is_tbl for _, is_tbl in parts):    # table atomic
        cursor = off
        for part, is_tbl in parts:
            if is_tbl:
                pt = part.rstrip()
                if count_tokens(pt) >= min_tokens:
                    out.append({"heading": head, "text": pt, "offset": cursor})
            else:
                emit((head, part, cursor), max_tokens, overlap, min_tokens, out)
            cursor += len(part)
        return
    for wtext, woff in sliding_windows(text, head, max_tokens, overlap):
        out.append({"heading": head, "text": wtext, "offset": off + woff})


def last_sentence(text: str) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text.rstrip())
    return (parts[-1] or "").strip()


def chunk_note(content: str):
    """Return (chunks, ) where each chunk is a dict with heading/text/offset/
    embed_text/content_hash/embed_hash/links."""
    fm, body, body_offset = extract_frontmatter(content)
    raw = []
    if fm is not None:
        f = fm.strip()
        if count_tokens(f) >= MIN_TOKENS:
            raw.append({"heading": None, "text": f, "offset": 0, "is_frontmatter": True})
    for sec in split_headings(body, body_offset):
        emit(sec, MAX_TOKENS, OVERLAP_TOKENS, MIN_TOKENS, raw)

    for i, c in enumerate(raw):
        prev = raw[i - 1] if i else None
        overlap_text = ""
        if prev and not c.get("is_frontmatter") and not prev.get("is_frontmatter"):
            overlap_text = last_sentence(prev["text"])
        c["embed_text"] = (overlap_text + "\n" + c["text"]) if overlap_text else c["text"]
        c["content_hash"] = hash16(c["text"])
        c["embed_hash"] = hash16(c["embed_text"])
        c["n_tokens"] = count_tokens(c["text"])
        c["links"] = sorted({m.strip() for m in WIKILINK_RE.findall(c["text"])})
    return raw


def cjk_shard(text: str) -> str:
    """Expand each Han run into overlapping bigrams."""
    def repl(m):
        r = m.group(0)
        return r if len(r) == 1 else " ".join(r[i:i + 2] for i in range(len(r) - 1))
    return CJK_RUN_RE.sub(repl, text)


def norm_target(s: str) -> str:
    s = s.strip()
    if s.lower().endswith(".md"):
        s = s[:-3]
    return s.replace("\\", "/").casefold().strip()


# =================================================================== EDGES
#: Normalizacao de **correspondencia**. `norm_target` (casefold) e o que o
#: indice ja usava para resolver por path/titulo exactos; `fold` e mais
#: agressiva: dobra acentos, tira acentos e tira espacos. Sem ela a cura
#: deterministica por basename nao fecha — a diferenca entre 741 e 748
#: arestas curadas (medido no indice vivo, 2026-11-08).
def fold(s: str) -> str:
    txt = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    return "".join(txt.lower().split())


#: O link tem FORMA de caminho? (pasta, ou extensao de ficheiro)
PATHISH_RE = re.compile(r"[/\\]|\.(ps1|py|md|json|ya?ml|txt|sh|js|ts|pdf)$", re.I)
#: A extensao que se tira ao comparar o basename do link com o titulo
EXT_RE = re.compile(r"\.(ps1|py|md|json|ya?ml|txt|sh|js|ts|pdf)$", re.I)
#: Nomes de **placeholder**: a promessa nao identifica uma nota nenhuma.
#: Lista FECHADA e auditavel — muda o balde, nunca a resolucao (o fuzzy
#: "Project 1" -> "projects" (0,625) fabricaria uma aresta; a lista nao).
GENERIC_RE = re.compile(
    r"^(?:project|projeto|projecto|nota|note|untitled|sem[ _-]?titulo|todo|tbd|"
    r"xxx|example|exemplo|sample|template|placeholder|wikilinks?)"
    r"(?:[ _-]?\d+)?$",
    re.I,
)


class EdgeResolver:
    """Resolve um `[[wikilink]]` para a nota que ele promete.

    **Tres comparacoes, todas deterministicas** — sem score, sem limiar,
    sem modelo. A ordem e a politica: o mais barato e mais seguro primeiro.

      1. `exacto`          o link E o path (ou o titulo) da nota
      2. `basename`        o ULTIMO segmento do link casa com UM titulo
      3. `basename+pasta`  o ultimo segmento casa com VARIOS e a PASTA do
                           link (quantos segmentos dela aparecem no path da
                           nota) escolhe UM

    Quando nenhuma decide, a promessa e guardada **com o motivo**:

      `caminho`   o link tem forma de caminho e nada casa — a promessa
                  por reparar (a nota existe, o link aponta para outro sitio)
      `entidade`  nome simples que nunca foi escrito — a nota por escrever
      `generico`  nome de placeholder (`Project 1`, `wikilinks`)
      `ambíguo`   o nome casa com VARIAS notas e a pasta nao decide —
                  **e a decisao do dono** (o alias aprendido do M4)

    Medido no indice vivo (2026-11-08, HEAD 8a6109e): o `[[README]]` de uma
    nota que quis dizer "o README disto" resolvia para o PRIMEIRO README do
    `os.walk` — 252 arestas apontavam para um vencedor arbitrario, e a
    ordem do `os.walk` nao e a mesma em todas as maquinas. Aqui essa
    promessa passa a `ambíguo` com `dst_id` NULL: uma lacuna honesta em vez
    de uma ligacao inventada. O alcance do braco graph **cresce** na mesma
    (a cura deterministica devolve mais do que a honestidade tira).
    """

    def __init__(self, notes):
        """`notes`: iteravel de (id, path, title)."""
        self.by_path = {}
        self.by_title = defaultdict(list)
        self.path_of = {}
        for nid, path, title in notes:
            self.by_path[norm_target(path)] = nid
            self.by_title[fold(title)].append(nid)
            self.path_of[nid] = path

    def resolve(self, raw):
        """-> (dst_id | None, edge_type)"""
        r = (raw or "").strip()
        if not r:
            return None, "entidade"
        # 1 · exacto — o link E o path da nota
        nid = self.by_path.get(norm_target(r))
        if nid is not None:
            return nid, "exacto"
        # 2 · exacto — o link E o titulo, e esse titulo e UNIQUE
        cands = self.by_title.get(fold(r), [])
        if len(cands) == 1:
            return cands[0], "exacto"
        # 3 · basename, e a pasta que decide quando o basename nao decide
        segs = r.replace("\\", "/").rstrip("/").split("/")
        bn = EXT_RE.sub("", segs[-1])
        folders = segs[:-1]
        cands = self.by_title.get(fold(bn), [])
        if len(cands) == 1:
            return cands[0], "basename"
        if len(cands) > 1:
            best, winners = 0, []
            for cand in cands:
                pl = self.path_of[cand].lower().replace("\\", "/")
                score = sum(1 for seg in folders if seg.lower() and seg.lower() in pl)
                if score > best:
                    best, winners = score, [cand]
                elif score == best:
                    winners.append(cand)
            if best > 0 and len(winners) == 1:
                return winners[0], "basename+pasta"
            # O nome NAO decide ⇒ **a promessa fica sem alvo** e a decisao
            # passa para o DONO (o alias aprendido do M4). Um alvo provisorio
            # (o primeiro-vencedor, ou um desempate lexicografico) seria uma
            # ligacao inventada: medido 2026-11-08 (A/B/C/D sobre o MESMO
            # corpus, fingerprint 033da0ba53dcb6bf), o desempate muda **529
            # das 1.027** arestas ambiguas e move o conjunto dourado em
            # **1 caso de 21** ⇒ o golden set nao arbitra o desempate.
            # Custa **1 caso** de MRR (0,3500 -> 0,3024) e **0** de recall
            # (0,4762 nos tres) ⇒ um grafo com lacunas honestas e o negocio.
            return None, "ambíguo"
        # 4 · nenhum candidato: o motivo da promessa nao cumprida.
        # A FORMA decide primeiro (a peca classifica assim): um link com
        # pasta e uma promessa por reparar — a nota existe noutro sitio, ou
        # falta escreve-la nesse caminho. So um nome SEM caminho e que
        # parece placeholder e `generico`.
        if PATHISH_RE.search(r):
            return None, "caminho"
        if GENERIC_RE.match(fold(bn)):
            return None, "generico"
        return None, "entidade"


# ================================================================== BUILD
def dedupe_files(files):
    """Drop byte-identical duplicates, keeping the shallowest path.
    Returns (kept_files, dropped_count)."""
    import hashlib as _h
    best = {}
    for path in files:
        try:
            with open(path, "rb") as fh:
                digest = _h.sha256(fh.read()).hexdigest()
        except OSError:
            continue
        depth = path.count(os.sep)
        cur = best.get(digest)
        if cur is None or depth < cur[0]:
            best[digest] = (depth, path)
    kept = [v[1] for v in best.values()]
    return kept, len(files) - len(kept)


def _checkpoint_existing(db_path):
    """Fecha o indice antigo como ficheiro autossuficiente (best effort).

    Um leitor que tenha o `index.sqlite` antigo aberto em modo WAL precisa do
    `-wal` para ler correctamente. Promover por cima desse ficheiro **sem**
    esvaziar o WAL deixaria esse leitor a ler um WAL que ja nao e seu ⇒
    esvaziar primeiro, promover depois.
    """
    if not os.path.exists(db_path):
        return
    try:
        con = sqlite3.connect(db_path)
        try:
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            con.close()
    except sqlite3.Error:
        pass  # best effort: um indice que nao abre nao impede a promocao


def build(vault=VAULT, db_path=INDEX_PATH):
    """Constroi o indice e **promove-o atomicamente**.

    O rebuild faz-se para um ficheiro **temporario** e so substitui o indice
    no fim (`os.replace`) ⇒ um rebuild que falhe a meio **deixa o indice
    anterior a servir** ⇒ zero downtime por rebuild.

    A versao anterior apagava o indice **antes** de construir ⇒ um rebuild
    falhado deixava o servico **sem indice nenhum**. Era o defeito mais caro
    do desenho da VPS (`docs/app-foundation/DESIGN-prod-vps-3-servicos-2-volumes.md`,
    camada de falha **L4**) ⇒ ⇒ aqui o indice antigo vive enquanto o novo
    se constroi.
    """
    tmp_path = db_path + ".building"
    for stale in (tmp_path, tmp_path + "-wal", tmp_path + "-shm"):
        if os.path.exists(stale):
            os.remove(stale)
    con = sqlite3.connect(tmp_path)
    #: O braço denso só existe se a extensão carregar. ⚠️ Medido 2026-11-09 no
    #: contentor da VPS: sem ela, o `except` imprimia "vec_chunk table skipped"
    #: e o `executescript` do schema **inteiro** abortava com `no such module:
    #: vec0` ⇒ o índice não era construído por causa de um braço dispensável.
    #: Agora a DDL do `vec0` vive em `SCHEMA_VEC` e só corre quando a extensão
    #: carregou — o aviso passa a ser verdade.
    vec_ok = False
    try:
        import sqlite_vec
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)
        vec_ok = True
    except Exception as e:  # sem a extensão: sem vec0, e o indice constroi-se
        print(f"WARNING: sqlite-vec unavailable ({e}); indice construido SEM o braco denso")
    con.executescript(SCHEMA)
    if vec_ok:
        con.executescript(SCHEMA_VEC)
    t0 = time.perf_counter()

    files = []
    for dp, dns, fns in os.walk(vault, topdown=True):
        dns[:] = [d for d in dns if d not in (".obsidian", ".trash", ".git", "_attachments")]
        for f in fns:
            if f.lower().endswith(".md"):
                files.append(os.path.join(dp, f))

    # Deduplicate byte-identical notes.
    # Measured on the real vault: 815 of 2172 notes (37.5%) are byte-identical
    # copies living under a nested `notas_estudo/notas_estudo/` sync artifact
    # (814 identical, 1 differing). Indexing both halves the corpus for no
    # recall gain and makes every result appear twice.
    files, dup_count = dedupe_files(files)
    print(f"deduplicated {dup_count} byte-identical notes; indexing {len(files)}")

    total_chunks, edges = 0, 0
    next_chunk_id = 1
    contents = {}          # path -> decoded text, read ONCE
    processed = 0
    for path in files:
        processed += 1
        try:
            raw = open(path, "rb").read()
            content = raw.decode("utf-8", errors="replace")
        except OSError:
            continue
        contents[path] = content
        st = os.stat(path)
        rel = os.path.relpath(path, vault).replace("\\", "/")
        title = os.path.splitext(os.path.basename(path))[0]
        chunks = chunk_note(content)
        fm, _, _ = extract_frontmatter(content)
        keys, values = [], {}
        if fm:
            for k, v in YAML_KEY_RE.findall(fm):
                keys.append(k)
                values.setdefault(k, v.strip())
        cur = con.execute(
            "INSERT INTO notes(path,title,bytes,mtime,frontmatter,fm_keys,fm_values,n_chunks,content_hash)"
            " VALUES(?,?,?,?,?,?,?,?,?)",
            (rel, title, len(raw), st.st_mtime, fm, json.dumps(keys), json.dumps(values),
             len(chunks), hash16(content)))
        nid = cur.lastrowid
        # Explicit chunk ids so we can batch-insert chunks + both FTS
        # indexes without a last_insert_rowid() round trip per chunk
        # (48k round trips -> 3 executemany calls per note).
        crows, frows, crows_cjk = [], [], []
        for seq, c in enumerate(chunks):
            cid = next_chunk_id
            next_chunk_id += 1
            crows.append((cid, nid, seq, c["heading"], None, c["text"], c["embed_text"],
                          c["offset"], c["n_tokens"], c["content_hash"], c["embed_hash"],
                          1 if c.get("is_frontmatter") else 0))
            frows.append((cid, c["heading"] or "", c["text"]))
            if CJK_RUN_RE.search(c["text"]):
                crows_cjk.append((cid, cjk_shard(c["text"])))
        con.executemany(
            "INSERT INTO chunks(id,note_id,seq,heading,heading_path,text,embed_text,offset,"
            "n_tokens,content_hash,embed_hash,is_frontmatter)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", crows)
        con.executemany("INSERT INTO fts_chunk(rowid,heading,body) VALUES(?,?,?)", frows)
        if crows_cjk:
            con.executemany("INSERT INTO fts_cjk(rowid,cjk_shard) VALUES(?,?)", crows_cjk)
        total_chunks += len(chunks)
        if len(files) and (processed % 200 == 0):
            con.commit()
            print(f"  ...{processed}/{len(files)} notes, {total_chunks} chunks", flush=True)

    # A resolucao das arestas so pode acontecer DEPOIS de indexar todas as
    # notas: o resolver precisa da **cardinalidade** de cada nome (quantas
    # notas se chamam "README"?) para saber se um link decide alguma coisa
    # ou se e a DECISAO DO DONO. O `setdefault` do indice antigo perdia essa
    # informacao — o primeiro a aparecer ficava com o nome, e o resto
    # apontava para ele em silencio.
    resolver = EdgeResolver(con.execute("SELECT id, path, title FROM notes").fetchall())
    by_type = Counter()
    resolved = 0
    for nid, rel, title in con.execute("SELECT id,path,title FROM notes"):
        content = contents.get(os.path.join(vault, rel.replace("/", os.sep)))
        if content is None:
            continue
        edge_rows = []
        for m in WIKILINK_RE.finditer(content):
            raw = m.group(1).strip()
            if not raw:
                continue
            dst_id, edge_type = resolver.resolve(raw)
            edge_rows.append((nid, raw, dst_id, norm_target(raw), edge_type))
            by_type[edge_type] += 1
            if dst_id is not None:
                resolved += 1
            edges += 1
        if edge_rows:
            con.executemany(
                "INSERT INTO edges(src_id,dst_raw,dst_id,dst_norm,edge_type) VALUES(?,?,?,?,?)",
                edge_rows)

    con.execute("INSERT INTO fts_note(rowid,title,alias) SELECT id,title,path FROM notes")
    con.commit()
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.execute("PRAGMA optimize")
    con.commit()
    con.execute("VACUUM")
    con.commit()
    build_s = time.perf_counter() - t0
    con.close()

    # --- a promocao: atomica, e so agora ---------------------------------
    # O indice antigo continua a servir durante TODO o rebuild: so este
    # `os.replace` troca o ficheiro, e e atomico no mesmo sistema de
    # ficheiros ⇒ nao ha janela em que o ficheiro nao existe.
    _checkpoint_existing(db_path)
    os.replace(tmp_path, db_path)
    for suffix in ("-wal", "-shm"):
        stale = db_path + suffix
        if os.path.exists(stale):
            os.remove(stale)

    print(f"notes={len(files)} chunks={total_chunks} edges={edges} build={build_s:.0f}s")
    # A promessa, por motivo — a pergunta que a coluna nova torna
    # respondivel: `SELECT edge_type, COUNT(*) FROM edges GROUP BY edge_type`
    # ⚠️ a contagem de "cumpridas" e pelo **`dst_id`**, nao pela etiqueta:
    # um `ambíguo` com alvo provisorio TEM `dst_id` ⇒ contar pela etiqueta
    # mentia (achado 2026-11-08, no A/B das tres resolucoes).
    cumpridas = resolved
    print(f"  arestas cumpridas={cumpridas}  nao cumpridas={edges - cumpridas}")
    for k, v in by_type.most_common():
        print(f"    {k:<16} {v:>6}")
    for suffix in ("", "-wal", "-shm"):
        p = db_path + suffix
        if os.path.exists(p):
            print(f"  {os.path.basename(p):<16} {os.path.getsize(p)/1024/1024:>8.2f} MiB")
    return db_path


# ================================================================== QUERY
def build_match_expr(q: str) -> tuple[str, bool]:
    """Return (fts5 MATCH expression, has_cjk). CJK runs become bigram
    phrases so 2-char Han queries hit the shard index."""
    terms, has_cjk = [], False
    for tok in re.findall(r'"[^"]*"|\S+', q):
        tok = tok.strip('"')
        if not tok:
            continue
        if CJK_RUN_RE.search(tok):
            has_cjk = True
            def repl(m):
                r = m.group(0)
                return r if len(r) == 1 else " ".join(f'"{r[i:i+2]}"' for i in range(len(r)-1))
            terms.append(CJK_RUN_RE.sub(repl, tok))
        else:
            terms.append(f'"{tok}"')
    return (" OR ".join(terms) if terms else '""'), has_cjk


def bm25_arm(con, q: str, limit=CANDIDATE_K, weights=(5.0, 1.0)):
    """Lexical arm. Uses OR so multi-word questions do not collapse to zero
    rows (measured: 'maturacao poreless embeddings' -> 0 hits with the
    default AND semantics, 50 with OR)."""
    expr, has_cjk = build_match_expr(q)
    out = {}
    if expr and expr != '""':
        rows = con.execute(
            f"SELECT rowid, bm25(fts_chunk, {weights[0]}, {weights[1]}) s "
            "FROM fts_chunk WHERE fts_chunk MATCH ? ORDER BY s LIMIT ?",
            (expr, limit)).fetchall()
        for rank, (rowid, s) in enumerate(rows, 1):
            out[rowid] = (rank, s)
    if has_cjk:
        rows = con.execute(
            "SELECT rowid FROM fts_cjk WHERE fts_cjk MATCH ? LIMIT ?",
            (expr, limit)).fetchall()
        for rank, (rowid,) in enumerate(rows, 1):
            out.setdefault(rowid, (rank, 0.0))
    return out


def vector_arm(conn, qvec, limit=CANDIDATE_K):
    """Dense arm. Usual shape: usearch/hnswlib ANN, or sqlite-vec linear scan.
    Returns {chunk_id: (rank, distance)}.

    ⚠️ **O `qvec` tem de ser serializado.** O `vec0` compara contra um blob
    float32; passar uma lista Python levanta `sqlite3.ProgrammingError` e o
    `except` abaixo devolvia `{}` em silencio ⇒ o braco denso nunca contribuia,
    mesmo com a tabela cheia. Medido a 2026-11-09: `vec_chunk` com 16.449
    vectores e `vector_hits=0`, `vector_ms=0,08` (demasiado rapido para um KNN
    real). Aceita lista OU bytes, para nao obrigar o chamador a saber disto.
    """
    try:
        import sqlite_vec

        con = conn
        con.enable_load_extension(True)
        sqlite_vec.load(con)
        con.enable_load_extension(False)

        payload = qvec
        if not isinstance(qvec, (bytes, bytearray, memoryview)):
            payload = sqlite_vec.serialize_float32(list(qvec))

        rows = con.execute(
            "SELECT chunk_id, distance FROM vec_chunk WHERE embedding MATCH ? AND k=?",
            (payload, limit)).fetchall()
        return {cid: (r, d) for r, (cid, d) in enumerate(rows, 1)}
    except Exception:
        return {}


def rrf(rank_lists, k: int | None = None) -> dict:
    """Reciprocal Rank Fusion.
        RRFscore(d) = sum_i  w_i / (k + rank_i(d))
    Cormack, Clarke & Buttcher, SIGIR 2009 - k=60 fixed in the paper.

    `rank_lists` is a list of (mapping, weight). Each mapping is either
    {doc: (rank, raw_score)} - an arm's own ranking - or {doc: rrf_score},
    an already-fused ranking being re-fused with another arm.

    **O `k` e' lido EM TEMPO DE CHAMADA** (`k=None` => o global `RRF_K`), e
    nao ligado em tempo de definicao. Era `k: int = RRF_K`, o que tornava a
    constante imutavel a partir de fora — e era o motivo exacto pelo qual o
    Eixo `rrf_k` estava BLOQUEADO no perfil (`eval/profile.py`). Medido a
    2026-11-09: `k=15` (medido no conjunto dourado) da `mrr 0,4852` para
    `0,6791`. O `DESIGN.md` §5.1 previa exactamente esta condicao — "Keep 60
    unless you have a labelled set to tune against".
    """
    k = RRF_K if k is None else k
    scores = {}
    for lst, w in rank_lists:
        for doc, val in lst.items():
            if isinstance(val, tuple):
                rank = val[0]
            else:
                # already-fused value: recover its equivalent rank
                rank = 1.0 / (val / w) - k if val > 0 else float(len(lst) + 1)
            scores[doc] = scores.get(doc, 0.0) + w / (k + rank)
    return scores


def graph_arm(con, seed_note_ids, hops=GRAPH_HOPS, max_seeds=GRAPH_MAX_SEEDS, stats=None):
    """Wikilink expansion. Returns {note_id: hop_distance} for notes reachable
    from the seeds.

    Bounded twice, and both bounds are necessary:
      - `max_seeds` caps the frontier per hop, so one hub note (the vault's
        top hubs have 170 outgoing links) cannot inject 170 candidates.
      - `GRAPH_MAX_NOTES` caps the total expansion size, because the
        frontier cap alone still allowed 142 reachable notes from 12 seeds
        when several seeds were hub-adjacent.

    `stats` (opcional) recebe `edges_traversed` e `notes_reached` — a contagem
    que o motor **ja faz** e que a casca expunha como `0` literal.
    """
    seen = set(seed_note_ids)
    frontier = list(seed_note_ids)[:max_seeds]
    out = {}
    edges_seen = 0
    hub_capped = len(seed_note_ids) > max_seeds
    for hop in range(1, hops + 1):
        if not frontier or len(out) >= GRAPH_MAX_NOTES:
            break
        ph = ",".join("?" * len(frontier))
        nxt = []
        rows = con.execute(
            f"SELECT DISTINCT dst_id FROM edges WHERE src_id IN ({ph}) "
            "AND dst_id IS NOT NULL", frontier).fetchall()
        for (nid,) in rows:
            edges_seen += 1
            if nid not in seen:
                seen.add(nid)
                out[nid] = hop
                nxt.append(nid)
                if len(out) >= GRAPH_MAX_NOTES:
                    hub_capped = True
                    break
        if len(nxt) > max_seeds:
            hub_capped = True
        frontier = nxt[:max_seeds]
    if stats is not None:
        stats["edges_traversed"] = edges_seen
        stats["notes_reached"] = len(out)
        stats["hub_capped"] = hub_capped
    return out


def search(con, q: str, qvec=None, k=10, weights=(5.0, 1.0)):
    """Full hybrid retrieval: BM25 + dense -> RRF -> graph expansion -> RRF.

    O `RRF_K` e o `CANDIDATE_K` sao lidos EM TEMPO DE CHAMADA (globais do
    modulo), como o `GRAPH_WEIGHT` — e' o que permite ao perfil
    (`eval/profile.py`) mexer neles sem mudar a assinatura do motor promovido.
    """
    t0 = time.perf_counter()
    bm = bm25_arm(con, q, limit=CANDIDATE_K, weights=weights)
    t_bm = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    vec = vector_arm(con, qvec, limit=CANDIDATE_K) if qvec is not None else {}
    t_vec = (time.perf_counter() - t1) * 1000

    fused = rrf([(bm, 1.0), (vec, 1.0)])
    # rank map of the fused list, so the graph arm can be fused as a peer
    fused_rank = {doc: (r, 0.0) for r, (doc, _s) in
                  enumerate(sorted(fused.items(), key=lambda x: -x[1]), start=1)}

    # graph expansion over the top notes of the fused list.
    # Look up note ids ONLY for the candidate chunks - loading the full
    # chunk->note map (24k rows) on every query cost ~10 ms.
    top = sorted(fused.items(), key=lambda x: -x[1])[:GRAPH_MAX_SEEDS]
    top_ids = [c for c, _ in top]
    chunk_note = {}
    if top_ids:
        ph = ",".join("?" * len(top_ids))
        chunk_note = dict(con.execute(
            f"SELECT id, note_id FROM chunks WHERE id IN ({ph})", top_ids))
    seeds = list({chunk_note[c] for c in top_ids if c in chunk_note})
    t2 = time.perf_counter()
    gstats: dict = {}
    gnotes = graph_arm(con, seeds, stats=gstats)
    t_graph = (time.perf_counter() - t2) * 1000

    # every chunk of a graph-expanded note becomes a weak candidate
    gchunks = {}
    if gnotes:
        ph = ",".join("?" * len(gnotes))
        for r, (cid, nid) in enumerate(con.execute(
                f"SELECT c.id, c.note_id FROM chunks c WHERE c.note_id IN ({ph})",
                list(gnotes)), start=1):
            gchunks[cid] = (r, 0.0)
    fused2 = rrf([(fused_rank, 1.0), (gchunks, GRAPH_WEIGHT)])

    # Hydrate ONLY the top-k chunks. Loading all 24k rows to serve 10
    # results was the dominant cost (measured 200 ms per query).
    ranked = sorted(fused2.items(), key=lambda x: -x[1])[:k]
    results = []
    if ranked:
        ph = ",".join("?" * len(ranked))
        hyd = {r[0]: r for r in con.execute(
            f"SELECT c.id, c.note_id, n.path, c.heading, c.text, c.offset, c.content_hash "
            f"FROM chunks c JOIN notes n ON n.id=c.note_id WHERE c.id IN ({ph})",
            [c for c, _ in ranked])}
        for cid, score in ranked:
            r = hyd.get(cid)
            if not r:
                continue
            results.append({
                "chunk_id": cid, "note_id": r[1], "path": r[2], "heading": r[3],
                "text": r[4], "offset": r[5], "rrf_score": round(score, 6),
                "from_graph": cid in gchunks,
                # o rank de CADA braco (1-based; null = o braco nao trouxe o
                # chunk). Os tres bracos partilham o espaco de chaves do
                # chunk_id (o `fts_chunk` tem content_rowid='id') ⇒ o rank e
                # sempre sobre o MESMO chunk, nunca uma contagem paralela.
                "rank_bm25": bm[cid][0] if cid in bm else None,
                "rank_dense": vec[cid][0] if cid in vec else None,
                "rank_graph": gchunks[cid][0] if cid in gchunks else None,
                # a VERSAO lida: sha256(texto_do_chunk)[:16], calculado na
                # construcao do indice. Se o texto mudar, o hash muda.
                "content_hash": r[6],
            })
    return results, {
        "bm25_ms": round(t_bm, 2), "vector_ms": round(t_vec, 2),
        "graph_ms": round(t_graph, 2),
        "total_ms": round((time.perf_counter() - t0) * 1000, 2),
        "bm25_hits": len(bm), "vector_hits": len(vec), "graph_notes": len(gnotes),
        "edges_traversed": gstats.get("edges_traversed", 0),
        "graph_notes_reached": gstats.get("notes_reached", 0),
        "seeds": len(seeds),
    }


if __name__ == "__main__":
    import sys
    if "--build" in sys.argv:
        build()
    else:
        con = sqlite3.connect(INDEX_PATH)
        for q in sys.argv[1:] or ["embedding vector dimensions", "学习",
                                  "maturacao embeddings", "kubernetes deployment"]:
            res, stats = search(con, q)
            print(f"\n>>> {q!r}  {stats}")
            for r in res[:5]:
                print(f"    {r['rrf_score']:.5f}  {r['path'][:58]:<58} "
                      f"{str(r['heading'])[:22]:<22} {'[graph]' if r['from_graph'] else ''}")

# --------------------------------------------------------------------------
# NOTA 2026-11-11 — este motor e' o RAMO DA NUVEM; o substrato corre local
# --------------------------------------------------------------------------
#
# ⚠️ **Este ficheiro e' o ramo de PRODUTO** (o que corre na caixa) e diz-lo
# e' o que impede a confusao com a copia do substrato:
#
# | | este repo (produto) | o substrato (cockpit) |
# |---|---|---|
# | provider | MiniMax `embo-01`, **nuvem** | `BAAI/bge-m3`, **local** |
# | dimensao | **1536** | **1024** |
# | onde vive | o indice da caixa (`/state/index.sqlite`) | o indice do cockpit |
# | quem embebe | `retrieval/embeber-corpus.py` | `athena/retrieval/embed_index.py` |
#
# A decisao que mudou de dono em 2026-11-10 e' a **ADR-0048**: o produto
# embebe na nuvem. Quando os dois ramos divergem no provider, **o produto
# ganha** — e por isso o `EMBED_DIM`/`EMBED_MODEL` daqui sao 1536/`embo-01`.
#
# ✅ **O QUE A RECONCILIACAO D-4 (2026-11-11) TROUXE PARA C:**
#
# Do ramo local, que **nao** existia aqui:
#   - a coluna `edge_type` na tabela `edges` (+ o indice `ix_edges_type`);
#   - o `EdgeResolver` e o `fold()` — a resolucao das arestas passa a dizer
#     **como** foi cumprida (`exacto`, `basename`, `basename+pasta`) ou
#     **porque nao** foi (`caminho`, `entidade`, `generico`, `ambíguo`);
#   - `RRF_K = 15` e `CANDIDATE_K = 50`, lidos **em tempo de chamada** (o `k`
#     ligado em tempo de definicao era o que bloqueava o eixo `rrf_k` no perfil
#     de `eval/profile.py`);
#   - o `build()` passa a resolver as arestas **depois** de indexar todas as
#     notas (o resolver precisa da cardinalidade de cada nome).
#
# **Deste lado, que o outro nao tinha:** o provider da nuvem, o `SCHEMA_VEC`
# separado (o `vec0` fora do `SCHEMA`), o caminho por env
# (`ATHENA_VAULT_ROOT`/`ATHENA_INDEX_PATH`) e o guarda `vec_ok`.
#
# ⛔ **O QUE AINDA ESTA POR DEVOLVER:** a copia do substrato
# (`athena/retrieval/vaultsearch.py`) continua a existir e a correr **local**,
# porque o indice do cockpit e' em `bge-m3` e mede-se la. As duas copias
# divergem agora **pelo provider e so pelo provider** — e nao ha gate de drift
# entre elas (o portao C3 cobre o `CONTRACT.md` e o `product.md`, nao o codigo).
# ⇒ **divida declarada:** o motor tem **duas casas** ate haver o gate.
