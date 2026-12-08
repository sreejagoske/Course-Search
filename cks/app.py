"""Course Knowledge Search System - Part 3 web application (Flask + PostgreSQL/pgvector).

Run:  python run.py      (see README.md)
Each route lists the use case number from the project description.
"""
import os
import re
import secrets
from datetime import timezone
from zoneinfo import ZoneInfo

import psycopg
from flask import (Flask, abort, flash, g, redirect, render_template, request, session, url_for)
from markupsafe import Markup, escape

import auth
import ingest
import search
import answer as answerer
from db import close_db, get_db, query, query_one, execute

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    DEMO_FAILURES=os.environ.get("CKS_DEMO_FAILURES", "1") == "1",   # show the "simulate failure" switch
    MAX_CONTENT_LENGTH=1_000_000,
)
app.teardown_appcontext(close_db)
NY = ZoneInfo("America/New_York")

DOC_TYPES = ["lecture_notes", "slides", "reading", "faq", "guide"]
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?[0-9 ()-]{7,20}$")
TOPIC_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


# ---------------------------------------------------------------- request hooks / helpers
@app.before_request
def before():
    auth.load_current_user()
    if request.method == "POST":
        auth.check_csrf()


@app.context_processor
def inject():
    return {"csrf_token": auth.csrf_token, "MODE_LABEL": search.MODE_LABEL, "DOC_TYPES": DOC_TYPES}


@app.template_filter("ts")
def fmt_ts(value):
    if value is None:
        return ""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(NY).strftime("%Y-%m-%d %H:%M")


@app.template_filter("doctype")
def fmt_doctype(v):
    return (v or "").replace("_", " ")


def form(name, max_len=None, default=""):
    v = (request.form.get(name) or default).strip()
    if max_len is not None and len(v) > max_len:
        raise ValueError(f"{name.replace('_', ' ').capitalize()} is too long (max {max_len} characters).")
    return v


def courses_all():
    return query("SELECT course_id, course_code, title FROM course ORDER BY course_code")


def topics_all():
    return query("SELECT topic_id, name FROM topic ORDER BY name")


def assigned_courses(uid):
    return query("""SELECT c.course_id, c.course_code, c.title
                    FROM   manages m JOIN course c ON c.course_id = m.course_id
                    WHERE  m.manager_id = %s ORDER BY c.course_code""", (uid,))


def safe_next(default):
    """Only allow local redirect targets (blocks open redirects such as //evil.com)."""
    nxt = request.form.get("next") or ""
    return nxt if nxt.startswith("/") and not nxt.startswith("//") and "\\" not in nxt else default


def go_home(message=None, category="error"):
    if message:
        flash(message, category)
    return redirect(url_for("home"))


@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
def http_error(e):
    return render_template("error.html", code=e.code, message=e.description), e.code


# ================================================================ public (13-15)
@app.route("/")
def index():
    """UC13: purpose + course titles; course content needs login."""
    if g.user:
        return redirect(url_for("home"))
    courses = query("SELECT course_code, title, description FROM course ORDER BY course_code")
    return render_template("index.html", courses=courses)


