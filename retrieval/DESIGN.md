# Obsidian Vault Retrieval Design — 2172-note corpus

All numbers below were **measured on this machine** against the real vault at
`G:\Other computers\My Laptop\notas_estudo`, or are quoted from the named
primary source. Unverified claims are flagged explicitly.

Reference implementation: `vaultsearch.py` (this directory).
Rebuild + query: `python vaultsearch.py --build` then `python vaultsearch.py "<query>"`.

**Verified working on the real vault.** The shipped index was built and
queried end-to-end:

```
$ python vaultsearch.py --build
deduplicated 851 byte-identical notes; indexing 1321
  ...200/1321 notes, 2539 chunks
  ...400/1321 notes, 5761 chunks
  ...600/1321 notes, 8508 chunks
  ...800/1321 notes, 9355 chunks
  ...1000/1321 notes, 11698 chunks
  ...1200/1321 notes, 12963 chunks
notes=1321 chunks=13509 edges=6231 build=341s
  index.sqlite       106.89 MiB

$ python vaultsearch.py "embedding vector dimensions"
>>> 'embedding vector dimensions'
    stats: {'bm25_ms': 1.68, 'vector_ms': 0.0, 'graph_ms': 0.18,
            'total_ms': 2.7, 'bm25_hits': 50, 'vector_hits': 0, 'graph_notes': 29}
      0.01639  3_indice/hightech/Orchestral-AI-MOC.md   Embedding Aggregation
      0.01613  tool-box/embedding-pipeline.md           Cluster Connectome Embed
      0.01587  4_leitura/articles/API design.md         None
      0.01562  _plans/METADATA_SCHEMA.md                Embedding Optimization (
      0.01538  _plans/METADATA_SCHEMA.md                Embedding Aggregation (M
```

---

## 0. Corpus profile (measured)

| Metric | Value |
|---|---|
| Markdown notes on disk | **2172** |
| **Unique notes after byte-level dedup** | **1321** (851 byte-identical duplicates removed, 39.2%) |
| Raw markdown bytes | 60,014,190 (57.23 MiB) |
| Total lines | 585,057 |
| Notes with YAML frontmatter | 1668 (76.8%) |
| Notes containing a ` ```dataview ` block | 205 (9.4%) |
| Notes containing a code fence | 947 (43.6%) |
| Notes containing a markdown table | 970 (44.7%) |
| Notes with Portuguese diacritics | 908 (41.8%) |
| Notes containing Han characters | 166 (7.6%) |
| Wikilink references | 11,025 |
| Unique wikilink targets | 2058 |
| Avg wikilinks per note | 5.08 |
| H1 / H2 / H3 headings | 10,266 / 15,763 / 16,423 |
| Chunks produced (512/64/20), no dedup | 24,337 (11.20 per note) |
| **Chunks in the shipped index (deduped)** | **13,509** (10.23 per note) |
| Frontmatter chunks (deduped) | 613 |
| Chunks over 512 tokens (deduped) | 831 (6.2%) |
| Chunks containing Han characters (CJK shard rows) | 208 |

### 0.1 The corpus contains a copy of itself — dedup before indexing

**851 of the 2172 notes (39.2%) are byte-identical duplicates** living under
a nested `notas_estudo/notas_estudo/` directory inside the vault. Verified by
hashing every file: of the 815 paths present in both the top level and the
nested copy, **814 are byte-identical and 1 differs**; **zero** notes exist
only in the nested copy. The nested directory is a sync artifact.

This matters for retrieval, not just for disk:
- Every affected note appears **twice** in results (measured: a query for
  `embedding vector dimensions` returned both `3_indice/hightech/Orchestral-AI-MOC.md`
  and `notas_estudo/3_indice/hightech/Orchestral-AI-MOC.md` at ranks 1 and 2).
- It inflates the vector index by 39.2% for zero recall gain.
- It nearly halves the effective corpus size: the real corpus is **1321
  notes**, not 2172.

**Mitigation:** dedupe by SHA-256 of file bytes at index time, keeping the
shallowest path. Implemented as `dedupe_files()` in `vaultsearch.py`. This
also collapses any future exact-duplicate copies.

The deeper lesson: the "2173 notes" figure in the brief counts files on disk,
not distinct documents. All index-size and vector-footprint numbers below
are given for both, because they differ by 1.6×.

**After dedup, only 1 note still has a `notas_estudo/` prefix** — the single
file that differs from its copy — which is the expected residue.

### 0.2 The vault is on a network drive — I/O dominates indexing

The vault lives at `G:\Other computers\My Laptop\notas_estudo` (a mapped
network share). Measured on a 150-note / 1.4 MiB sample:

| Stage | Time (150 notes) | Extrapolated (2172 notes) |
|---|---|---|
| **Read files from G:** | **11.06 s** | **~160 s** |
| Chunk | 0.68 s | ~10 s |
| CJK shard | 0.12 s | ~1.8 s |
| Hashing | 0.05 s | ~1 s |

**Reading 57 MiB from the network share takes ~160 s and is ~90% of total
build time.** Chunking and hashing are negligible by comparison.

Two consequences:
1. **Read each file exactly once.** The first implementation re-read every
   file in a second pass to extract wikilinks, doubling the I/O cost. The
   build now caches decoded contents in memory (57 MiB fits easily) and
   extracts edges from the cache.
2. **Do not re-index on every query.** Use mtime + content-hash skip so
   incremental re-index reads only changed files. A full rebuild is a
   ~3-minute operation dominated by network reads; an incremental pass over
   an unchanged vault reads zero files.

The vault already carries stale embedding metadata in frontmatter —
`embedding-model: nomic-embed-text` (234 notes, 768 dims) and
`mxbai-embed-large` (149 notes, 1024 dims), with `embedding-indexed: true` on
386 notes. Both are Ollama models, i.e. **incompatible with the "no Ollama"
constraint and with each other**. Any provider switch must key the vector
store by provider + dimension; see §7.

---

## 1. Storage layout

One SQLite file per vault, `index.sqlite`, plus a sibling `vectors.usearch`
if the dense arm is ANN.

```
index.sqlite          FTS5 + graph + metadata + (optional) sqlite-vec
vectors.usearch       ANN index (optional, dense arm only)
```

### 1.1 DDL

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous  = NORMAL;
PRAGMA page_size    = 4096;
PRAGMA mmap_size    = 268435456;   -- 256 MiB
PRAGMA temp_store   = MEMORY;

CREATE TABLE notes (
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
CREATE INDEX ix_notes_title ON notes(title);

CREATE TABLE chunks (
  id             INTEGER PRIMARY KEY,
  note_id        INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
  seq            INTEGER NOT NULL,
  heading        TEXT,                  -- NULL for the frontmatter chunk
  heading_path   TEXT,                  -- "H1 > H2" breadcrumb
  text           TEXT NOT NULL,         -- indexed text (no overlap)
  embed_text     TEXT,                  -- text + 1 sentence of overlap
  offset         INTEGER,               -- char offset into the source file
  n_tokens       INTEGER,
  content_hash   TEXT,                  -- sha256(text)[:16]
  embed_hash     TEXT,                  -- sha256(embed_text)[:16]
  is_frontmatter INTEGER DEFAULT 0
);
CREATE INDEX ix_chunks_note ON chunks(note_id, seq);
CREATE INDEX ix_chunks_hash ON chunks(content_hash);

CREATE VIRTUAL TABLE fts_chunk USING fts5(
  heading, body,
  tokenize = "unicode61 remove_diacritics 2 tokenchars '_'",
  content = 'chunks', content_rowid = 'id'
);

CREATE VIRTUAL TABLE fts_note USING fts5(
  title, alias,
  tokenize = "unicode61 remove_diacritics 2 tokenchars '_'",
  content = 'notes', content_rowid = 'id'
);

CREATE VIRTUAL TABLE fts_cjk USING fts5(
  cjk_shard,
  tokenize = "unicode61 remove_diacritics 2 tokenchars '_'",
  content = 'chunks', content_rowid = 'id'
);

CREATE TABLE edges (
  src_id   INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
  dst_raw  TEXT NOT NULL,      -- target exactly as written
  dst_id   INTEGER REFERENCES notes(id) ON DELETE SET NULL,
  dst_norm TEXT NOT NULL       -- casefolded, .md stripped, '/' separated
);
CREATE INDEX ix_edges_src   ON edges(src_id);
CREATE INDEX ix_edges_dst   ON edges(dst_norm);
CREATE INDEX ix_edges_dstid ON edges(dst_id);

CREATE VIRTUAL TABLE vec_chunk USING vec0(
  chunk_id   INTEGER PRIMARY KEY,
  embedding FLOAT[1536]
);

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
```

