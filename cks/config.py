"""One place for connection settings.

DATABASE_URL defaults to the PostgreSQL started by docker-compose.yml
(user postgres, password cks, port 5433, database cks). Set the DATABASE_URL
environment variable to use any other server, e.g. postgresql:///cks for a local socket.
"""
import os
from urllib.parse import urlsplit, urlunsplit

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:cks@localhost:5433/cks")


def url_for_db(dbname, base=None):
    """Same server and login as `base` (default DATABASE_URL), different database name."""
    p = urlsplit(base or DATABASE_URL)
    return urlunsplit((p.scheme, p.netloc, "/" + dbname, p.query, p.fragment))
