"""Ingestion pipeline: split -> embed -> publish, and safe content replacement.

Chunking configuration (same as Part 2, recorded in the embedding_model row):
  model   sentence-transformers/all-MiniLM-L6-v2, Xenova fp32 ONNX @751bff37..., 384-d
  chunks  at most 200 WordPiece tokens (model limit 256), 40-token overlap when a
          section must be split; splitter "recursive markdown v1 (heading > paragraph >
          sentence)". Source location = section_label + char_start/char_end offsets.
Part 3 extension (backward compatible): text before the first '## ' heading, or a
document with no headings at all, becomes a section labelled "Introduction". For every
Part 2 document (all start with a heading) the chunks are identical.

New document (use case 23):
  1. INSERT document as 'pending' (+ topic links)         -> committed
  2. split + embed outside any transaction                  (may fail)
  3. ONE transaction: re-check assignment, insert chunks, set 'ready'
     on failure: set 'failed' with the error text; the manager can retry.
Content replacement (use case 24):
  1. split + embed the NEW text first, outside any transaction (may fail -> nothing changed)
  2. ONE transaction: lock the document row (FOR UPDATE), re-check the manager's
     assignment, delete old chunks, insert new chunks, update source_text/updated_at.
  Any error rolls the whole transaction back, so readers only ever see the previous ready
  version or the complete new one, and a failed replacement keeps the last ready version.
"""
import re
import threading

from embed import Embedder, to_pgvector

CHUNK_TOKENS = 200
OVERLAP_TOKENS = 40
MAX_SOURCE_CHARS = 100_000
MAX_CHUNKS = 500

_embedder = None
_lock = threading.Lock()


def get_embedder() -> Embedder:
    global _embedder
    with _lock:
        if _embedder is None:
            _embedder = Embedder()
    return _embedder


class IngestionError(Exception):
    pass


# ---------------------------------------------------------------- chunking
def _sections(text):
    heads = list(re.finditer(r"^## (.+)$", text, flags=re.M))
    out = []
    first = heads[0].start() if heads else len(text)
    if text[:first].strip():
        out.append(("Introduction", 0, first))
    for i, h in enumerate(heads):
        out.append((h.group(1).strip(), h.end(), heads[i + 1].start() if i + 1 < len(heads) else len(text)))
    return out


def split_document(text, emb):
    """Return [(section_label, passage, char_start, char_end)], offsets index into text."""
    chunks = []
    for label, body_start, body_end in _sections(text):
        units = []
        for p in re.finditer(r"\S[\s\S]*?(?=\n\s*\n|\Z)", text[body_start:body_end]):
            ps = body_start + p.start()
            for s in re.finditer(r"[^.!?]+[.!?]+(?:\s|$)|[^.!?]+$", p.group(0)):
                if s.group(0).strip():
                    a = ps + s.start()
                    b = ps + s.start() + len(s.group(0).rstrip())
                    units.append((a, b, emb.count_tokens(text[a:b])))
        j = 0
        while j < len(units):
            k, tok = j, 0
            while k < len(units) and (tok + units[k][2] <= CHUNK_TOKENS or k == j):
                tok += units[k][2]
                k += 1
            a, b = units[j][0], units[k - 1][1]
            chunks.append((label[:200], text[a:b], a, b))
            if k >= len(units):
                break
            back, nj = 0, k
            while nj - 1 > j and back + units[nj - 1][2] <= OVERLAP_TOKENS:
                nj -= 1
                back += units[nj][2]
            j = nj
    return chunks


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip() + "\n"


def prepare_chunks(text, simulate_failure=None):
    """Split and embed. Raises IngestionError with a readable message."""
    if simulate_failure == "embed":
        raise IngestionError("Simulated embedding failure (demo switch was ticked).")
    emb = get_embedder()
    try:
        pieces = split_document(text, emb)
    except Exception as e:                                    # tokenizer problems etc.
        raise IngestionError(f"Splitting failed: {e}")
    if not pieces:
        raise IngestionError("The text produced no passages to index.")
    if len(pieces) > MAX_CHUNKS:
        raise IngestionError(f"The text produced {len(pieces)} chunks; the limit is {MAX_CHUNKS}.")
    try:
        vecs = emb.embed([p[1] for p in pieces])
    except Exception as e:                                    # model missing, bad vector...
        raise IngestionError(f"Embedding failed: {e}")
    return [(p, to_pgvector(v)) for p, v in zip(pieces, vecs)]


