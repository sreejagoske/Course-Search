"""The three retrieval modes. Retrieval is always a PostgreSQL query.

keyword : PostgreSQL full-text search. plainto_tsquery('english', q) (all terms must
          match after stemming / stop-word removal), ranked by ts_rank_cd; uses the
          GIN index on chunk.passage_tsv. Score: higher is better.
exact   : exact cosine search. Every eligible chunk (ready document, active model,
          course/topic filter applied FIRST) is compared with the query vector and
          sorted by embedding <=> q. enable_indexscan is turned off inside the
          transaction so the HNSW index can never be used: the plan is a sequential
          scan + top-k sort. Distance: lower is better (0 = same direction).
hnsw    : approximate cosine search through the HNSW index (m=16,
          ef_construction=64), hnsw.ef_search = 40, iterative index scans in
          relaxed order so filtered searches keep scanning until k rows pass the
          filters (or the scan limit is hit). Results are re-sorted by distance.
Embeddings are L2-normalized, so cosine distance = 1 - dot product.
"""
import time

from embed import to_pgvector

MODES = ("keyword", "exact", "hnsw", "hybrid")
MODE_LABEL = {"keyword": "Keyword (full-text)", "exact": "Exact vector (cosine)", "hnsw": "HNSW vector (cosine)",
              "hybrid": "Hybrid (keyword + vector, RRF)"}
RRF_K = 60          # reciprocal-rank-fusion constant (the usual default from Cormack et al. 2009)
HYBRID_POOL = 50    # how many candidates each list contributes before fusing
HNSW_EF_SEARCH = 40
MAX_QUERY_CHARS = 500

_FILTERS = """
  AND  (%(course)s::text IS NULL OR c.course_code = %(course)s)
  AND  (%(topic)s::text IS NULL OR EXISTS (
          SELECT 1 FROM doc_topic dt JOIN topic t ON t.topic_id = dt.topic_id
          WHERE  dt.doc_id = d.doc_id AND t.name = %(topic)s))"""

_COLS = """ch.doc_id, ch.chunk_no, ch.section_label, ch.passage_text, ch.char_start, ch.char_end,
       d.title, d.source_ref, c.course_code"""

KEYWORD_SQL = f"""
SELECT {_COLS}, ts_rank_cd(ch.passage_tsv, q) AS score
FROM   chunk ch
JOIN   document d ON d.doc_id = ch.doc_id
JOIN   course   c ON c.course_id = d.course_id,
       plainto_tsquery('english', %(text)s) q
WHERE  d.ingestion_status = 'ready'
  AND  ch.passage_tsv @@ q {_FILTERS}
ORDER BY score DESC, ch.doc_id, ch.chunk_no
LIMIT  %(k)s"""

# Vector modes: the inner query touches ONLY the chunk table, ordered by the distance
# operator, so the planner can drive it with the HNSW index (hnsw mode) or a sequential
# scan + top-k sort (exact mode). Eligibility (ready document, active model, course/topic
# filters) is computed first as an InitPlan (ARRAY(...)) and applied as a filter on that
# scan; metadata is joined only to the k winners. The "+ 0" makes those two filters
# non-indexable on purpose, so B-tree indexes on chunk (primary key, model_id) cannot be
# chosen instead of the HNSW index for the ordering.
_ELIGIBLE = f"""
  ch.model_id + 0 = (SELECT model_id FROM embedding_model WHERE is_active)
  AND ch.doc_id + 0 = ANY (ARRAY(
        SELECT d.doc_id FROM document d JOIN course c ON c.course_id = d.course_id
        WHERE  d.ingestion_status = 'ready' {_FILTERS}))"""

VECTOR_SQL = f"""
WITH hits AS MATERIALIZED (
    SELECT ch.doc_id, ch.chunk_no, ch.embedding <=> %(q)s::vector AS score
    FROM   chunk ch
    WHERE  {_ELIGIBLE}
    ORDER BY ch.embedding <=> %(q)s::vector
    LIMIT  %(k)s)
SELECT {_COLS}, h.score
FROM   hits h
JOIN   chunk ch   ON ch.doc_id = h.doc_id AND ch.chunk_no = h.chunk_no
JOIN   document d ON d.doc_id = ch.doc_id
JOIN   course   c ON c.course_id = d.course_id
ORDER BY h.score, ch.doc_id, ch.chunk_no"""

# Same SQL for both vector modes; only the session settings differ (see run_search).
# The leading comment makes the two texts different, and run_search passes prepare=False,
# so a plan prepared for one mode is never reused for the other (psycopg auto-prepares a
# statement after 5 executions on one connection, and a cached plan ignores SET LOCAL).
EXACT_SQL = "/* mode: exact */" + VECTOR_SQL
HNSW_SQL = "/* mode: hnsw */" + VECTOR_SQL


