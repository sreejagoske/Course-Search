"""Write reflection/query_plans.txt: EXPLAIN (ANALYZE, BUFFERS) of the exact SQL each mode runs.
Each plan is captured after two warm-up runs. The 384-number query vector is shortened in the output.
Usage: python reflection/capture_plans.py   (server from config.py / DATABASE_URL)"""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import psycopg
from psycopg.rows import dict_row
from ingest import get_embedder
from search import explain
from config import DATABASE_URL

CASES = [
    ("A. Exact cosine search (baseline, no HNSW)", "exact",
     "What happens to committed work if the server crashes?", None, None),
    ("B. HNSW cosine search, unfiltered", "hnsw",
     "What happens to committed work if the server crashes?", None, None),
    ("C. HNSW cosine search, course + topic filter (iterative scan)", "hnsw",
     "order of tasks that depend on each other", "CS-GY 6033", "graphs"),
    ("D. Keyword (full-text) search", "keyword", "two-phase locking", None, None),
]

def main():
    conn = psycopg.connect(DATABASE_URL,
                           row_factory=dict_row, autocommit=True)
    emb = get_embedder()
    out = []
    for title, mode, q, course, topic in CASES:
        for _ in range(2):
            explain(conn, emb, q, mode, 5, course, topic)
        plan = explain(conn, emb, q, mode, 5, course, topic)
        plan = re.sub(r"'\[[^\]]*\]'", "'[384 numbers]'", plan)
        extra = f"  (course {course}, topic {topic})" if course else ""
        out.append(f"{title}\nquery: {q}{extra}\n{plan}\n")
    path = os.path.join(os.path.dirname(__file__), "query_plans.txt")
    open(path, "w").write("\n".join(out))
    print("wrote", path)

if __name__ == "__main__":
    main()