@app.route("/accessibility")
def accessibility():
    """Accessibility statement and keyboard shortcuts (public)."""
    return render_template("accessibility.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """UC14: student self-registration. The role is fixed to 'student' on the server."""
    if g.user:
        return redirect(url_for("home"))
    if request.method == "GET":
        return render_template("register.html", f={})
    f = request.form
    try:
        name = form("name", 100)
        email = form("email", 255).lower()
        pw, pw2 = request.form.get("password", ""), request.form.get("password2", "")
        phones = [p for p in (form("phone1", 20), form("phone2", 20)) if p]
        addr = [form("building_number", 10), form("street", 100), form("city", 60),
                form("state", 2).upper(), form("zip_code", 5)]
        if not name:
            raise ValueError("Name is required.")
        if not EMAIL_RE.match(email):
            raise ValueError("Enter a valid email address.")
        if not 8 <= len(pw) <= 128:
            raise ValueError("Password must be 8 to 128 characters.")
        if pw != pw2:
            raise ValueError("The two passwords do not match.")
        if any(not PHONE_RE.match(p) for p in phones):
            raise ValueError("Phone numbers may contain digits, spaces, ( ) - and a leading +.")
        if addr[3] and not re.fullmatch(r"[A-Z]{2}", addr[3]):
            raise ValueError("State must be a two-letter abbreviation.")
        if addr[4] and not re.fullmatch(r"[0-9]{5}", addr[4]):
            raise ValueError("ZIP code must be 5 digits.")
    except ValueError as e:
        flash(str(e), "error")
        return render_template("register.html", f=f), 400
    conn = get_db()
    try:
        with conn.transaction():                       # user + student + settings + phones together
            uid = conn.execute(
                """INSERT INTO app_user (email, name, password_hash, role, building_number, street,
                                         city, state, zip_code)
                   VALUES (%s, %s, %s, 'student', %s, %s, %s, %s, %s) RETURNING user_id""",
                (email, name, auth.hash_password(pw), *[a or None for a in addr])).fetchone()["user_id"]
            conn.execute("INSERT INTO student (user_id) VALUES (%s)", (uid,))
            conn.execute("INSERT INTO user_settings (user_id) VALUES (%s)", (uid,))
            for p in dict.fromkeys(phones):
                conn.execute("INSERT INTO user_phone (user_id, phone_number) VALUES (%s, %s)", (uid, p))
    except psycopg.errors.UniqueViolation:
        flash("That email address is already registered.", "error")
        return render_template("register.html", f=f), 400
    flash("Registration successful. Please log in.", "ok")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    """UC15: check email + password against app_user; start a session on success."""
    if request.method == "GET":
        return render_template("login.html", email="")
    email = (request.form.get("email") or "").strip().lower()[:255]
    pw = request.form.get("password") or ""
    user = query_one("SELECT user_id, name, role, password_hash FROM app_user WHERE email = %s", (email,))
    if user is None or not auth.verify_password(user["password_hash"], pw):
        flash("Login failed: email or password is incorrect.", "error")    # same text either way
        return render_template("login.html", email=email), 401
    auth.upgrade_hash_if_needed(user["user_id"], user["password_hash"], pw)
    auth.start_session(user)
    return redirect(url_for("home"))


@app.route("/logout", methods=["POST"])
def logout():
    """UC21 / UC28: destroy the session."""
    name = g.user["name"] if g.user else None
    session.clear()
    g.user = None          # the page below is rendered as a logged-out visitor
    return render_template("goodbye.html", name=name)


# ================================================================ home pages
@app.route("/home")
@auth.login_required
def home():
    uid = g.user["user_id"]
    settings = query_one("SELECT default_mode, default_k FROM user_settings WHERE user_id = %s", (uid,))
    if g.user["role"] == "student":
        saved = query("""SELECT d.doc_id, d.title, c.course_code, s.saved_at
                         FROM saved s JOIN document d ON d.doc_id = s.doc_id
                         JOIN course c ON c.course_id = d.course_id
                         WHERE s.student_id = %s ORDER BY s.saved_at DESC LIMIT 5""", (uid,))
        recent = query("""SELECT query_text, search_mode, course_filter, topic_filter, searched_at
                          FROM search_record WHERE user_id = %s
                          ORDER BY searched_at DESC LIMIT 5""", (uid,))
        return render_template("home_student.html", saved=saved, recent=recent, settings=settings,
                               courses=courses_all(), topics=topics_all())
    stats = query("""SELECT cs.*, c.title FROM course_stats cs JOIN course c ON c.course_id = cs.course_id
                     WHERE cs.course_id IN (SELECT course_id FROM manages WHERE manager_id = %s)
                     ORDER BY cs.course_code""", (uid,))
    attention = query("""SELECT d.doc_id, d.title, c.course_code, d.ingestion_status, d.ingestion_error
                         FROM document d JOIN course c ON c.course_id = d.course_id
                         WHERE d.ingestion_status <> 'ready'
                           AND d.course_id IN (SELECT course_id FROM manages WHERE manager_id = %s)
                         ORDER BY d.updated_at DESC""", (uid,))
    return render_template("home_manager.html", stats=stats, attention=attention, settings=settings,
                           courses=courses_all(), topics=topics_all())


@app.route("/settings", methods=["GET", "POST"])
@auth.login_required
def settings():
    uid = g.user["user_id"]
    if request.method == "POST":
        mode = request.form.get("default_mode")
        k = request.form.get("default_k")
        if mode not in search.MODES or k not in ("5", "10"):
            return go_home("Invalid settings.")
        execute("""UPDATE user_settings SET default_mode = %s, default_k = %s, email_notifications = %s
                   WHERE user_id = %s""", (mode, int(k), request.form.get("email_notifications") == "on", uid))
        return go_home("Settings saved.", "ok")
    s = query_one("SELECT * FROM user_settings WHERE user_id = %s", (uid,))
    return render_template("settings.html", s=s)


# ================================================================ search (16, 28)
@app.route("/search")
@auth.login_required
def search_view():
    uid = g.user["user_id"]
    st = query_one("SELECT default_mode, default_k FROM user_settings WHERE user_id = %s", (uid,))
    a = request.args
    params = {"q": (a.get("q") or "").strip(), "mode": a.get("mode") or st["default_mode"],
              "k": a.get("k") or str(st["default_k"]), "course": a.get("course") or "",
              "topic": a.get("topic") or ""}
    courses, topics = courses_all(), topics_all()
    ctx = dict(p=params, courses=courses, topics=topics, rows=None, error=None, pool=search.HYBRID_POOL)
    if "q" not in a:                                   # just show the form
        return render_template("search.html", **ctx)
    # ---- validation (server side; the form only helps)
    q, mode = params["q"], params["mode"]
    if not q:
        ctx["error"] = "Enter a question or some keywords."
    elif len(q) > search.MAX_QUERY_CHARS:
        ctx["error"] = f"Queries are limited to {search.MAX_QUERY_CHARS} characters."
    elif mode not in search.MODES:
        ctx["error"] = "Unknown search mode."
    elif params["k"] not in ("5", "10"):
        ctx["error"] = "k must be 5 or 10."
    elif params["course"] and params["course"] not in {c["course_code"] for c in courses}:
        ctx["error"] = "Unknown course filter."
    elif params["topic"] and params["topic"] not in {t["name"] for t in topics}:
        ctx["error"] = "Unknown topic filter."
    if ctx["error"]:
        return render_template("search.html", **ctx), 400
    k = int(params["k"])
    try:
        rows, embed_ms, ret_ms = search.run_search(get_db(), ingest.get_embedder() if mode != "keyword" else None,
                                                   q, mode, k, params["course"] or None, params["topic"] or None)
    except ValueError as e:                            # vector validation failed
        ctx["error"] = f"The query could not be embedded: {e}"
        return render_template("search.html", **ctx), 400
    execute("""INSERT INTO search_record (user_id, query_text, search_mode, k, course_filter, topic_filter,
                                          result_count, embed_ms, retrieval_ms)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (uid, q, mode, k, params["course"] or None, params["topic"] or None, len(rows),
             None if embed_ms is None else round(embed_ms, 3), round(ret_ms, 3)))
    ctx.update(rows=rows, embed_ms=embed_ms, ret_ms=ret_ms)
    return render_template("search.html", **ctx)


