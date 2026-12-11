# BriefReady Backend

FastAPI service that turns client conversations (WhatsApp, numbered or plain messages, in English or Hinglish) into an evidence-verified project brief. It is rules-first and deterministic, with an optional OpenAI-compatible LLM and an automatic rules fallback.

- Specification: [`../docs/MASTER_TECHNICAL_SPEC.md`](../docs/MASTER_TECHNICAL_SPEC.md)
- API contract: [`../docs/API_CONTRACT.md`](../docs/API_CONTRACT.md) and [`../docs/openapi.json`](../docs/openapi.json)
- Decisions: [`../docs/DECISIONS.md`](../docs/DECISIONS.md)
- Feature map: [`../docs/FEATURE_MAP.md`](../docs/FEATURE_MAP.md)

## Quick start (SQLite, no API key)

```bash
cd backend
python -m venv .venv && . .venv/bin/activate      # Python 3.12+
pip install -r requirements-dev.txt
cp .env.example .env                               # optional; defaults work locally
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs. Tables are created automatically in development (`DB_AUTO_CREATE=true`).

```bash
curl -s localhost:8000/api/v1/samples | head
curl -s -X POST localhost:8000/api/v1/analyze -H 'content-type: application/json' \
  -d '{"conversation":{"raw_text":"Need a website, budget 30k. Login nahi chahiye. Maybe a blog."},"project_type":"website"}'
```

## Tests

```bash
pytest                                   # SQLite, about 6 s
TEST_DATABASE_URL=postgresql://user:pass@localhost/briefready_test pytest   # same suite against PostgreSQL
ruff check .
```

`tests/test_contract.py` fails if `docs/openapi.json` or `docs/API_CONTRACT.md` drift from the code. After changing a route or schema, regenerate the OpenAPI file:

```bash
python scripts/export_openapi.py
```

## Database and migrations

```bash
alembic upgrade head                                  # uses DATABASE_URL
alembic revision --autogenerate -m "describe change"  # after model changes; review the file
```

SQLite is used locally and PostgreSQL in production (`postgres://` URLs are converted to `postgresql+asyncpg://`). In production, set `DB_AUTO_CREATE=false` and rely on migrations; the Docker image runs them on start.

## Optional LLM

Set all three variables to enable the LLM:

```
LLM_API_KEY=...
LLM_BASE_URL=https://api.openai.com/v1      # any OpenAI-compatible endpoint
LLM_MODEL=...
```

When they are not set, analysis runs `rules_only` and no conversation content leaves the server. If the key is missing or invalid, or the provider times out, rate-limits or returns malformed output, the response reports `analysis_mode: "rules_fallback"` with a `llm.fallback_reason`. LLM proposals must quote the conversation verbatim and pass V1–V5; they never confirm anything automatically. Clients can force rules-only per request with `"use_llm": false`.

## Deploy (free or low-cost)

```bash
docker build -t briefready-api backend
docker run -p 8000:8000 -e ENVIRONMENT=production -e JWT_SECRET=... -e DATABASE_URL=postgresql://... -e DB_AUTO_CREATE=false briefready-api
```

The image works on Render, Railway, Fly.io or Koyeb, with PostgreSQL from Neon, Supabase or Render. Required in production: `JWT_SECRET`, `DATABASE_URL` and `CORS_ORIGINS` (the frontend origin). The health check is at `GET /health`.

| Variable | Production value |
|---|---|
| `ENVIRONMENT` | `production` (startup fails without `JWT_SECRET`) |
| `JWT_SECRET` | long random string, e.g. `python -c "import secrets;print(secrets.token_urlsafe(48))"` |
| `DATABASE_URL` | PostgreSQL URL (`postgres://` and `postgresql://` are converted to asyncpg) |
| `DB_AUTO_CREATE` | `false`: the container runs `alembic upgrade head` before starting |
| `CORS_ORIGINS` | the deployed frontend origin, e.g. `https://briefready.example.com` (comma-separated, no trailing slash) |
| `WEB_CONCURRENCY` | worker processes, default `1`. Analysis and PDF export are CPU-bound, so with PostgreSQL use 2-4 if the host has the cores. Keep `1` on SQLite. |
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | optional. Leave empty for rules-only. |

The app keeps no per-process state (sessions are JWTs and everything else is in the database), so several workers or instances can run behind one load balancer.

## Layout

```
app/
  main.py            app factory: middleware, CORS, routers, lifespan
  core/              config, errors (uniform envelope), security, middleware
  api/               deps (DB session, current user) and thin route modules
  schemas/           Pydantic contracts (enums, analysis, brief, workspace)
  services/          use cases (analysis, auth, projects, review, carryover, versions, collaboration, export, webhooks)
  engines/           pure deterministic processing and lexicons/*.json; llm/ adapters
  repositories/      query helpers
  models/            SQLAlchemy 2.0 entities
  db/                async engine and session
  fixtures/          sample conversations (Instant Demo)
  assets/fonts/      DejaVu fonts for Unicode PDF export
alembic/             migrations
scripts/             export_openapi.py
tests/               engine, API, LLM, webhook and contract tests
```
