# BriefReady — Engineering Decisions Log

Status: **DRAFT for owner approval** (Phase 1). Every entry records a decision taken because no approved artefact covered it, or because two sources of truth disagreed. Phase 2 and Phase 3 should add entries here rather than silently change behaviour.

## D-001 No pre-existing specification, contract or fixtures

The Phase 1 prompt sets this order of authority: Master Technical Specification, then API contract, then existing architecture and fixtures, then the prompt. The repository `dimple9079/BriefReady` was created empty at the owner's request, so none of those documents existed.

- Phase 1 therefore wrote `docs/MASTER_TECHNICAL_SPEC.md`, `docs/API_CONTRACT.md` and `docs/openapi.json` from the prompt. All three are drafts until the owner approves them.
- The sample fixtures in `backend/app/fixtures/samples.json` were written for Phase 1. Once approved, treat them as fixtures: add new ones, but do not rewrite the existing ones.

## D-002 The Phase 1 prompt was truncated

The prompt ends mid-sentence in the API consistency section ("For every route … Validate inputs"). Every route already has typed request and response schemas, input validation, the uniform error envelope and documented status codes. Any further requirements in the missing part still need to be supplied and checked.

## D-003 The 27 features were derived, not supplied

The prompt requires "all 27 approved features" without listing them. The list in `docs/FEATURE_MAP.md` was derived from the 8-stage workflow and the workspace capabilities named in the prompt. If the approved list differs, amend `FEATURE_MAP.md` and record the change here.

## D-004 Finding taxonomy

- The approved types are deliverable, feature, constraint, date, responsibility, vague_term, missing_decision and conflict. "Technical" and "project-specific" requirements have no type of their own: they are `constraint` or `feature` with `category` set to `technical` or `project_specific`. This keeps the approved enum unchanged.
- Explicit exclusions ("login nahi chahiye", "no payment gateway") are findings with `polarity: exclude`. They are not a separate type or status. A confirmed exclusion goes into the brief's Exclusions section, never into Confirmed Requirements.
- Severity is `high | medium | low`, priority is `P1 | P2 | P3`, and severity maps to priority one-to-one by default (`SEVERITY_TO_PRIORITY`). A reviewer may change a question's priority.

## D-005 Review model

- The review states are exactly `pending | accepted | edited | rejected | added_by_user`. There is no generic `resolved` boolean.
- The API actions are `accept | edit | reject | relabel | reset`. There is no `relabelled` state: a `relabel` action produces `review_state: edited`, and the finding's `original` block keeps the extracted type, status, title and statement, so the change can be audited and reset.
- Neither a reviewer nor the LLM can confirm a vague term, a missing decision or a conflict. To confirm the underlying content, the reviewer must change the type at the same time (for example vague_term to constraint).
- Conflicts cannot be created by hand or relabelled into existence, because a conflict requires real incompatible evidence. They are settled with `POST /conflicts/{id}/resolve` or rejected.
- When a conflict is resolved by choosing evidence, the member finding backed by that evidence becomes `confirmed`. The other member stays `conflict` and V5 keeps it out of the brief. Rejecting the conflict returns all its members to `confirmed`.
- Re-analysing a project carries review work over (`preserve_review`, default true). Findings are matched on content (original type, original title, verbatim evidence), never on positional IDs. If the client wording behind a reviewed finding disappears, that review is dropped.

## D-006 Resolution Coverage Meter

Open items are findings whose extracted status is `unclear`, `missing` or `conflict`. An item counts as resolved when any of these is true:

- it was rejected, meaning not applicable;
- it was edited or relabelled to confirmed;
- its conflict has a recorded resolution;
- a linked question was answered.

Accepting an unclear item as-is does not resolve it, because acceptance only confirms the ambiguity is real. `review_percent` is reported separately.

## D-007 Verification stages V1–V6

V1 to V6 are stage names only. Evidence IDs are `E1…`, finding IDs `F1…`, message IDs `m1…` and question IDs `Q1…`, so the namespaces never collide.

| Stage | Check |
|---|---|
| V1 | Source span: the quote equals `message.text[start:end]` and the message exists |
| V2 | Semantic support: the quote contains a trigger or alias for the finding |
| V3 | Status: hedges and vague wording are never confirmed; a conflict needs at least two spans |
| V4 | Unsupported inference: numbers and dates in the title or statement must appear in the evidence, unless reviewer-authored |
| V5 | Conflict: the values are genuinely incompatible, and members of unresolved conflicts are not presented as confirmed |
| V6 | Final brief gate: only confirmed findings that pass V1–V5 and are not rejected enter confirmed sections |

`POST /briefs/generate` re-runs V1–V5 on the client-supplied snapshot, so a tampered quote, message or title is caught. The brief records these cases as `gate.integrity_failures`.

