# Course Knowledge Search

A Flask web application for searching course material by meaning. It sits on a PostgreSQL 16 + pgvector database. Students search lecture notes, guides and readings by keyword, by meaning (vector search) or both together, save documents and ask questions answered from the notes. Knowledge managers add, edit and re-index documents for the courses they are assigned to.

All retrieval happens inside PostgreSQL queries. The app only turns the query text into an embedding and renders the results.

**CS-GY 6083 Principles of Database Systems, Project Part 3 (AI Track)**
Sreeja Goske (sg9745), individual project

---

## Features

**Students**
- **Four search modes:**
  - **Keyword:** full-text search with a GIN index and `ts_rank`.
  - **Exact vector:** cosine distance over every eligible chunk.
  - **HNSW vector:** approximate search with an HNSW index.
  - **Hybrid:** keyword and vector results fused with reciprocal rank fusion in a single SQL query.
- **Filters:** search by course and topic. The filters sit inside the same `WHERE` clause as the ranking, so results are never filtered after ranking.
- **Ask:** short extractive answers from the course notes. Every sentence is quoted word for word from a cited passage. It answers "Not enough in the course notes" when nothing is close enough.
- **Saved documents, search history and personal settings:** the default search mode and the number of results.

**Knowledge managers**
- **Documents:** add, edit and delete documents in their assigned courses.
- **Ingestion:** splitting into chunks, embedding and indexing, run in a single transaction. A failure rolls back cleanly and can be retried.
- **Topics and reports:** manage topics, and view reports on searches and documents.

**Everywhere**
- **Accessibility:** WCAG 2.1 AA (skip link, labelled landmarks, visible focus, errors linked to their fields, announced results). Checked with axe-core on every page in light and dark mode.
- **Display and input:** keyboard shortcuts (`/` search, `j`/`k` move through results, `?` show all), dark mode and reduced motion.

## Tech stack

| Component | Version |
|---|---|
| PostgreSQL | 16 |
| pgvector | 0.8.0 |
| Python | 3.12 |
| Flask | 3.1.3 |
| psycopg | 3.3 |
| onnxruntime / tokenizers / numpy | 1.29 / 0.23 / 2.5 |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` (ONNX, 384 dimensions, mean pooling, L2-normalised) |

## Run it locally

You only need **Docker Desktop**; Python is not needed on your computer.

```bash
docker compose up --build -d     # app + PostgreSQL 16/pgvector
docker compose logs -f app       # wait for "Running on", then press Ctrl+C
```

Open **http://localhost:5000**. The first start builds the database and downloads the model, which takes a few minutes.

```bash
docker compose down              # stop (the data is kept)
docker compose down -v           # stop and delete the database
docker compose run --rm app python tests/test_use_cases.py   # run the test suite
```

<details>
<summary>Without Docker for the app (Python 3.10+)</summary>

```bash
docker compose up -d db                 # PostgreSQL + pgvector on localhost:5433
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python download_model.py                # pinned model files, SHA-256 checked
python setup_db.py                      # schema + data + migrations
python run.py                           # http://127.0.0.1:5000
```

To use your own PostgreSQL (pgvector 0.8 or newer), set `DATABASE_URL`, for example `postgresql://user:pw@localhost:5432/cks`.
</details>

## Demo accounts

All demo accounts use the password `password123`. You log in with the email.

| Role | Email | Courses |
|---|---|---|
| Student | `sreeja.goske@cks.edu` | – |
| Student | `lucas.meyer@cks.edu`, `aisha.bello@cks.edu`, `kenji.watanabe@cks.edu`, `priya.raman@cks.edu` | – |
| Knowledge manager | `maya.chen@cks.edu` | CS-GY 6083, CS-GY 6923 |
| Knowledge manager | `daniel.ortiz@cks.edu` | CS-GY 6033, CS-GY 6083 |

`CKS_DEMO_FAILURES=1` adds a "simulate a failure" option to the manager's document form. It is used in the demo to show a failed ingestion, a rollback and a retry. Set it to `0` to hide it.

## Project structure

```
app.py               Flask routes
search.py            SQL for the keyword, exact, HNSW and hybrid modes
answer.py            Ask: extractive answers with citations
ingest.py            splitting into chunks + embedding + indexing, in one transaction
embed.py             ONNX embedding of the query and the chunks
auth.py, db.py       login, password hashing, connection handling
setup_db.py          builds the database: schema, data, migrations
db/schema.sql        Part 2 schema (unchanged)
db/data.sql          Part 2 data (unchanged)
db/migrations/       001 allows 'hybrid' as a search mode; 002 adds the Sreeja demo account
db/cks_backup.sql    full dump of the finished database (used for hosting)
templates/, static/  pages, styles, scripts, self-hosted fonts
tests/               89 use-case checks
reflection/          search-quality evaluation, query plans, extension studies
postman/             Postman collection: every use case as an HTTP request with tests
```

## Tests and evaluation

```bash
python tests/test_use_cases.py          # 89 checks; builds its own database, cks_test
python reflection/run_reflection.py     # 10 queries x 3 modes -> reflection/results.md
python reflection/capture_plans.py      # EXPLAIN ANALYZE of each mode -> reflection/query_plans.txt
python reflection/extensions_eval.py    # hybrid vs exact, Ask on 14 questions
python reflection/ivfflat_study.py      # IVFFlat vs HNSW on a scratch database
```

## Testing the HTTP endpoints with Postman

`postman/CKS.postman_collection.json` has every use case as a request (68 requests, 107 tests).
In Postman: **Import** → pick the file → open the collection's **Variables** → set `baseUrl`
(`http://localhost:5000` or your Render URL) → **Run collection**.

The app is a server-rendered Flask site, so responses are HTML pages, not JSON. Postman keeps the
session cookie, and a collection script copies the CSRF token from each page into `{{csrf}}` for the
next POST. The failure/rollback requests need `CKS_DEMO_FAILURES=1`. The same run from a terminal:

```bash
npx newman run postman/CKS.postman_collection.json --env-var baseUrl=http://localhost:5000
```

## Schema changes since Part 2

`db/schema.sql` and `db/data.sql` are the Part 2 files, unchanged. Two migrations run on top of them, and `setup_db.py` applies both automatically:

- `001_hybrid_mode.sql` widens the `CHECK` constraints on `search_record.search_mode` and `user_settings.default_mode` to allow `'hybrid'`.
- `002_demo_user_sreeja.sql` adds data only: the Sreeja Goske demo account.

## Deployment

The app runs on Render (web service) with Neon (PostgreSQL with pgvector). `render.yaml` is included, and the full steps are in [`DEPLOY.md`](DEPLOY.md).

1. Create a Neon project and copy its connection string. The app fills the empty database on its first start (`setup_db.py --if-empty`).
2. On Render, choose **New → Blueprint**, pick this repository and paste the Neon connection string as `DATABASE_URL`.
