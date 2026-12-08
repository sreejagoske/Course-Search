"""Reproducible data loader for the Course Knowledge Search System (Part 2).

  python3 load_data.py            # DATABASE_URL defaults to postgresql:///cks
Requires schema.sql to have been run. Re-running wipes all rows and reloads the same data.
Pipeline per document (same as the application will do in Part 3):
  1. insert document as 'pending' and commit
  2. split the text into chunks and embed them (outside any transaction)
  3. one transaction: insert all chunks, set status 'ready', commit
"""
import hashlib, os, re, time
from datetime import datetime, timedelta, timezone

import psycopg
from embed import Embedder, to_pgvector, MODEL_NAME, MODEL_VERSION, DIM
import corpus

CHUNK_TOKENS = 200        # max word-piece tokens per chunk (model limit is 256)
OVERLAP_TOKENS = 40       # overlap when a long section has to be split
SPLITTER = "recursive markdown v1 (heading > paragraph > sentence)"
BASE = datetime(2026, 9, 1, 9, 0, tzinfo=timezone(timedelta(hours=-4)))
DSN = os.environ.get("DATABASE_URL", "postgresql:///cks")


def hash_password(pw: str, email: str) -> str:
    salt = hashlib.sha256(email.encode()).digest()[:16]       # deterministic for reproducibility
    dk = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt$16384$8$1${salt.hex()}${dk.hex()}"


# ------------------------------------------------------------------ chunking
def split_document(text: str, emb: Embedder):
    """Return [(section_label, passage, char_start, char_end)] with offsets into text."""
    chunks = []
    heads = list(re.finditer(r"^## (.+)$", text, flags=re.M))
    for i, h in enumerate(heads):
        label = h.group(1).strip()
        body_start = h.end()
        body_end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        # paragraphs -> sentences, keeping character offsets
        units = []
        for p in re.finditer(r"\S[\s\S]*?(?=\n\s*\n|\Z)", text[body_start:body_end]):
            ps = body_start + p.start()
            for s in re.finditer(r"[^.!?]+[.!?]+(?:\s|$)|[^.!?]+$", p.group(0)):
                if s.group(0).strip():
                    a = ps + s.start(); b = ps + s.start() + len(s.group(0).rstrip())
                    units.append((a, b, emb.count_tokens(text[a:b])))
        # greedily pack sentences up to CHUNK_TOKENS, carrying ~OVERLAP_TOKENS back
        j = 0
        while j < len(units):
            k, tok = j, 0
            while k < len(units) and (tok + units[k][2] <= CHUNK_TOKENS or k == j):
                tok += units[k][2]; k += 1
            a, b = units[j][0], units[k - 1][1]
            chunks.append((label, text[a:b], a, b))
            if k >= len(units):
                break
            back, nj = 0, k
            while nj - 1 > j and back + units[nj - 1][2] <= OVERLAP_TOKENS:
                nj -= 1; back += units[nj][2]
            j = nj
    return chunks


# ------------------------------------------------------------------ search
SEARCH_SQL = """
SELECT ch.doc_id, ch.chunk_no, ch.embedding <=> %(q)s::vector AS distance
FROM   chunk ch
JOIN   document d ON d.doc_id = ch.doc_id
JOIN   course   c ON c.course_id = d.course_id
WHERE  d.ingestion_status = 'ready'
  AND  ch.model_id = (SELECT model_id FROM embedding_model WHERE is_active)
  AND  (%(course)s::text IS NULL OR c.course_code = %(course)s)
  AND  (%(topic)s::text IS NULL OR EXISTS (
          SELECT 1 FROM doc_topic dt JOIN topic t ON t.topic_id = dt.topic_id
          WHERE dt.doc_id = d.doc_id AND t.name = %(topic)s))
ORDER BY distance
LIMIT  %(k)s"""