# ================================================================ ask (optional RAG extension)
@app.route("/ask")
@auth.login_required
def ask():
    """Answer a question from retrieved passages, with citations, or say the evidence is insufficient."""
    a = request.args
    params = {"q": (a.get("q") or "").strip(), "course": a.get("course") or "", "topic": a.get("topic") or ""}
    courses, topics = courses_all(), topics_all()
    ctx = dict(p=params, courses=courses, topics=topics, result=None, error=None,
               threshold=answerer.ABSTAIN_DISTANCE)
    if "q" not in a:
        return render_template("ask.html", **ctx)
    q = params["q"]
    if not q:
        ctx["error"] = "Type a question."
    elif len(q) > search.MAX_QUERY_CHARS:
        ctx["error"] = f"Questions are limited to {search.MAX_QUERY_CHARS} characters."
    elif params["course"] and params["course"] not in {c["course_code"] for c in courses}:
        ctx["error"] = "Unknown course filter."
    elif params["topic"] and params["topic"] not in {t["name"] for t in topics}:
        ctx["error"] = "Unknown topic filter."
    if ctx["error"]:
        return render_template("ask.html", **ctx), 400
    try:
        ctx["result"] = answerer.answer(get_db(), ingest.get_embedder(), q,
                                        params["course"] or None, params["topic"] or None)
    except ValueError as e:
        ctx["error"] = f"The question could not be embedded: {e}"
        return render_template("ask.html", **ctx), 400
    return render_template("ask.html", **ctx)


