# Library of Statistics: backend

FastAPI modular monolith. Phase 1-2 of the roadmap: auth, dataset library (upload, versioning,
preview, download, search) and the first statistical workspace endpoints.

## Run it

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # set SUPABASE_JWT_SECRET (and DATABASE_URL for Postgres)
alembic upgrade head            # creates tables
uvicorn app.main:app --reload   # docs at http://localhost:8000/docs
pytest                          # 30 tests
```

## Endpoints

| Method | Path | Notes |
|---|---|---|
| POST | `/datasets` | multipart: `file`, `title`, `license` required; auth required |
| GET | `/datasets` | `q`, `subject`, `dataset_type`, `license`, `min/max_rows`, `min/max_columns`, `mine`, `sort`, `limit`, `offset` |
| GET/PATCH | `/datasets/{id}` | PATCH = metadata only, owner only |
| POST/GET | `/datasets/{id}/versions` | new upload needs a `change_note`; identical file is rejected |
| GET | `/datasets/{id}/versions/{n}` , `/preview`, `/download` | |
| POST | `/analytics/{describe,missing,frequency,histogram,correlation}` | `version` omitted = latest; `save: true` persists (login) |
| GET | `/analytics/saved`, `/analytics/saved/{id}` | private to the author |
| GET | `/health` | |

Every analysis response is a *reproducibility record*: dataset id, exact version, file SHA-256,
parameters, library versions, and the result.

## Design decisions worth knowing

- **Versions are immutable.** Each upload is a new row and a new file; the SHA-256 of the original bytes is stored.
- **404, not 403,** for anything you may not see, so restricted datasets don't reveal they exist.
- **Statistics are pure functions** (`app/statistics/services.py`): DataFrame in, JSON-safe dict out. NaN/inf become `null`.
- **Correlation** uses pairwise-complete data, reports `n` per pair, and returns `null` for undefined coefficients.
  p-values are unadjusted; the response says so.
- **Storage and auth sit behind small seams** (`core/storage.py`, `core/auth.py`).

## Known limitations / next steps

- Only tested against SQLite. Run the migration and the tests against a real Postgres before relying on it.
- Auth verifies Supabase's **HS256** shared secret (`SUPABASE_JWT_SECRET`). If your project uses asymmetric signing keys, switch `_decode` to JWKS.
- Production storage: set `STORAGE_BACKEND=supabase`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and create a **private** bucket named `datasets`. The secret key is server-only: put it in Render's environment settings, never in git or the frontend. Local disk is for development only.
- Uploads are parsed in-request. Fine at the 25 MB default limit; move to background jobs if you raise it.
- No rate limiting, malware scanning, or admin/moderation yet.
- Dataset variable descriptions can only be set at upload time.