KEYWORD_SQL = """
SELECT ch.doc_id, ch.chunk_no, ts_rank_cd(ch.passage_tsv, q) AS score
FROM   chunk ch
JOIN   document d ON d.doc_id = ch.doc_id
JOIN   course   c ON c.course_id = d.course_id,
       plainto_tsquery('english', %(text)s) q
WHERE  d.ingestion_status = 'ready' AND ch.passage_tsv @@ q
  AND  (%(course)s::text IS NULL OR c.course_code = %(course)s)
  AND  (%(topic)s::text IS NULL OR EXISTS (
          SELECT 1 FROM doc_topic dt JOIN topic t ON t.topic_id = dt.topic_id
          WHERE dt.doc_id = d.doc_id AND t.name = %(topic)s))
ORDER BY score DESC
LIMIT  %(k)s"""


def run_search(conn, emb, text, mode, k, course, topic):
    embed_ms = None
    params = {"k": k, "course": course, "topic": topic, "text": text}
    if mode != "keyword":
        t0 = time.perf_counter()
        params["q"] = to_pgvector(emb.embed([text])[0])
        embed_ms = (time.perf_counter() - t0) * 1000
    with conn.transaction():
        if mode == "exact":
            conn.execute("SET LOCAL enable_indexscan = off")        # never use HNSW
        elif mode == "hnsw":
            conn.execute("SET LOCAL enable_seqscan = off")          # force the index path
            conn.execute("SET LOCAL hnsw.ef_search = 40")
            conn.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")
        t0 = time.perf_counter()
        rows = conn.execute(KEYWORD_SQL if mode == "keyword" else SEARCH_SQL, params).fetchall()
        retrieval_ms = (time.perf_counter() - t0) * 1000
    return rows, embed_ms, retrieval_ms


