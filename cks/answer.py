"""Ask (optional RAG extension): answer a question from retrieved passages, with citations.

This is an *extractive* answerer. It does not generate new text: the answer is made of whole
sentences copied from the retrieved passages, each followed by a citation [n] to the passage it
came from. That keeps it CPU-only (no language model to download or pay for) and means every
sentence is, by construction, supported by the passage it cites.

Steps
  1. Retrieve: exact cosine search (search.run_search, mode "exact") for the top RETRIEVE_K
     passages, with the usual course/topic filters applied before ranking.
  2. Insufficient evidence: if even the best passage is farther than ABSTAIN_DISTANCE, say so
     and show the closest passages instead of pretending to answer.
  3. Select: split the passages within PASSAGE_WINDOW of the best one into sentences, embed them,
     and keep up to MAX_SENTENCES sentences closer than SENTENCE_MAX_DISTANCE.
  4. Present: sentences in passage-rank order, each with its citation; sources listed below.

Thresholds were fixed before the evaluation in reflection/extensions_eval.py, from the reflection
observation that a best distance above about 0.7 usually meant no passage really matched.
"""
import re
import time

import search

RETRIEVE_K = 5
ABSTAIN_DISTANCE = 0.70
PASSAGE_WINDOW = 0.12
SENTENCE_MAX_DISTANCE = 0.75
MAX_SENTENCES = 3

_SENT = re.compile(r"[^.!?]+(?:[.!?]+|$)")


def split_sentences(text):
    return [s.strip() for s in _SENT.findall(text) if len(s.strip()) > 20]


def answer(conn, embedder, question, course=None, topic=None):
    """Return a dict: status ('answered' | 'insufficient' | 'no_passages'), sentences, sources, timings."""
    t0 = time.perf_counter()
    rows, embed_ms, retrieval_ms = search.run_search(conn, embedder, question, "exact", RETRIEVE_K, course, topic)
    out = {"question": question, "passages": rows, "sentences": [], "sources": [],
           "embed_ms": embed_ms, "retrieval_ms": retrieval_ms}
    if not rows:
        out["status"] = "no_passages"
        return _done(out, t0)
    best = rows[0]["score"]
    if best > ABSTAIN_DISTANCE:
        out["status"] = "insufficient"
        return _done(out, t0)

    # candidate sentences from the passages close to the best one
    cands = []
    for rank, r in enumerate(rows):
        if r["score"] > best + PASSAGE_WINDOW:
            break
        for pos, s in enumerate(split_sentences(r["passage_text"])):
            cands.append({"rank": rank, "pos": pos, "text": s, "row": r})
    if not cands:
        out["status"] = "insufficient"
        return _done(out, t0)

    qv = embedder.embed([question])[0]
    sv = embedder.embed([c["text"] for c in cands])
    for c, v in zip(cands, sv):
        c["distance"] = float(1.0 - (qv @ v))        # vectors are L2-normalised → cosine distance
    picked = sorted((c for c in cands if c["distance"] <= SENTENCE_MAX_DISTANCE), key=lambda c: c["distance"])[:MAX_SENTENCES]
    if not picked:
        out["status"] = "insufficient"
        return _done(out, t0)
    picked.sort(key=lambda c: (c["rank"], c["pos"]))   # read in source order

    src_index = {}
    for c in picked:
        r = c["row"]; key = (r["doc_id"], r["chunk_no"])
        if key not in src_index:
            src_index[key] = len(src_index) + 1
            out["sources"].append({"n": src_index[key], **r})
        out["sentences"].append({"text": c["text"], "cite": src_index[key], "distance": c["distance"],
                                 "supported": c["text"] in r["passage_text"]})
    out["status"] = "answered"
    return _done(out, t0)


def _done(out, t0):
    out["total_ms"] = (time.perf_counter() - t0) * 1000
    return out
