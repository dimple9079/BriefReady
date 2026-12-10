# BriefReady frontend

React 19 + TypeScript (strict) + Vite + Tailwind CSS v4 + GSAP + React Router + Axios. It talks only to the Phase 1 FastAPI backend, and every request and response type is generated from [`docs/openapi.json`](../docs/openapi.json).

## Run locally

```bash
# 1. Backend (from the repo root)
python -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt
cd backend && uvicorn app.main:app --port 8000      # SQLite by default, CORS allows localhost:5173

# 2. Frontend (new terminal)
cd frontend
cp .env.example .env.local                          # optional; defaults work for local dev
npm install
npm run dev                                         # http://localhost:5173
```

No login or AI key is needed. Instant analysis is anonymous, and the "guest workspace" uses the backend's passwordless `POST /api/v1/auth/demo`.

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend origin (no trailing slash). The only place the API URL is set (`src/config/env.ts`). |
| `VITE_ROUTER_MODE` | `browser` | `hash` for static hosts without an SPA fallback. |
| `VITE_TOKEN_STORAGE` | `local` | `memory` keeps the token only for the tab's lifetime (see DECISIONS D-019). |
| `VITE_BASE_PATH` | `/` | Public base path when served from a sub-folder. |

No secrets live in the frontend. In production, add the frontend origin to the backend's `CORS_ORIGINS`.

## Scripts

| Script | What it does |
|---|---|
| `npm run dev` | Vite dev server |
| `npm run build` | Type-check (`tsc -b`) and production build to `dist/` |
| `npm run typecheck` | Type-check only |
| `npm run lint` | oxlint |
| `npm test` | Vitest (unit, component and API-contract tests) |
| `npm run gen:api` | Regenerate `src/api/schema.gen.ts` from `docs/openapi.json` |

`src/test/contract.test.ts` checks every method and path called in `src/api/endpoints.ts` against `docs/openapi.json`, so the frontend cannot call a route the backend doesn't have.

## Structure

```
src/
  api/          schema.gen.ts (generated), types.ts, client.ts (axios + auth), endpoints.ts, errors.ts
  auth/         token store, AuthProvider, RequireAuth
  components/
    ui/         Button, Card, Field, Dialog, Notice, EmptyState, Segmented, Ticket, Decor
    layout/     SiteNav, SiteFooter, Layout
    analysis/   StatusBadge, CoverageMeter, MessageThread, FindingCard, FindingsBoard,
                QuestionsList, BriefDocument, ReviewDialogs, ConversationComposer, ModeBadge
  features/project/  Review, Brief, Questions & checklist, Conversation, Versions, Sharing,
                     Webhooks panels, plus ProjectSettingsDialog
  pages/        Landing, Instant (/analyze), HowItWorks, Auth, Projects, Project, Shared, NotFound
  lib/          labels, formatting, async hooks, GSAP helper
  styles/       index.css (design tokens in @theme)
```

## Design system

The colour, type, radius and shadow tokens live in `src/styles/index.css` under `@theme`, and components use semantic utilities (`bg-canvas`, `text-muted`, `bg-accent`, `shadow-offset`…), never raw hex values. Status colours are used only for Confirmed / Unclear / Missing / Conflict, and always come with an icon and a text label. Animations go through `useGsap`, which turns them off under `prefers-reduced-motion`.

## Where logic lives

The backend owns all analysis, verification, review rules, coverage and the brief. The frontend renders what it returns and sends user actions. It never computes findings, statuses or coverage itself.
