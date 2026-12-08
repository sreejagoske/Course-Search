"""Search quality reflection: run the same queries through keyword, exact and HNSW search.

The 10 queries below were written down BEFORE any result was looked at (spec tip 34):
  E = exact terminology, P = paraphrase (different words from the documents), F = with filters.
Output: reflection/results.json (top-5 per mode, plus HNSW-vs-exact overlap) and
        reflection/results.md (side-by-side tables).
Also records a sensitivity check: HNSW with a small ef_search and with iterative scans off,
to show when the approximate index starts to disagree with exact search.
Usage:  python reflection/run_reflection.py   (server from config.py / DATABASE_URL)
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import psycopg  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402
from ingest import get_embedder  # noqa: E402
from search import run_search  # noqa: E402
from config import DATABASE_URL  # noqa: E402

QUERIES = [
    ("E1", "exact terms", "two-phase locking", None, None),
    ("E2", "exact terms", "Boyce-Codd normal form", None, None),
    ("E3", "exact terms", "Dijkstra's algorithm with a binary heap", None, None),
    ("P1", "paraphrase", "How can several users update data without interfering with one another?", None, None),
    ("P2", "paraphrase", "How do I avoid storing the same fact in two places in my tables?", None, None),
    ("P3", "paraphrase", "What makes a lookup by key fast without reading the whole table?", None, None),
    ("P4", "paraphrase", "How do you break a big problem into overlapping smaller ones and reuse the answers?", None, None),
    ("P5", "paraphrase", "What happens to committed work if the server crashes?", None, None),
    ("F1", "filtered", "order of tasks that depend on each other", "CS-GY 6033", "graphs"),
    ("F2", "filtered", "choosing the best way to run a query", "CS-GY 6083", "query-processing"),
]
K = 5


def short(r):
    return {"doc": r["title"], "chunk": r["chunk_no"], "section": r["section_label"],
            "score": round(float(r["score"]), 4), "passage": r["passage_text"][:160]}


def main():
    conn = psycopg.connect(DATABASE_URL, autocommit=True, row_factory=dict_row)
    emb = get_embedder()
    out = []
    for qid, kind, text, course, topic in QUERIES:
        row = {"id": qid, "kind": kind, "query": text, "course": course, "topic": topic, "modes": {}}
        for mode in ("keyword", "exact", "hnsw"):
            rows, _, _ = run_search(conn, emb, text, mode, K, course, topic)
            row["modes"][mode] = [short(r) for r in rows]
        # agreement of HNSW (default ef_search=40, iterative scan) with exact search, at k=5 and k=10
        for k in (5, 10):
            ex = {(r["doc_id"], r["chunk_no"]) for r in run_search(conn, emb, text, "exact", k, course, topic)[0]}
            hn = {(r["doc_id"], r["chunk_no"]) for r in run_search(conn, emb, text, "hnsw", k, course, topic)[0]}
            row[f"overlap@{k}"] = f"{len(ex & hn)}/{len(ex)}" if ex else "empty"
        # sensitivity: low search effort, and no iterative scan (matters for filtered queries)
        sens = {}
        ex10 = [(r["doc_id"], r["chunk_no"]) for r in run_search(conn, emb, text, "exact", 10, course, topic)[0]]
        for label, ef, it in (("ef=10", 10, True), ("ef=40 no-iter", 40, False), ("ef=10 no-iter", 10, False)):
            hn = [(r["doc_id"], r["chunk_no"]) for r in run_search(conn, emb, text, "hnsw", 10, course, topic, ef, it)[0]]
            sens[label] = {"returned": len(hn), "overlap": len(set(hn) & set(ex10)), "exact": len(ex10)}
        row["sensitivity"] = sens
        out.append(row)
    json.dump(out, open(os.path.join(ROOT, "reflection", "results.json"), "w"), indent=1)

    md = ["# Search quality reflection: top-5 results per mode\n"]
    for r in out:
        f = (f" · course {r['course']}" if r["course"] else "") + (f" · topic {r['topic']}" if r["topic"] else "")
        md.append(f"## {r['id']} ({r['kind']}): {r['query']}{f}\n")
        md.append("| Rank | Keyword (ts_rank_cd) | Exact cosine (distance) | HNSW cosine (distance) |")
        md.append("|---|---|---|---|")
        for i in range(K):
            cells = []
            for m in ("keyword", "exact", "hnsw"):
                L = r["modes"][m]
                cells.append(f"{L[i]['doc']} #{L[i]['chunk']} ({L[i]['score']})" if i < len(L) else "–")
            md.append(f"| {i + 1} | " + " | ".join(cells) + " |")
        md.append(f"\nHNSW vs exact overlap: {r['overlap@5']} at k=5, {r['overlap@10']} at k=10. "
                  f"Sensitivity (k=10): {r['sensitivity']}\n")
    open(os.path.join(ROOT, "reflection", "results.md"), "w").write("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
