# BriefReady

**Turn client conversations into clear, evidence-backed project briefs.**

BriefReady helps freelancers and teams convert unstructured client messages into a structured project brief without treating assumptions as requirements. It identifies confirmed details, highlights uncertainty and missing information, detects conflicting statements, and turns unresolved points into questions that can be reviewed before work begins.

<p align="center">
  <a href="https://brief-ready-hn7d-7afzmkf8m-sirvidimple483-2444s-projects.vercel.app/"><strong>Open Live Application</strong></a>
  &nbsp;·&nbsp;
  <a href="https://briefready-u51x.onrender.com/health">API Health</a>
  &nbsp;·&nbsp;
  <a href="https://github.com/dimple9079/BriefReady">Source Code</a>
</p>

## The problem

Project requirements often arrive through long chats, emails, and follow-up messages. Important details can be vague, incomplete, or contradictory. Relying on memory or manually rewriting these conversations can lead to scope misunderstandings and avoidable rework.

BriefReady makes the requirements review process explicit: each finding is connected to its source, uncertain details remain unresolved, and the brief is built around information that has been reviewed.

## Core workflow

1. **Add a conversation** — paste client messages or use a sample conversation.
2. **Review extracted findings** — inspect requirements grouped as Confirmed, Unclear, Missing, or Conflict.
3. **Verify the evidence** — trace findings back to the original client wording.
4. **Resolve open questions** — review missing details and conflicting statements before treating them as agreed scope.
5. **Prepare the brief** — create and edit the project brief, review deliverables and checklist items, then copy or export the result.

The core analysis workflow is available without creating an account or configuring an AI provider. Rules-based analysis is the default.

## Key capabilities

- Evidence-linked requirement findings with source quotations.
- Four review states: **Confirmed**, **Unclear**, **Missing**, and **Conflict**.
- Prioritised questions for incomplete or contradictory requirements.
- Review decisions that can be accepted, edited, rejected, or added by the user.
- Confirmed-information brief and deliverables checklist.
- English and Hinglish conversation support.
- Rules-based analysis with an optional, opt-in LLM-assisted mode and rules fallback.
- Anonymous instant analysis, project workspaces, and review workflows.
- Copy and PDF export, including Unicode text support.
- Light and dark themes, responsive layouts, and browser-side data controls for the instant workflow.

## Technology

| Layer | Technologies |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, React Router, Axios, GSAP |
| Backend | Python, FastAPI, Pydantic |
| Data layer | SQLAlchemy (async), Alembic |
| Database | SQLite for local development; PostgreSQL in production |
| API documentation | OpenAPI, Swagger UI |
| Testing | Pytest, Vitest, oxlint, browser-based end-to-end checks |
| Deployment | Vercel (frontend), Render (API), Neon (PostgreSQL) |

## Architecture

The frontend is responsible for the user interface and review interactions. The FastAPI backend owns conversation analysis, requirement verification, review rules, coverage calculations, and brief generation. The frontend consumes the backend API contract generated from the project's OpenAPI specification.

In the default rules-only mode, analysis is deterministic and does not require an external AI API key. An optional OpenAI-compatible provider can be configured on the server; LLM-assisted analysis is opt-in, and proposed findings must pass the verification rules before they can be used.

## Live deployment

| Component | URL |
|---|---|
| Web application | [Open BriefReady](https://brief-ready-hn7d-7afzmkf8m-sirvidimple483-2444s-projects.vercel.app/) |
| Backend health | [Check API status](https://briefready-u51x.onrender.com/health) |
| API documentation | [Swagger UI](https://briefready-u51x.onrender.com/docs) |

The hosted backend uses PostgreSQL. The free hosting tier may take a short time to wake up after a period of inactivity.

## Run locally

### Prerequisites

- Python 3.12 or later
- Node.js and npm
- Git

### 1. Clone the repository

```bash
git clone https://github.com/dimple9079/BriefReady.git
cd BriefReady
```

### 2. Start the backend

**Windows (Command Prompt)**

```bat
cd backend
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

**macOS / Linux**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

The local backend uses SQLite by default. Once it starts, open [http://localhost:8000/docs](http://localhost:8000/docs) to explore the API.

### 3. Start the frontend

Open a **second terminal** from the repository root.

```bash
cd frontend
npm ci
npm run dev
```

Open [http://localhost:5173](http://localhost:5173).

For local development, the frontend uses `http://localhost:8000` as its default API origin. See [frontend/README.md](frontend/README.md) for environment configuration.

## Configuration

The core workflow does not require an API key. To enable optional LLM-assisted analysis, configure these variables on the backend server:

```env
LLM_API_KEY=your_provider_api_key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=your_model_name
```

Leave these variables unset to use rules-only analysis. Never place provider secrets in frontend environment variables or commit them to the repository.

For production deployment, the backend also requires a PostgreSQL `DATABASE_URL`, a strong `JWT_SECRET`, and the deployed frontend origin in `CORS_ORIGINS`. Refer to [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md) for complete configuration and deployment details.

## Verification

The Phase 3 completion work included:

- **Backend:** 100 automated tests passed; Ruff checks clean.
- **Frontend:** 72 Vitest tests passed; TypeScript checks passed; oxlint reported no errors.
- **Browser workflow:** 35 end-to-end checks passed across anonymous and signed-in journeys, exports, access control, and responsive layouts.
- **Database:** migrations applied to a fresh database; Alembic reported no pending model changes.

These results describe the recorded Phase 3 validation run. The optional live LLM provider path was not part of that validation; rules-only mode is the tested default.

## Project documentation

- [Backend setup, tests, migrations, and deployment](backend/README.md)
- [Frontend setup, scripts, environment variables, and browser checks](frontend/README.md)
- [Master Technical Specification](docs/MASTER_TECHNICAL_SPEC.md)
- [API Contract](docs/API_CONTRACT.md)
- [OpenAPI Specification](docs/openapi.json)
- [Feature Map — 27 features across 8 stages](docs/FEATURE_MAP.md)
- [Architecture and Technical Decisions](docs/DECISIONS.md)

## Development history

| Phase | Scope | Status |
|---|---|---|
| Phase 1 | Backend, processing engine, database, API, and technical documentation | Merged — PR [#1](https://github.com/dimple9079/BriefReady/pull/1) |
| Phase 2 | Frontend implementation and backend integration | Merged — PR [#2](https://github.com/dimple9079/BriefReady/pull/2) |
| Phase 3 | Reliability fixes, performance optimisation, feature completion, and end-to-end validation | Merged — PR [#3](https://github.com/dimple9079/BriefReady/pull/3) |

---

BriefReady is a project workflow tool designed to make client requirements easier to verify, discuss, and hand over before implementation begins.
