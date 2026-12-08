"""Evaluate the two optional extensions on the reflection queries (python reflection/extensions_eval.py).

1. Hybrid search: top-5 for the same 10 queries, with each result's keyword and vector rank, and
   overlap with the exact-vector top-5.
2. Ask (extractive RAG): the same 10 questions plus 4 no-answer questions, fixed before running.
   Citation support is checked separately from retrieval:
     * support   – is every answer sentence copied word for word from the passage it cites?
     * retrieval – how close was the best passage (and did the system abstain when it should)?

Writes reflection/extensions_results.md and extensions_results.json.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

import psycopg  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402

import answer as A  # noqa: E402
from config import DATABASE_URL  # noqa: E402
from ingest import get_embedder  # noqa: E402
from run_reflection import QUERIES as _Q  # noqa: E402
from search import run_search  # noqa: E402

QUERIES = [dict(id=i, kind=k, query=t, course=c, topic=tp) for i, k, t, c, tp in _Q]

NO_ANSWER = [   # chosen before running; none of these is covered by the course notes
    ("N1", "What is the capital of Australia?"),
    ("N2", "How do I bake sourdough bread?"),
    ("N3", "Who won the 2018 FIFA World Cup?"),
    ("N4", "How does MongoDB shard a collection across servers?"),
]


def main():
    conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, autocommit=True)
    emb = get_embedder()
    out = {"hybrid": [], "ask": []}
    md = ["# Optional extensions: evaluation", ""]

    md += ["## Hybrid search (k = 5)", "", "| ID | Query | Hybrid top-5 (keyword rank / vector rank) | Same top-5 set as exact |", "|---|---|---|---|"]
    for q in QUERIES:
        hy = run_search(conn, emb, q["query"], "hybrid", 5, q["course"], q["topic"])[0]
        ex = run_search(conn, emb, q["query"], "exact", 5, q["course"], q["topic"])[0]
        hs = {(r["doc_id"], r["chunk_no"]) for r in hy}
        es = {(r["doc_id"], r["chunk_no"]) for r in ex}
        rows = [{"doc": r["title"], "section": r["section_label"], "chunk": r["chunk_no"], "score": float(r["score"]),
                 "kw_rank": r["kw_rank"], "vec_rank": r["vec_rank"], "distance": r["distance"]} for r in hy]
        out["hybrid"].append({"id": q["id"], "query": q["query"], "course": q["course"], "topic": q["topic"],
                              "rows": rows, "overlap_with_exact": len(hs & es)})
        cell = "<br>".join(f'{i+1}. {r["doc"]} · {r["section"]} (kw {r["kw_rank"] or "–"} / vec {r["vec_rank"] or "–"})'
                           for i, r in enumerate(rows))
        md.append(f'| {q["id"]} | {q["query"]} | {cell} | {len(hs & es)}/5 |')

    md += ["", "## Ask (extractive answers with citations)", "",
           f"Abstain when the best passage distance > {A.ABSTAIN_DISTANCE}; at most {A.MAX_SENTENCES} sentences, "
           f"each ≤ {A.SENTENCE_MAX_DISTANCE} from the question.", "",
           "| ID | Question | Outcome | Best passage distance | Sentences | Verbatim in cited passage | Answer |", "|---|---|---|---|---|---|---|"]
    for qid, text, course, topic in [(q["id"], q["query"], q["course"], q["topic"]) for q in QUERIES] + [(i, t, None, None) for i, t in NO_ANSWER]:
        r = A.answer(conn, emb, text, course, topic)
        best = r["passages"][0]["score"] if r["passages"] else None
        sents = [{"text": s["text"], "cite": s["cite"], "distance": s["distance"], "supported": s["supported"]} for s in r["sentences"]]
        srcs = [{"n": s["n"], "doc": s["title"], "section": s["section_label"], "chunk": s["chunk_no"]} for s in r["sources"]]
        out["ask"].append({"id": qid, "question": text, "course": course, "topic": topic, "status": r["status"],
                           "best_distance": best, "sentences": sents, "sources": srcs})
        ans = " ".join(f'{s["text"]} [{s["cite"]}]' for s in sents) if sents else "—"
        md.append(f'| {qid} | {text} | {r["status"]} | {best:.4f} | {len(sents)} | '
                  f'{sum(s["supported"] for s in sents)}/{len(sents)} | {ans} |')

    with open(os.path.join(HERE, "extensions_results.json"), "w") as f:
        json.dump(out, f, indent=1, default=float)
    with open(os.path.join(HERE, "extensions_results.md"), "w") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
