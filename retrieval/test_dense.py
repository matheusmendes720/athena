"""End-to-end dense-arm integration test on the SHIPPED index.
Uses deterministic pseudo-embeddings (no API key available) to prove the
vector -> RRF -> graph -> hydrate pipeline works and to measure the
dense arm's contribution to fusion.
"""
from __future__ import annotations

import os
import sqlite3
import statistics
import time

import numpy as np

import vaultsearch as vs

DIM = 1536
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    con = sqlite3.connect(os.path.join(HERE, "index.sqlite"))
    chunk_ids = [r[0] for r in con.execute("SELECT id FROM chunks")]
    N = len(chunk_ids)
    print(f"chunks in index: {N}")

    # Deterministic pseudo-embeddings: hash the chunk text into DIM dims.
    # Not semantic - this validates the PLUMBING and the latency, not quality.
    rng = np.random.default_rng(3)
    print("generating pseudo-embeddings...")
    t0 = time.perf_counter()
    X = rng.standard_normal((N, DIM)).astype(np.float32)
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    print(f"  {time.perf_counter()-t0:.1f}s  ({X.nbytes/1024/1024:.1f} MiB)")

    # Dense arm: numpy brute force (the recommended approach at this size)
    def vector_arm(qvec, limit=50):
        sims = X @ qvec
        idx = np.argpartition(-sims, limit)[:limit]
        idx = idx[np.argsort(-sims[idx])]
        return {int(chunk_ids[i]): (r, float(-sims[i])) for r, i in enumerate(idx, 1)}

    queries = [
        "embedding vector dimensions",
        "maturacao embeddings",
        "kubernetes deployment strategy",
        "como usar pydantic dataclasses",
        "学习",
    ]
    print("\n=== dense arm latency (numpy brute force, in-RAM) ===")
    lat = []
    for q in queries:
        qv = rng.standard_normal(DIM).astype(np.float32)
        qv /= np.linalg.norm(qv)
        t = time.perf_counter()
        va = vector_arm(qv)
        lat.append((time.perf_counter() - t) * 1000)
    print(f"  p50={statistics.median(lat):.2f} ms  max={max(lat):.2f} ms  (N={N}, dim={DIM})")

    # Full hybrid through the shipped search(), injecting the dense arm.
    print("\n=== full hybrid (BM25 + dense + graph) via search() ===")
    patched = {}
    orig = vs.vector_arm
    def vector_arm_patched(con, qvec, limit=50):
        if qvec is None:
            return {}
        sims = X @ qvec
        idx = np.argpartition(-sims, limit)[:limit]
        idx = idx[np.argsort(-sims[idx])]
        return {int(chunk_ids[i]): (r, float(-sims[i])) for r, i in enumerate(idx, 1)}
    vs.vector_arm = vector_arm_patched

    tot = []
    for q in queries:
        qv = rng.standard_normal(DIM).astype(np.float32)
        qv /= np.linalg.norm(qv)
        res, st = vs.search(con, q, qvec=qv, k=5)
        tot.append(st["total_ms"])
        print(f"  {q[:34]:<36} bm25={st['bm25_ms']:>5} vec={st['vector_ms']:>5} "
              f"graph={st['graph_ms']:>5} total={st['total_ms']:>6}ms "
              f"bm25hits={st['bm25_hits']:>3} vechits={st['vector_hits']:>3}")
        for r in res[:3]:
            g = " [graph]" if r["from_graph"] else ""
            print(f"        {r['rrf_score']:.5f}  {r['path'][:52]:<52}{g}")
    print(f"\n  median total = {statistics.median(tot):.2f} ms   max = {max(tot):.2f} ms")
    vs.vector_arm = orig


if __name__ == "__main__":
    main()
