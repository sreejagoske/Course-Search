"""Database access: one psycopg connection per request, stored on flask.g.

Every SQL statement in the application goes through psycopg with %s / %(name)s
placeholders (server-side parameter binding), never string formatting.
"""
import os

import psycopg
from psycopg.rows import dict_row
from flask import g

from config import DATABASE_URL as DSN


def get_db() -> psycopg.Connection:
    """Open (once per request) a connection that returns rows as dicts.

    autocommit=True: single statements commit on their own; multi-statement work
    uses `with conn.transaction():` so it commits or rolls back as one unit.
    """
    if "db" not in g:
        g.db = psycopg.connect(DSN, autocommit=True, row_factory=dict_row)
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql, params=None):
    return get_db().execute(sql, params).fetchall()


def query_one(sql, params=None):
    return get_db().execute(sql, params).fetchone()


def execute(sql, params=None):
    return get_db().execute(sql, params)
