# Course Knowledge Search System – Part 3 (web application)
Sreeja Goske (sg9745) · CS-GY 6083 AI Track · individual project

Flask web application on top of the Part 2 PostgreSQL + pgvector database. Students search course
material with keyword, exact vector or HNSW vector search; knowledge managers maintain documents
in their assigned courses. Retrieval is always done by PostgreSQL queries.

## Versions used
| Component | Version |
|---|---|
| PostgreSQL | 16.15 |
| pgvector | 0.8.0 |
| Python | 3.12 |
| Flask | 3.1.3 |
| psycopg | 3.3.9 |
| onnxruntime / tokenizers / numpy | 1.29.0 / 0.23.3 / 2.5 |
| Embedding model | sentence-transformers/all-MiniLM-L6-v2, Xenova fp32 ONNX export, revision 751bff37182d3f1213fa05d7196b954e230abad9, 384 dimensions, mean pooling, L2-normalized |

## Quick start (macOS / Linux)
Install **Docker Desktop** and **Python 3.10+**, open Docker Desktop once, then in this folder:
```bash
./start.sh            # first run sets everything up (a few minutes), then opens http://127.0.0.1:5000
./start.sh --reset    # rebuild the database from db/schema.sql + db/data.sql
./stop.sh             # stop the database container (data is kept)
```
`start.sh` checks Python and Docker (and starts Docker Desktop if needed), starts PostgreSQL 16 + pgvector
on port 5433, creates `.venv`, installs `requirements.txt`, downloads the pinned model, builds the
database on the first run, and starts the site.

## Manual setup (any OS)
```bash
docker compose up -d                 # PostgreSQL 16 + pgvector on localhost:5433 (user postgres / password cks)
python -m venv .venv                 # then activate: source .venv/bin/activate   (Windows: .venv\Scripts\activate)
pip install -r requirements.txt
python download_model.py             # pinned all-MiniLM-L6-v2 ONNX files -> models/minilm, SHA-256 checked
python setup_db.py                   # builds the database named in DATABASE_URL: schema.sql + data.sql
python run.py                        # http://127.0.0.1:5000
```
Using your own PostgreSQL instead of Docker: set `DATABASE_URL` (e.g. `postgresql://user:pw@localhost:5432/cks`)
and, for start.sh, `CKS_NO_DOCKER=1`. The server needs pgvector 0.8+.

## Accessibility
Targets WCAG 2.1 AA. Skip link, labelled landmarks, `aria-current` navigation, announced search results and
messages, errors linked to their fields, visible focus everywhere, keyboard shortcuts (`/`, `j`/`k`, `g`+key, `?`),
dark mode and reduced motion. See `/accessibility` in the app. Checked with axe-core on every page in light and dark mode.

Demo accounts (password `password123`): students `sreeja.goske@cks.edu` (Upper East Side, Manhattan; added by migration 002), `priya.raman@cks.edu`, `lucas.meyer@cks.edu`,
`aisha.bello@cks.edu`, `kenji.watanabe@cks.edu`; managers `maya.chen@cks.edu` (CS-GY 6083, CS-GY 6923)
and `daniel.ortiz@cks.edu` (CS-GY 6033, CS-GY 6083).

`CKS_DEMO_FAILURES=1` (default) shows a "simulate a failure" menu on the manager's document forms,
used in the demo to show failed ingestion, retry and transaction rollback. Set it to 0 to hide it.

## Everything in Docker (no Python on your computer)
```bash
docker compose up --build -d      # Python 3.12 app + PostgreSQL 16/pgvector; http://localhost:5000
docker compose logs -f app        # wait for "Running on"
docker compose run --rm app python tests/test_use_cases.py
```

## GitHub and hosting
See `DEPLOY.md` (private GitHub repo, Neon database, Render web service; `render.yaml` included).

## Tests and evaluation
```bash
python tests/test_use_cases.py          # 89 checks; re-creates database cks_test itself
python reflection/run_reflection.py     # 10 queries x 3 modes -> reflection/results.md / results.json
python reflection/capture_plans.py      # EXPLAIN ANALYZE of each mode -> reflection/query_plans.txt
python reflection/extensions_eval.py    # hybrid vs exact, Ask on 14 questions -> reflection/extensions_results.*
python reflection/ivfflat_study.py      # IVFFlat vs HNSW on a scratch database -> reflection/ivfflat_results.*
```

## Optional extensions
* **Hybrid search**: a fourth mode on the search page. Keyword (OR) and exact-vector top-50 lists are
  fused in SQL with reciprocal rank fusion (k = 60).
* **Ask** (`/ask`): extractive answers from the course notes. Up to 3 sentences, each cited `[n]` and
  copied word for word from its passage. It says "Not enough in the course notes" when the best passage
  distance is above 0.70.
* **IVFFlat study**: `reflection/ivfflat_study.py` compares IVFFlat and HNSW on a throwaway copy of the
  database; the app itself only has the HNSW index.

## Schema changes since Part 2
One migration. `db/schema.sql` and `db/data.sql` are the Part 2 files unchanged; then
`db/migrations/001_hybrid_mode.sql` widens the CHECK constraints on `search_record.search_mode` and
`user_settings.default_mode` to allow `'hybrid'`. `setup_db.py`, `rebuild.sh` and `start.sh` apply it automatically.
Two behaviour changes, both backward compatible:
* New passwords are hashed with werkzeug's scrypt. The Part 2 seed hashes (hashlib scrypt) are still
  accepted and are re-hashed in the werkzeug format the first time each user logs in.
* The splitter also indexes text that comes before the first `## ` heading (label "Introduction"),
  so plain text without headings can be ingested. For all 32 ready Part 2 documents it produces
  exactly the stored chunks (checked).