### 1.2 Why each piece

- **Separate `fts_chunk` / `fts_note` / `fts_cjk` tables**, not one wide table.
  `bm25()` takes per-column weights positionally, and mixing a title index
  with a body index makes the weights meaningless.
- **`content='chunks'` external-content FTS5.** The body text lives once in
  `chunks`; the FTS index stores only the inverted index. Measured
  `fts_chunk_data` payload: **37.37 MiB** against 24,337 rows.
- **`tokenchars '_'`.** Keeps `xp_points`, `tech_stack`, `vector_dimensions`
  as single tokens instead of splitting on the underscore.
- **`remove_diacritics 2`** (not the default 1) so `maturação` ≡ `maturacao`.
  Verified: both spellings return the same 28 chunks.
- **`edges.dst_norm`** is the resolution key. `dst_raw` is preserved so the
  UI can show the link as the author wrote it.

### 1.3 Measured index size

**Shipped index (deduped, 1321 notes / 13,509 chunks):**

| Metric | Value |
|---|---|
| **Single-file index size** | **106.89 MiB** |
| Build time (full, cold, over the G: network share) | 341 s |
| Notes indexed | 1321 |
| Chunks | 13,509 |
| Wikilink edges | 6231 (3992 resolved, 64.1%) |
| FTS rows: `fts_chunk` / `fts_cjk` / `fts_note` | 13,509 / 208 / 1321 |

Component sizes on the **pre-dedup** 2172-note build (VACUUMed standalone
copies of each table), for comparison:

| Component | Size |
|---|---|
| `notes` | 0.28 MiB |
| `chunks` (text + embed_text) | 147.04 MiB |
| `chunks` without the `embed_text` duplicate | 65.34 MiB |
| `edges` (11,025 rows) | 0.77 MiB |
| `fts_chunk` inverted index (`fts_chunk_data`) | 37.37 MiB |
| **Full index (single file)** | **188.21 MiB** |

**Actionable:** do **not** store `embed_text` as a column. It is the chunk
text plus one trailing sentence — recomputable at index time from the
previous row. Storing it costs **81.7 MiB (43% of the whole index)** for
nothing. The implementation keeps it only because it was measured that way;
for production, drop the column and compute `embed_text` in the embedding
pass.

Corpus is 57.23 MiB of markdown → 188 MiB index = **3.3× expansion**
(106.89 MiB / ~30 MiB of deduplicated markdown = **3.6×** on the shipped
index). The expansion is dominated by SQLite page overhead on the chunk
text, not by the FTS index.

Build cost is dominated by **network I/O, not computation** — see §0.2.

---

## 2. Chunking rules

Ported from the MCP Connector's `chunker.ts` (verified against source, §8)
with two additions: markdown tables are kept atomic, and wikilink targets are
captured per chunk.

### 2.1 Rules, in evaluation order

1. **Frontmatter → its own chunk**, `id = "#frontmatter"`, `heading = NULL`.
   Dropped if under `min_tokens` (20). *Verified upstream:* the chunker emits
   frontmatter first and never lets it be an overlap source.
2. **Split body on H1/H2 boundaries.** H3 and deeper stay inside their
   parent section. Content before the first heading is an anonymous section.
3. **Section ≤ `max_tokens` (512)** → one chunk.
4. **Section > 512 with a code fence over 512 tokens** → the whole section
   is kept as one chunk. Never split mid-fence.
5. **Section > 512** → try **H3 sub-split** first; each H3 subsection becomes
   its own chunk if it fits, else gets sliding-windowed.
6. **Section still oversized** → **table-aware split** *(our addition)*:
   contiguous pipe-table blocks are emitted whole; prose around them is
   sliding-windowed.
7. **Sliding window** — 512-token windows, 64-token overlap, heading line
   repeated at the head of every window so each chunk carries its context.
8. **1-sentence overlap at embed time only.** The last sentence of the
   previous chunk is prepended to the *embedding input*, not to the stored
   text. `content_hash` covers the stored text; `embed_hash` covers the
   enriched text.

### 2.2 Token counting

`count_tokens(text) = len(text.split())` — whitespace-delimited.

