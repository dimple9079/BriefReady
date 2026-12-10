# BriefReady API Contract — v1

Status: **DRAFT for owner approval**. Machine-readable contract: [`openapi.json`](openapi.json) (generated from the running app; regenerate with `python scripts/export_openapi.py` from `backend/`). This document and `openapi.json` must stay in sync with `backend/app/schemas`.

- Base path: `/api/v1` (plus `/health`). Interactive docs: `/docs` (Swagger), `/redoc`.
- JSON everywhere except exports (`text/markdown`, `application/pdf`).
- Auth: `Authorization: Bearer <access_token>` for workspace routes. Core routes are anonymous and **stateless** (no DB reads or writes).
- Every response carries `X-Request-ID` (echoed when the client sends one).
- Unknown request fields are rejected (`422`), except the documented snapshot leniency (see `AnalysisSnapshot`).

## Error envelope

```json
{"error": {"code": "validation_error", "message": "Request validation failed.", "details": [{"loc": ["body","conversation"], "msg": "...", "type": "..."}], "request_id": "..."}}
```

| HTTP | `code` values |
|---|---|
| 400 | `bad_request` |
| 401 | `not_authenticated`, `invalid_token`, `token_expired`, `invalid_credentials` |
| 403 | `insufficient_role`, `account_disabled`, `demo_disabled` |
| 404 | `not_found`, `no_analysis`, `user_not_found`, `share_link_invalid` |
| 409 | `email_taken`, `already_member` |
| 413 | `payload_too_large` (body > `MAX_REQUEST_BYTES`, default 2 MiB) |
| 422 | `validation_error`, `empty_conversation`, `duplicate_message_id`, `evidence_not_found`, `invalid_finding`, `invalid_relabel`, `invalid_review_action`, `invalid_resolution`, `not_a_conflict`, `invalid_role`, `invalid_webhook_url`, `same_version` |
| 500 | `internal_error` (details never leak internals) |

Projects the caller cannot see return `404` (not `403`) so IDs are not disclosed; `403 insufficient_role` is returned only to members lacking the role.

## Limits

| Limit | Default | Env |
|---|---|---|
| Messages per conversation | 200 | `MAX_MESSAGES` |
| Characters per message | 5,000 | `MAX_MESSAGE_CHARS` |
| Characters per conversation | 50,000 | `MAX_CONVERSATION_CHARS` |
| Findings in a snapshot | 500 | `MAX_FINDINGS` |
| Request body | 2 MiB | `MAX_REQUEST_BYTES` |
| Password | 8–128 chars | — |
| Share-link lifetime | 1–365 days (default 30) | `SHARE_LINK_DEFAULT_DAYS` |

## Enumerations

| Enum | Values |
|---|---|
| `FindingStatus` | `confirmed`, `unclear`, `missing`, `conflict` |
| `FindingType` | `deliverable`, `feature`, `constraint`, `date`, `responsibility`, `vague_term`, `missing_decision`, `conflict` |
| `ReviewState` | `pending`, `accepted`, `edited`, `rejected`, `added_by_user` |
| `ReviewAction` | `accept`, `edit`, `reject`, `relabel`, `reset` |
| `Severity` | `high` (blocks scoping, pricing or scheduling), `medium` (changes design or effort), `low` (can be settled later) |
| `Priority` | `P1` (ask before quoting), `P2` (ask before build starts), `P3` (can be deferred). Default mapping high→P1, medium→P2, low→P3 |
| `Polarity` | `include`, `exclude` (explicit "not required") |
| `FindingSource` | `rules`, `llm`, `user` |
| `AnalysisMode` | `rules_only`, `llm_enhanced`, `rules_fallback` |
| `fallback_reason` | `missing_api_key`, `invalid_api_key`, `timeout`, `rate_limited`, `malformed_response`, `provider_error`, `disabled_by_request` |
| `Tone` | `formal` (email), `short` (WhatsApp) |
| `Language` | `auto`, `en`, `hinglish` |
| `ProjectType` | `website`, `ecommerce`, `mobile_app`, `web_app`, `branding_design`, `marketing`, `other` |
| `VerificationResult` | `pass`, `fail`, `not_applicable` |
| `MemberRole` | `owner`, `editor`, `viewer` |
| `WebhookEvent` | `analysis.completed`, `finding.reviewed`, `conflict.resolved`, `brief.generated`, `version.created`, `webhook.test` |

