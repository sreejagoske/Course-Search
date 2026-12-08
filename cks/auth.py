"""Passwords, sessions, CSRF tokens and role checks.

* Passwords: werkzeug.security (maintained library), scrypt. Part 2 seed accounts
  were hashed with hashlib.scrypt in the format scrypt$N$r$p$salt$hash; those are
  still verified, and re-hashed with werkzeug the first time the user logs in.
* Session: Flask's signed session cookie holds user_id (plus a CSRF token).
  Every protected request re-reads the user row from the database, so a deleted
  user or a changed role takes effect immediately; the role in the cookie is
  never trusted for authorization.
* Role checks for managers always query the manages table (see require_manages).
"""
import functools
import hashlib
import hmac
import secrets

from flask import abort, g, redirect, request, session, url_for, flash
from werkzeug.security import check_password_hash, generate_password_hash

from db import query_one, execute


# ---------------------------------------------------------------- passwords
def hash_password(password: str) -> str:
    return generate_password_hash(password, method="scrypt")


def verify_password(stored: str, password: str) -> bool:
    if stored.startswith("scrypt$"):                     # Part 2 seed format
        try:
            _, n, r, p, salt_hex, dk_hex = stored.split("$")
            dk = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt_hex),
                                n=int(n), r=int(r), p=int(p), dklen=len(dk_hex) // 2)
            return hmac.compare_digest(dk.hex(), dk_hex)
        except (ValueError, TypeError):
            return False
    return check_password_hash(stored, password)


def needs_rehash(stored: str) -> bool:
    return stored.startswith("scrypt$")


# ---------------------------------------------------------------- CSRF
def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf():
    """Called before every POST: the form must echo the session's token."""
    sent = request.form.get("csrf_token", "")
    if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
        abort(400, "Invalid or missing form token. Reload the page and try again.")


# ---------------------------------------------------------------- session
def load_current_user():
    """Authenticate the session: look the user up by the stored user_id."""
    g.user = None
    uid = session.get("user_id")
    if uid is None:
        return
    g.user = query_one("SELECT user_id, email, name, role FROM app_user WHERE user_id = %s", (uid,))
    if g.user is None:                                   # account deleted: end the session
        session.clear()


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in first.", "error")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def role_required(role):
    def deco(view):
        @functools.wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user["role"] != role:
                abort(403, "This page is only for " + ("knowledge managers." if role == "manager" else "students."))
            return view(*args, **kwargs)
        return wrapped
    return deco


def manages_course(user_id: int, course_id: int) -> bool:
    """Server-side check: is this manager assigned to this course?"""
    return query_one("SELECT 1 FROM manages WHERE manager_id = %s AND course_id = %s",
                     (user_id, course_id)) is not None


def require_manages(course_id: int):
    if not manages_course(g.user["user_id"], course_id):
        abort(403, "You are not assigned to this course.")


def start_session(user):
    session.clear()                                      # new session id, no fixation
    session["user_id"] = user["user_id"]
    session["role"] = user["role"]                       # display only, never trusted
    session["name"] = user["name"]
    session.permanent = False


def upgrade_hash_if_needed(user_id: int, stored: str, password: str):
    if needs_rehash(stored):
        execute("UPDATE app_user SET password_hash = %s WHERE user_id = %s",
                (hash_password(password), user_id))