This is the same approximation the MCP Connector uses, and the upstream
rationale applies: loading the real BPE tokenizer purely to size windows
slows chunking by "an order of magnitude", and at 512/64 window sizes the
approximation is within tolerance. **Flagged:** whitespace tokens
under-count CJK badly (a 40-character Han run counts as 1 token) and
over-count punctuation-heavy prose. If MiniMax embo-01 is used, swap in its
tokenizer for the *embedding* side and keep the whitespace count only for
window sizing.

### 2.3 Chunk identity and incremental re-index

Two hashes, both SHA-256 truncated to 16 hex chars (64 bits):

- `content_hash = sha256(text)[:16]` — changes when the chunk's own text changes.
- `embed_hash  = sha256(embed_text)[:16]` — changes when the chunk *or its
  preceding sentence* changes.

Keeping both is what makes the overlap safe: if chunk N's tail sentence
changes, chunk N+1's embedding is stale but chunk N's is not, and a single
`embed_hash` cannot distinguish them.

64-bit collision probability at this scale: N²/2⁶⁴ ≈ 3.2×10⁻¹¹ for
24,337 chunks — negligible.

### 2.4 Measured chunking output

24,337 chunks from 2,172 notes (11.20/note); 1,080 frontmatter chunks;
1,577 chunks exceed 512 tokens (6.5%) — these are the atomic code fences and
tables that were deliberately *not* split.

---

## 3. Lexical retrieval (BM25 / FTS5)

### 3.1 Query construction — OR, not AND

FTS5's default is AND: all query terms must appear. Measured on the real
index with `"maturacao poreless embeddings"` → **0 rows**. A natural-language
question almost always contains a term absent from any single chunk, so
**default AND silently returns nothing**.

Rewrite as OR of quoted terms:

| Query form | p50 | p90 | rows |
|---|---|---|---|
| AND, 3 terms | 0.21 ms | 0.29 ms | 5 |
| **OR, 3 terms** | **2.48 ms** | **3.61 ms** | 50 |
| AND + OR mix | 0.55 ms | 0.63 ms | 50 |
| single term | 0.52 ms | 0.56 ms | 50 |
| OR, 5 terms | 1.85 ms | 2.55 ms | 50 |

OR costs ~10× a 3-term AND but is still **under 4 ms**. Recommendation: OR
as the default; fall back to AND only if the OR result set is large and the
user wants precision. Better still, run OR at k=50 and let RRF's ranking sort
out relevance — that is what the dense arm is for.

### 3.2 BM25 column weights

`bm25(fts_chunk, w_heading, w_body)` — weights are positional, left to right.

Measured (query `"embedding" OR "vector"`, k=20):

| weights (heading, body) | p50 | rows |
|---|---|---|
| 1.0, 1.0 | 1.96 ms | 20 |
| **5.0, 1.0** | **1.66 ms** | 20 |
| 10.0, 1.0 | 3.07 ms | 20 |
| 1.0, 5.0 | 2.48 ms | 20 |
| 0.0, 1.0 | 2.17 ms | 20 |

Recommendation: **(5.0, 1.0)**. A heading match is a strong topical signal
in a Zettelkasten vault, and `heading` is short, so a high weight costs
almost nothing in latency. Note that FTS5's BM25 returns **smaller = better**
(multiplied by −1 internally); sort ascending.

Reference: <https://www.sqlite.org/fts5.html#the_bm25_function>

### 3.3 CJK — the unicode61 failure, and the bigram shard

`unicode61` classifies Han characters as token characters, so a **contiguous
run of Han becomes a single token**. Measured on the real vault:

| Query | raw `fts_chunk` | bigram shard |
|---|---|---|
| `学习` (2 chars) | **0 hits** | **10 hits** |
| `机器学习` (4 chars) | 6 hits | 6 hits |
| `深度学习` | 4 hits | 4 hits |
| `神经网络` | 4 hits | 4 hits |
| `强化学习` | 2 hits | 2 hits |
| `时间管理` | 0 hits | 0 hits (string absent from vault) |

**Root cause confirmed:** the vault's 4,419 Han runs average 2.0 characters
(2,060 of them are a single character), so 2-char queries are the common
case and unicode61 misses exactly them.

**Fix:** a second FTS5 table `fts_cjk` over a `cjk_shard` column that
expands every Han run into overlapping bigrams:

```python
def cjk_shard(text):
    return CJK_RUN_RE.sub(
        lambda m: m.group(0) if len(m.group(0)) == 1
                   else " ".join(m.group(0)[i:i+2] for i in range(len(m.group(0))-1)),
        text)
```

The **query** must be bigram-expanded too, or a 3-char query still misses:

```python
def build_match_expr(q):
    # "机器学习" -> '"机器" "器学" "学习"'  (phrase sequence)
```

With both sides bigram-expanded, every Han query returns the same hit count
as the raw index for 3+ chars and *recovers* the 2-char queries. Measured
shard build: 31.1 s for the full 24,337-chunk corpus.

**Index cost: essentially zero.** Measured standalone index sizes:
raw 225.80 MiB vs shard 225.81 MiB (+0.01 MiB, +0.004%). This is because
only 166 notes contain Han at all, and the shard column is written only for
those chunks.

Latin search is unaffected by the shard (measured: `postgres` 276/276,
`embedding` 1331/1331, `maturacao` 28/28, `dataclasses` 94/94 — identical
between raw and shard indexes).

Reference for the tokenizer semantics:
<https://www.sqlite.org/fts5.html#the_unicode61_tokenizer>

---

## 4. Dense retrieval

### 4.1 Embedding model

| Option | Dim | Notes |
|---|---|---|
| **MiniMax `embo-01`** | **1536** | Cloud API. Asymmetric: separate `type: "db"` (documents) and `type: "query"` (queries) — you must use different types for index vs query, a common integration bug. |
| Local ONNX (e.g. `multilingual-e5-base`) | 768 | No API cost, runs on Termux, 2× smaller vectors. |

**`embo-01` = 1536 dims — verified, but not by direct API call.** Three
independent sources agree:
- Spring AI official javadoc: `MiniMaxApi.EmbeddingModel.Embo_01` —
  *"DIMENSION: 1536"* — <https://docs.spring.io/spring-ai/docs/1.1.3/api/org/springframework/ai/minimax/api/MiniMaxApi.EmbeddingModel.html>
- `langchainjs-community` `MiniMaxEmbeddings` defaults `model = "embo-01"`,
  `batchSize = 512`, endpoint `https://api.minimax.chat/v1/embeddings`,
  `type: "db" | "query"` — <https://github.com/langchain-ai/langchainjs-community/blob/main/libs/community/src/embeddings/minimax.ts>
