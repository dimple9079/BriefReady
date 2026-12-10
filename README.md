# BriefReady

BriefReady turns messy client chats into a verified project brief. Every confirmed requirement is backed by an exact client quote. Vague, missing and conflicting details become prioritised questions instead of guesses.

| Phase | Scope | Status |
|---|---|---|
| 1 | Backend, processing engine, database, API and docs (`/backend`, `/docs`) | Merged (PR #1) |
| 2 | Frontend (`/frontend`), integrated with the Phase 1 API | Merged (PR #2) |
| 3 | Final optimisation, completion, end-to-end testing and deployment readiness | In review |

Start here:

- [Backend README](backend/README.md): run, test and deploy
- [Frontend README](frontend/README.md): run, env vars, structure
- [Master Technical Specification](docs/MASTER_TECHNICAL_SPEC.md)
- [API Contract](docs/API_CONTRACT.md) and [OpenAPI](docs/openapi.json)
- [Feature Map (27 features × 8 stages)](docs/FEATURE_MAP.md)
- [Decisions](docs/DECISIONS.md)

## Quick start (backend and frontend)

```bash
python -m venv .venv && . .venv/bin/activate && pip install -r backend/requirements.txt
(cd backend && uvicorn app.main:app --port 8000) &
cd frontend && npm install && npm run dev   # open http://localhost:5173
```

The core workflow needs no account and no AI key. Analysis is rules-only unless the server sets `LLM_API_KEY`, and even then the user has to opt in for each analysis.