# ================================================================ browse / open document (17)
@app.route("/browse")
@auth.login_required
def browse():
    course, topic = request.args.get("course") or None, request.args.get("topic") or None
    docs = query("""
        SELECT d.doc_id, d.title, d.doc_type, d.source_ref, d.updated_at, c.course_code,
               ds.chunk_count, ds.avg_rating, ds.feedback_count,
               (SELECT string_agg(t.name, ', ' ORDER BY t.name) FROM doc_topic dt
                  JOIN topic t ON t.topic_id = dt.topic_id WHERE dt.doc_id = d.doc_id) AS topics
        FROM   document d JOIN course c ON c.course_id = d.course_id
        JOIN   document_stats ds ON ds.doc_id = d.doc_id
        WHERE  d.ingestion_status = 'ready'
          AND  (%(course)s::text IS NULL OR c.course_code = %(course)s)
          AND  (%(topic)s::text IS NULL OR EXISTS (SELECT 1 FROM doc_topic dt JOIN topic t
                   ON t.topic_id = dt.topic_id WHERE dt.doc_id = d.doc_id AND t.name = %(topic)s))
        ORDER BY c.course_code, d.title""", {"course": course, "topic": topic})
    return render_template("browse.html", docs=docs, courses=courses_all(), topics=topics_all(),
                           course=course or "", topic=topic or "")


def readable_doc(doc_id):
    """Students: ready documents only. Managers: ready documents, plus any status in assigned courses."""
    d = query_one("""SELECT d.*, c.course_code, c.title AS course_title, u.name AS uploader,
                            ds.chunk_count, ds.avg_rating, ds.feedback_count
                     FROM document d JOIN course c ON c.course_id = d.course_id
                     JOIN app_user u ON u.user_id = d.uploader_id
                     JOIN document_stats ds ON ds.doc_id = d.doc_id
                     WHERE d.doc_id = %s""", (doc_id,))
    if d is None:
        abort(404, "Document not found.")
    if d["ingestion_status"] != "ready":
        if g.user["role"] != "manager" or not auth.manages_course(g.user["user_id"], d["course_id"]):
            abort(404, "Document not found.")
    return d


@app.route("/doc/<int:doc_id>")
@auth.login_required
def doc_view(doc_id):
    d = readable_doc(doc_id)
    chunks = query("""SELECT chunk_no, section_label, char_start, char_end FROM chunk
                      WHERE doc_id = %s ORDER BY chunk_no""", (doc_id,))
    hit = request.args.get("chunk", type=int)
    hit_chunk = next((c for c in chunks if c["chunk_no"] == hit), None)
    text = d["source_text"]
    if hit_chunk:                                      # escape each piece, wrap the passage in <mark>
        a, b = hit_chunk["char_start"], hit_chunk["char_end"]
        body = Markup("{}<mark id=\"hit\">{}</mark>{}").format(text[:a], text[a:b], text[b:])
    else:
        body = escape(text)
    topics = query("""SELECT t.name FROM doc_topic dt JOIN topic t ON t.topic_id = dt.topic_id
                      WHERE dt.doc_id = %s ORDER BY t.name""", (doc_id,))
    ctx = dict(d=d, chunks=chunks, hit=hit_chunk, body=body, topics=topics)
    if g.user["role"] == "student":
        uid = g.user["user_id"]
        ctx["is_saved"] = query_one("SELECT 1 FROM saved WHERE student_id = %s AND doc_id = %s", (uid, doc_id))
        ctx["my_fb"] = query_one("SELECT rating, comment, given_at FROM feedback WHERE student_id = %s AND doc_id = %s",
                                 (uid, doc_id))
    else:
        ctx["can_edit"] = auth.manages_course(g.user["user_id"], d["course_id"])
    return render_template("doc.html", **ctx)


# ================================================================ saved documents (18)
@app.route("/saved")
@auth.role_required("student")
def saved_list():
    rows = query("""SELECT d.doc_id, d.title, d.doc_type, c.course_code, s.saved_at
                    FROM saved s JOIN document d ON d.doc_id = s.doc_id
                    JOIN course c ON c.course_id = d.course_id
                    WHERE s.student_id = %s ORDER BY s.saved_at DESC""", (g.user["user_id"],))
    return render_template("saved.html", rows=rows)


@app.route("/saved/<int:doc_id>", methods=["POST"])
@auth.role_required("student")
def save_doc(doc_id):
    if query_one("SELECT 1 FROM document WHERE doc_id = %s AND ingestion_status = 'ready'", (doc_id,)) is None:
        return go_home("That document cannot be saved (it does not exist or is not published).")
    row = query_one("""INSERT INTO saved (student_id, doc_id) VALUES (%s, %s)
                       ON CONFLICT (student_id, doc_id) DO NOTHING RETURNING doc_id""",
                    (g.user["user_id"], doc_id))
    flash("Document saved." if row else "You have already saved this document.", "ok" if row else "error")
    return redirect(safe_next(url_for("saved_list")))