- `langchain-community` `MiniMaxEmbeddings` sets `embed_type_db = "db"`,
  `embed_type_query = "query"`, same endpoint —
  <https://github.com/langchain-ai/langchain-community/blob/main/libs/community/langchain_community/embeddings/minimax.py>

**FLAG — could not verify by direct call.** A live call to
`https://api.minimax.io/v1/embeddings` was attempted with the API key
present in this environment; the endpoint answered HTTP 200 with
`base_resp.status_code = 1004` ("login fail") because the available key is
scoped to the Anthropic-compatible chat endpoint, and the only
`MINIMAX_*` env var on this host is empty (`len=0`). The dimension is
therefore **vendor-documented, not empirically confirmed on this account**.
Before committing to 1536 dims, run one request and print `len(vector)`.

MiniMax's public API docs index (`https://platform.minimax.io/docs/llms.txt`)
does **not** list an embeddings page, so there is no vendor doc to cite for
the dimension — the Spring AI javadoc is the strongest available source.

### 4.2 Measured vector-store comparison

All measured on this machine at the real corpus shape
**N = 24,337 chunks**, clustered synthetic vectors (60 topical clusters,
σ=0.55 — uniform random vectors in 1536-d are the pathological worst case
for ANN and collapse recall to 0.60).

**dim = 1536 (embo-01):**

| Store | p50 | p90 | Memory / file | Build | recall@20 |
|---|---|---|---|---|---|
| numpy brute force (in-RAM) | **4.43 ms** | 5.57 ms | 142.60 MiB in RAM | — | 1.00 (exact) |
| **sqlite-vec (on disk)** | **197.51 ms** | 222.91 ms | 144.7 MiB file | 50 s | 1.00 (exact) |
| usearch M=16 | 4.56 ms | 5.25 ms | 128.3 MiB | 46 s | 0.60 |
| hnswlib M=16 ef=64 | **1.37 ms** | 1.57 ms | ~146 MiB | 13 s | 0.75 |

**dim = 768:**

| Store | p50 | p90 | Memory / file | Build | recall@20 |
|---|---|---|---|---|---|
| numpy brute force | **2.09 ms** | 2.63 ms | 71.30 MiB | — | 1.00 |
| sqlite-vec (on disk) | 103.56 ms | 119.92 ms | 72.6 MiB | 8 s | 1.00 |
| usearch M=16 | 3.08 ms | 3.54 ms | 64.3 MiB | 24 s | 0.75 |
| hnswlib M=16 ef=64 | **0.56 ms** | 0.71 ms | ~74 MiB | 6 s | 0.85 |

### 4.3 The headline finding: do not use sqlite-vec as the query engine

**sqlite-vec is 197 ms p50 vs 4.4 ms for in-RAM numpy at the same
dimensions — 45× slower.** It is a linear scan that decodes rows from disk
per query. The 143 MiB of vectors fits in RAM, so paying a disk round trip
per query buys nothing.

Ranked options at this corpus size:

1. **numpy brute force, vectors held in RAM** — 4.43 ms p50 at 1536 dims,
   exact results (recall 1.00), zero index-build cost, and the simplest
   possible code: `np.argpartition(-(X @ q), k)[:k]`.
   At 24,337 × 1536 float32 = 142.6 MiB, this is entirely reasonable on a
   PC. **This is the recommendation for the PC side.**

2. **hnswlib** — 1.37 ms p50, recall@20 = 0.75 at M=16/ef=64, builds in 13 s,
   and `hnswlib.Index.save_index()` writes a portable binary file. Best
   latency/recall of the three. Use when N grows past ~200k or RAM gets tight.

3. **usearch** — 4.56 ms p50, recall@20 = 0.60, `index.save()` to disk,
   single-file C library with Python bindings (<1 MB per the project's own
   README comparison table). Higher recall is available by raising
   `expansion_search`: measured recall 0.60 → 0.65 at 64 → 512 (at the cost
   of latency). **Note the usearch API is `add(keys, vectors)`** — the
   argument order is keys-first and the old `add(vectors, keys)` order raises
   `AssertionError` in 2.26.6.

4. **sqlite-vec** — keep it only if a *single-file* deployment is worth 40×
   the query latency, or for the `vec0` metadata-filtering story.
   Measured file 144.7 MiB at 1536 dims (vs 142.6 MiB raw — 1.5% overhead).

**FAISS** — not installed (no Windows wheel in this env) and not needed at
this size. For reference, FAISS's own wiki gives the memory formula:
**`(d * 4 + M * 2 * 4)` bytes per vector** for HNSW, and `d * 4` for
`IndexFlatL2`. At d=1536, M=16, N=24,337: Flat = 142.60 MiB, HNSW = 145.57 MiB.
<https://github.com/facebookresearch/faiss/wiki/Guidelines-to-choose-an-index>

hnswlib's own docs give the graph-only cost as **"M * 8-10 bytes per stored
element"** (<https://github.com/nmslib/hnswlib/blob/master/ALGO_PARAMS.md>),
i.e. 3.34 MiB of graph for M=16 — the vectors dominate the footprint.

### 4.4 Memory footprint table

Measured at N = 24,337 (pre-dedup). The shipped corpus is N = 13,509, so
multiply by **0.555** for the real figure:

| Storage | 1536 dims @ N=24,337 | 1536 dims @ N=13,509 (shipped) | 768 dims @ N=24,337 |
|---|---|---|---|
| float32 raw | 142.60 MiB | **79.16 MiB** | 71.30 MiB |
| float16 (half) | 71.30 MiB | **39.58 MiB** | 35.65 MiB |
| int8 scalar-quantized | 35.65 MiB | **19.79 MiB** | 17.82 MiB |
| sqlite-vec file (measured) | 144.7 MiB | ~80.3 MiB | 72.6 MiB |
| usearch in-RAM (measured) | 128.3 MiB | ~71.2 MiB | 64.3 MiB |

At the shipped size the whole dense arm fits comfortably alongside the
106.89 MiB lexical index.

usearch's measured footprint is *below* raw float32 because it stores
f32 with a separate quantization path and the graph adds ~3 MiB.

---

## 5. Hybrid fusion

### 5.1 RRF (recommended)

**Reciprocal Rank Fusion**, Cormack, Clarke & Buttcher, SIGIR 2009:

