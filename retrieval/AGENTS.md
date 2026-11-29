# AGENTS.md · `retrieval/`

**Escopo:** o motor de retrieval e o contrato que ele contradiz — **7** ficheiros, **2.641** linhas (`git ls-files` + `wc -l`, 2026-11-29). `vaultsearch.py` **1.112** (era 706) · `DESIGN.md` **965** (contrato, 13 seções §0–§12) · `embeber-corpus.py` **211** · `bench_final.py` **120** · `test_dense.py` **90**. **39** ficheiros referenciam o motor (`git grep -l vaultsearch`, 2026-11-29).
**Pai:** [`../AGENTS.md`](../AGENTS.md). **Repo:** standalone (`matheusmendes720/athena`, HEAD `9e1eda6`); o motor é o **ramo da nuvem** (MiniMax `embo-01` 1536d, ADR-0048) — a cópia do substrato (cockpit, `bge-m3` 1024d) vive noutro repo, **sem gate de drift entre as duas casas** (dívida declarada, NOTA 2026-11-11).
> **Fatos do arquivo, não do contrato.** Onde `vaultsearch.py` e `DESIGN.md` discordam, o card marca a divergência. `DESIGN.md` é **contrato**: correção por acréscimo datado, nunca reescrevendo.

## OVERVIEW

O motor **não é pacote**: a casca carrega-o por caminho (`src/athena/retrieve.py`, `src/athena/eval/measure.py:105`) e os testes idem (`test_edges.py:33`); abre o índice **só leitura** (`mode=ro`). O wheel empacota **só** `vaultsearch.py` (`pyproject.toml` force-include) — `index.sqlite` é estado, não versão.

## WHERE TO LOOK
- Contrato: `DESIGN.md` (965, §0–§12) · motor: `vaultsearch.py` (1.112) · promoção: `README.md`.
- `embeber-corpus.py` (211): povoa `vec_chunk` via nuvem MiniMax `embo-01` (hífen no nome ⇒ carregado por `spec_from_file_location` em `test_embeber_corpus.py:60`).
- `bench_final.py`: precisa `usearch`+`hnswlib`+`sqlite-vec` (⛔ ausentes ⇒ não roda). `test_dense.py`: precisa `numpy`+CWD=retrieval+índice real.
## THE ENGINE — anatomia (`:NN` de `vaultsearch.py`, grep 2026-11-29)
1. **Build** (`build()`, `:650`): carrega `sqlite_vec`, roda SCHEMA; sem a extensão o `vec0` falha e o build aborta. Lê o vault por env (`ATHENA_VAULT_ROOT`), dedup sha256, grava notes/chunks/fts; rebuild promove com `os.replace` (ADR-0045 D-9). **Custo:** build frio **341 s**, ~90% I/O de rede no `G:` (contrato §0.2, 2026-10-26).
2. **Chunking** (`emit()`/`chunk_note()`): `MAX_TOKENS=512`, `OVERLAP=64`, `MIN=20`; frontmatter chunk próprio, H1/H2 dividem, fence/tabela atômicos, H3 sub-split; token = `len(text.split())` (whitespace, não BPE). CJK bigramas (`cjk_shard()`).
3. **Lexical** (`bm25_arm()`, `:843`): `build_match_expr()` (`:824`) junta com **OR** (o AND do FTS5 colapsa a 0 linhas); `bm25(fts_chunk,5.0,1.0)`, menor=melhor; `limit=CANDIDATE_K=50` (`:124`, lido em tempo de chamada).
4. **Denso** (`vector_arm()`, `:865`): só com `qvec`; `SELECT ... FROM vec_chunk WHERE embedding MATCH ?`. `EMBED_DIM=1536` (`:41`), `EMBED_MODEL="embo-01"` (`:47`).
5. **RRF** (`rrf()`, `:905`): **`RRF_K=15`** (`:48`, MEDIDO; era 60), lido em **tempo de chamada** (`k=None`⇒global). Duas fusões: bm25+denso, depois +grafo (`GRAPH_WEIGHT=0.5`).
6. **Grafo** (`graph_arm()`): sementes dos 12 primeiros **chunks** (contrato §6.2 pede NOTAS — divergência); `GRAPH_HOPS=1` (`:132`), tetos 12 sementes/12 por hop/40 total; `EdgeResolver` (`:517`) resolve arestas depois de indexar. A âncora nunca recebe boost.
7. **`search()`** (`:972`): bm25 → denso (se qvec) → RRF#1 → top-12 chunks → grafo → RRF#2 → hidrata só top-k. Devolve `rank_bm25/dense/graph` + `stats`; `rrf_score` **não calibrado**; `from_graph=True` = "está em nota expandida", não "veio do grafo".
## O BRAÇO DENSO — estado real (2026-11-29)
- **Corpus:** `embeber-corpus.py` povoa `vec_chunk` (nuvem `embo-01`, 1536d, ADR-0048; decisão do dono 2026-11-10). O encadeamento (lotes, float32, retomada, paragem no 1002) está provado **sem nuvem** em `tests/test_embeber_corpus.py`.
- **Consulta:** `retrieve.py::_query_vector` (`:217`) carrega `retrieval/embed_index.py` por caminho — ⚠️ ficheiro **ausente** da árvore e do wheel ⇒ `qvec=None` ⇒ o braço denso **degrada** neste checkout. `ATHENA_DENSE_QUERY=0` desliga-o (a suite usa isso; o reparo SH-2 também).
- **VPS:** `ci/dense-arm.json` declara **desligado** (2026-11-10): `vec_chunk` 0 vectores vs 13.109 chunks; vec0 v0.1.9 carrega, dim 1536 bate; causa = **cota 1002** (não RAM). `retrieval/index.sqlite` **ausente** aqui (derivado, gitignored).
- ❌ As frases antigas "o braço denso nunca executa" / "vec_chunk nunca recebe nada" / "EMBED_MODEL constante morta" estão **datadas**: o pipeline de embedding existe (corpus + consulta); o que falta é a cota e o `embed_index.py` na árvore.

