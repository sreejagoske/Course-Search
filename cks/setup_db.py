"""Create (or re-create) the database and load the Part 2 schema and data. No psql needed.

    python setup_db.py            # the database named in DATABASE_URL (default: cks)
    python setup_db.py cks_test   # another database on the same server
    python setup_db.py --if-empty # build only if missing or empty (Docker, Render + Neon)

Steps: DROP DATABASE IF EXISTS / CREATE DATABASE, CREATE EXTENSION vector,
run db/schema.sql, db/data.sql, then db/migrations/*.sql in order, ANALYZE, print row counts.
"""
import os
import sys

import psycopg
from psycopg import sql

from config import DATABASE_URL, url_for_db

HERE = os.path.dirname(os.path.abspath(__file__))


def rebuild(dbname="cks", quiet=False):
    with psycopg.connect(url_for_db("postgres"), autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(dbname)))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(dbname)))
    return load(url_for_db(dbname), dbname, quiet)


def load(url, dbname, quiet=False):
    """Load schema, data and migrations into an existing, empty database (e.g. a hosted one)."""
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        for f in ("schema.sql", "data.sql"):
            with open(os.path.join(HERE, "db", f), encoding="utf-8") as fh:
                conn.execute(fh.read())
        mig_dir = os.path.join(HERE, "db", "migrations")          # Part 3 migrations, in order
        for f in sorted(os.listdir(mig_dir)) if os.path.isdir(mig_dir) else []:
            if f.endswith(".sql"):
                with open(os.path.join(mig_dir, f), encoding="utf-8") as fh:
                    conn.execute(fh.read())
        conn.execute("ANALYZE")
        counts = conn.execute("""SELECT (SELECT count(*) FROM app_user), (SELECT count(*) FROM course),
                                        (SELECT count(*) FROM document), (SELECT count(*) FROM chunk),
                                        (SELECT extversion FROM pg_extension WHERE extname = 'vector')""").fetchone()
    if not quiet:
        print(f"database {dbname} ready: {counts[0]} users, {counts[1]} courses, "
              f"{counts[2]} documents, {counts[3]} chunks (pgvector {counts[4]})")
    return url


def default_dbname():
    """The database named in DATABASE_URL (``cks`` with the default settings)."""
    from urllib.parse import urlsplit
    return urlsplit(DATABASE_URL).path.lstrip("/") or "cks"


def is_loaded(dbname):
    """True if the database exists and already holds the passages (so a restart keeps your changes)."""
    try:
        with psycopg.connect(url_for_db(dbname), connect_timeout=5) as conn:
            return conn.execute("SELECT count(*) FROM chunk").fetchone()[0] > 0
    except psycopg.Error:
        return False


def exists(dbname):
    """True if we can connect to the database (it exists but may be empty)."""
    try:
        with psycopg.connect(url_for_db(dbname), connect_timeout=10):
            return True
    except psycopg.Error:
        return False


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--if-empty"]
    name = args[0] if args else default_dbname()
    if "--if-empty" in sys.argv and is_loaded(name):
        print(f"database {name} already loaded; keeping it (run 'python setup_db.py' to rebuild)")
    elif "--if-empty" in sys.argv and exists(name):
        load(url_for_db(name), name)          # hosted database (Neon): fill it in place, no DROP/CREATE
    else:
        rebuild(name)
