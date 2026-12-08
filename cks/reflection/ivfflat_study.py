"""IVFFlat study (optional extension): a second approximate index compared with HNSW and exact search.

Runs on a scratch copy of the database (cks_ivf), so the application's database is never changed.

    python reflection/ivfflat_study.py

For each configuration, on the 10 reflection queries at k = 10:
  * overlap with the exact top 10 (shared passages / exact result count), averaged;
  * how many rows came back (filtered queries can come back short);
  * database retrieval latency: 3 warm-up runs, then 10 timed runs per query; median and p95 over
    all timed runs. The timed boundary is conn.execute(...).fetchall() of the search SQL only;
    the query embedding is computed once beforehand and is not included.
Also index build time and size. EXPLAIN is checked once per configuration to confirm which access
path really ran. Results go to reflection/ivfflat_results.md and ivfflat_results.json.
"""
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import psycopg  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402

import setup_db  # noqa: E402
from config import url_for_db  # noqa: E402
from embed import to_pgvector  # noqa: E402
from ingest import get_embedder  # noqa: E402
from run_reflection import QUERIES  # noqa: E402
from search import EXACT_SQL  # noqa: E402

K, WARM, RUNS = 10, 3, 10
LISTS = 12                       # ≈ sqrt(155 rows); pgvector suggests rows/1000 for small tables, i.e. 1 list
SQL = EXACT_SQL.replace("/* mode: exact */", "/* study */")


def p95(xs):
    xs = sorted(xs); return xs[min(len(xs) - 1, int(round(0.95 * (len(xs) - 1))))]


def run(conn, settings, params, explain=False):
    with conn.transaction():
        for s in settings:
            conn.execute(s)
        if explain:
            return "\n".join(r["QUERY PLAN"] for r in conn.execute("EXPLAIN (ANALYZE, COSTS OFF) " + SQL, params, prepare=False))
        t0 = time.perf_counter()
        rows = conn.execute(SQL, params, prepare=False).fetchall()
        return rows, (time.perf_counter() - t0) * 1000


def measure(conn, name, settings, qs, exact):
    lat, overlaps, counts, short = [], [], [], 0
    for q in qs:
        for _ in range(WARM):
            run(conn, settings, q["params"])
        for i in range(RUNS):
            rows, ms = run(conn, settings, q["params"])
            lat.append(ms)
        got = [(r["doc_id"], r["chunk_no"]) for r in rows]
        ex = exact[q["id"]]
        overlaps.append(len(set(got) & set(ex)) / max(1, len(ex)))
        counts.append(len(got)); short += len(got) < len(ex)
    plan = run(conn, settings, qs[-1]["params"], explain=True)   # a filtered query
    path = ("ivfflat" if "chunk_embedding_ivf" in plan else "hnsw" if "chunk_embedding_hnsw" in plan
            else "seq scan" if "Seq Scan on chunk" in plan else "other")
    return {"config": name, "access_path": path, "mean_overlap": sum(overlaps) / len(overlaps),
            "min_overlap": min(overlaps), "min_rows": min(counts), "short_queries": short,
            "per_query_overlap": {q["id"]: o for q, o in zip(qs, overlaps)},
            "median_ms": statistics.median(lat), "p95_ms": p95(lat)}


def main():
    url = setup_db.rebuild("cks_ivf", quiet=True)
    conn = psycopg.connect(url, row_factory=dict_row, autocommit=True)
    emb = get_embedder()
    qs = []
    for qid, kind, text, course, topic in QUERIES:
        qs.append({"id": qid, "kind": kind, "params": {"q": to_pgvector(emb.embed([text])[0]), "k": K,
                                                       "course": course, "topic": topic, "text": text}})
    conn.execute("ANALYZE")

    exact_set = ["SET LOCAL enable_indexscan = off"]
    exact = {q["id"]: [(r["doc_id"], r["chunk_no"]) for r in run(conn, exact_set, q["params"])[0]] for q in qs}
    force = ["SET LOCAL enable_seqscan = off", "SET LOCAL enable_bitmapscan = off", "SET LOCAL jit = off"]
    out = {"rows": conn.execute("SELECT count(*) AS n FROM chunk").fetchone()["n"], "k": K, "lists": LISTS, "configs": []}
    out["configs"].append(measure(conn, "exact (seq scan)", exact_set, qs, exact))

    # HNSW: rebuild once to time it; m and ef_construction fixed, only ef_search varies.
    conn.execute("DROP INDEX chunk_embedding_hnsw")
    t0 = time.perf_counter()
    conn.execute("CREATE INDEX chunk_embedding_hnsw ON chunk USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64)")
    out["hnsw_build_ms"] = (time.perf_counter() - t0) * 1000
    out["hnsw_size_kb"] = conn.execute("SELECT pg_relation_size('chunk_embedding_hnsw') / 1024 AS kb").fetchone()["kb"]
    for ef in (10, 40, 100):
        for it in ("off", "relaxed_order"):
            out["configs"].append(measure(conn, f"HNSW ef_search={ef}, iterative={it}",
                                          force + [f"SET LOCAL hnsw.ef_search = {ef}", f"SET LOCAL hnsw.iterative_scan = {it}"], qs, exact))

    # IVFFlat: only this index present while it is measured.
    conn.execute("DROP INDEX chunk_embedding_hnsw")
    t0 = time.perf_counter()
    conn.execute(f"CREATE INDEX chunk_embedding_ivf ON chunk USING ivfflat (embedding vector_cosine_ops) WITH (lists = {LISTS})")
    out["ivf_build_ms"] = (time.perf_counter() - t0) * 1000
    out["ivf_size_kb"] = conn.execute("SELECT pg_relation_size('chunk_embedding_ivf') / 1024 AS kb").fetchone()["kb"]
    conn.execute("ANALYZE chunk")
    for probes in (1, 3, LISTS):
        for it in ("off", "relaxed_order"):
            out["configs"].append(measure(conn, f"IVFFlat probes={probes}, iterative={it}",
                                          force + [f"SET LOCAL ivfflat.probes = {probes}", f"SET LOCAL ivfflat.iterative_scan = {it}"], qs, exact))
    conn.close()
    with psycopg.connect(url_for_db("postgres"), autocommit=True) as admin:
        admin.execute("DROP DATABASE IF EXISTS cks_ivf WITH (FORCE)")

    out["software"] = {"postgresql": "16.15", "pgvector": "0.8.0"}
    json.dump(out, open(os.path.join(HERE, "ivfflat_results.json"), "w"), indent=1)
    md = [f"# IVFFlat vs HNSW vs exact ({out['rows']} passages, k = {K}, 10 queries)", "",
          f"HNSW (m = 16, ef_construction = 64): build {out['hnsw_build_ms']:.1f} ms, size {out['hnsw_size_kb']} kB.  ",
          f"IVFFlat (lists = {LISTS}): build {out['ivf_build_ms']:.1f} ms, size {out['ivf_size_kb']} kB.", "",
          "| Configuration | Plan used | Mean overlap@10 | Worst query | Fewest rows | Short queries | Median ms | p95 ms |",
          "|---|---|---|---|---|---|---|---|"]
    for c in out["configs"]:
        md.append(f"| {c['config']} | {c['access_path']} | {c['mean_overlap']:.3f} | {c['min_overlap']:.1f} | {c['min_rows']} | "
                  f"{c['short_queries']} | {c['median_ms']:.3f} | {c['p95_ms']:.3f} |")
    open(os.path.join(HERE, "ivfflat_results.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