@app.route("/saved/<int:doc_id>/remove", methods=["POST"])
@auth.role_required("student")
def unsave_doc(doc_id):
    n = execute("DELETE FROM saved WHERE student_id = %s AND doc_id = %s", (g.user["user_id"], doc_id)).rowcount
    flash("Removed from saved documents." if n else "That document was not in your saved list.", "ok" if n else "error")
    return redirect(safe_next(url_for("saved_list")))


# ================================================================ feedback (19)
@app.route("/feedback/<int:doc_id>", methods=["POST"])
@auth.role_required("student")
def give_feedback(doc_id):
    if query_one("SELECT 1 FROM document WHERE doc_id = %s AND ingestion_status = 'ready'", (doc_id,)) is None:
        return go_home("Feedback can only be given on published documents.")
    try:
        rating = int(request.form.get("rating", ""))
        comment = form("comment", 1000) or None
        if not 1 <= rating <= 5:
            raise ValueError
    except ValueError:
        flash("Rating must be a whole number from 1 to 5, and the comment at most 1000 characters.", "error")
        return redirect(url_for("doc_view", doc_id=doc_id))
    # student_id comes from the session, so a student can only create/modify their own row
    execute("""INSERT INTO feedback (student_id, doc_id, rating, comment) VALUES (%s, %s, %s, %s)
               ON CONFLICT (student_id, doc_id)
               DO UPDATE SET rating = EXCLUDED.rating, comment = EXCLUDED.comment, given_at = now()""",
            (g.user["user_id"], doc_id, rating, comment))
    flash("Your feedback was saved.", "ok")
    return redirect(url_for("doc_view", doc_id=doc_id))


# ================================================================ history (20)
@app.route("/history")
@auth.login_required
def history():
    rows = query("""SELECT query_text, search_mode, k, course_filter, topic_filter, result_count,
                           embed_ms, retrieval_ms, searched_at
                    FROM search_record WHERE user_id = %s
                    ORDER BY searched_at DESC LIMIT 200""", (g.user["user_id"],))
    return render_template("history.html", rows=rows)


# ================================================================ manager: courses & documents (22)
@app.route("/manage")
@auth.role_required("manager")
def manage():
    uid = g.user["user_id"]
    courses = assigned_courses(uid)
    docs = query("""
        SELECT d.doc_id, d.course_id, d.title, d.doc_type, d.ingestion_status, d.ingestion_error,
               d.updated_at, ds.chunk_count, ds.avg_rating, ds.feedback_count,
               (SELECT string_agg(t.name, ', ' ORDER BY t.name) FROM doc_topic dt
                  JOIN topic t ON t.topic_id = dt.topic_id WHERE dt.doc_id = d.doc_id) AS topics
        FROM   document d JOIN document_stats ds ON ds.doc_id = d.doc_id
        WHERE  d.course_id IN (SELECT course_id FROM manages WHERE manager_id = %s)
        ORDER BY d.title""", (uid,))
    by_course = {c["course_id"]: [d for d in docs if d["course_id"] == c["course_id"]] for c in courses}
    return render_template("manage.html", courses=courses, by_course=by_course)


def _doc_form_values():
    title = form("title", 200)
    doc_type = request.form.get("doc_type", "")
    source_ref = form("source_ref", 300)
    if not title or not source_ref:
        raise ValueError("Title and source reference are required.")
    if doc_type not in DOC_TYPES:
        raise ValueError("Choose a valid document type.")
    topic_ids = set()
    valid = {t["topic_id"] for t in topics_all()}
    for t in request.form.getlist("topics"):
        if not t.isdigit() or int(t) not in valid:
            raise ValueError("Unknown topic selected.")
        topic_ids.add(int(t))
    return title, doc_type, source_ref, topic_ids


def _source_text():
    raw = request.form.get("source_text", "")
    if len(raw) > ingest.MAX_SOURCE_CHARS:
        raise ValueError(f"Source text is limited to {ingest.MAX_SOURCE_CHARS:,} characters.")
    if not raw.strip():
        raise ValueError("Source text cannot be empty.")
    return ingest.normalize_text(raw)


def _simulate():
    v = request.form.get("simulate") or None
    return v if (app.config["DEMO_FAILURES"] and v in ("embed", "db")) else None