ID namespaces: messages `m1…` (or client-supplied), evidence `E1…`, findings `F1…`, questions `Q1…`, brief checklist `C1…`. Verification stages are `V1…V6` and never used as IDs.

## Core schemas

**ConversationInput** — exactly one of:
- `raw_text: string` — split automatically: WhatsApp exports (iOS `[d/m/y, h:mm AM] Name: text` and Android `d/m/y, hh:mm - Name: text`, multi-line), numbered lines (`1.`, `2)`, `3 -`), `Name: text` lines, blank-line paragraphs, else one message.
- `messages: [{id?, sender?, timestamp?, text}]` — kept in order; IDs must be unique.

**Message** `{id, index, sender, timestamp, text, raw_start, raw_end, language}` — `text` is the original, trimmed of surrounding whitespace only; `raw_text[raw_start:raw_end] == text`.

**Evidence** `{id, message_id, start, end, quote}` — `message.text[start:end] == quote` (checked by V1).

**Finding**
```
id, type, status, severity, polarity, category (general|technical|project_specific|…), title, statement,
value (normalised, e.g. "INR:40000"), slot (budget|deadline|platform|… or null), matched_terms[],
evidence_ids[], related_finding_ids[], conflict {slot, sides:[{evidence_id, message_id, value}], suggested_evidence_id} | null,
resolution {chosen_evidence_id, resolution_text, note, resolved_by, resolved_at} | null,
rationale, source, brief_eligible, verification {V1..V5: {result, detail}, adjustments[]},
review_state, original {type,status,title,statement} | null, reviewer_note, reviewed_by, reviewed_at
```
Guarantees: `missing_decision` findings have `evidence_ids: []` and empty `statement`; `vague_term` is never `confirmed`; `conflict` status requires ≥2 incompatible evidence spans.

**Question** `{id, finding_ids[], priority, category, text (in requested tone), text_formal, text_short, answered, answer, dismissed}`.

**Coverage** `{total_findings, needs_resolution, resolved, resolution_percent, reviewed, review_percent, by_status, by_review_state, open_questions}`.

**AnalyzeResponse** `{schema_version, analysis_id, created_at, analysis_mode, llm {configured, attempted, succeeded, model, fallback_reason, proposed, accepted, rejected}, project_type, project_name, language_requested, language_detected, tone, messages[], evidence[], findings[], questions[], not_stated[], verification {stages:[{stage,name,passed,failed,not_applicable}] (V1–V6), adjustments, discarded_candidates, brief_eligible}, coverage, warnings[]}`.

**AnalysisSnapshot** `{analysis_id?, analysis_mode, project_type, project_name?, messages[≥1], evidence[], findings[], questions[]}` — a full `AnalyzeResponse` may be posted as-is; response-only fields are ignored and recomputed.

**Brief** `{schema_version, project_name, project_type, analysis_mode, generated_at, tone, overview, confirmed_requirements {deliverables, features, constraints, dates, responsibilities: [BriefItem]}, deliverables_checklist [{id,label,finding_id}], not_stated [string], unresolved_decisions [ExcludedItem], exclusions [BriefItem], unconfirmed [ExcludedItem], client_questions [Question], coverage, gate {stage:"V6", status: passed|passed_with_exclusions, ready_to_send, blockers[], integrity_failures, included, excluded}}`.
`BriefItem {finding_id, type, title, statement, category, evidence:[{evidence_id, message_id, quote}], review_state, confirmed_by: client|reviewer}`; `ExcludedItem {finding_id, title, type, status, reason}`.

## Endpoints

Role column: — = anonymous; `auth` = any signed-in user; `viewer` / `editor` / `owner` = minimum project role.

