"""End-to-end tests of every use case (13-28) through the Flask test client.

Re-creates a scratch database (cks_test, same server as DATABASE_URL) from db/schema.sql +
db/data.sql first, so it can be rerun any time:
    python tests/test_use_cases.py
Prints one line per check and exits non-zero if any check fails.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
TEST_DB = os.environ.get("TEST_DB", "cks_test")
from config import url_for_db  # noqa: E402
os.environ["DATABASE_URL"] = url_for_db(TEST_DB)
os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ["CKS_DEMO_FAILURES"] = "1"
import config  # noqa: E402
config.DATABASE_URL = os.environ["DATABASE_URL"]
import setup_db  # noqa: E402
setup_db.rebuild(TEST_DB, quiet=True)

import psycopg  # noqa: E402
import app as cks  # noqa: E402

DB = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
results = []


def check(name, cond, detail=""):
    results.append(bool(cond))
    print(("PASS " if cond else "FAIL ") + name + (f"  [{detail}]" if detail and not cond else ""))


def one(sql, *p):
    r = DB.execute(sql, p).fetchone()
    return r[0] if r else None


class Client:
    def __init__(self):
        self.c = cks.app.test_client()

    def token(self):
        html = self.c.get("/login").get_data(as_text=True)
        return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

    def get(self, url, **kw):
        return self.c.get(url, **kw)

    def post(self, url, data=None, csrf=True, **kw):
        data = dict(data or {})
        if csrf:
            data["csrf_token"] = self.token()
        return self.c.post(url, data=data, **kw)

    def login(self, email, pw="password123"):
        return self.post("/login", {"email": email, "password": pw})


def text(r):
    return r.get_data(as_text=True)


doc_id = lambda title: one("SELECT doc_id FROM document WHERE title = %s", title)
uid = lambda email: one("SELECT user_id FROM app_user WHERE email = %s", email)

# ---------------------------------------------------------------- 13-15 public pages
anon = Client()
r = anon.get("/")
check("UC13 home page lists course titles", r.status_code == 200 and "Principles of Database Systems" in text(r))
check("UC13 course content needs login (search redirects to login)", anon.get("/search?q=x").status_code == 302)
check("UC13 document page needs login", anon.get(f"/doc/{doc_id('B+-Tree Indexes')}").status_code == 302)

r = anon.post("/register", {"name": "Test Student", "email": "Test.Student@cks.edu", "password": "secret123",
                            "password2": "secret123", "phone1": "+1 212-555-0101", "phone2": "+1 212-555-0102",
                            "role": "manager"})
check("UC14 registration succeeds", r.status_code == 302)
check("UC14 email stored lower-case, role forced to student (role=manager ignored)",
      one("SELECT role FROM app_user WHERE email = 'test.student@cks.edu'") == "student")
new_uid = uid("test.student@cks.edu")
check("UC14 student row, settings row and two phones created",
      one("SELECT count(*) FROM student WHERE user_id = %s", new_uid) == 1
      and one("SELECT count(*) FROM user_settings WHERE user_id = %s", new_uid) == 1
      and one("SELECT count(*) FROM user_phone WHERE user_id = %s", new_uid) == 2)
check("UC14 password stored hashed (werkzeug scrypt), not plain text",
      one("SELECT password_hash FROM app_user WHERE user_id = %s", new_uid).startswith("scrypt:"))
r = anon.post("/register", {"name": "Dup", "email": "test.student@cks.edu", "password": "secret123", "password2": "secret123"})
check("UC14 duplicate email rejected", r.status_code == 400 and "already registered" in text(r))
r = anon.post("/register", {"name": "X", "email": "not-an-email", "password": "secret123", "password2": "secret123"})
check("UC14 invalid email rejected", r.status_code == 400)
r = anon.post("/register", {"name": "X", "email": "x@cks.edu", "password": "short", "password2": "short"})
check("UC14 short password rejected", r.status_code == 400)
r = anon.post("/register", {"name": "X", "email": "y@cks.edu", "password": "secret123", "password2": "secret124"})
check("UC14 mismatched passwords rejected", r.status_code == 400)

r = anon.login("priya.raman@cks.edu", "wrong-password")
check("UC15 wrong password rejected with a generic message",
      r.status_code == 401 and "email or password is incorrect" in text(r))
r = anon.login("nobody@cks.edu", "password123")
check("UC15 unknown email gives the same generic message", r.status_code == 401 and "email or password is incorrect" in text(r))
check("CSRF: POST without the form token is refused",
      anon.post("/login", {"email": "priya.raman@cks.edu", "password": "password123"}, csrf=False).status_code == 400)

# ---------------------------------------------------------------- student use cases
st = Client()
r = st.login("priya.raman@cks.edu")
check("UC15 correct login redirects to the home page", r.status_code == 302 and r.headers["Location"].endswith("/home"))
check("UC15 legacy Part 2 hash upgraded to werkzeug format on login",
      one("SELECT password_hash FROM app_user WHERE email = 'priya.raman@cks.edu'").startswith("scrypt:"))
r = st.get("/home")
check("Student home shows student features only", "Saved" in text(r) and "Add document" not in text(r))

q = "How can several users update data without interfering with one another?"
n_before = one("SELECT count(*) FROM search_record WHERE user_id = %s", uid("priya.raman@cks.edu"))
for mode in ("keyword", "exact", "hnsw"):
    r = st.get("/search", query_string={"q": q, "mode": mode, "k": "5"})
    check(f"UC16 {mode} search runs", r.status_code == 200)
r = st.get("/search", query_string={"q": q, "mode": "exact", "k": "10"})
n_res = text(r).count('class="result"')
check("UC16 exact search returns k=10 ranked passages with distance", n_res == 10 and "cosine distance" in text(r))
check("UC16 results show title, course, source reference, section and passage",
      "Concurrency Control and Locking" in text(r) and "CS-GY 6083" in text(r) and "section" in text(r))
r = st.get("/search", query_string={"q": "two-phase locking", "mode": "exact", "k": "5",
                                     "course": "CS-GY 6083", "topic": "transactions"})
hits = re.findall(r'<div class="ttl">\s*<a [^>]+>([^<]+)</a>', text(r))
ok_titles = {t for (t,) in DB.execute("""SELECT d.title FROM document d JOIN doc_topic dt ON dt.doc_id = d.doc_id
                                          JOIN topic t ON t.topic_id = dt.topic_id WHERE t.name = 'transactions'""")}
check("UC16 course + topic filter applied before ranking", hits and all(h in ok_titles for h in hits), str(hits))
r = st.get("/search", query_string={"q": "zzzqqq unobtainium", "mode": "keyword", "k": "5"})
check("UC16 no-results message", "No results" in text(r))
r = st.get("/search", query_string={"q": "", "mode": "exact", "k": "5"})
check("UC16 empty query rejected", r.status_code == 400)
r = st.get("/search", query_string={"q": "x" * 501, "mode": "exact", "k": "5"})
check("UC16 over-long query rejected", r.status_code == 400)
r = st.get("/search", query_string={"q": "indexes", "mode": "ivfflat", "k": "5"})
check("UC16 unknown mode rejected", r.status_code == 400)
r = st.get("/search", query_string={"q": "indexes", "mode": "exact", "k": "7"})
check("UC16 k other than 5/10 rejected", r.status_code == 400)
r = st.get("/search", query_string={"q": "indexes", "mode": "exact", "k": "5", "course": "XX 1"})
check("UC16 unknown course filter rejected", r.status_code == 400)
r = st.get("/search", query_string={"q": "x' OR 1=1; DROP TABLE chunk; --", "mode": "keyword", "k": "5"})
check("SQL injection text is treated as data (table still there)", r.status_code == 200 and one("SELECT count(*) FROM chunk") > 0)
n_after = one("SELECT count(*) FROM search_record WHERE user_id = %s", uid("priya.raman@cks.edu"))
check("UC16 each successful search is logged in search_record", n_after - n_before == 7, f"{n_after - n_before}")

r = st.get("/browse", query_string={"course": "CS-GY 6033"})
check("UC17 browse by course", "Dynamic Programming" in text(r) and "B+-Tree Indexes" not in text(r))
r = st.get("/browse", query_string={"topic": "indexing"})
check("UC17 browse by topic", "B+-Tree Indexes" in text(r))
did = doc_id("B+-Tree Indexes")
r = st.get(f"/doc/{did}?chunk=2")
check("UC17 open source text with the retrieved passage highlighted", '<mark id="hit">' in text(r))
pend = one("SELECT doc_id FROM document WHERE ingestion_status <> 'ready' LIMIT 1")
check("UC17 students cannot open pending/failed documents", st.get(f"/doc/{pend}").status_code == 404)

sid = uid("priya.raman@cks.edu")
DB.execute("DELETE FROM saved WHERE student_id = %s AND doc_id = %s", (sid, did))
st.post(f"/saved/{did}")
check("UC18 save a document", one("SELECT count(*) FROM saved WHERE student_id = %s AND doc_id = %s", sid, did) == 1)
r = st.post(f"/saved/{did}", follow_redirects=True)
check("UC18 duplicate save prevented with a message", "already saved" in text(r)
      and one("SELECT count(*) FROM saved WHERE student_id = %s AND doc_id = %s", sid, did) == 1)
check("UC18 saved list shows it", "B+-Tree Indexes" in text(st.get("/saved")))
st.post(f"/saved/{did}/remove")
check("UC18 remove a saved document", one("SELECT count(*) FROM saved WHERE student_id = %s AND doc_id = %s", sid, did) == 0)
r = st.post(f"/saved/{did}", {"next": "//evil.example.com/"})
check("Open redirect blocked on 'next'", "evil.example.com" not in r.headers.get("Location", ""))

st.post(f"/feedback/{did}", {"rating": "4", "comment": "Clear explanation"})
check("UC19 submit feedback", one("SELECT rating FROM feedback WHERE student_id = %s AND doc_id = %s", sid, did) == 4)
st.post(f"/feedback/{did}", {"rating": "5", "comment": "Even better on re-read"})
check("UC19 update own feedback (still one row)",
      one("SELECT count(*) FROM feedback WHERE student_id = %s AND doc_id = %s", sid, did) == 1
      and one("SELECT rating FROM feedback WHERE student_id = %s AND doc_id = %s", sid, did) == 5)
st.post(f"/feedback/{did}", {"rating": "7"})
check("UC19 out-of-range rating rejected", one("SELECT rating FROM feedback WHERE student_id = %s AND doc_id = %s", sid, did) == 5)
other = uid("lucas.meyer@cks.edu")
before = one("SELECT count(*) FROM feedback WHERE student_id = %s", other)
st.post(f"/feedback/{did}", {"rating": "1", "student_id": str(other)})
check("UC19 cannot write another student's feedback (student_id comes from the session)",
      one("SELECT count(*) FROM feedback WHERE student_id = %s", other) == before)

r = st.get("/history")
check("UC20 history shows own queries with method, filters and latency",
      q in text(r) and "two-phase locking" in text(r) and "Retrieval ms" in text(r))
lucas_q = one("SELECT query_text FROM search_record WHERE user_id = %s LIMIT 1", other)
check("UC20 history does not show other users' queries", lucas_q not in text(r))

xss = Client()
xss.post("/register", {"name": "<script>alert(1)</script>", "email": "xss@cks.edu", "password": "secret123", "password2": "secret123"})
xss.login("xss@cks.edu", "secret123")
xss.get("/search", query_string={"q": "<img src=x onerror=alert(2)>", "mode": "keyword", "k": "5"})
h = text(xss.get("/home")) + text(xss.get("/history"))
check("XSS: user text is escaped in HTML", "<script>alert(1)" not in h and "&lt;script&gt;" in h and "<img src=x" not in h)

check("Students cannot open manager pages", st.get("/manage").status_code == 403 and st.get("/manage/doc/new").status_code == 403)
check("Students cannot add documents by posting directly",
      st.post("/manage/doc/new", {"course_id": "1", "title": "x", "doc_type": "faq", "source_ref": "x",
                                  "source_text": "## A\nB."}).status_code == 403)
r = st.post("/logout")
check("UC21 logout shows goodbye page", "Goodbye" in text(r))
check("UC21 session destroyed (home now redirects to login)", st.get("/home").status_code == 302)

# ---------------------------------------------------------------- manager use cases
mg = Client()
mg.login("maya.chen@cks.edu")                        # manages CS-GY 6083 and CS-GY 6923
r = mg.get("/manage")
check("UC22 assigned courses with status, chunk counts and topics",
      "CS-GY 6083" in text(r) and "CS-GY 6923" in text(r) and "CS-GY 6033" not in text(r) and "pill" in text(r))
r = mg.get("/home")
check("Manager home shows manager features only", "Add document" in text(r) and "Saved" not in text(r))
c6083 = one("SELECT course_id FROM course WHERE course_code = 'CS-GY 6083'")
c6033 = one("SELECT course_id FROM course WHERE course_code = 'CS-GY 6033'")
tid = one("SELECT topic_id FROM topic WHERE name = 'transactions'")
NEW_TEXT = ("## Deadlocks\nA deadlock happens when two transactions each wait for a lock the other holds. "
            "The lock manager detects it with a waits-for graph and aborts one victim.\n\n"
            "## Prevention\nWait-die and wound-wait use transaction timestamps to decide who waits, so no cycle can form.\n")
r = mg.post("/manage/doc/new", {"course_id": str(c6083), "title": "Deadlock Handling", "doc_type": "lecture_notes",
                                 "source_ref": "Lecture 11 supplement", "topics": [str(tid)], "source_text": NEW_TEXT},
            follow_redirects=True)
nd = doc_id("Deadlock Handling")
check("UC23 add document: chunked, embedded and published",
      "Ingestion succeeded" in text(r) and one("SELECT ingestion_status FROM document WHERE doc_id = %s", nd) == "ready"
      and one("SELECT count(*) FROM chunk WHERE doc_id = %s", nd) == 2)
r = mg.get("/search", query_string={"q": "what happens when two transactions wait for each other forever", "mode": "exact", "k": "5"})
check("UC23 new document is immediately searchable", "Deadlock Handling" in text(r))
r = mg.post("/manage/doc/new", {"course_id": str(c6083), "title": "Will Fail First", "doc_type": "faq",
                                 "source_ref": "FAQ", "source_text": "## Q\nWhy?\n", "simulate": "embed"}, follow_redirects=True)
fd = doc_id("Will Fail First")
check("UC23 failed ingestion: shown with details, stays unpublished",
      "Ingestion failed" in text(r) and one("SELECT ingestion_status FROM document WHERE doc_id = %s", fd) == "failed"
      and one("SELECT ingestion_error FROM document WHERE doc_id = %s", fd))
r = mg.post(f"/manage/doc/{fd}/retry", follow_redirects=True)
check("UC23 retry succeeds and publishes", one("SELECT ingestion_status FROM document WHERE doc_id = %s", fd) == "ready")
r = mg.post("/manage/doc/new", {"course_id": str(c6033), "title": "Not Mine", "doc_type": "faq", "source_ref": "x",
                                 "source_text": "## A\nB.\n"})
check("UC23 cannot add to an unassigned course (forged course_id)", r.status_code == 403 and doc_id("Not Mine") is None)
r = mg.post("/manage/doc/new", {"course_id": str(c6083), "title": "Empty", "doc_type": "faq", "source_ref": "x", "source_text": "   "})
check("UC23 empty source text rejected", r.status_code == 400 and doc_id("Empty") is None)

bt = doc_id("B+-Tree Indexes")
old_chunks = DB.execute("SELECT chunk_no, passage_text FROM chunk WHERE doc_id = %s ORDER BY chunk_no", (bt,)).fetchall()
old_text = one("SELECT source_text FROM document WHERE doc_id = %s", bt)
form_base = {"title": "B+-Tree Indexes", "doc_type": one("SELECT doc_type FROM document WHERE doc_id = %s", bt),
             "source_ref": "Lecture 8 notes (rev. 2)",
             "topics": [str(t) for (t,) in DB.execute("SELECT topic_id FROM doc_topic WHERE doc_id = %s", (bt,))]}
mg.post(f"/manage/doc/{bt}/edit", {**form_base, "source_text": old_text})
check("UC24 metadata-only edit: saved, chunks untouched (no re-embedding)",
      one("SELECT source_ref FROM document WHERE doc_id = %s", bt) == "Lecture 8 notes (rev. 2)"
      and DB.execute("SELECT chunk_no, passage_text FROM chunk WHERE doc_id = %s ORDER BY chunk_no", (bt,)).fetchall() == old_chunks)
r = mg.post(f"/manage/doc/{bt}/edit", {**form_base, "source_text": NEW_TEXT, "simulate": "db"}, follow_redirects=True)
check("UC24 replacement failing inside the transaction rolls back (last ready version kept)",
      "replacement failed" in text(r)
      and one("SELECT source_text FROM document WHERE doc_id = %s", bt) == old_text
      and DB.execute("SELECT chunk_no, passage_text FROM chunk WHERE doc_id = %s ORDER BY chunk_no", (bt,)).fetchall() == old_chunks
      and one("SELECT ingestion_status FROM document WHERE doc_id = %s", bt) == "ready")
r = mg.post(f"/manage/doc/{bt}/edit", {**form_base, "source_text": NEW_TEXT, "simulate": "embed"}, follow_redirects=True)
check("UC24 replacement failing at embedding keeps the old version",
      one("SELECT source_text FROM document WHERE doc_id = %s", bt) == old_text)
NEWER = ("## B+-tree basics\nA B+-tree keeps keys sorted in balanced leaves linked left to right, so range scans "
         "follow leaf pointers.\n\n## Fan-out\nHigh fan-out keeps the tree shallow: three or four levels index millions of rows.\n")
r = mg.post(f"/manage/doc/{bt}/edit", {**form_base, "source_text": NEWER}, follow_redirects=True)
rows = DB.execute("""SELECT ch.chunk_no, substring(d.source_text FROM ch.char_start + 1 FOR ch.char_end - ch.char_start)
                            = ch.passage_text FROM chunk ch JOIN document d ON d.doc_id = ch.doc_id
                     WHERE ch.doc_id = %s ORDER BY ch.chunk_no""", (bt,)).fetchall()
check("UC24 successful replacement: new text and new chunks together, offsets consistent",
      "Content replaced" in text(r) and len(rows) == 2 and all(ok for _, ok in rows))
dp = doc_id("Dynamic Programming: Rod Cutting")                  # CS-GY 6033, not Maya's
check("UC24 cannot edit a document in an unassigned course",
      mg.get(f"/manage/doc/{dp}/edit").status_code == 403
      and mg.post(f"/manage/doc/{dp}/edit", {**form_base, "source_text": NEWER}).status_code == 403)

rel = doc_id("Concurrency Control and Locking")
DB.execute("INSERT INTO saved (student_id, doc_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (sid, rel))
DB.execute("INSERT INTO feedback (student_id, doc_id, rating) VALUES (%s, %s, 5) ON CONFLICT DO NOTHING", (sid, rel))
r = mg.post(f"/manage/doc/{rel}/delete", follow_redirects=True)
check("UC25 delete removes chunks, topic links, saves and feedback",
      "Deleted" in text(r) and doc_id("Concurrency Control and Locking") is None
      and one("SELECT count(*) FROM chunk WHERE doc_id = %s", rel) == 0
      and one("SELECT count(*) FROM doc_topic WHERE doc_id = %s", rel) == 0
      and one("SELECT count(*) FROM saved WHERE doc_id = %s", rel) == 0
      and one("SELECT count(*) FROM feedback WHERE doc_id = %s", rel) == 0)
check("UC25 cannot delete a document in an unassigned course",
      mg.post(f"/manage/doc/{dp}/delete").status_code == 403 and doc_id("Dynamic Programming: Rod Cutting") is not None)

mg.post("/manage/topics", {"action": "create", "name": "  Query   Optimization "})
check("UC26 create topic with normalized name", one("SELECT count(*) FROM topic WHERE name = 'query-optimization'") == 1)
r = mg.post("/manage/topics", {"action": "create", "name": "QUERY optimization"}, follow_redirects=True)
check("UC26 duplicate normalized topic rejected", "already exists" in text(r)
      and one("SELECT count(*) FROM topic WHERE name = 'query-optimization'") == 1)
qo = one("SELECT topic_id FROM topic WHERE name = 'query-optimization'")
mg.post("/manage/topics", {"action": "link", "doc_id": str(bt), "topic_id": str(qo)})
check("UC26 associate a document with a topic", one("SELECT count(*) FROM doc_topic WHERE doc_id = %s AND topic_id = %s", bt, qo) == 1)
check("UC26 cannot tag a document in an unassigned course",
      mg.post("/manage/topics", {"action": "link", "doc_id": str(dp), "topic_id": str(qo)}).status_code == 403)

r = mg.get("/manage/reports")
rep = text(r)
check("UC27 reports: counts, feedback and searches by course and method",
      "Documents and chunks" in rep and "Searches by course and method" in rep and "Avg rating" in rep)
check("UC27 reports show no query text and no unrelated course", q not in rep and "two-phase locking" not in rep
      and "CS-GY 6033" not in rep)
r = mg.get("/search", query_string={"q": "greedy choice property", "mode": "hnsw", "k": "5"})
check("UC28 managers can search (HNSW)", r.status_code == 200 and 'class="result"' in text(r))
mg.post("/logout")
check("UC28 manager logout destroys the session", mg.get("/manage").status_code == 302)

# ---------------------------------------------------------------- query plans (demo item)
from psycopg.rows import dict_row  # noqa: E402
import search as S  # noqa: E402
from ingest import get_embedder  # noqa: E402
pc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row)
emb = get_embedder()
for _ in range(7):                                    # more than psycopg's auto-prepare threshold
    S.run_search(pc, emb, "crash recovery", "exact", 5)
    S.run_search(pc, emb, "crash recovery", "hnsw", 5)
pe = S.explain(pc, emb, "crash recovery", "exact", 5)
ph = S.explain(pc, emb, "crash recovery", "hnsw", 5)
pf = S.explain(pc, emb, "crash recovery", "hnsw", 5, "CS-GY 6083", "transactions")
check("Plan: exact search never uses the HNSW index (seq scan + top-N sort)",
      "chunk_embedding_hnsw" not in pe and "Seq Scan on chunk" in pe and "top-N heapsort" in pe)
check("Plan: HNSW mode uses chunk_embedding_hnsw, also with filters", "chunk_embedding_hnsw" in ph and "chunk_embedding_hnsw" in pf)
r_ex = [(r["doc_id"], r["chunk_no"]) for r in S.run_search(pc, emb, "crash recovery", "exact", 10, "CS-GY 6083", "transactions")[0]]
r_no = S.run_search(pc, emb, "crash recovery", "hnsw", 10, "CS-GY 6083", "transactions", ef_search=10, iterative=False)[0]
r_it = S.run_search(pc, emb, "crash recovery", "hnsw", 10, "CS-GY 6083", "transactions")[0]
check("HNSW without iterative scan can return fewer than k under a filter; the app's iterative scan does not",
      len(r_no) < len(r_ex) and len(r_it) == len(r_ex), f"{len(r_no)} {len(r_it)} {len(r_ex)}")

# ---------------------------------------------------------------- optional extensions
ex = Client()
check("EXT pages need login (/ask redirects to login)", ex.get("/ask?q=locks").status_code == 302)
ex.login("priya.raman@cks.edu")
check("EXT migration 001: 'hybrid' allowed by both CHECK constraints",
      one("""SELECT count(*) FROM pg_constraint WHERE conname IN
             ('search_record_search_mode_check', 'user_settings_default_mode_check')
             AND pg_get_constraintdef(oid) LIKE %s""", '%hybrid%') == 2)
before = one("SELECT count(*) FROM search_record WHERE search_mode = 'hybrid'")
r = ex.get("/search", query_string={"q": "two-phase locking", "mode": "hybrid", "k": "5"})
hits = re.findall(r'<div class="ttl">\s*<a [^>]+>([^<]+)</a>', text(r))
check("EXT hybrid search returns k fused results with keyword and vector ranks, and is logged",
      r.status_code == 200 and len(hits) == 5 and "fused score" in text(r) and "keyword #1" in text(r)
      and one("SELECT count(*) FROM search_record WHERE search_mode = 'hybrid'") == before + 1)
r = ex.get("/search", query_string={"q": "How can several users update data without interfering with one another?",
                                    "mode": "hybrid", "k": "5"})
check("EXT hybrid finds results where AND-keyword search finds none", r.status_code == 200 and 'class="result"' in text(r))
r = ex.get("/search", query_string={"q": "order of tasks that depend on each other", "mode": "hybrid", "k": "10",
                                    "course": "CS-GY 6033", "topic": "graphs"})
courses_seen = set(re.findall(r'<div class="meta">(CS-GY \d+)', text(r)))
check("EXT hybrid applies course/topic filters before ranking", r.status_code == 200 and courses_seen == {"CS-GY 6033"}, str(courses_seen))
r = ex.get("/search", query_string={"q": "Boyce-Codd normal form", "mode": "hybrid", "k": "5"})
check("EXT hybrid shows a keyword-only result (no vector rank) without crashing",
      r.status_code == 200 and "not in vector top 50" in text(r))
ex.post("/settings", {"default_mode": "hybrid", "default_k": "5"})
check("EXT hybrid can be saved as the default method",
      one("SELECT default_mode FROM user_settings WHERE user_id = %s", uid("priya.raman@cks.edu")) == "hybrid")
ex.post("/settings", {"default_mode": "exact", "default_k": "10"})
import answer as A  # noqa: E402
r = ex.get("/ask", query_string={"q": "What happens to committed work if the server crashes?"})
body = text(r)
check("EXT Ask answers with numbered citations to listed sources",
      r.status_code == 200 and "<h2 id=\"ans-h\" style=\"margin-top:0\">Answer</h2>" in body and 'class="cite"' in body and 'id="src-1"' in body)
res = A.answer(pc, emb, "What happens to committed work if the server crashes?")
check("EXT every answer sentence appears word for word in the passage it cites",
      res["status"] == "answered" and res["sentences"] and all(s["supported"] for s in res["sentences"])
      and all(s["text"] in next(x for x in res["sources"] if x["n"] == s["cite"])["passage_text"] for s in res["sentences"]))
r = ex.get("/ask", query_string={"q": "How do I bake sourdough bread?"})
check("EXT Ask says the evidence is insufficient for an off-topic question", r.status_code == 200 and "Not enough in the course notes" in text(r)
      and "<h2 id=\"ans-h\" style=\"margin-top:0\">Answer</h2>" not in text(r))
check("EXT Ask rejects empty and over-long questions",
      ex.get("/ask?q=").status_code == 400 and ex.get("/ask", query_string={"q": "x" * 501}).status_code == 400)
r = ex.get("/ask", query_string={"q": "<script>alert(1)</script> locks"})
check("EXT Ask escapes the question (no XSS)", "<script>alert(1)</script>" not in text(r))

DB.execute("DELETE FROM app_user WHERE email = 'xss@cks.edu'")
ok = sum(results)
print(f"\n{ok}/{len(results)} checks passed")
sys.exit(0 if ok == len(results) else 1)
