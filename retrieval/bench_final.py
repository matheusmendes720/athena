"""FINAL consolidated benchmark - single clean run, no concurrency.
Compares: numpy brute force, sqlite-vec (disk), usearch, hnswlib
at the real corpus shape N=24337, dim=1536 (MiniMax embo-01) and dim=768.
"""
from __future__ import annotations

import os
import sqlite3
import tempfile
import time

import numpy as np

N = 24337
DIM = int(os.environ.get("DIM", "1536"))


def pct(xs, p):
    xs = sorted(xs)
    k = (len(xs) - 1) * p / 100
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def timed(fn, reps):
    lat = []
    for _ in range(reps):
        t = time.perf_counter()
        fn()
        lat.append((time.perf_counter() - t) * 1000)
    return lat


def main():
    from usearch.index import Index
    import hnswlib
    import sqlite_vec

    rng = np.random.default_rng(11)
    K = 60
    centers = rng.standard_normal((K, DIM)).astype(np.float32)
    centers /= np.linalg.norm(centers, axis=1, keepdims=True)
    labels = rng.integers(0, K, N)
    X = centers[labels] + rng.standard_normal((N, DIM)).astype(np.float32) * 0.55
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    q = X[0].copy()

    print(f"### N={N}, dim={DIM}, clustered(60 topics) ###")
    print(f"  raw float32 vectors: {N*DIM*4/1024/1024:.2f} MiB\n")

    # ground truth
    sims = X @ q
    truth = set(np.argpartition(-sims, 20)[:20].tolist())

    # 1) numpy brute force
    lat = timed(lambda: np.argpartition(-(X @ q), 20)[:20], 50)
    print(f"  numpy brute force     : p50={pct(lat,50):>7.2f} ms  p90={pct(lat,90):>7.2f} ms  (in-RAM, 0 bytes disk)")

    # 2) sqlite-vec on disk
    path = os.path.join(tempfile.gettempdir(), f"vecbench_{DIM}.db")
    for f in (path, path+"-wal", path+"-shm"):
        if os.path.exists(f):
            os.remove(f)
    con = sqlite3.connect(path)
    con.enable_load_extension(True)
    sqlite_vec.load(con)
    con.enable_load_extension(False)
    con.execute(f"CREATE VIRTUAL TABLE v USING vec0(chunk_id INTEGER PRIMARY KEY, embedding FLOAT[{DIM}])")
    t0 = time.perf_counter()
    rows = [(i, X[i].tobytes()) for i in range(N)]
    con.executemany("INSERT INTO v(chunk_id, embedding) VALUES (?,?)", rows)
    con.commit()
    ins = time.perf_counter() - t0
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.commit()
    con.close()
    sz = os.path.getsize(path)
    con = sqlite3.connect(path)
    con.enable_load_extension(True)
    sqlite_vec.load(con)
    con.enable_load_extension(False)
    lat = timed(lambda: con.execute(
        "SELECT chunk_id, distance FROM v WHERE embedding MATCH ? AND k=20",
        (q.tobytes(),)).fetchall(), 30)
    print(f"  sqlite-vec (disk)     : p50={pct(lat,50):>7.2f} ms  p90={pct(lat,90):>7.2f} ms  "
          f"file={sz/1024/1024:.1f} MiB  insert={ins:.0f}s")
    con.close()

    # 3) usearch
    t0 = time.perf_counter()
    idx = Index(ndim=DIM, metric="cos", connectivity=16, expansion_add=128, expansion_search=64)
    idx.add(np.arange(N), X)
    bu = time.perf_counter() - t0
    lat = timed(lambda: idx.search(q, 20), 50)
    got = set(idx.search(q, 20).keys.tolist())
    print(f"  usearch M=16          : p50={pct(lat,50):>7.2f} ms  p90={pct(lat,90):>7.2f} ms  "
          f"mem={idx.memory_usage/1024/1024:.1f} MiB  build={bu:.0f}s  recall@20={len(truth&got)/20:.2f}")

    # 4) hnswlib
    t0 = time.perf_counter()
    h = hnswlib.Index(space="cosine", dim=DIM)
    h.init_index(max_elements=N, M=16, ef_construction=200)
    h.add_items(X, np.arange(N))
    bh = time.perf_counter() - t0
    h.set_ef(64)
    lat = timed(lambda: h.knn_query(q, k=20), 50)
    got = set(h.knn_query(q, k=20)[0][0].tolist())
    print(f"  hnswlib M=16 ef=64    : p50={pct(lat,50):>7.2f} ms  p90={pct(lat,90):>7.2f} ms  "
          f"build={bh:.0f}s  recall@20={len(truth&got)/20:.2f}")

    for f in (path, path+"-wal", path+"-shm"):
        if os.path.exists(f):
            try:
                os.remove(f)
            except OSError:
                pass


if __name__ == "__main__":
    main()