## DIVERGÊNCIAS COM O CONTRATO (ainda abertas)
- **Sementes em CHUNKS, não NOTAS** (contrato §6.2) ⇒ o grafo pode ficar sem vizinhança.
- **`embed_text`** é ~37% do índice e **zero** leitura em `search()`; `fts_note`/`fm_keys`/`meta` nunca consultados (censo 2026-10-30/31).
- **`sqlite-vec` vs numpy in-RAM**: 197,51 ms vs 4,43 ms p50 = 45x (contrato §4.2/4.3); ⛔ não re-medível (`usearch`/`hnswlib` ausentes).
- **Dimensão**: o produto é **nuvem 1536** (ADR-0048 supersede ADR-0004 D-3 `bge-m3` 1024); o `PLAN-phases.md:118` (REQ-AT-MOTOR-03) ainda cita a contradição antiga — **datado**.
- `hub_capped` vem sempre `false` (o motor não o entrega no `stats`); `subgraph.seeds` não produzido; `rank_bm25/dense/graph` existem mas são **opcionais/anuláveis** no schema.
## CONVENTIONS
- **Nunca dá boost na âncora**; **nunca** 2 hops nem sem teto; **nunca** hidrata tudo (só top-k); **nunca** AND no FTS5 (MATCH é OR).
- `RRF_K`/`CANDIDATE_K` lidos em tempo de chamada (NOTA 2026-11-11) para o eixo `rrf_k` do `eval/profile.py`.
- `SCHEMA_VEC` separado do `SCHEMA` com guarda `vec_ok` — no contentor sem `sqlite_vec` o índice ainda constrói (a extensão está declarada em `pyproject.toml` desde 2026-11-09).

## ANTI-PATTERNS
- **Nunca** reindexar sem budget (341 s, ~90% I/O rede). **Nunca** abrir `index.sqlite` em escrita (derivado, `mode=ro`).
- **Nunca** contar `vec_chunk` para provar vetores: conte as shadow `vec_chunk_chunks`/`vec_chunk_rowids` (a tabela `vec0` existe vazia).
- **Nunca** ler `rrf_score` como relevância nem `from_graph=True` como "veio do grafo"; `hub_capped` vem sempre `false`.
- **Nunca** editar `DESIGN.md` como histórico (contrato, acréscimo datado). **Nunca** confiar em `erayaydn0/obsidian-vault-search` (404, contrato §8.1).
- **Nunca** re-embeder sem dimensão decidida: produto = **nuvem 1536** (ADR-0048); a divergência com o substrato (`bge-m3` 1024) continua **sem gate**.

## STATE
| Medida | Valor | Medido |
|---|---|---|
| motor | vaultsearch.py 1.112 · EdgeResolver :517 · build :650 · search :972 | wc -l/grep, 2026-11-29 |
| constantes | RRF_K=15 · CANDIDATE_K=50 · EMBED_DIM=1536 · GRAPH_HOPS=1 | grep, 2026-11-29 |
| índice | ausente neste checkout (derivado); VPS 0 vectores/13.109 chunks, cota 1002 | find + ci/dense-arm.json, 2026-11-29 |
| menções | 39 ficheiros referenciam vaultsearch | git grep -l, 2026-11-29 |

## HOW TO RE-MEASURE
```bash
cd retrieval && C:/Python314/python.exe vaultsearch.py "<q>"   # CWD=retrieval; índice por ATHENA_INDEX_PATH
python retrieval/embeber-corpus.py --indice /state/index.sqlite [--lote 32]   # povoa vec_chunk (nuvem)
# censo READ-ONLY (vec0 exige enable_load_extension; conte as shadow tables):
C:/Python314/python.exe -c "import sqlite3;c=sqlite3.connect('file:retrieval/index.sqlite?mode=ro',uri=True);print(c.execute('select count(*) from vec_chunk_rowids').fetchone())"
```
⛔ `python vaultsearch.py --build` reconstrói (341 s) e torna o índice não-comparável — não rodar sem budget. O `python` do PATH é `C:/Python314/python.exe`; `python3` é outro stub — nunca usar.
