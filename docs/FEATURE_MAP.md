# BriefReady — Feature Map (27 features × 8 stages)

Status: **DRAFT for owner approval.** The 27 features were derived from the Phase 1 prompt; see [DECISIONS D-003](DECISIONS.md#d-003-the-27-features-were-derived-not-supplied). Module paths are relative to `backend/app`, and test files to `backend/tests`.

## The 8 workflow stages

| # | Stage | Engine / service |
|---|---|---|
| S1 | Input and context | `schemas/analysis.py` (ConversationInput, AnalyzeRequest), `engines/parser.py` |
| S2 | Processing (order, IDs, offsets) | `engines/parser.py`, `engines/evidence.py`, `engines/text.py` |
| S3 | Extraction | `engines/extractor.py`, `engines/lexicons/*.json`, optional `engines/llm/*` |
| S4 | Ambiguity, missing info and conflicts | `engines/ambiguity.py`, `engines/conflicts.py` |
| S5 | Verification V1–V5 | `engines/verification.py` |
| S6 | Review | `services/review_service.py`, `engines/review_rules.py`, `engines/coverage.py`, `services/carryover.py` |
| S7 | Brief and V6 gate | `engines/brief.py`, `engines/questions.py` |
| S8 | Workspace delivery | `services/project_service.py`, `services/version_service.py`, `services/collaboration_service.py`, `services/export_service.py`, `services/webhook_service.py` |

## Features

| # | Feature | Stage | Modules | Routes | Tests |
|---|---|---|---|---|---|
| 1 | Single and multi-message input (raw text or structured messages) | S1 | `engines/parser.py`, `schemas/analysis.py` | `POST /api/v1/analyze`, `PUT /projects/{id}/conversation`, `POST …/conversation/messages` | `test_engine_parsing.py`, `test_api_workspace.py::test_project_crud_and_conversation` |
| 2 | WhatsApp export parsing (iOS and Android, multi-line) | S1–S2 | `engines/parser.py` | `POST /api/v1/analyze` | `test_engine_parsing.py::test_whatsapp_*`, `::test_android_whatsapp_format` |
| 3 | English and romanized Hinglish support | S1, S3 | `engines/lexicons/cues.json`, `engines/text.py`, `engines/extractor.py` | `POST /api/v1/analyze` | `test_engine_parsing.py::test_hinglish_detection`, `test_engine_extraction.py::test_explicit_exclusions_english_and_hinglish` |
| 4 | Project-type context (expected decisions per type) | S1, S4 | `engines/lexicons/project_types.json`, `engines/ambiguity.py` | `project_type` on analyze/projects | `test_engine_extraction.py::test_deliverable_implies_project_specific_slots` |
| 5 | Sample conversations and Instant Demo | S1, S8 | `fixtures/samples.json`, `services/analysis_service.py`, `services/auth_service.py` | `GET /api/v1/samples[/{id}]`, `POST /api/v1/auth/demo` | `test_api_core.py::test_samples`, `test_api_workspace.py::test_demo_account_seeds_analysed_project` |
| 6 | Message-level evidence with exact quotes and offsets | S2 | `engines/evidence.py` | all analysis responses | `test_engine_parsing.py::test_evidence_offsets_point_into_message` |
| 7 | Requirement extraction (deliverables, features, constraints, dates, responsibilities, technical and project-specific) | S3 | `engines/extractor.py`, `engines/lexicons/terms.json` | `POST /api/v1/analyze`, `POST /projects/{id}/analyze` | `test_engine_extraction.py::test_basic_requirements_*`, `::test_responsibility_extraction` |
| 8 | Vague-term detection (never confirmed) | S4 | `engines/ambiguity.py`, `engines/lexicons/vague_terms.json` | ↑ | `test_engine_extraction.py::test_vague_terms_never_confirmed`, `::test_reference_site_is_vague` |
| 9 | Missing-decision detection (no fabricated quotes) | S4 | `engines/ambiguity.py` | ↑ | `test_engine_extraction.py::test_missing_decisions_have_no_evidence` |
| 10 | Conflict detection on real incompatible evidence | S4 | `engines/conflicts.py` | ↑ | `test_engine_extraction.py::test_budget_conflict_*`, `::test_restated_same_budget_is_not_conflict`, `::test_platform_conflict`, `::test_hedged_statements_do_not_create_conflicts` |
| 11 | V1–V6 verification pipeline | S5, S7 | `engines/verification.py`, `engines/brief.py` | `verification` in responses, `brief.gate` | `test_engine_verification.py` (V1 tamper, V3, V4, V6) |
| 12 | Optional OpenAI-compatible LLM with rules fallback | S3 | `engines/llm/*`, `services/analysis_service.py` | `use_llm` flag, `llm` status block | `test_llm.py` |
| 13 | Interactive review (accept, edit, reject, relabel, reset, add) | S6 | `services/review_service.py` | `POST /projects/{id}/findings`, `…/findings/{fid}/review` | `test_api_workspace.py::test_review_lifecycle_and_coverage` |
| 14 | Conflict resolution | S6 | `services/review_service.py`, `engines/review_rules.py` | `POST …/conflicts/{fid}/resolve` | `test_api_workspace.py::test_conflict_resolution`, `test_engine_verification.py::test_resolved_conflict_enters_brief` |
| 15 | Confirmed-only verified brief | S7 | `engines/brief.py` | `POST /api/v1/briefs/generate`, `POST /projects/{id}/brief` | `test_engine_verification.py::test_v6_brief_only_contains_confirmed`, `test_api_core.py::test_brief_generate_confirmed_only_and_tones` |
| 16 | Not Stated list, exclusions and unconfirmed items | S7 | `engines/brief.py` | ↑ | `test_engine_verification.py::test_v6_*`, `::test_markdown_render` |
| 17 | Prioritised client questions | S4, S7 | `engines/questions.py` | `GET/PATCH /projects/{id}/questions` | `test_engine_verification.py::test_questions_*`, `test_api_workspace.py::test_questions_and_checklist` |
| 18 | Formal (email) and short (WhatsApp) tones with the same meaning | S7 | `engines/questions.py` (`retone`) | `tone` on analyze, brief, questions and exports | `test_engine_verification.py::test_questions_both_tones_same_meaning`, `test_api_core.py::test_brief_generate_confirmed_only_and_tones` |
| 19 | Accounts, auth and demo login | S8 | `services/auth_service.py`, `core/security.py`, `api/deps.py` | `/api/v1/auth/*` | `test_api_workspace.py::test_register_login_me`, `::test_auth_required_and_bad_token` |
| 20 | Projects workspace (CRUD, reset) | S8 | `services/project_service.py` | `/api/v1/projects[/{id}]`, `/reset` | `test_api_workspace.py::test_project_crud_and_conversation` |
| 21 | Conversation, analysis and review persistence (including review carry-over) | S6, S8 | `services/project_service.py`, `services/carryover.py`, `models/entities.py` | `/conversation`, `/analyze`, `/analysis` | `test_api_workspace.py::test_reanalysis_preserves_reviews` |
| 22 | Deliverables checklist | S7, S8 | `engines/brief.py`, `services/review_service.py` | `/projects/{id}/checklist[/{item}]` | `test_api_workspace.py::test_questions_and_checklist` |
| 23 | Resolution Coverage Meter | S6 | `engines/coverage.py` | `GET /projects/{id}/coverage`, `coverage` in responses | `test_engine_verification.py::test_coverage_meter` |
| 24 | Versions and compare | S8 | `services/version_service.py` | `/projects/{id}/versions[/compare\|/{n}]` | `test_api_workspace.py::test_versions_and_compare` |
| 25 | Collaboration (roles) and read-only share links | S8 | `services/collaboration_service.py` | `/members`, `/share-links`, `/api/v1/shared/{token}` | `test_api_workspace.py::test_members_and_roles`, `::test_share_links`, `::test_share_link_expiry` |
| 26 | Markdown and PDF export | S8 | `engines/brief.py` (`render_markdown`), `services/export_service.py` | `/api/v1/exports/*`, `/projects/{id}/export/*` | `test_api_core.py::test_exports`, `test_api_workspace.py::test_project_exports` |
| 27 | Signed webhooks with retries and a delivery log | S8 | `services/webhook_service.py` | `/projects/{id}/webhooks[...]` | `test_webhooks.py` |

## Cross-cutting

| Concern | Where | Tests |
|---|---|---|
| Uniform error envelope, request IDs, 413 body limit, security headers | `core/errors.py`, `core/middleware.py` | `test_api_core.py::test_validation_error_envelope`, `::test_body_size_limit`, `::test_404_envelope` |
| Stateless core (no DB access) | `api/routes/core.py` | `test_api_core.py::test_analyze_core_does_not_touch_db` |
| Contract sync (OpenAPI file and contract doc) | `scripts/export_openapi.py` | `test_contract.py` |
| PostgreSQL compatibility | `alembic/`, `db/session.py` | Full suite with `TEST_DATABASE_URL=postgresql://…` |

## Frontend coverage (Phase 2)

| # | Feature | Where in the UI | Frontend module |
|---|---|---|---|
| 1–3 | Input (paste or per message), WhatsApp, Hinglish | /analyze, project → Conversation | `components/analysis/ConversationComposer.tsx`, `features/project/ConversationPanel.tsx` |
| 4 | Project-type context | /analyze sidebar, new-project dialog, project settings | `pages/InstantPage.tsx`, `pages/ProjectsPage.tsx`, `features/project/ProjectSettingsDialog.tsx` |
| 5 | Samples and Instant Demo | /analyze samples list; landing "Guest workspace" | `pages/InstantPage.tsx`, `pages/LandingPage.tsx` |
| 6 | Evidence with exact quotes | Highlighted spans in the thread, quotes on cards (two-way linking) | `MessageThread.tsx`, `FindingCard.tsx` |
| 7–10 | Confirmed / unclear / missing / conflict | Status badges (icon + label + colour), filters, conflict sides | `StatusBadge.tsx`, `FindingsBoard.tsx` |
| 11 | V1–V6 verification | Brief gate ("Ready / Not ready"), held-back list, /how-it-works | `BriefDocument.tsx`, `pages/HowItWorksPage.tsx` |
| 12 | Optional LLM | Opt-in checkbox only when `/health` reports `llm_configured`; mode badge on every result | `pages/InstantPage.tsx`, `ModeBadge.tsx` |
| 13–14 | Review and conflict resolution | Project → Review | `features/project/ReviewPanel.tsx`, `ReviewDialogs.tsx` |
| 15–16 | Confirmed-only brief, not stated, exclusions | /analyze "Brief & export", project → Brief & export | `BriefDocument.tsx`, `features/project/BriefPanel.tsx` |
| 17–18 | Questions and tones | Questions tabs, tone toggles | `QuestionsList.tsx`, `features/project/QuestionsPanel.tsx` |
| 19 | Accounts, guest login | /login, /register, "Continue as guest" | `pages/AuthPage.tsx`, `auth/*` |
| 20–21 | Projects and persistence | /projects, /projects/:id, settings and reset | `pages/ProjectsPage.tsx`, `pages/ProjectPage.tsx` |
| 22 | Deliverables checklist | Project → Questions & checklist | `features/project/QuestionsPanel.tsx` |
| 23 | Coverage meter | Result and project headers | `CoverageMeter.tsx` |
| 24 | Versions and compare | Project → Versions | `features/project/VersionsPanel.tsx` |
| 25 | Members and share links | Project → Sharing; /shared/:token | `features/project/SharingPanel.tsx`, `pages/SharedPage.tsx` |
| 26 | Markdown / PDF export | Brief tabs | `api/client.ts` (`download`) |
| 27 | Webhooks | Project → Webhooks (owner only) | `features/project/WebhooksPanel.tsx` |

Known gap: the shared view has no evidence highlighting (D-020).

## Phase 3 additions

| Feature | Where | Files |
|---|---|---|
| India-specific checks: advance payment and GST/invoice questions (plus existing ₹, lakh, UPI, COD) | Missing info and questions for every project type | `backend/app/engines/lexicons/project_types.json` (D-026) |
| Budget, advance and revision prompts on every project type | Same | ↑ |
| Instant autosave and Clear data (browser only) | /analyze | `frontend/src/lib/instantDraft.ts`, `pages/InstantPage.tsx` (D-027) |
| Copy brief | Brief tabs (instant and project) | `components/ui/CopyButton.tsx`, `lib/clipboard.ts` |
| Dark mode | Nav toggle, follows system setting | `lib/theme.ts`, `styles/index.css` (D-028) |
| Devanagari in PDF exports | PDF downloads | `backend/app/services/export_service.py`, `app/assets/fonts/` (D-029) |
| Reanalysis notice with carried-over review count | Project → Review | `pages/ProjectPage.tsx`, `features/project/ConversationPanel.tsx` |