# Hybrid (optional extension): reciprocal rank fusion of two ranked lists, all in SQL.
#   * keyword list: the query's stemmed words joined with OR (plainto_tsquery joins them with AND,
#     which is why plain keyword search finds nothing for most natural questions), ranked by ts_rank_cd;
#   * vector list: exact cosine distance over the same eligible passages;
#   * fused score = sum over the lists a passage appears in of 1 / (60 + rank in that list).
# Filters are applied to both lists before ranking, exactly as in the other modes.
HYBRID_SQL = f"""/* mode: hybrid */
WITH elig AS MATERIALIZED (
    SELECT d.doc_id FROM document d JOIN course c ON c.course_id = d.course_id
    WHERE  d.ingestion_status = 'ready' {_FILTERS}),
q AS (SELECT replace(plainto_tsquery('english', %(text)s)::text, ' & ', ' | ')::tsquery AS tsq),
vec AS (
    SELECT ch.doc_id, ch.chunk_no, ch.embedding <=> %(q)s::vector AS dist,
           row_number() OVER (ORDER BY ch.embedding <=> %(q)s::vector, ch.doc_id, ch.chunk_no) AS r
    FROM   chunk ch
    WHERE  ch.model_id = (SELECT model_id FROM embedding_model WHERE is_active)
      AND  ch.doc_id IN (SELECT doc_id FROM elig)
    ORDER BY r LIMIT %(pool)s),
kw AS (
    SELECT ch.doc_id, ch.chunk_no,
           row_number() OVER (ORDER BY ts_rank_cd(ch.passage_tsv, q.tsq) DESC, ch.doc_id, ch.chunk_no) AS r
    FROM   chunk ch, q
    WHERE  ch.passage_tsv @@ q.tsq AND ch.doc_id IN (SELECT doc_id FROM elig)
    ORDER BY r LIMIT %(pool)s),
fused AS (
    SELECT doc_id, chunk_no, sum(1.0 / ({RRF_K} + r)) AS score
    FROM   (SELECT doc_id, chunk_no, r FROM vec UNION ALL SELECT doc_id, chunk_no, r FROM kw) u
    GROUP BY doc_id, chunk_no)
SELECT {_COLS}, f.score::float8 AS score, v.dist AS distance, v.r AS vec_rank, k.r AS kw_rank
FROM   fused f
JOIN   chunk ch   ON ch.doc_id = f.doc_id AND ch.chunk_no = f.chunk_no
JOIN   document d ON d.doc_id = ch.doc_id
JOIN   course   c ON c.course_id = d.course_id
LEFT JOIN vec v   ON v.doc_id = f.doc_id AND v.chunk_no = f.chunk_no
LEFT JOIN kw  k   ON k.doc_id = f.doc_id AND k.chunk_no = f.chunk_no
ORDER BY f.score DESC, v.dist NULLS LAST, ch.doc_id, ch.chunk_no
LIMIT  %(k)s"""


def run_search(conn, embedder, text, mode, k, course=None, topic=None, ef_search=HNSW_EF_SEARCH,
               iterative=True):
    """Return (rows, embed_ms, retrieval_ms). Caller validates inputs first."""
    params = {"text": text, "k": k, "course": course, "topic": topic, "pool": HYBRID_POOL}
    embed_ms = None
    if mode != "keyword":
        t0 = time.perf_counter()
        vec = embedder.embed([text])[0]          # raises ValueError on bad dimension / NaN / zero
        params["q"] = to_pgvector(vec)
        embed_ms = (time.perf_counter() - t0) * 1000
    with conn.transaction():
        if mode == "exact":
            conn.execute("SET LOCAL enable_indexscan = off")      # exact baseline never touches HNSW
        elif mode == "hnsw":
            conn.execute("SET LOCAL enable_seqscan = off")        # make the planner take the index:
            conn.execute("SET LOCAL enable_bitmapscan = off")     # no seq/bitmap scan on chunk
            conn.execute("SET LOCAL jit = off")                   # a sub-ms query; JIT only adds time
            conn.execute("SELECT set_config('hnsw.ef_search', %s, true)", (str(int(ef_search)),))
            conn.execute("SELECT set_config('hnsw.iterative_scan', %s, true)",
                         ("relaxed_order" if iterative else "off",))
        sql = {"keyword": KEYWORD_SQL, "exact": EXACT_SQL, "hnsw": HNSW_SQL, "hybrid": HYBRID_SQL}[mode]
        t0 = time.perf_counter()
        rows = conn.execute(sql, params, prepare=False).fetchall()
        retrieval_ms = (time.perf_counter() - t0) * 1000
    return rows, embed_ms, retrieval_ms


def explain(conn, embedder, text, mode, k, course=None, topic=None):
    """EXPLAIN (ANALYZE, BUFFERS) of the exact SQL a mode runs (used in the demo/report)."""
    params = {"text": text, "k": k, "course": course, "topic": topic, "pool": HYBRID_POOL}
    if mode != "keyword":
        params["q"] = to_pgvector(embedder.embed([text])[0])
    with conn.transaction():
        if mode == "exact":
            conn.execute("SET LOCAL enable_indexscan = off")
        elif mode == "hnsw":
            conn.execute("SET LOCAL enable_seqscan = off")
            conn.execute("SET LOCAL enable_bitmapscan = off")
            conn.execute("SET LOCAL jit = off")
            conn.execute("SET LOCAL hnsw.ef_search = 40")
            conn.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")
        sql = {"keyword": KEYWORD_SQL, "exact": EXACT_SQL, "hnsw": HNSW_SQL, "hybrid": HYBRID_SQL}[mode]
        cur = conn.execute("EXPLAIN (ANALYZE, BUFFERS, COSTS OFF) " + sql, params, prepare=False)
        return "\n".join(list(r.values())[0] for r in cur.fetchall())