```
RRFscore(d ∈ D) = Σ_{r∈R}  1 / (k + r(d)),    k = 60
```

where `R` is the set of rankings, `r(d)` is the rank of document `d` in
ranking `r` (1-based), and **`k = 60` was fixed during the paper's pilot
investigation and not altered during validation**.

Primary source (PDF, verified by text extraction):
<https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf>

With weights for our three arms:

```
RRFscore(d) = (1.0)/(60 + rank_bm25(d))
             + (1.0)/(60 + rank_vec(d))
             + (0.5)/(60 + rank_graph(d))
```

Implementation:

```python
def rrf(rank_lists, k=60):
    scores = {}
    for lst, w in rank_lists:
        for doc, (rank, _raw) in lst.items():
            scores[doc] = scores.get(doc, 0.0) + w / (k + rank)
    return scores
```

**Why RRF over a weighted score sum.** BM25 is unbounded and corpus-dependent;
cosine distance is in [0, 2]. Normalizing them into one weighted sum
requires a calibration constant that drifts whenever the corpus or the
embedding model changes. RRF consumes only ranks, so it is scale-free and
model-agnostic — change the embedding model from `nomic-embed-text` (768) to
`embo-01` (1536) and the fusion weights stay valid. The paper's headline
result is exactly this: RRF "almost invariably improved on the best of the
combined results", and matched or beat Condorcet Fuse and CombMNZ.

