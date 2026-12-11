# Putting Course Knowledge Search on GitHub and online

## A. GitHub (private repository)

```zsh
# once: git + GitHub CLI, then log in
xcode-select --install                 # skip if already installed
# Homebrew (only if `brew` is not found):
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install gh
gh auth login                          # GitHub.com → HTTPS → log in with a web browser

git config --global user.name  "Sreeja Goske"
git config --global user.email "your-github-email@example.com"

cd ~/Downloads/cks
git init
git add .
git status                             # .venv/ and models/ must NOT be listed
git commit -m "Course Knowledge Search: CS-GY 6083 Project Part 3"
git branch -M main
gh repo create cks-part3 --private --source=. --push
```

Later changes: `git add . && git commit -m "what changed" && git push`.
Without Homebrew: create an empty private repo named `cks-part3` on github.com, then
`git remote add origin https://github.com/<you>/cks-part3.git && git push -u origin main`
(use a personal access token as the password).

## B. Database on Neon (free PostgreSQL with pgvector)

1. neon.tech → sign up → **Create project** (PostgreSQL 16, AWS US East).
2. **Connect** → copy the connection string (`postgresql://…neon.tech/neondb?sslmode=require`).

Nothing else: on its first start the Render app runs `python setup_db.py --if-empty`, which loads
schema, data and migrations into the empty Neon database (155 chunks). Later restarts keep the data.

## C. App on Render (from the website)

Either **Blueprint** (uses `render.yaml`): render.com → **New → Blueprint** → pick `cks-part3` →
paste the Neon URL as `DATABASE_URL` → **Apply**.

Or **by hand**: render.com → **New → Web Service** → pick `cks-part3`, then
- Runtime: Python 3 · Instance: Free
- Build command: `pip install -r requirements.txt && python download_model.py`
- Start command: `python setup_db.py --if-empty && gunicorn -w 1 --threads 4 --timeout 120 -b 0.0.0.0:$PORT app:app`
- Environment: `DATABASE_URL` = Neon URL · `SECRET_KEY` = output of
  `openssl rand -hex 32` · `CKS_DEMO_FAILURES` = `0` · `PYTHON_VERSION` = `3.12.7`
- **Create Web Service**; first build ≈ 5 min; open the `https://….onrender.com` link.

Notes: the free plan sleeps after 15 idle minutes (first visit then takes ~50 s); every `git push`
redeploys; the demo accounts use `password123`, so keep the link private or change them.