### System and core (stateless)
| Method | Path | Role | Request | Response |
|---|---|---|---|---|
| GET | `/health` | — | — | `{status, version, environment, database, llm_configured, default_analysis_mode}` |
| GET | `/api/v1/samples` | — | — | `{items: [Sample]}` |
| GET | `/api/v1/samples/{sample_id}` | — | — | `Sample {id, title, description, project_type, language, tone, conversation}` |
| POST | `/api/v1/analyze` | — | `{conversation, project_type="other", language="auto", tone="formal", use_llm=true, project_name?}` | `AnalyzeResponse` |
| POST | `/api/v1/briefs/generate` | — | `{analysis: AnalysisSnapshot, tone="formal", include_markdown=true}` | `{brief, markdown?}` |
| POST | `/api/v1/exports/markdown` | — | `{analysis, tone, filename?}` | `text/markdown` attachment |
| POST | `/api/v1/exports/pdf` | — | `{analysis, tone, filename?}` | `application/pdf` attachment |

### Auth
| Method | Path | Role | Request | Response |
|---|---|---|---|---|
| POST | `/api/v1/auth/register` | — | `{email, password, display_name}` | 201 `TokenResponse {access_token, token_type, expires_at, user, demo_project_id}` |
| POST | `/api/v1/auth/login` | — | `{email, password}` | `TokenResponse` |
| POST | `/api/v1/auth/demo` | — | — | 201 `TokenResponse` with a seeded, analysed sample project (`demo_project_id`) |
| GET | `/api/v1/auth/me` | auth | — | `UserOut {id, email, display_name, is_demo, created_at}` |

### Projects, conversation, analysis, brief
Prefix `/api/v1/projects`.
| Method | Path | Role | Request | Response |
|---|---|---|---|---|
| GET | `` | auth | — | `{items: [ProjectOut], total}` |
| POST | `` | auth | `{name, description?, project_type, language, tone, raw_text? \| messages?}` | 201 `ProjectOut` |
| GET | `/{id}` | viewer | — | `ProjectOut {id, name, description, project_type, language, tone, owner_id, role, message_count, has_analysis, resolution_percent, latest_version, created_at, updated_at}` |
| PATCH | `/{id}` | editor | `{name?, description?, project_type?, language?, tone?}` | `ProjectOut` |
| DELETE | `/{id}` | owner | — | 204 |
| POST | `/{id}/reset` | owner | — | `ProjectOut` (conversation, analysis, review, checklist cleared; versions kept) |
| GET | `/{id}/conversation` | viewer | — | `{project_id, input_format, messages}` |
| PUT | `/{id}/conversation` | editor | `{raw_text \| messages}` | `ConversationOut` |
| POST | `/{id}/conversation/messages` | editor | `{messages: [MessageInput]}` | 201 `ConversationOut` |
| POST | `/{id}/analyze` | editor | `{use_llm=true, tone?, create_version=true, preserve_review=true}` | `{analysis_id, project_id, analysis: AnalyzeResponse, carried_over_reviews}` |
| GET | `/{id}/analysis` | viewer | — | `ProjectAnalysisOut` (review state applied) |
| POST | `/{id}/brief` | viewer | `{tone?, include_markdown=true}` | `BriefResponse` |
| GET | `/{id}/export/markdown?tone=` | viewer | — | `text/markdown` |
| GET | `/{id}/export/pdf?tone=` | viewer | — | `application/pdf` |

### Review, conflicts, questions, coverage, checklist
Prefix `/api/v1/projects/{id}`.
| Method | Path | Role | Request | Response |
|---|---|---|---|---|
| GET | `/findings?status=&type=&review_state=` | viewer | — | `{items: [Finding], coverage}` |
| POST | `/findings` | editor | `{type, status="confirmed", title, statement?, severity?, polarity?, evidence_message_id?, evidence_quote?, note?}` | 201 `{finding, coverage}` (`review_state: added_by_user`) |
| POST | `/findings/{fid}/review` | editor | `{action, title?, statement?, status?, type?, severity?, note?}` | `{finding, coverage}` |
| POST | `/conflicts/{fid}/resolve` | editor | `{chosen_evidence_id? , resolution_text?, note?}` (at least one) | `{finding, coverage}` |
| GET | `/questions?tone=` | viewer | — | `{items: [Question], tone}` |
| PATCH | `/questions/{qid}` | editor | `{answered?, answer?, dismissed?, priority?, text_formal?, text_short?}` | `Question` |
| GET | `/coverage` | viewer | — | `Coverage` |
| GET | `/checklist` | viewer | — | `{items: [ChecklistItemOut], done, total}` |
| POST | `/checklist` | editor | `{label}` | 201 `ChecklistItemOut` |
| PATCH | `/checklist/{item_id}` | editor | `{done?, label?}` | `ChecklistItemOut` |
| DELETE | `/checklist/{item_id}` | editor | — | 204 |

