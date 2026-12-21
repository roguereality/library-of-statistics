# Library of Statistics: frontend

Next.js (App Router) + TypeScript + Tailwind CSS v4. Talks to the FastAPI backend; sign-in goes through Supabase Auth.

## Run it

```bash
cd frontend
cp .env.example .env.local     # then fill it in (see below)
npm install
npm run dev                    # http://localhost:3000
```

`.env.local`:

| Variable | Meaning |
|---|---|
| `NEXT_PUBLIC_API_URL` | Where the backend runs, e.g. `http://localhost:8000` |
| `NEXT_PUBLIC_SUPABASE_URL` | Your Supabase project URL |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | The *publishable* key (`sb_publishable_...`). Safe to expose. Never put a secret key here. |

Without the Supabase values the site still runs for browsing; sign-in and uploads show a clear notice instead.
The backend's `CORS_ORIGINS` must include the address the site is served from.

## See it with demo data

In another terminal, from `backend/`:

```bash
alembic upgrade head
RESPONDENT_SECRET=dev-secret-dev-secret python -m scripts.seed_demo
RESPONDENT_SECRET=dev-secret-dev-secret uvicorn app.main:app --reload
```

The seed script creates six clearly-labelled simulated datasets and four questions. Local development only.

## Where things live

- `src/app/globals.css`: the whole theme (colors, radii, fonts, shadows, file animations). Restyle here first.
- `src/components/FileObject.tsx`: the colorful CSV sheets. `stack` = number of versions; wrap in a `group/file` parent to get the hover animation.
- `src/components/ui/`: buttons, chips, form fields, notices.
- `src/components/charts/`: hand-built SVG charts (histogram, bars, rating columns, correlation heatmap).
- `src/components/question/QuestionWidget.tsx`: answering and live results.
- `src/lib/api.ts`: typed client for the backend.

## Not built yet

Dark mode, saved-analyses page, "my datasets" page, uploading a new version from the site, and the admin screens for creating daily questions (use the API for now).