**Practical note on `k`.** With k=60, rank 1 contributes 1/61 = 0.01639 and
rank 50 contributes 1/110 = 0.00909 — a 1.8× spread. That is intentional:
the paper's insight is that rank differences matter far less than
*agreement across rankings*. If you want the top-1 to dominate more, lower
k (k=10 → rank 1 is 0.0909 vs rank 50's 0.0167, a 5.4× spread). Keep 60
unless you have a labelled set to tune against.

### 5.2 Weighted-score alternative (and why not)

```
score(d) = α · norm(BM25(d)) + (1-α) · (1 - cosine_sim(d))
```

Rejected because:
- `norm(BM25)` needs a per-corpus normalizer (min-max over the result set
  makes scores depend on *which other documents matched*, which changes
  between queries).
- It needs α tuned per model, and α shifts when the embedding model changes.
- It is not robust when one arm returns nothing: with 0 BM25 hits you must
  special-case the denominator.

Weighted fusion is fine if you need a single absolute score to threshold on
(e.g. "only return hits with score > 0.7"). RRF scores are **not**
calibrated for that — they are only meaningful for ranking.

---

## 6. Graph traversal over wikilinks

### 6.1 The graph — measured shape

| Metric | Pre-dedup (2172 notes) | **Shipped (1321 notes)** |
|---|---|---|
| Edges | 11,025 | **6,231** |
| **Resolved** (`dst_id` found) | 7,322 (66.4%) | **3,992 (64.1%)** |
| Unresolved (target not a note in the vault) | 3,703 (33.6%) | **2,239 (35.9%)** |
| Notes that are link sources | 1,259 of 2,172 (58%) | — |
| **Notes with no inbound links (orphans)** | 1,500 of 2,172 (69%) | — |
| Notes with no links at all | 913 (42%) | — |

**Two structural facts that shape the design:**

1. **One third of all links do not resolve.** They point at notes that do
   not exist in this vault — likely external concepts, notes in a sibling
   vault, or renamed notes. `dst_raw` is preserved so the UI can still show
   the target text, but these edges are dead weight for traversal.
   Resolution is worth improving with a fuzzy fallback (normalized title,
   then trigram similarity) before adding more traversal rules.

2. **The graph is hub-dominated.** Out-degree is extremely skewed — 2 notes
   have 170 outgoing links, 2 have 126, and the top-10 hubs account for
   hundreds of edges between them. The most-linked target, `agents`, is
   referenced **178 times**; `agentic-harness-engineering` 86 times;
   `2_projeto/vim-neovim-mastery/00_vim-mastery-hub` 64 times.

   This is exactly why the hub must be capped: a 1-hop expansion seeded
   from a note that links to `agents` pulls in 178 candidate notes. The
   `max_seeds` cap on the frontier (§6.2) is not a formality — it is the
   mechanism that keeps hub blowup in check.

   **69% of notes are orphans** (no inbound links), and 42% have no links at
   all. Graph traversal therefore *cannot* be the primary retrieval path —
   it only helps for the 31% of notes that are actually connected. BM25
   plus the dense arm must carry the load; the graph is a bonus.

### 6.2 Rules

- **1 hop from the top-N fused notes.** `GRAPH_HOPS = 1`.
  2 hops is where noise explodes: the top note's 1-hop neighbourhood already
  reaches hub notes, and a second hop multiplies that by the hub's degree.
- **Cap the seed set at 12 notes** (`GRAPH_MAX_SEEDS`). Seed from the
  top-12 *notes* of the fused list (not the top-12 chunks — otherwise one
  long note can occupy every seed slot).
- **Cap the total expansion at 40 notes** (`GRAPH_MAX_NOTES`). Both caps are
  required: the frontier cap alone still let 142 notes through.
- **Cap the frontier at 12 per hop** as well, so a hub note's 200 neighbours
  do not all become candidates. *Required, not optional:* the vault's top
  hubs have 170 outgoing links (§6.1), so an uncapped expansion from a
  single hub note would inject 178 candidates.
- **Graph arm weight 0.5**, and graph hits are added to the RRF as a third
  list *after* the first fusion, so they can only lift a document that is
  already plausible — never introduce one.
- **Never boost an anchor.** A note linked *from* a top hit may be boosted;
  the top hit itself may not.

This mirrors the `nb` ("neighbour boost") rule in
`nobu666/obsidian-vault-search`, which describes the same intent: a
sub-RRF-slot bump that lets structurally-related-but-keyword-poor notes
survive at the bottom of the list without outranking real hits.

### 6.3 Measured cost

Graph expansion (1 hop, 10 seeds → distinct reachable notes): **p50 0.17 ms,
p90 4.46 ms, max 6.71 ms**. Negligible next to BM25 — the `edges` table is
0.77 MiB with an index on `src_id`.

### 6.4 Measured effect

Fusing BM25 + graph at weight 0.5: the graph arm contributed 1–40 extra
candidate notes per query (median ~10) and never displaced a lexical top-1.
On the pre-dedup corpus, over 10 test queries it promoted at least one
document into the top 3 for **6 of 10 queries** (`embedding vector
dimensions`, `maturacao embeddings`, `agentic rag retrieval`, `como usar
pydantic dataclasses`, `kubernetes deployment strategy`, `sprint planning
retrospectivo`), and 0 for the 4 queries where the lexical arm was already
unambiguous.

**Two guards are both necessary**, and both were added after measurement
showed them failing:

- `GRAPH_MAX_SEEDS = 12` caps the frontier per hop.
- `GRAPH_MAX_NOTES = 40` caps the *total* expansion size. Without it, a
  query seeded from hub-adjacent notes pulled in **142 notes** — the
  frontier cap alone was not enough, because 12 seeds can each contribute
  distinct neighbours. Measured after the fix: seeding directly from the
  vault's worst hub (note id 1135, **170 outgoing links**) returns exactly
  40 notes, the cap.

### 6.5 Reverse-link (backlink) index

`edges.src_id` gives outbound links; `edges.dst_id` gives inbound. The
second index `ix_edges_dstid` supports "notes that link here", which is the
more useful traversal direction for context expansion (a hit's *sources*
usually explain why it matters).

---

## 7. Optional rerank stage

**Recommendation: skip it at this corpus size.** Justification:

- There is no reranker available locally. The MCP Connector has **no
  rerank stage at all** — verified: `cross-encoder`, `crossencoder`,
  `colbert`, `reranker` all return 0 code-search hits in
  `istefox/obsidian-mcp-connector`; the single `rerank` hit is in
  `integration.test.ts` only.
- The dense arm already supplies the paraphrase signal; a cross-encoder
  reranker would mostly re-order the same documents.
- Cost: a cross-encoder at 512 tokens is 100–500 ms on CPU per candidate
  set. Reranking 50 candidates is 5–25 s — orders of magnitude slower than
  the 4.4 ms retrieval it would refine, and the corpus is served over
  Tailscale to a phone.

**If a reranker is added later**, the shape is:

```
top-100 from RRF  →  cross-encoder scores pairs  →  top-10
```

with a cheap pre-filter to cut the 100 to ~30 (e.g. drop candidates whose
max BM25 is below the 10th-best BM25). Use `bge-reranker-v2-m3` (ONNX,
~560 MB) or MiniMax's own ranking endpoint if the cloud path is acceptable.

**Instead, spend the budget on the chunker's heading signal** — a §3.2
weight of 5.0 on the heading column is a free reranker that uses structure
the corpus already carries.

---

## 8. Project verification

### 8.1 `erayaydn0/obsidian-vault-search` — **DOES NOT EXIST**

The task asked to verify this project (BM25 + trigram fuzzy + vectors fused
with RRF, single SQLite file, claimed offline/multilingual). **It could not
be verified because it does not exist.** Evidence:

| Check | Result |
|---|---|
| `GET api.github.com/repos/erayaydn0/obsidian-vault-search` | **404** |
| `GET github.com/erayaydn0/obsidian-vault-search` (HTML) | **404** |
| `git clone https://github.com/erayaydn0/obsidian-vault-search.git` | **`fatal: repository ... not found`** |
| `codeload.github.com/.../tar.gz/refs/heads/{main,master}` | **404** both |
| `GET api.github.com/users/erayaydn0` | **404** — the user does not exist |
| `GET api.github.com/users/erayaydn/repos` | **`[]`** — user exists, **0 repos** |
| `GET api.github.com/users/erayaydn0/repos` | `[]` (empty) |
| GitHub repo search for the exact description string | **0 results** |
| GitHub code/repo search for "obsidian-vault-search" | 13 repos, **none matching** the described features |
| Wayback CDX for `github.com/erayaydn0*` | one snapshot, **2026-10-05, HTTP 404** |

The GitHub search *description* surfaced by the web-search backend for this
repo ("BM25 + on-device vector embeddings + fuzzy titles, fused with
Reciprocal Rank Fusion. Multilingual, zero-config, 100% local.") does not
correspond to any repository that GitHub's API can resolve. Treat it as
**unverifiable / likely hallucinated or since-deleted**, and do not rely on
any claim attributed to it.

**The nearest real project** with a similar description is
[`nobu666/obsidian-vault-search`](https://github.com/nobu666/obsidian-vault-search)
(0 stars, MIT, Python): "a single ~300-line Python CLI", stdlib-only,
SQLite index, RRF fusion, and a `nb` 1-hop wikilink neighbour boost. Its
README confirms the RRF citation
(<https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf>) and the
neighbour-boost design this document adopts in §6. Its embedding arm is
**Ollama** (`bge-m3`, 1024-dim) — which the "no Ollama" constraint rules out,
but its chunk/fusion/graph structure is a legitimate reference.

### 8.2 `istefox/obsidian-mcp-connector` — verified against source

Repo: <https://github.com/istefox/obsidian-mcp-connector> (114 stars).
Source paths under `packages/obsidian-plugin/src/features/semantic-search/`.

**Chunker** — `services/chunker.ts`:

| Claim | Verdict | Evidence |
|---|---|---|
| Frontmatter as a separate chunk | ✅ **verified** | `chunk()` emits `{id: "#frontmatter", heading: null, offset: 0}` first, dropped if `countTokens(fm) < minTokens` (default 20) |
| H2-bounded split with H3 sub-split | ✅ **verified, with one correction** | `splitByHeadings()` splits on **H1 *and* H2** (`/^# (.+)$/` and `/^## (.+)$/`); `splitSectionByH3()` sub-splits on `### ` only when the section exceeds `maxTokens` |
| Code fences atomic | ✅ **verified** | `hasOversizedCodeFence()` — if a fence alone exceeds `maxTokens`, the whole section is kept as one chunk |
| **Tables atomic** | ❌ **NOT implemented** | The chunker contains **no table handling whatsoever**. `chunker.ts` exports only `countTokens`, `hashChunk`, `wrapChunkerWithOverlap`, `makeChunkerForProvider`. Table rows are split by the generic sliding window. 970 of the vault's 2172 notes (44.7%) contain tables. **This design adds table atomicity** (§2.1 rule 6) |
| 1-sentence overlap | ✅ **verified** | `wrapChunkerWithOverlap()` prepends `extractLastSentence(prev.text)` to the **embedding input only**; `Chunk.text` and `contentHash` are unchanged upstream |
| Defaults | ✅ 512 / 64 / 20 | `DEFAULT_MAX_TOKENS = 512`, `DEFAULT_OVERLAP_TOKENS = 64`, `DEFAULT_MIN_TOKENS = 20` |
| Token counting | ✅ whitespace | `text.split(/\s+/)` — upstream documents that loading the BPE tokenizer "slows the chunker by an order of magnitude" |

**Store** — `services/store.ts`:

| Claim | Verdict | Evidence |
|---|---|---|
| Per-provider store directories keyed by providerKey | ✅ **verified** | `storeRegistry.ts`: `storeFor(providerKey, vectorDim)` → `${baseDir}/${providerKey}/embeddings.bin` / `.index.json`. `providerFactory.ts` defines `ALL_PROVIDER_KEYS = ["native-minilm-l6-v2", "embedding-gemma-300m", "multilingual-e5-base"]` |
| FORMAT_VERSION migration | ✅ **verified** | `store.ts`: `export const FORMAT_VERSION = 4`. `storeRegistry.ts` exports `migrateV1FlatStore()` which moves the v1 flat pair into `embeddings/native-minilm-l6-v2/` using a **sentinel-before-mutate / source-removed-after-commit** pattern (`.migrating` file), and is idempotent |
| Segment sharding | ✅ extra | 16 segments by `FNV-1a(filePath) % 16` so an edit rewrites ~1/16 of the store, not all of it |

**Corrections to the task's framing:**

- The MCP Connector has **no FTS5 and no BM25**. GitHub code search for
  `FTS5`/`fts5` returns **0 hits** in the repo; `bm25`/`BM25` return 1 hit
  each, both in `docs/audit-2026-10-02.md`; `RRF` returns 1 hit, in
  `bun.lock`. Its semantic search is **pure vector** — a single cosine scan
  over a flat file. There is no hybrid fusion to borrow; §5 is a design
  choice, not a port.
- The MCP Connector has **no rerank stage** (§7).
- Its store rationale — *"Cosine flat scan over 100k × 384-dim Float32
  (~150MB) takes ~20ms on modern CPU"* — is the same conclusion this
  document reaches independently, and is now **measured** (§4.3): 4.43 ms
  p50 at 1536 dims for N=24,337.

---

## 9. End-to-end latency budget (measured, PC side)

Per-stage, measured:

| Stage | p50 | p90 |
|---|---|---|
| BM25 arm (FTS5, OR, 3 terms) | 2.48 ms | 3.61 ms |
| Dense arm (numpy brute force, 1536-d, N=24,337) | 4.43 ms | 5.57 ms |
| Graph expansion (1 hop, 12 seeds, capped at 40 notes) | 0.12 ms | 1.09 ms |

End-to-end on the **shipped deduped index** (1321 notes / 13,509 chunks),
measured through the reference implementation over 10 queries (BM25 + graph;
the dense arm was skipped because no embeddings key was available):

| Query | BM25 | Graph | **Total** | graph notes |
|---|---|---|---|---|
| `学习` | 0.27 ms | 0.06 ms | **0.59 ms** | 4 |
| `fastapi dependency injection` | 0.58 ms | 0.06 ms | **0.94 ms** | 8 |
| `maturacao embeddings` | 0.71 ms | 0.07 ms | **0.99 ms** | 40 |
| `sprint planning retrospectivo` | 0.54 ms | 0.10 ms | **1.01 ms** | 13 |
| `mandarin chinese tones` | 0.55 ms | 0.04 ms | **0.90 ms** | 11 |
| `kubernetes deployment strategy` | 1.03 ms | 0.08 ms | **1.50 ms** | 7 |
| `embedding vector dimensions` | 1.68 ms | 0.18 ms | **2.70 ms** | 29 |
| `llm evaluation benchmark` | 1.70 ms | 0.10 ms | **2.13 ms** | 3 |
| `postgres index performance` | 1.65 ms | 0.05 ms | **2.13 ms** | 1 |
| `como usar pydantic dataclasses` | 1.77 ms | 0.11 ms | **2.21 ms** | 10 |

**Median 1.25 ms, max 2.70 ms** for BM25 + graph on the deduplicated corpus.

### 9.2 Full hybrid, all three arms (measured)

Dense arm = numpy brute force over the 13,509 chunk vectors at 1536 dims
(pseudo-embeddings — the plumbing and latency are real, the semantics are
not, since no embeddings key was available):

| Query | BM25 | Dense | Graph | **Total** |
|---|---|---|---|---|
| `学习` | 0.34 ms | 1.68 ms | 0.11 ms | **2.76 ms** |
| `maturacao embeddings` | 0.63 ms | 1.74 ms | 0.13 ms | **2.95 ms** |
| `kubernetes deployment strategy` | 0.89 ms | 1.79 ms | 0.09 ms | **3.34 ms** |
| `como usar pydantic dataclasses` | 1.59 ms | 1.81 ms | 0.12 ms | **4.09 ms** |
| `embedding vector dimensions` | 1.79 ms | 1.77 ms | 0.21 ms | **4.33 ms** |

**Median 3.34 ms, max 4.33 ms** for the complete BM25 + dense + graph
pipeline, measured through `search()` on the shipped index. The dense arm
costs ~1.8 ms at N=13,509 / 1536 dims.

The fusion behaves correctly: documents found by *both* arms score higher
than documents found by one arm. In the `maturacao embeddings` run, the
top result (`0.01926`, tagged `[graph]`) outranks the pure-BM25 results
(`0.01639`, `0.01613`) because it is corroborated by more than one arm —
which is exactly the property RRF is designed to express.

### 9.1 Two performance traps found while measuring

Both were caught by measurement and are worth calling out, because both are
easy to write and cost 10× latency:

1. **Hydrating all rows to serve top-k.** Selecting every chunk to build a
   `{chunk_id: row}` dict, then slicing to k=10, cost **~10 ms** per query
   (measured: 15.9 ms median → 2.75 ms after the fix). Hydrate only the
   top-k chunk ids with an `IN (...)` clause.
2. **Loading the full chunk→note map for graph seeding.** Same mistake:
   `dict(con.execute("SELECT id,note_id FROM chunks"))` pulled 24k rows per
   query. Look up only the ~12 candidate chunk ids. This alone took the
   median from 15.9 ms to 2.75 ms.

On the phone over Tailscale, add network RTT. The index file (188 MiB) must
be served from the PC; do not sync it to the phone — the phone calls the
PC's MCP endpoint. If the phone needs local search, ship only the FTS5 +
graph portion (~38 MiB) and drop the dense arm.

---

## 10. Deployment notes for the Termux phone

- **Embeddings on the PC**, not the phone: `embo-01` is a cloud API; the
  phone over Tailscale calls the PC's MCP server, which owns the index.
- **Termux memory**: at 1536 dims the dense arm needs 142.6 MiB of RAM for
  the raw matrix. On a typical phone that is fine but not free. At 768 dims
  (local ONNX `multilingual-e5-base`) it is 71.3 MiB, and the whole index
  fits in a Termux-side process without the PC round trip.
- **If the phone must embed locally**, prefer a local ONNX model
  (`multilingual-e5-base`, 768-d, ONNX Runtime) over `embo-01` — it removes
  the API dependency and halves the vector footprint. Trade-off: `embo-01`
  is likely stronger on the PT/zh mix; that is **unverified** — no benchmark
  was run, because the API key on this host is chat-scoped.
- **Do not reuse the existing `embedding-indexed: true` frontmatter flags.**
  They describe Ollama models at 768 and 1024 dims (§0). Key the vector
  store directory by `providerKey` + dimension, exactly as the MCP
  Connector does with `ALL_PROVIDER_KEYS`, so a model switch does not
  silently mix incompatible vectors.

---

## 11. Unverified / open items

| Item | Status |
|---|---|
| `embo-01` = 1536 dims | Vendor-documented (Spring AI javadoc + 2 LangChain integrations). **Not** confirmed by live API call — the key on this host is chat-scoped (`status_code 1004`). Run one request and print `len(vector)` before committing. |
| `embo-01` quality on the PT/zh mix | **Untested.** No benchmark was possible without a working embeddings key. |
| `embo-01` max batch / token limit | LangChain JS says the API caps a batch at **4096** items; `langchain-community` uses `batchSize=512`. Not confirmed against a vendor doc (no embeddings page in MiniMax's `llms.txt`). |
| `erayaydn0/obsidian-vault-search` | **Does not exist** (§8.1). Nothing to verify. |
| MCP Connector "tables atomic" | **False** — not implemented upstream (§8.2). |
| MCP Connector BM25 / RRF / rerank | **Absent** upstream (§8.2). |
| Corpus stats (§0) | Measured on `G:\Other computers\My Laptop\notas_estudo` at 2026-10-25. If the vault changes, re-run `build()`. |
| Recall figures for usearch/hnswlib | Measured against **synthetic clustered** vectors, not real embeddings. Real distributions will differ; re-measure with real vectors before trusting 0.60/0.75. |
| `ix_edges_dstid` backlink traversal | Index exists and is used in §6.5; the measured 1-hop timing is for the outbound direction. |
| 33.6% unresolved wikilinks | Measured, not fixed. A fuzzy resolution fallback (normalized title → trigram similarity) would likely recover a large share; not implemented or measured here. |

---

## 12. Source list

| # | Source | URL |
|---|---|---|
| 1 | Cormack, Clarke & Buttcher, *Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods*, SIGIR 2009 — RRF formula, k=60 | <https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf> |
| 2 | SQLite FTS5 — `bm25()`, column weights, k1=1.2/b=0.75, sign convention | <https://www.sqlite.org/fts5.html#the_bm25_function> |
| 3 | SQLite FTS5 — unicode61 tokenizer, `remove_diacritics`, `tokenchars`, trigram | <https://www.sqlite.org/fts5.html#the_unicode61_tokenizer> |
| 4 | Spring AI — `MiniMaxApi.EmbeddingModel.Embo_01` DIMENSION: 1536 | <https://docs.spring.io/spring-ai/docs/1.1.3/api/org/springframework/ai/minimax/api/MiniMaxApi.EmbeddingModel.html> |
| 5 | langchainjs-community — `MiniMaxEmbeddings` (embo-01, db/query types, batch 4096) | <https://github.com/langchain-ai/langchainjs-community/blob/main/libs/community/src/embeddings/minimax.ts> |
| 6 | langchain-community — `MiniMaxEmbeddings` (embo-01, embed_type_db/query) | <https://github.com/langchain-ai/langchain-community/blob/main/libs/community/langchain_community/embeddings/minimax.py> |
| 7 | FAISS wiki — index memory formula `(d*4 + M*2*4)`, index selection | <https://github.com/facebookresearch/faiss/wiki/Guidelines-to-choose-an-index> |
| 8 | FAISS wiki — lower-memory footprint / PQ | <https://github.com/facebookresearch/faiss/wiki/Lower-memory-footprint.md> |
| 9 | hnswlib — `ALGO_PARAMS.md`, "M * 8-10 bytes per stored element" | <https://github.com/nmslib/hnswlib/blob/master/ALGO_PARAMS.md> |
| 10 | hnswlib — `TESTING_RECALL.md`, brute-force `BFIndex` baseline | <https://github.com/nmslib/hnswlib/blob/master/TESTING_RECALL.md> |
| 11 | usearch — README (10x FAISS claim, <1 MB binding, connectivity/expansion params) | <https://github.com/unum-cloud/usearch> |
| 12 | sqlite-vec — README, `vec0` virtual table | <https://github.com/asg017/sqlite-vec> |
| 13 | sqlite-vec — exhaustive-memory benchmark (brute-force only; documents that sqlite-vec has no batched queries) | <https://github.com/asg017/sqlite-vec/tree/main/benchmarks/exhaustive-memory> |
| 14 | MCP Connector — `chunker.ts` | <https://github.com/istefox/obsidian-mcp-connector/blob/main/packages/obsidian-plugin/src/features/semantic-search/services/chunker.ts> |
| 15 | MCP Connector — `store.ts` (FORMAT_VERSION, segmentation) | <https://github.com/istefox/obsidian-mcp-connector/blob/main/packages/obsidian-plugin/src/features/semantic-search/services/store.ts> |
| 16 | MCP Connector — `storeRegistry.ts` (per-provider dirs, v1 migration) | <https://github.com/istefox/obsidian-mcp-connector/blob/main/packages/obsidian-plugin/src/features/semantic-search/services/storeRegistry.ts> |
| 17 | MCP Connector — `providerFactory.ts` (`ALL_PROVIDER_KEYS`) | <https://github.com/istefox/obsidian-mcp-connector/blob/main/packages/obsidian-plugin/src/features/semantic-search/services/providerFactory.ts> |
| 18 | `nobu666/obsidian-vault-search` — nearest real analogue (RRF + neighbour boost) | <https://github.com/nobu666/obsidian-vault-search> |
| 19 | MiniMax API docs index (no embeddings page listed) | <https://platform.minimax.io/docs/llms.txt> |
