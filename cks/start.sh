#!/usr/bin/env bash
# Start Course Knowledge Search with one command (macOS / Linux).
#
#   ./start.sh            first run: sets everything up, then starts the site
#   ./start.sh --reset    rebuild the database from db/schema.sql + db/data.sql + db/migrations
#   ./stop.sh             stop the database container
#
# Needs: Docker Desktop and Python 3.10+.  Set CKS_NO_DOCKER=1 and DATABASE_URL
# to use a PostgreSQL 16 + pgvector server you already have instead of Docker.
set -euo pipefail
cd "$(dirname "$0")"

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
ok()   { printf '  \033[32m✓\033[0m %s\n' "$*"; }
fail() { printf '\n  \033[31m✗ %s\033[0m\n\n' "$*"; exit 1; }

RESET=0; [[ "${1:-}" == "--reset" ]] && RESET=1
PORT="${PORT:-5000}"

bold "Course Knowledge Search"

# ---------------------------------------------------------------- Python
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
[[ -n "$PY" ]] || fail "Python 3.10 or newer not found. Install it from https://www.python.org/downloads/ and run ./start.sh again."
ok "Python: $($PY --version)"

# ---------------------------------------------------------------- Database (Docker)
if [[ "${CKS_NO_DOCKER:-0}" != "1" ]]; then
  if ! command -v docker >/dev/null 2>&1 && [[ -x /Applications/Docker.app/Contents/Resources/bin/docker ]]; then
    export PATH="$PATH:/Applications/Docker.app/Contents/Resources/bin"
  fi
  command -v docker >/dev/null 2>&1 || fail "Docker not found. Install Docker Desktop from https://www.docker.com/products/docker-desktop/, open it once, then run ./start.sh again."

  if ! docker info >/dev/null 2>&1; then
    printf '  … starting Docker Desktop'
    [[ "$(uname)" == "Darwin" ]] && open -a Docker || true
    for _ in $(seq 1 90); do docker info >/dev/null 2>&1 && break; printf '.'; sleep 2; done
    echo
    docker info >/dev/null 2>&1 || fail "Docker is installed but not running. Open Docker Desktop, wait for 'Engine running', then run ./start.sh again."
  fi
  ok "Docker is running"

  docker compose up -d db >/dev/null 2>&1 || {
    docker compose up -d db   # show the real error
    fail "Could not start the database. If it says 'port is already allocated', change 5433 in docker-compose.yml and set DATABASE_URL to match."
  }
  printf '  … waiting for PostgreSQL'
  for _ in $(seq 1 60); do docker compose exec -T db pg_isready -U postgres >/dev/null 2>&1 && break; printf '.'; sleep 1; done
  echo
  docker compose exec -T db pg_isready -U postgres >/dev/null 2>&1 || fail "PostgreSQL did not start. Run 'docker compose logs db' to see why."
  ok "PostgreSQL 16 + pgvector on localhost:5433"
fi

# ---------------------------------------------------------------- Python packages
if [[ ! -x .venv/bin/python ]]; then
  "$PY" -m venv .venv || fail "Could not create the virtual environment."
fi
# shellcheck disable=SC1091
source .venv/bin/activate
REQ_HASH="$(shasum requirements.txt 2>/dev/null | cut -d' ' -f1 || sha1sum requirements.txt | cut -d' ' -f1)"
if [[ "$(cat .venv/.req-hash 2>/dev/null || true)" != "$REQ_HASH" ]]; then
  echo "  … installing packages (first run takes a few minutes)"
  python -m pip install --quiet --upgrade pip
  python -m pip install --quiet -r requirements.txt || fail "Package install failed. Check your internet connection and try again."
  echo "$REQ_HASH" > .venv/.req-hash
fi
ok "Python packages installed"

# ---------------------------------------------------------------- Model
if [[ ! -f models/minilm/model.onnx || ! -f models/minilm/tokenizer.json ]]; then
  echo "  … downloading the embedding model (about 90 MB)"
  python download_model.py >/dev/null || fail "Model download failed. Check your internet connection and run ./start.sh again."
fi
ok "Embedding model ready"

# ---------------------------------------------------------------- Data
HAS_DATA="$(python - <<'PY' 2>/dev/null || echo 0
import psycopg
from config import DATABASE_URL
try:
    with psycopg.connect(DATABASE_URL, connect_timeout=5) as c:
        print(c.execute("SELECT count(*) FROM chunk").fetchone()[0])
except Exception:
    print(0)
PY
)"
if [[ "$RESET" == "1" || "${HAS_DATA:-0}" == "0" ]]; then
  echo "  … building the database"
  python setup_db.py || fail "Building the database failed (see the message above)."
else
  ok "Database ready ($HAS_DATA passages)"
fi

# ---------------------------------------------------------------- Run
export SECRET_KEY="${SECRET_KEY:-$(python -c 'import secrets; print(secrets.token_hex(32))')}"
URL="http://127.0.0.1:$PORT"
echo
bold "Open $URL"
echo "  Student: priya.raman@cks.edu / password123"
echo "  Manager: maya.chen@cks.edu  / password123"
echo "  Press Ctrl+C to stop the website; run ./stop.sh to stop the database."
echo
( sleep 2; command -v open >/dev/null 2>&1 && open "$URL" || { command -v xdg-open >/dev/null 2>&1 && xdg-open "$URL"; } ) >/dev/null 2>&1 &
exec python -c "from app import app; app.run(host='127.0.0.1', port=$PORT, debug=False)"
