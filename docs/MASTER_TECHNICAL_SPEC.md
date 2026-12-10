# BriefReady: Master Technical Specification

Status: **DRAFT for owner approval** (written in Phase 1 because no approved specification existed; see [DECISIONS D-001](DECISIONS.md#d-001-no-pre-existing-specification-contract-or-fixtures)). Once approved, this document outranks the API contract and the code.

## 1. Product

BriefReady turns messy client conversations into a verified project brief. Inputs can be single messages, numbered lists or WhatsApp exports, in English or romanized Hinglish. Every confirmed statement in the brief is tied to an exact quote from the client. Anything vague, missing or contradictory is held back and turned into prioritised questions for the client.

Users are freelancers and small agencies (web, app, design, marketing) who scope work from chat. Two usage modes exist:

- **Anonymous:** the Instant Demo and core analysis run statelessly, with no account and no storage.
- **Workspace:** accounts with persistent projects, review, versions, collaboration, sharing, exports and webhooks.

## 2. Non-negotiable trust rules

1. The original client text is preserved exactly. Offsets satisfy `raw_text[raw_start:raw_end] == message.text` and `message.text[start:end] == evidence.quote`.
2. No invented requirements. Every non-missing finding has at least one verbatim evidence span.
3. A vague term (such as "modern", "simple", "fast" or "like Myntra") is never a confirmed specification.
4. A missing decision has no quote and never appears as a client statement.
5. A conflict requires incompatible evidence on the same slot. Restatements ("Rs 25,000" and "25k") and overlapping ranges are not conflicts. Neither are hedged statements.
6. LLM output is a proposal only. It passes the same verification as rules output and can never confirm anything on its own.
7. The brief is confirmed-only: the V6 gate admits confirmed, unrejected findings that pass V1–V5, or the chosen side of a resolved conflict.
8. Tone (formal or short) changes wording only, never the meaning, referenced findings or priority.
9. The analysis mode is always reported truthfully (`rules_only`, `llm_enhanced`, `rules_fallback`).
10. In rules-only mode no conversation content leaves the server.

## 3. Architecture

```
FastAPI (app/main.py)
 ├─ core/        config (env), errors (uniform envelope), security (PBKDF2, JWT, HMAC), middleware (request ID, body limit, headers)
 ├─ api/routes/  thin HTTP layer: core, auth, projects, review, workspace_extras (versions, members, shares, webhooks)
 ├─ schemas/     Pydantic v2 contracts (enums, analysis, brief, workspace)
 ├─ services/    use-cases: analysis, auth, project, review, carryover, version, collaboration, export, webhook
 ├─ engines/     pure, deterministic processing (no I/O): parser, evidence, extractor, ambiguity, conflicts,
 │               verification, questions, coverage, brief, review_rules, lexicon (+ lexicons/*.json), llm/
 ├─ repositories/ query helpers over SQLAlchemy models
 ├─ models/      SQLAlchemy 2.0 ORM entities
 └─ db/          async engine and session (SQLite locally, PostgreSQL in production); Alembic migrations in /backend/alembic
```

- **One process, no queues.** Webhooks are delivered from FastAPI background tasks, each with its own DB session. No Redis, broker or vector store is used.
- **Engines are pure.** They take Pydantic models and return Pydantic models, so the stateless core and the workspace share exactly the same logic.
- **Lexicons are data.** Triggers, aliases, hedges, negations, vague terms and project-type slots live in JSON and are validated at startup.

## 4. Processing pipeline (8 stages)

| Stage | Behaviour |
|---|---|
| S1 Input | `ConversationInput` takes exactly one of `raw_text` or `messages[]`. Limits are 200 messages, 5,000 characters per message and 50,000 in total. `project_type`, `language` (`auto` / `en` / `hinglish`) and `tone` provide context. |
| S2 Processing | Format detection (WhatsApp iOS/Android, numbered, speaker lines, paragraphs, single). Each message gets a stable ID (`m1…` or client-supplied), an index, sender, timestamp, offsets into the raw text and a per-message language. Text is only trimmed of surrounding whitespace. |
| S3 Extraction | Lexicon-driven matching per clause: deliverables, features, constraints (budget, platform, technical), dates (absolute = confirmed, relative such as "by Diwali" = unclear), responsibilities (client or developer), and project-specific items. Polarity covers negations in English and Hinglish ("no login", "nahi chahiye"); hedges ("maybe", "shayad", "not sure") produce `unclear`. Optional LLM candidates are merged after verbatim-quote checks. |
| S4 Ambiguity | Vague terms become `vague_term` / `unclear`. Missing decisions per project type and per deliverable (for example an online store needs payment, catalogue size and shipping) become `missing_decision` / `missing` with no evidence. Conflicts are found by comparing normalised slot values (money in INR, dates, platform sets, include vs exclude). Members of a conflict become `conflict`, and the latest "actually…" statement is offered as a suggestion only. |
| S5 Verification | V1 source span, V2 semantic support, V3 status rules, V4 unsupported inference, V5 conflict integrity. Failing candidates are downgraded or discarded, and every adjustment is logged in `verification.adjustments`. |
| S6 Review | Review states are `pending`, `accepted`, `edited`, `rejected` and `added_by_user`. Actions are accept, edit, relabel, reject, reset, add, resolve conflict, answer or dismiss a question, and tick or add checklist items. The Resolution Coverage Meter tracks open items. Re-analysis carries review work over by content match. |
| S7 Brief (V6) | Overview, confirmed requirements (deliverables, features, constraints, dates, responsibilities) with quotes, deliverables checklist, Not Stated, unresolved decisions, exclusions, unconfirmed items with reasons, prioritised questions in the chosen tone, coverage, and a gate report (`ready_to_send` plus blockers). |
| S8 Delivery | Markdown and PDF export, versions with compare, members (owner / editor / viewer), read-only share links, and signed webhooks. |

### Severity and priority

- `high` blocks scoping, pricing or the schedule (budget, deadline, deliverables, conflicts). It maps to **P1**: ask before quoting.
- `medium` changes design or implementation effort. It maps to **P2**: ask before the build starts.
- `low` is a detail that can be settled later. It maps to **P3**: can be deferred.

Questions are ordered P1 → P3, then by message order.

## 5. Data model (persistent workspace)

| Table | Purpose |
|---|---|
| `users` | email (unique, case-insensitive), PBKDF2 hash, display name, `is_demo`, `is_active` |
| `projects` | owner, name, description, type, language, tone, `current_analysis_id` |
| `project_members` | (project, user) → role (`owner` / `editor` / `viewer`); the creator is stored as the single `owner` and also recorded in `projects.owner_id` |
| `project_messages` | ordered stored conversation (message ID, sender, timestamp, text, offsets) |
| `analyses` | one row per analysis run: mode and full engine payload (messages, evidence, report) |
| `findings` | finding JSON document plus indexed type, status and review_state, keyed by (analysis, `F#`) |
| `questions` | question JSON document keyed by (analysis, `Q#`) |
| `checklist_items` | label, linked finding, `done`, `added_by_user`, position |
| `project_versions` | numbered snapshots (findings, questions, messages, coverage) for history and compare |
| `share_links` | SHA-256 token hash, prefix, expiry, revoked, access count |
| `webhooks`, `webhook_deliveries` | URL, events, secret, active; delivery attempts, status and error |

All IDs are UUID hex strings. Timestamps are timezone-aware UTC. Deletes cascade from projects. Migrations are managed by Alembic (`0001` initial schema) and tested on SQLite and PostgreSQL.

## 6. LLM integration (optional)

- Configured only by `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL`, for any OpenAI-compatible `/chat/completions` endpoint. JSON mode and temperature 0 are used, and the timeout and retries are configurable.
- The prompt demands verbatim quotes. Responses are validated item by item, so malformed items are dropped and a malformed whole response triggers fallback.
- Failure handling covers a missing key, an invalid key (401/403), timeout, rate limit (429), malformed output and outage (5xx or network). In every case the result is `rules_fallback` with the matching `fallback_reason`. The core and judge workflow never needs a paid key.

## 7. Security

- Authentication is a JWT bearer (HS256). Production refuses to start without `JWT_SECRET`.
- Authorisation checks project role on every workspace route. Projects the user cannot see return 404.
- Inputs are validated by strict Pydantic models (unknown fields rejected), with size limits and a 2 MiB body cap.
- Secrets are shown once: share-link tokens are hashed, and webhook secrets are shown only at creation.
- Outbound webhooks are protected against SSRF (private, loopback, link-local and metadata IPs are blocked at registration and at send time), do not follow redirects, and are HMAC-signed.
- Response headers are `nosniff`, `DENY` framing, `no-referrer` and `no-store`. CORS uses an allow-list.
- Rate limiting is deferred to the hosting edge or Phase 3 (D-010).

## 8. Deployment

- `backend/Dockerfile` (Python 3.12-slim, non-root) runs `alembic upgrade head`, then uvicorn on `$PORT`. It suits Render, Railway, Fly.io or Koyeb free tiers, with free PostgreSQL from Neon, Supabase or Render.
- `postgres://` URLs are normalised to `postgresql+asyncpg://`.
- `/health` reports DB status and LLM configuration for platform health checks.

## 9. Phase boundaries

- **Phase 1 (this):** backend, documentation and tests.
- **Phase 2:** the frontend consumes `docs/API_CONTRACT.md` and `docs/openapi.json` unchanged. New needs go through DECISIONS.md and contract updates, never ad-hoc endpoints.
- **Phase 3:** integration, end-to-end tests, deployment and hardening (rate limiting, monitoring).