@app.route("/manage/doc/new", methods=["GET", "POST"])
@auth.role_required("manager")
def doc_new():
    """UC23: add a document; publish only after successful chunking + embedding."""
    uid = g.user["user_id"]
    courses = assigned_courses(uid)
    if request.method == "GET":
        return render_template("doc_form.html", mode="new", f={}, courses=courses, topics=topics_all(),
                               sel_topics=set(), demo=app.config["DEMO_FAILURES"])
    try:
        course_id = int(request.form.get("course_id", "0"))
        title, doc_type, source_ref, topic_ids = _doc_form_values()
        text = _source_text()
    except ValueError as e:
        flash(str(e) if str(e) else "Invalid input.", "error")
        return render_template("doc_form.html", mode="new", f=request.form, courses=courses, topics=topics_all(),
                               sel_topics={int(t) for t in request.form.getlist("topics") if t.isdigit()},
                               demo=app.config["DEMO_FAILURES"]), 400
    auth.require_manages(course_id)                    # server-side assignment check
    conn = get_db()
    with conn.transaction():                           # step 1: pending document + topic links
        if not auth.manages_course(uid, course_id):
            abort(403)
        doc_id = conn.execute(
            """INSERT INTO document (course_id, uploader_id, title, doc_type, source_ref, source_text)
               VALUES (%s, %s, %s, %s, %s, %s) RETURNING doc_id""",
            (course_id, uid, title, doc_type, source_ref, text)).fetchone()["doc_id"]
        for t in topic_ids:
            conn.execute("INSERT INTO doc_topic (doc_id, topic_id) VALUES (%s, %s)", (doc_id, t))
    ok, msg, _ = ingest.ingest_document(conn, doc_id, uid, _simulate())    # steps 2-3
    flash(msg if ok else "Ingestion failed: " + msg + " The document stays unpublished; use Retry.",
          "ok" if ok else "error")
    return redirect(url_for("doc_manage", doc_id=doc_id))


def _managed_doc(doc_id):
    d = query_one("""SELECT d.*, c.course_code, ds.chunk_count FROM document d
                     JOIN course c ON c.course_id = d.course_id
                     JOIN document_stats ds ON ds.doc_id = d.doc_id WHERE d.doc_id = %s""", (doc_id,))
    if d is None:
        abort(404, "Document not found.")
    auth.require_manages(d["course_id"])
    return d


@app.route("/manage/doc/<int:doc_id>")
@auth.role_required("manager")
def doc_manage(doc_id):
    d = _managed_doc(doc_id)
    chunks = query("""SELECT chunk_no, section_label, char_start, char_end, left(passage_text, 160) AS preview
                      FROM chunk WHERE doc_id = %s ORDER BY chunk_no""", (doc_id,))
    topics = query("""SELECT t.name FROM doc_topic dt JOIN topic t ON t.topic_id = dt.topic_id
                      WHERE dt.doc_id = %s ORDER BY t.name""", (doc_id,))
    return render_template("doc_manage.html", d=d, chunks=chunks, topics=topics, demo=app.config["DEMO_FAILURES"])


@app.route("/manage/doc/<int:doc_id>/retry", methods=["POST"])
@auth.role_required("manager")
def doc_retry(doc_id):
    d = _managed_doc(doc_id)
    if d["ingestion_status"] == "ready":
        flash("This document is already published.", "error")
    else:
        ok, msg, _ = ingest.ingest_document(get_db(), doc_id, g.user["user_id"], _simulate())
        flash(msg if ok else "Ingestion failed again: " + msg, "ok" if ok else "error")
    return redirect(url_for("doc_manage", doc_id=doc_id))