def _insert_chunks(conn, doc_id, prepared):
    model_id = conn.execute("SELECT model_id FROM embedding_model WHERE is_active").fetchone()
    if model_id is None:
        raise IngestionError("No active embedding model is recorded in embedding_model.")
    model_id = model_id["model_id"]
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO chunk (doc_id, chunk_no, model_id, passage_text, embedding,
                                  section_label, char_start, char_end)
               VALUES (%s, %s, %s, %s, %s::vector, %s, %s, %s)""",
            [(doc_id, i + 1, model_id, p[1], vec, p[0], p[2], p[3])
             for i, (p, vec) in enumerate(prepared)])
    return len(prepared)


def _assert_assignment(conn, doc_id, manager_id):
    """Lock the document and re-check the manager's assignment inside the transaction."""
    row = conn.execute(
        """SELECT d.doc_id, d.course_id, d.source_text, d.ingestion_status
           FROM   document d
           WHERE  d.doc_id = %s
             AND  EXISTS (SELECT 1 FROM manages m WHERE m.manager_id = %s AND m.course_id = d.course_id)
           FOR UPDATE OF d""", (doc_id, manager_id)).fetchone()
    if row is None:
        raise PermissionError("Document not found in your assigned courses.")
    return row


def ingest_document(conn, doc_id, manager_id, simulate_failure=None):
    """Steps 2-3 for a pending/failed document. Returns (ok, message, n_chunks)."""
    text = conn.execute("SELECT source_text FROM document WHERE doc_id = %s", (doc_id,)).fetchone()["source_text"]
    try:
        prepared = prepare_chunks(text, simulate_failure)
        with conn.transaction():
            _assert_assignment(conn, doc_id, manager_id)
            conn.execute("DELETE FROM chunk WHERE doc_id = %s", (doc_id,))   # leftovers of an older attempt
            n = _insert_chunks(conn, doc_id, prepared)
            if simulate_failure == "db":
                raise IngestionError("Simulated database failure while publishing; the transaction "
                                     "was rolled back, so no chunks were kept.")
            conn.execute("""UPDATE document SET ingestion_status = 'ready', ingestion_error = NULL,
                                   updated_at = greatest(now(), uploaded_at)
                            WHERE doc_id = %s""", (doc_id,))
        return True, f"Ingestion succeeded: {n} chunks embedded; the document is now published.", n
    except PermissionError:
        raise
    except Exception as e:
        msg = str(e) if isinstance(e, IngestionError) else f"{type(e).__name__}: {e}"
        conn.execute("""UPDATE document SET ingestion_status = 'failed', ingestion_error = %s,
                               updated_at = greatest(now(), uploaded_at)
                        WHERE doc_id = %s""", (msg[:2000], doc_id))
        return False, msg, 0


def replace_content(conn, doc_id, manager_id, new_text, simulate_failure=None):
    """Swap a ready document's text and chunks atomically. Returns (ok, message, n)."""
    try:
        prepared = prepare_chunks(new_text, simulate_failure)       # before touching anything
        with conn.transaction():
            _assert_assignment(conn, doc_id, manager_id)
            conn.execute("DELETE FROM chunk WHERE doc_id = %s", (doc_id,))
            n = _insert_chunks(conn, doc_id, prepared)
            if simulate_failure == "db":
                raise IngestionError("Simulated database failure after the old chunks were deleted and "
                                     "the new ones inserted; the transaction was rolled back.")
            conn.execute("""UPDATE document SET source_text = %s, ingestion_status = 'ready',
                                   ingestion_error = NULL, updated_at = greatest(now(), uploaded_at)
                            WHERE doc_id = %s""", (new_text, doc_id))
        return True, f"Content replaced: {n} new chunks embedded and published together.", n
    except PermissionError:
        raise
    except Exception as e:
        msg = str(e) if isinstance(e, IngestionError) else f"{type(e).__name__}: {e}"
        return False, msg, 0
