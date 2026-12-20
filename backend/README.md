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
| POST/PATCH | `/daily-questions`, `/daily-questions/{id}` | admin only (ids in `ADMIN_USER_IDS`) |
| GET | `/daily-questions`, `/daily-questions/today`, `/daily-questions/{id}` | drafts hidden from non-admins |
| POST | `/daily-questions/{id}/responses` | logged in, or anonymous with an `X-Participant-Token` header |
| GET/DELETE | `/daily-questions/{id}/responses/mine` | see or withdraw your own answer |
| GET | `/daily-questions/{id}/results` | live tallies; who may see them depends on the question's `results_visibility` |
| POST | `/daily-questions/{id}/publish-dataset` | admin; after close, releases anonymised answers to the Dataset Library |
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

## Daily question rules (decided in code, easy to change)

- Types: `single_choice`, `multi_choice`, `numeric`, `rating`. No free text yet (privacy and moderation).
- One answer per person per question. Changing an answer is off unless the question sets `allow_revision`.
- A question's text, options and bounds are locked once the first answer arrives.
- `results_visibility`: `after_answer` (default, reduces anchoring), `always`, or `after_close`.
- Answers store no user id. Each is keyed by an HMAC of the person's identity *per question* (needs `RESPONDENT_SECRET`;
  never change it after launch or people could answer twice). Anonymous answers use a browser token and are
  flagged `anonymous`; results can be filtered with `verified_only=true`.
- Results never show confidence intervals: they assume random sampling, which an open poll is not.
- Release to a dataset needs a closed question and at least `MIN_RESPONSES_FOR_RELEASE` answers (default 30).
  The CSV has no ids, times rounded to the hour, and shuffled rows.

## Known limitations / next steps

- Daily question: no rate limiting or bot protection yet, no community suggestions/voting, no moderation tools.

- Only tested against SQLite. Run the migration and the tests against a real Postgres before relying on it.
- Auth verifies Supabase's **HS256** shared secret (`SUPABASE_JWT_SECRET`). If your project uses asymmetric signing keys, switch `_decode` to JWKS.
- Production storage: set `STORAGE_BACKEND=supabase`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and create a **private** bucket named `datasets`. The secret key is server-only: put it in Render's environment settings, never in git or the frontend. Local disk is for development only.
- Uploads are parsed in-request. Fine at the 25 MB default limit; move to background jobs if you raise it.
- No rate limiting, malware scanning, or admin/moderation yet.
- Dataset variable descriptions can only be set at upload time.