## D-008 LLM handling

- The provider is any OpenAI-compatible chat-completions API (`LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`), and nothing is hardcoded. The LLM is enabled only when all three are set and the request has `use_llm: true`.
- The LLM only proposes candidates. Candidates whose quotes are not verbatim are dropped before verification and counted in `llm.rejected`. LLM conflicts that the slot comparator cannot verify are downgraded to `unclear`. LLM missing decisions carry no quote.
- Every failure falls back to rules output with `analysis_mode: rules_fallback` and a `fallback_reason` of `missing_api_key | invalid_api_key | timeout | rate_limited | malformed_response | provider_error`. With `rules_only`, no content leaves the server. Rules output is never labelled `llm_enhanced`.

## D-009 Persistence shape

Findings and questions are stored as validated JSON documents (`data` column), with the queryable fields (type, status, review_state) in their own indexed columns. The approved finding schema can therefore evolve without a migration per field, and the API and the database cannot drift apart. The analysis payload (messages, evidence and the engine report) is stored unchanged for audit purposes.

## D-010 Security choices

- Passwords use PBKDF2-HMAC-SHA256 with 310,000 iterations from the standard library, chosen over bcrypt to avoid a native dependency on free hosts. The format is versioned (`pbkdf2_sha256$iter$salt$hash`) so the scheme can be upgraded later.
- Authentication uses JWT bearer tokens (HS256). `JWT_SECRET` is mandatory in production, and the app refuses to start without it.
- Share-link tokens and webhook secrets are shown once. Share tokens are stored as SHA-256 hashes only.
- Webhooks are signed with HMAC-SHA256 (`X-BriefReady-Signature: sha256=…`). Private, loopback, link-local and metadata IPs are rejected at registration and again at send time. Redirects are not followed.
- The request body limit is 2 MiB (413 with the uniform envelope). Security headers are set on every response, and CORS uses an explicit allow-list.
- Not in Phase 1: rate limiting. The prompt forbids Redis and similar infrastructure, so rate limiting should come from the hosting platform's edge proxy or be added in Phase 3.

## D-011 PDF export

PDFs are generated in-process with `fpdf2`, using the bundled DejaVu Sans fonts (licence in `app/assets/fonts/LICENSE-DejaVu.txt`) so that Hinglish and Unicode punctuation render. No headless browser or system packages are needed, which keeps the backend hostable on free tiers.

## D-012 Questions are English

Questions are generated in English in both tones, even when the conversation is Hinglish, and the quoted client wording is preserved verbatim. Tone changes only the phrasing, never the referenced findings, priority or meaning; `tests/test_engine_verification.py::test_questions_both_tones_same_meaning` covers this.

## D-013 Repository visibility

The repository was created private, following the default policy for new repositories. The owner can make it public at any time in GitHub settings.

## D-014 `AnalysisSnapshot` accepts a full `AnalyzeResponse`

`POST /briefs/generate` and `/exports/*` take `{"analysis": <snapshot>}`. The frontend can send back the exact `AnalyzeResponse` it received: response-only fields (llm, verification, coverage, warnings…) are ignored and recomputed. Nested items stay strictly validated (`extra=forbid`).

## D-015 Python version

The code is tested on Python 3.12 (the Docker image) and 3.14 (development). `greenlet` is pinned explicitly because SQLAlchemy's asyncio extension needs it and some platforms do not install it transitively.

## D-016 Phase 2 inputs

The Phase 2 prompt arrived cut off mid-sentence (it ends at "Use") inside the design section, and only one of the two referenced screenshots was attached (the cream hero with tilted ticket cards). The charcoal section style was built from the written description ("charcoal full-width sections, cream cards on dark"). Anything specified after the cut-off was not implemented and should be supplied for Phase 3.

## D-017 Review needs a project, so Instant mode is read-only

Review actions (accept, edit, reject, add, resolve) exist only as project routes (`/projects/{id}/findings…`). The stateless `/analyze` has no review endpoint. Instant analysis therefore shows findings, questions and the brief read-only. Its "Review in workspace" button signs in a passwordless guest (`POST /auth/demo`), creates a project with the same conversation (`POST /projects`) and analyses it (`POST /projects/{id}/analyze`). No review rules are re-implemented on the client.

## D-018 Generated API types

`frontend/src/api/schema.gen.ts` is generated from `docs/openapi.json` with `openapi-typescript@7` (`npm run gen:api`, run through npx because its TypeScript peer range excludes TS 7). `src/test/contract.test.ts` fails if `endpoints.ts` calls a method/path that isn't in the spec. Fields with server defaults appear as required in the generated request types, and the frontend sends them explicitly.

## D-019 Token storage