# ------------------------------------------------------------------ main
def main():
    emb = Embedder()
    conn = psycopg.connect(DSN, autocommit=True)
    conn.execute("""TRUNCATE search_record, feedback, saved, doc_topic, chunk, document,
                    embedding_model, topic, manages, course, user_settings, user_phone,
                    knowledge_manager, student, app_user RESTART IDENTITY CASCADE""")
    uid = {}
    # users, subclasses, phones, settings
    for i, (role, people) in enumerate((("manager", corpus.MANAGERS), ("student", corpus.STUDENTS))):
        for j, (email, name, (bno, street, city, state, zipc)) in enumerate(people):
            uid[email] = conn.execute(
                """INSERT INTO app_user (email, name, password_hash, role, building_number, street,
                                         city, state, zip_code, registered_at)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING user_id""",
                (email, name, hash_password("password123", email), role, bno, street, city, state,
                 zipc, BASE - timedelta(days=30 - 2 * i - j))).fetchone()[0]
            conn.execute(f"INSERT INTO {'knowledge_manager' if role == 'manager' else 'student'} (user_id) VALUES (%s)",
                         (uid[email],))
            mode, k, notif = corpus.SETTINGS.get(email, ("exact", 5, False))
            conn.execute("""INSERT INTO user_settings (user_id, default_mode, default_k, email_notifications)
                            VALUES (%s,%s,%s,%s)""", (uid[email], mode, k, notif))
    for email, phones in corpus.PHONES.items():
        for ph in phones:
            conn.execute("INSERT INTO user_phone VALUES (%s,%s)", (uid[email], ph))
    # courses, assignments, topics, model
    cid = {code: conn.execute("INSERT INTO course (course_code, title, description) VALUES (%s,%s,%s) RETURNING course_id",
                              (code, title, desc)).fetchone()[0] for code, title, desc in corpus.COURSES}
    for n, (email, code) in enumerate(corpus.MANAGES):
        conn.execute("INSERT INTO manages VALUES (%s,%s,%s)", (uid[email], cid[code], BASE - timedelta(days=20 - n)))
    tid = {t: conn.execute("INSERT INTO topic (name) VALUES (%s) RETURNING topic_id", (t,)).fetchone()[0]
           for t in corpus.TOPICS}
    model_id = conn.execute(
        """INSERT INTO embedding_model (model_name, model_version, dimension, chunk_size, chunk_overlap,
                                        splitter, is_active) VALUES (%s,%s,%s,%s,%s,%s,TRUE) RETURNING model_id""",
        (MODEL_NAME, MODEL_VERSION, DIM, CHUNK_TOKENS, OVERLAP_TOKENS, SPLITTER)).fetchone()[0]

    # documents: ingestion pipeline
    did, total_chunks = {}, 0
    all_docs = [d + ("ready", None) for d in corpus.DOCUMENTS] + corpus.PENDING_DOCUMENTS
    for n, (code, uploader, title, dtype, ref, topics, text, status, err) in enumerate(all_docs):
        text = text.strip() + "\n"
        ts = BASE + timedelta(days=n // 2, hours=n % 2)
        doc_id = conn.execute(
            """INSERT INTO document (course_id, uploader_id, title, doc_type, source_ref, source_text,
                                     uploaded_at, updated_at, ingestion_status)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'pending') RETURNING doc_id""",
            (cid[code], uid[uploader], title, dtype, ref, text, ts, ts)).fetchone()[0]   # step 1 (autocommit)
        did[title] = doc_id
        for t in topics:
            conn.execute("INSERT INTO doc_topic VALUES (%s,%s)", (doc_id, tid[t]))
        if status == "failed":
            conn.execute("UPDATE document SET ingestion_status='failed', ingestion_error=%s WHERE doc_id=%s",
                         (err, doc_id))
            continue
        if status == "pending":
            continue
        pieces = split_document(text, emb)                                             # step 2
        vecs = emb.embed([p[1] for p in pieces])
        with conn.transaction():                                                       # step 3
            with conn.cursor() as cur:
                cur.executemany(
                    """INSERT INTO chunk (doc_id, chunk_no, model_id, passage_text, embedding,
                                          section_label, char_start, char_end)
                       VALUES (%s,%s,%s,%s,%s::vector,%s,%s,%s)""",
                    [(doc_id, i + 1, model_id, p[1], to_pgvector(v), p[0], p[2], p[3])
                     for i, (p, v) in enumerate(zip(pieces, vecs))])
            conn.execute("UPDATE document SET ingestion_status='ready', updated_at=%s WHERE doc_id=%s",
                         (ts + timedelta(minutes=2), doc_id))
        total_chunks += len(pieces)

    # student actions
    for n, (email, title) in enumerate(corpus.SAVED):
        conn.execute("INSERT INTO saved VALUES (%s,%s,%s)", (uid[email], did[title], BASE + timedelta(days=40, hours=n)))
    for n, (email, title, rating, comment) in enumerate(corpus.FEEDBACK):
        conn.execute("INSERT INTO feedback VALUES (%s,%s,%s,%s,%s)",
                     (uid[email], did[title], rating, comment, BASE + timedelta(days=45, hours=n)))
    # searches: run them for real and log them
    now = datetime(2026, 11, 8, 12, 0, tzinfo=timezone(timedelta(hours=-5)))
    for email, text, mode, k, course, topic, mins in corpus.SEARCHES:
        rows, embed_ms, ret_ms = run_search(conn, emb, text, mode, k, course, topic)
        conn.execute("""INSERT INTO search_record (user_id, query_text, searched_at, search_mode, k,
                            course_filter, topic_filter, result_count, embed_ms, retrieval_ms)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                     (uid[email], text, now - timedelta(minutes=mins), mode, k, course, topic, len(rows),
                      None if embed_ms is None else round(embed_ms, 3), round(ret_ms, 3)))
    conn.execute("ANALYZE")
    print(f"loaded {len(uid)} users, {len(cid)} courses, {len(tid)} topics, "
          f"{len(all_docs)} documents, {total_chunks} chunks, {len(corpus.SEARCHES)} searches")


if __name__ == "__main__":
    main()