Review action rules: `accept` keeps content; `edit` changes title/statement/severity and optionally type/status; `relabel` changes type and/or status; `reject` excludes it; `reset` restores the extracted original. All non-reset changes set `review_state: edited` (except user-added items, which stay `added_by_user`). A `vague_term`, `missing_decision` or `conflict` can never be set to `confirmed` without changing the type; nothing can become a `conflict` manually.

### Versions
| Method | Path | Role | Request | Response |
|---|---|---|---|---|
| GET | `/{id}/versions` | viewer | — | `[VersionOut {id, number, label, created_by, created_at, resolution_percent, finding_count}]` |
| POST | `/{id}/versions` | editor | `{label?}` | 201 `VersionOut` |
| GET | `/{id}/versions/{number}` | viewer | — | `VersionDetail` (+ `snapshot`) |
| GET | `/{id}/versions/compare?from=&to=` | viewer | — | `{from_version, to_version, added, removed, changed: [{key, title, type, from_finding_id, to_finding_id, changes: {field: [old, new]}}], unchanged, messages_added, messages_removed, coverage_from, coverage_to, coverage_delta}` |

### Collaboration and sharing
| Method | Path | Role | Request | Response |
|---|---|---|---|---|
| GET | `/{id}/members` | viewer | — | `[MemberOut {user_id, email, display_name, role, added_at}]` |
| POST | `/{id}/members` | owner | `{email, role="viewer"}` (editor/viewer) | 201 `MemberOut` |
| PATCH | `/{id}/members/{user_id}` | owner | `{role}` | `MemberOut` |
| DELETE | `/{id}/members/{user_id}` | owner, or self to leave | — | 204 |
| GET | `/{id}/share-links` | editor | — | `[ShareLinkOut]` (no tokens) |
| POST | `/{id}/share-links` | editor | `{expires_in_days?}` | 201 `ShareLinkOut {id, token_prefix, token, url_path, expires_at, revoked, access_count, created_at}` — token shown once |
| DELETE | `/{id}/share-links/{link_id}` | editor | — | 204 (revoked) |
| GET | `/api/v1/shared/{token}` | — | — | `SharedProjectOut {project, messages, findings, questions, checklist, coverage, brief, read_only: true}` |

### Webhooks
| Method | Path | Role | Request | Response |
|---|---|---|---|---|
| GET | `/{id}/webhooks` | owner | — | `[WebhookOut]` (secret hidden, `secret_hint`) |
| POST | `/{id}/webhooks` | owner | `{url, events[≥1], description?, active=true}` | 201 `WebhookOut` incl. `secret` once |
| PATCH | `/{id}/webhooks/{wid}` | owner | `{url?, events?, description?, active?}` | `WebhookOut` |
| DELETE | `/{id}/webhooks/{wid}` | owner | — | 204 |
| POST | `/{id}/webhooks/{wid}/test` | owner | — | 202 (sends `webhook.test`) |
| GET | `/{id}/webhooks/{wid}/deliveries` | owner | — | `[{id, event, attempts, success, status_code, error, created_at}]` |

Delivery: `POST` JSON `{id, event, created_at, project_id, data}` with headers `X-BriefReady-Event`, `X-BriefReady-Delivery`, `X-BriefReady-Signature: sha256=<hex HMAC-SHA256(secret, raw body)>`. Up to `WEBHOOK_MAX_ATTEMPTS` (3) with backoff on network errors, 429 and 5xx; other 4xx are not retried. Redirects are not followed; private/loopback/link-local targets are refused unless `WEBHOOK_ALLOW_PRIVATE_TARGETS=true`.