@app.route("/manage/doc/<int:doc_id>/edit", methods=["GET", "POST"])
@auth.role_required("manager")
def doc_edit(doc_id):
    """UC24: edit metadata (no re-embedding) or replace content (atomic re-chunk + re-embed)."""
    uid = g.user["user_id"]
    d = _managed_doc(doc_id)
    sel = {r["topic_id"] for r in query("SELECT topic_id FROM doc_topic WHERE doc_id = %s", (doc_id,))}
    if request.method == "GET":
        return render_template("doc_form.html", mode="edit", f=d, d=d, courses=assigned_courses(uid),
                               topics=topics_all(), sel_topics=sel, demo=app.config["DEMO_FAILURES"])
    try:
        title, doc_type, source_ref, topic_ids = _doc_form_values()
        text = _source_text()
    except ValueError as e:
        flash(str(e), "error")
        return redirect(url_for("doc_edit", doc_id=doc_id))
    conn = get_db()
    # 1) metadata + topics: one short transaction with the assignment re-checked under a row lock
    with conn.transaction():
        locked = conn.execute("""SELECT d.doc_id FROM document d WHERE d.doc_id = %s AND EXISTS
                                   (SELECT 1 FROM manages m WHERE m.manager_id = %s AND m.course_id = d.course_id)
                                 FOR UPDATE OF d""", (doc_id, uid)).fetchone()
        if locked is None:
            abort(403, "You are no longer assigned to this course.")
        conn.execute("""UPDATE document SET title = %s, doc_type = %s, source_ref = %s,
                               updated_at = greatest(now(), uploaded_at) WHERE doc_id = %s""",
                     (title, doc_type, source_ref, doc_id))
        conn.execute("DELETE FROM doc_topic WHERE doc_id = %s AND NOT (topic_id = ANY(%s::int[]))", (doc_id, list(topic_ids)))
        for t in topic_ids:
            conn.execute("INSERT INTO doc_topic VALUES (%s, %s) ON CONFLICT DO NOTHING", (doc_id, t))
    msgs = ["Metadata and topics saved (no re-embedding needed)."]
    # 2) content: only if the text actually changed
    if text != d["source_text"]:
        if d["ingestion_status"] == "ready":
            ok, msg, _ = ingest.replace_content(conn, doc_id, uid, text, _simulate())
            if ok:
                msgs.append(msg)
            else:
                flash(" ".join(msgs), "ok")
                flash("Content replacement failed: " + msg + " The previous ready version is still published, "
                      "unchanged. Your new text was not saved; paste it again to retry.", "error")
                return redirect(url_for("doc_manage", doc_id=doc_id))
        else:                                          # pending/failed: store new text, then ingest it
            with conn.transaction():
                conn.execute("UPDATE document SET source_text = %s WHERE doc_id = %s", (text, doc_id))
            ok, msg, _ = ingest.ingest_document(conn, doc_id, uid, _simulate())
            msgs.append(msg if ok else "Ingestion failed: " + msg)
            if not ok:
                flash(" ".join(msgs), "error")
                return redirect(url_for("doc_manage", doc_id=doc_id))
    flash(" ".join(msgs), "ok")
    return redirect(url_for("doc_manage", doc_id=doc_id))


@app.route("/manage/doc/<int:doc_id>/delete", methods=["POST"])
@auth.role_required("manager")
def doc_delete(doc_id):
    """UC25: delete a document; FK cascades remove chunks, topic links, saves and feedback."""
    uid = g.user["user_id"]
    conn = get_db()
    with conn.transaction():
        d = conn.execute("""SELECT d.doc_id, d.title FROM document d WHERE d.doc_id = %s AND EXISTS
                              (SELECT 1 FROM manages m WHERE m.manager_id = %s AND m.course_id = d.course_id)
                            FOR UPDATE OF d""", (doc_id, uid)).fetchone()
        if d is None:
            abort(403, "Document not found in your assigned courses.")
        counts = conn.execute("""SELECT (SELECT count(*) FROM chunk WHERE doc_id = %(d)s) AS chunks,
                                        (SELECT count(*) FROM doc_topic WHERE doc_id = %(d)s) AS topics,
                                        (SELECT count(*) FROM saved WHERE doc_id = %(d)s) AS saves,
                                        (SELECT count(*) FROM feedback WHERE doc_id = %(d)s) AS feedback""",
                              {"d": doc_id}).fetchone()
        conn.execute("DELETE FROM document WHERE doc_id = %s", (doc_id,))
    flash(f"Deleted “{d['title']}” with {counts['chunks']} chunks, {counts['topics']} topic links, "
          f"{counts['saves']} saved-document links and {counts['feedback']} feedback records.", "ok")
    return redirect(url_for("manage"))


# ================================================================ topics (26)
def normalize_topic(name):
    return re.sub(r"[\s_]+", "-", name.strip().lower()).strip("-")