The bearer token is kept in `localStorage` by default, so sessions survive reloads. This exposes it to any XSS on the origin. The app renders no user HTML (React escapes everything) and has no third-party scripts. `VITE_TOKEN_STORAGE=memory` keeps the token in memory only. An httpOnly-cookie session would need backend changes and is deferred to Phase 3. A 401 clears the stored session.

## D-020 Shared view has no evidence list (backend gap)

`GET /api/v1/shared/{token}` returns the project, conversation, findings, questions and brief, but not the `evidence` array. The brief itself contains quotes (shown normally), but the shared "Findings & conversation" tab cannot link findings to highlighted quotes. The UI says that evidence is unavailable in shared links instead of rebuilding it on the client. Fix: add `evidence` to `SharedProjectOut` in Phase 3.

## D-021 Frontend dependencies

The runtime dependencies are react, react-dom, react-router-dom, axios and gsap (all requested), plus lucide-react (icons, tree-shaken) and @fontsource packages (self-hosted Space Grotesk, Inter and Instrument Serif, so there are no external font requests). There is no UI kit, state library or extra animation package.

## D-022 Guest workspaces

A guest session is a backend demo user and lasts as long as its token (180 minutes). Guest projects belong to that throwaway user and cannot be moved to a registered account, because there is no merge endpoint. The UI says this before you start. The backend also seeds each demo user with an analysed sample project, which the guest entry point opens directly.

## D-023 Export filenames

The export endpoints only accept `filename` values matching `^[A-Za-z0-9 _\-.]+$`. The frontend sanitises the project name (`safeFilename`) and falls back to `briefready-brief`, instead of sending names with punctuation that the API rejects.

## D-024 Route code-splitting and batched project list

Measured first (`frontend/e2e/perf.mjs`, timed API calls). Every page except the landing page is loaded with `React.lazy`, and the Instant page is prefetched when the browser is idle. Landing JavaScript went from 617 KB to about 520 KB raw (gzip 204 → 180 KB); the rest of the entry chunk is react-dom, react-router, gsap (landing hero) and axios. `GET /projects` used several queries per project; it now batches message counts, latest versions and stored findings/questions for all listed projects (31 projects × 50 messages: 217 → 24 ms). Coverage in the list is computed from the same stored data as `/coverage`, and a test keeps them equal. Mutating buttons ignore repeat clicks while a request is in flight.

## D-025 CPU-bound work off the event loop

Analysis stages, brief rendering and PDF/Markdown exports run in `asyncio.to_thread`, so one large analysis or PDF no longer stalls other requests (`/health` worst case under 8 parallel 200-message analyses and 4 PDFs: 2.1 s → 0.5–1.0 s). The app is stateless; scale with `WEB_CONCURRENCY` workers (Docker default 1). No queue, cache or extra service was added because measurements did not need one.

## D-026 Advance payment, GST/invoice and revisions slots

India-specific missing-decision checks were limited to UPI, COD and rupee formats. `advance_payment` (medium) and `gst_invoice` (low) slots were added, and `revisions` now applies to every project type. They only produce missing-information items and client questions (formal and short). BriefReady still does no invoicing, payments or contracts. "Advance booking" does not count as an advance payment. New slots lower coverage scores slightly for conversations that never mention payment terms.

## D-027 Instant autosave and Clear data

The Instant page stores the draft conversation and last result in `localStorage` (`briefready.instant.v1`), debounced, so nothing is sent to or stored on the server. "Clear data" wipes the draft, result and storage after confirmation. Project data is already saved server-side; "Reset project" clears it.

## D-028 Dark mode

Dark mode remaps the existing colour tokens under `:root[data-theme='dark']`; components are unchanged. Sections marked `data-band` (the light "paper" bands of the Phase 2 theme) keep their light tokens so the design reads the same. The choice is saved in `briefready.theme` and defaults to the system setting; an inline script in `index.html` sets it before first paint.

## D-029 Devanagari in PDF exports

Core PDF fonts cannot draw Devanagari, and such text was silently dropped from PDFs. When the brief contains Devanagari, the export registers Noto Sans Devanagari (OFL, bundled in `app/assets/fonts`) as a fallback font and enables HarfBuzz text shaping (`uharfbuzz`). Latin-only briefs (including romanised Hinglish) skip this, because shaping makes PDF rendering about 2–3× slower.

## D-030 Error responses keep CORS headers

Starlette's catch-all 500 handler runs outside every middleware, so its response had no CORS headers and the browser reported "could not reach the API" instead of the error. An innermost middleware now returns the standard JSON 500 inside the CORS layer, and CORS is the outermost middleware so 413 responses are readable too. Found through a 200-message test whose budget conflict summary exceeded the schema's length limits; conflict titles now list distinct values (up to six) and summaries are clipped, while every evidence side is kept.