@app.route("/manage/topics", methods=["GET", "POST"])
@auth.role_required("manager")
def topics_page():
    uid = g.user["user_id"]
    conn = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "create":
            name = normalize_topic(request.form.get("name", "")[:100])
            if not TOPIC_RE.match(name) or len(name) > 60:
                flash("Topic names may use letters, digits and single hyphens (max 60), e.g. “query-processing”.", "error")
            else:
                try:
                    conn.execute("INSERT INTO topic (name) VALUES (%s)", (name,))
                    flash(f"Topic “{name}” created.", "ok")
                except psycopg.errors.UniqueViolation:
                    flash(f"Topic “{name}” already exists.", "error")
        elif action in ("link", "unlink"):
            doc_id = request.form.get("doc_id", type=int)
            topic_id = request.form.get("topic_id", type=int)
            with conn.transaction():
                ok = conn.execute("""SELECT 1 FROM document d WHERE d.doc_id = %s AND EXISTS
                                       (SELECT 1 FROM manages m WHERE m.manager_id = %s AND m.course_id = d.course_id)
                                     FOR UPDATE OF d""", (doc_id, uid)).fetchone()
                if ok is None or conn.execute("SELECT 1 FROM topic WHERE topic_id = %s", (topic_id,)).fetchone() is None:
                    abort(403, "You can only tag documents in your assigned courses with existing topics.")
                if action == "link":
                    n = conn.execute("INSERT INTO doc_topic VALUES (%s, %s) ON CONFLICT DO NOTHING",
                                     (doc_id, topic_id)).rowcount
                    flash("Topic linked." if n else "That document already has this topic.", "ok" if n else "error")
                else:
                    conn.execute("DELETE FROM doc_topic WHERE doc_id = %s AND topic_id = %s", (doc_id, topic_id))
                    flash("Topic removed from the document.", "ok")
        return redirect(url_for("topics_page"))
    topics = query("""SELECT t.topic_id, t.name,
                             count(dt.doc_id) FILTER (WHERE d.course_id IN
                                 (SELECT course_id FROM manages WHERE manager_id = %s)) AS my_docs,
                             count(dt.doc_id) AS all_docs
                      FROM topic t LEFT JOIN doc_topic dt ON dt.topic_id = t.topic_id
                      LEFT JOIN document d ON d.doc_id = dt.doc_id
                      GROUP BY t.topic_id ORDER BY t.name""", (uid,))
    docs = query("""SELECT d.doc_id, d.title, c.course_code,
                           coalesce((SELECT array_agg(t.topic_id ORDER BY t.name) FROM doc_topic dt
                                     JOIN topic t ON t.topic_id = dt.topic_id WHERE dt.doc_id = d.doc_id), '{}') AS tids
                    FROM document d JOIN course c ON c.course_id = d.course_id
                    WHERE d.course_id IN (SELECT course_id FROM manages WHERE manager_id = %s)
                    ORDER BY c.course_code, d.title""", (uid,))
    names = {t["topic_id"]: t["name"] for t in topics}
    return render_template("topics.html", topics=topics, docs=docs, names=names)


# ================================================================ reports (27)
@app.route("/manage/reports")
@auth.role_required("manager")
def reports():
    uid = g.user["user_id"]
    mine = "(SELECT course_id FROM manages WHERE manager_id = %(u)s)"
    p = {"u": uid}
    stats = query(f"""SELECT cs.*, c.title,
                             (SELECT count(*) FROM document d WHERE d.course_id = cs.course_id
                                AND d.ingestion_status = 'pending') AS pending_count,
                             (SELECT count(*) FROM document d WHERE d.course_id = cs.course_id
                                AND d.ingestion_status = 'failed') AS failed_count
                      FROM course_stats cs JOIN course c ON c.course_id = cs.course_id
                      WHERE cs.course_id IN {mine} ORDER BY cs.course_code""", p)
    docfb = query(f"""SELECT c.course_code, d.doc_id, d.title, ds.chunk_count, ds.feedback_count, ds.avg_rating
                      FROM document d JOIN document_stats ds ON ds.doc_id = d.doc_id
                      JOIN course c ON c.course_id = d.course_id
                      WHERE d.course_id IN {mine}
                      ORDER BY c.course_code, ds.avg_rating DESC NULLS LAST, d.title""", p)
    comments = query(f"""SELECT c.course_code, d.title, f.rating, f.comment, f.given_at
                         FROM feedback f JOIN document d ON d.doc_id = f.doc_id
                         JOIN course c ON c.course_id = d.course_id
                         WHERE d.course_id IN {mine}
                         ORDER BY f.given_at DESC LIMIT 50""", p)
    # Aggregates only: no query text and no user identities. A search is attributed to a
    # course only when it was filtered to that course (course_filter stores the course code).
    searches = query(f"""SELECT sr.course_filter AS course_code, sr.search_mode, count(*) AS searches,
                                round(avg(sr.result_count), 1) AS avg_results,
                                round(avg(sr.embed_ms), 1) AS avg_embed_ms,
                                round(avg(sr.retrieval_ms), 1) AS avg_retrieval_ms,
                                count(*) FILTER (WHERE sr.result_count = 0) AS zero_result
                         FROM search_record sr
                         WHERE sr.course_filter IN (SELECT c.course_code FROM course c WHERE c.course_id IN {mine})
                         GROUP BY sr.course_filter, sr.search_mode
                         ORDER BY sr.course_filter, sr.search_mode""", p)
    return render_template("reports.html", stats=stats, docfb=docfb, comments=comments, searches=searches)


if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
