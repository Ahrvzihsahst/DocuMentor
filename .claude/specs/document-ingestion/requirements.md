# Requirements Document

**Feature**: `document-ingestion`
**Spec phase**: 1 / 4 (requirements)
**Owner**: Biswajit
**Last updated**: 2026-05-09
**Status**: 🟡 Draft — pending user approval

---

## Introduction

`document-ingestion` is the RAG backbone of DocuMentor: the pipeline that takes a user-uploaded PDF and turns it into a query-ready, page-cited, tenant-isolated set of vector chunks in pgvector. It owns the path **PDF → text-layer validation → R2 upload → page-aware chunks → contextual prefix → 768-d embeddings → pgvector + HNSW**, plus the document lifecycle (`ingesting → ready | failed`), per-user deduplication, cross-tenant isolation enforcement at the SQL layer, the DPDP-compliant deletion cascade, and the quota/usage metering that gates every ingestion.

It is a **prerequisite for every other v0.1 spec** — `qa-agent` retrieves from the chunks this feature writes; `chat-ui` only renders documents this feature lists; `pdf-viewer-citations` highlights spans this feature emits page metadata for; `quota-and-dpdp` extends the deletion cascade this feature defines; `observability-and-security` instruments the spans this feature emits.

The functional surface is bounded but the **correctness bar is the highest in the codebase**: a missing `WHERE user_id = $1` here leaks documents across tenants, a wrong page number here puts a fabricated citation in a court filing, and a partial deletion here breaches DPDP. Those three classes of failure are blockers, not bugs.

---

## Alignment with Product Vision

This feature is the load-bearing structural piece for three of the five Product Principles in `.claude/steering/product.md`:

| Principle | How `document-ingestion` upholds it |
|---|---|
| **Cited or silent** | Page metadata is preserved on every chunk so the QA agent can emit `[doc:X, page:Y]` markers; without correct page numbers per chunk, the entire anti-hallucination guardrail is blind. |
| **Compliance is not a feature** | DPDP residency is enforced (Mumbai Supabase + India-edge R2); the delete-my-data cascade purges R2 + chunks + audit-log records in one transaction; consent/`user_id` is the only retrieval scope. |
| **Free-tier discipline scaling to paid-tier discipline** | Local 768-d embeddings (zero per-request cost), contextual prefix via Gemini Flash (free tier), R2 ($0 egress), pgvector colocated (one less moving part). Same code path scales to 1,000 users — only the infra tier flips. |

It also directly enables the user flows in product.md:

- **Flow 1 — first cited answer in < 3 minutes**: ≤ 30 sec sync ingestion budget for a 50-page PDF is the latency floor.
- **Flow 2 — cross-document search**: `(user_id, document_id)` filter on chunks plus tag-based subset retrieval.
- **Flow 4 — right-to-erasure**: ON DELETE CASCADE from `documents` to `chunks`, plus per-user R2 prefix purge, plus audit-log entry, in a single atomic action.

It also locks in the four hard product risks from product.md:
- **Cross-tenant chunk leak** — mitigated by the SQL-layer `WHERE user_id = $1` invariant + mandatory CI integration test.
- **HF Space cold start** — mitigated by loading the embedding model at startup (Singleton).
- **pgvector at quota** — mitigated by the hard 300-page cap (R1.4), the ≤ 1-chunk-per-page-per-1000-tokens chunking budget (NFR §Performance), ingestion-time accounting, and an observability signal before pgvector saturates.
- **Scanned PDF rage-quit** — mitigated by client-side text-layer detection rejecting scans before upload.

ADRs locked at this layer: ADR-0001 (pgvector on Supabase), ADR-0002 (LangGraph state machine downstream), ADR-0005 (inline citation markers — pages must be page-exact in chunks for this to work).

---

## Requirements

> **Requirement IDs are stable.** Subsequent design and tasks reference these IDs (e.g. `R3.2`, `R7.1`). Do not renumber on edit; mark removed criteria with `~~strikethrough~~` and add new ones at the end of the section.

### Requirement 1 — Pre-upload validation

**User Story:** As a CA who often grabs PDFs from regulator portals, I want the app to reject unsuitable files (scans, oversized PDFs, non-PDF files) **before** the upload starts, so that I never waste 30 seconds watching a progress bar fail and never see a v0.2 OCR roadmap message after an upload completes.

#### Acceptance Criteria

1. WHEN the user selects a file in the upload dropzone, THEN the client SHALL run pdf.js text-layer detection on the file in-browser before any network request.
2. IF the selected file is not a PDF (MIME-type sniff or magic-byte check fails), THEN the client SHALL reject the file with the exact message *"Only PDF files are supported."* and SHALL NOT initiate an upload.
3. IF the selected PDF byte size exceeds 25 MB, THEN the client SHALL reject the upload with the exact message *"PDFs must be ≤ 25 MB. This file is {size_mb} MB."* and SHALL NOT initiate an upload.
4. IF the selected PDF page count exceeds 300, THEN the client SHALL reject the upload with the exact message *"PDFs must be ≤ 300 pages. This file has {page_count} pages."* and SHALL NOT initiate an upload.
5. IF pdf.js detects no text layer on **any** page sampled (first page, middle page, last page), THEN the client SHALL reject the upload with the exact message *"This PDF appears to be scanned. OCR is coming in v0.2 — try a text-based PDF."* and SHALL NOT initiate an upload.
6. WHEN any client-side rejection occurs, THEN the client SHALL NOT call any backend endpoint and SHALL NOT consume the user's document quota.
7. WHEN client-side validation passes, THEN the client SHALL compute the SHA-256 of the file bytes and pass it to the backend as part of the upload metadata.

---

### Requirement 2 — Authenticated PDF upload to R2

**User Story:** As a CA, I want my uploaded PDF to land in DocuMentor's India-resident object store under my own user-scoped prefix, so that no other user can ever address my object key and so that DPDP residency is non-negotiable from the first byte stored.

#### Acceptance Criteria

1. WHEN the client calls `POST /api/documents/upload` without a valid Clerk session, THEN the backend SHALL return `{"error": {"code": "unauthorized", "message": "..."}}` with HTTP 401 and SHALL NOT touch R2.
2. WHEN the request is authenticated and validation has passed, THEN the backend SHALL stream the PDF bytes to Cloudflare R2 with the object key `users/{user_id}/{document_id}.pdf`.
3. WHEN the R2 upload succeeds, THEN the backend SHALL insert a row into `documents` with `(id, user_id, title, r2_key, page_count, byte_size, sha256, status='ingesting', tags='{}', created_at=now())` immediately after the R2 write completes. (R2 is not transactional with Postgres; this is a Saga: R2 write first, DB insert second.)
4. IF the R2 upload fails for any reason, THEN the backend SHALL NOT insert a `documents` row, SHALL NOT consume quota, and SHALL return `{"error": {"code": "upload_failed", "message": "..."}}` with HTTP 502.
4a. IF the R2 upload succeeds but the `documents` row insert fails, THEN the backend SHALL issue a compensating R2 delete for the just-written object and SHALL return `{"error": {"code": "upload_failed", "message": "..."}}` with HTTP 502; if the compensating R2 delete also fails, the backend SHALL log a P0 reconciliation event tagged with the orphan R2 key for the janitor to clean up.
5. WHEN the upload step completes, THEN the response SHALL be `{"data": {"document_id": uuid, "status": "ingesting", "ingestion_mode": "sync" | "async"}, "error": null}` and SHALL be returned within 2 seconds for the upload phase alone (excluding ingestion).
6. WHEN the backend writes a row to `documents`, THEN it SHALL use SQLAlchemy parameterized queries — never an f-string-built SQL statement.
7. The R2 object key SHALL be derivable only from `(user_id, document_id)`; the backend SHALL NOT use user-supplied filenames in the object key.

---

### Requirement 3 — Per-user deduplication

**User Story:** As a CA who occasionally re-uploads the same notice from two different folders, I want the system to recognize the duplicate against my own corpus and reuse the existing ingestion, so that I don't waste a doc-quota slot and I don't pay re-ingestion latency.

#### Acceptance Criteria

1. WHEN a user uploads a PDF whose SHA-256 already exists in `documents` for the same `user_id`, THEN the backend SHALL NOT write a new R2 object, SHALL NOT insert a new `documents` row, and SHALL NOT consume document quota.
2. IF a duplicate is detected, THEN the backend SHALL return `{"data": {"document_id": <existing_uuid>, "status": <current_status>, "duplicate_of_existing": true}, "error": null}` with HTTP 200.
3. The `documents` table SHALL enforce uniqueness via `UNIQUE (user_id, sha256)` at the database layer; the backend SHALL NOT rely on application-level checks alone.
4. IF two different users upload the same PDF (same SHA-256), THEN the system SHALL treat them as independent documents — there is no global dedup, only per-user dedup. (Cross-tenant isolation overrides storage savings.)

---

### Requirement 4 — Sync vs async ingestion routing

**User Story:** As a first-time user uploading a 30-page GST notice, I want the document to be queryable within the same browser session without polling, so that the < 3-minute time-to-value flow holds; as a power user uploading a 280-page judgment, I want the upload to return immediately and ingest in the background, so that I am never blocked on a long-running request.

#### Acceptance Criteria

1. WHEN `page_count ≤ 50`, THEN ingestion SHALL run synchronously in the upload request handler and the response SHALL carry `"status": "ready"` (or `"failed"` with a reason) before returning.
2. WHEN `page_count > 50`, THEN ingestion SHALL be enqueued onto Inngest via `services/usage` event publication and the response SHALL carry `"status": "ingesting"` and `"ingestion_mode": "async"`.
3. WHEN sync ingestion is selected, THEN the entire pipeline (parse → chunk → contextual prefix → embed → pgvector write) SHALL complete in ≤ 30 seconds (p95) for a 50-page PDF on HF Space CPU Basic (16 GB RAM).
4. WHEN async ingestion is selected, THEN the Inngest worker SHALL receive the event with an idempotency key derived from `document_id` so that retries do not produce duplicate chunks.
5. IF the Inngest worker is invoked twice for the same `document_id`, THEN the second invocation SHALL detect existing chunks for that `document_id` and exit without writing duplicates.
6. WHEN the async ingestion completes successfully, THEN the worker SHALL flip `documents.status` from `'ingesting'` to `'ready'` in the same transaction as the final chunk write.
7. IF async ingestion fails after exhausting Inngest retries, THEN the worker SHALL flip `documents.status` to `'failed'` and populate `documents.failure_reason` with a structured code (one of: `parse_error`, `embedding_oom`, `pgvector_quota`, `provider_unavailable`, `ingestion_timeout`, `unknown`).

---

### Requirement 5 — Page-aware chunking

**User Story:** As a CA whose answers depend on citing the *exact* page where the regulator stated the demand amount, I need every retrieved chunk to carry the page number it came from, so that the citation pill and the PDF-viewer highlight always land on the right page span.

#### Acceptance Criteria

1. WHEN parsing a PDF, THEN the system SHALL use **PyMuPDF in a subprocess** with a wall-clock limit of 60 s and an RSS limit of 1 GB; if either is exceeded, the subprocess SHALL be killed and ingestion SHALL fail with `failure_reason='parse_error'`.
2. WHEN extracting text, THEN the parser SHALL emit one `(page: int, text: str)` tuple per page; pages with empty text-layer text SHALL produce `(page, "")`.
3. WHEN chunking, THEN the chunker SHALL use a recursive character splitter with **1000 tokens per chunk, 150 token overlap**, separators `["\n\n", "\n", ". ", " "]`, and SHALL NOT split a chunk across two pages — every chunk SHALL belong to exactly one source page. (Cost: short pages produce sub-1000-token chunks; this is acceptable because page-exact citations dominate over recall-by-token-budget at our scale and uphold ADR-0005. The page-bound-vs-token-bound tradeoff may be revisited in design if recall on the golden set falls below the v0.1 threshold.)
4. WHEN a chunk is produced, THEN it SHALL carry `(document_id, user_id, page, content, token_count)` with no missing fields; `user_id` SHALL be denormalized onto every chunk row at write time (per `context/spec.md` §5.3).
5. WHEN the parser finds no usable text on any page (text-layer-was-detected-but-empty case), THEN ingestion SHALL fail with `failure_reason='parse_error'` and the user SHALL see `status='failed'` rather than a `'ready'` document with zero chunks.
6. WHEN tokenizing for chunk size measurement, THEN the system SHALL use the same tokenizer family as the embedding model (or a documented superset) so that "1000 tokens" is consistent between chunking and embedding-input limits.

---

### Requirement 6 — Contextual retrieval prefix

**User Story:** As a user whose questions reference vague document context ("the notice mentioned the demand amount"), I need each chunk to carry a 1–2 sentence "where this fits in the doc" preamble so that retrieval recall does not collapse on context-dependent questions, lifting recall ~30% per the Anthropic technique without inflating per-request cost.

#### Acceptance Criteria

1. WHEN ingesting a document, THEN for each chunk the system SHALL call `core.llm_router` with prompt `prompts/contextual.v1.md` and Gemini 2.5 Flash to produce a 1–2 sentence "context prefix" describing where the chunk sits in the broader document.
2. The contextual prefix call SHALL go through `core/llm_router.py` and SHALL NOT import a provider SDK directly (per `code-standards.md` §LangGraph and §Module Boundaries).
3. WHEN the prefix is produced, THEN it SHALL be stored in `chunks.contextual` and **prepended to `chunks.content`** before the embedding is computed, so retrieval scores benefit from the context.
4. IF the contextual-prefix LLM call fails (rate limit, timeout, provider outage on every fallback), THEN the chunk SHALL be persisted with `contextual = NULL` and the embedding SHALL be computed over `chunks.content` alone — ingestion SHALL NOT fail because of contextual-prefix failures.
5. WHEN the contextual prefix is computed, THEN the system SHALL record one `usage_events` row per chunk with `event_type='ingestion'`, `model='gemini-2.5-flash'`, and the input/output token counts and µUSD cost.
6. The contextual-prefix call SHALL respect a per-document budget cap (default: 1¢ USD per document) — if the cap is exceeded, the remaining chunks SHALL be embedded without contextual prefix and the event SHALL be logged at `WARN` level.

---

### Requirement 7 — Embedding & vector persistence

**User Story:** As the system, I need to compute and persist 768-dimensional embeddings for every chunk in pgvector with the right index for fast user-scoped retrieval, so that downstream `qa-agent` retrieval lands within the latency budget and the cross-tenant integration test passes by construction.

#### Acceptance Criteria

1. WHEN the API container starts, THEN `BAAI/bge-base-en-v1.5` SHALL be loaded into container memory **once at startup** (Singleton per `structure.md` §Design Patterns) — never lazily on first request.
2. IF the embedding model fails to load at startup, THEN the FastAPI health check at `GET /health` SHALL return HTTP 503 so the orchestrator does not route traffic to the container.
3. WHEN embedding chunks, THEN the system SHALL batch chunks (default: 32 per batch) and the per-chunk embedding latency SHALL be < 50 ms p95 on HF Space CPU Basic.
4. The embedding output SHALL be a 768-dimensional `vector(768)` matching the `chunks.embedding` column; mismatched dimensions SHALL be rejected at the SQLAlchemy layer rather than silently truncated.
5. The `chunks` table SHALL have an HNSW index on `embedding` using `vector_cosine_ops`, plus a B-tree index on `(user_id, document_id)` for the SQL-layer filter; both indexes SHALL be created in the same migration that creates the table.
6. WHEN writing chunks, THEN the system SHALL bulk-insert all chunks for a document in a single transaction; if the transaction fails, the document status SHALL flip to `'failed'` and **no partial chunks SHALL remain** for that `document_id`.
7. The total chunks-table size for a 1,000-user, 50-doc-per-user, ~5M-chunk projection SHALL fit on Supabase Pro 8 GB; the design SHALL document the per-chunk storage budget so v0.2 capacity does not silently overshoot.

---

### Requirement 8 — Cross-tenant isolation (CI gate)

**User Story:** As the founder, I need a hard guarantee that no SQL path can return another user's chunks, so that one missing `WHERE user_id = $1` cannot end the product, and so that this guarantee is enforced by CI rather than by reviewer attention.

#### Acceptance Criteria

1. Every retrieval query against the `chunks` table SHALL include `WHERE user_id = $1` at the SQL layer; the LLM is **never** trusted to enforce isolation.
2. The integration test `tests/integration/test_cross_tenant_isolation.py` SHALL seed two distinct users, ingest one PDF per user, run a retrieval query for user A whose top-similarity chunk would otherwise belong to user B's document, and assert the returned set contains zero chunks belonging to user B.
3. The integration test in (2) SHALL be a **mandatory CI gate** — it SHALL run on every PR, and a failing test SHALL block merge.
4. The chunk-write path SHALL also denormalize `user_id` onto every `chunks` row (matching `context/spec.md` §5.3), so the index `(user_id, document_id)` enables fast filtering without joining `documents` on every retrieval.
5. ANY new code path that issues a query against `chunks` (today: only retrieval; in future: maybe re-rank, audit, deletion) SHALL include `WHERE user_id = $1` and SHALL be exercised by the cross-tenant integration test or a parallel test in the same file.
6. WHEN a PR introduces a query against `chunks` that does not include a `user_id` filter, THEN the cross-tenant integration test (R8.2) SHALL fail and CI SHALL block merge. (The CLAUDE.md "Hard rules" code-review guidance is documented separately as a process control; this AC asserts the system-level enforcement.)

---

### Requirement 9 — Document status state machine

**User Story:** As a user looking at my document list, I want each document's state to be clear (`ingesting`, `ready`, or `failed` with a reason), so that I know which documents I can chat with and which need attention; as the operator, I want stuck `ingesting` rows to converge to a terminal state, so that the database does not accumulate zombies.

#### Acceptance Criteria

1. The `documents.status` column SHALL be one of exactly three values: `'ingesting'`, `'ready'`, `'failed'`. No other values SHALL be permitted (CHECK constraint at the DB layer).
2. WHEN ingestion succeeds (sync or async), THEN the transition `'ingesting' → 'ready'` SHALL happen in the same transaction as the final chunk write.
3. WHEN ingestion fails, THEN the transition `'ingesting' → 'failed'` SHALL happen in the same transaction that records `failure_reason`, and any partially-written chunks for that `document_id` SHALL be deleted in the same transaction.
4. The `qa-agent` chat router SHALL refuse to retrieve from a document not in `'ready'` state and SHALL return `{"error": {"code": "document_not_ready", "message": "..."}}` with HTTP 409.
5. A janitor worker (Inngest cron, every 5 minutes) SHALL identify rows where `status = 'ingesting' AND created_at < now() - interval '5 minutes'`, transition them to `'failed'` with `failure_reason='ingestion_timeout'`, and delete any partial chunks for those documents.
6. There SHALL NOT be intermediate states (`pending_review`, `manual_intervention`, `retrying`) in v0.1 — operator actions live in runbooks, not in the schema (per `structure.md` "State pattern").

---

### Requirement 10 — Document listing & status visibility

**User Story:** As a user with up to 50 documents (paid tier ceiling), I want to see all my documents with their title, page count, status, tags, and upload date, so that I can find the one I want to chat with; as a user during ingestion, I want to see the live status without manual refresh, so that I know when I can start asking questions.

#### Acceptance Criteria

1. WHEN the client calls `GET /api/documents`, THEN the backend SHALL return all rows from `documents` for the authenticated user where `deleted_at IS NULL`, ordered by `created_at DESC`, with the shape `{"data": [{"id", "title", "page_count", "byte_size", "status", "failure_reason", "tags", "created_at"}], "error": null}`.
2. The `GET /api/documents` query SHALL include `WHERE user_id = $1` at the SQL layer (cross-tenant isolation invariant from R8).
3. WHEN a document is in `'ingesting'` state, THEN the client SHALL poll `GET /api/documents/{id}` every 2 seconds until the status flips to `'ready'` or `'failed'` (no SSE for ingestion in v0.1; SSE is reserved for chat).
4. WHEN the user has zero documents, THEN the response SHALL be `{"data": [], "error": null}` (HTTP 200), not an error.
5. The `GET /api/documents/{id}` endpoint SHALL return HTTP 404 if the document does not exist OR belongs to a different user — the response SHALL NOT differentiate "does not exist" from "belongs to someone else" (per OWASP best practice on enumeration).
6. WHEN the user is over their plan's document quota, THEN `GET /api/documents` SHALL still succeed (read access is not gated by quota); only writes are gated.

---

### Requirement 11 — Document deletion (DPDP cascade)

**User Story:** As a user exercising my DPDP right-to-erasure for a single document, I want one click to atomically delete the PDF in R2, all chunks in pgvector, and an audit-log entry of the deletion, so that there is no residual data and no manual operator step required.

#### Acceptance Criteria

1. WHEN the client calls `DELETE /api/documents/{id}` with a valid Clerk session, AND the document belongs to the authenticated user, THEN the backend SHALL execute the following Saga (R2 is not transactional with Postgres):
   - **Step (a)** — delete the R2 object at `users/{user_id}/{document_id}.pdf`. If this step fails, the Saga aborts and no DB or Langfuse mutation occurs.
   - **Step (b)** — inside a single Postgres transaction, delete the `documents` row (which cascades to `chunks` via `ON DELETE CASCADE`) AND insert one `audit_events` row recording `(user_id, action='document_delete', document_id, occurred_at)`.
   - **Step (c)** — call the Langfuse delete-by-tag API to purge any traces tagged with this `document_id` (per `product.md` Flow 4). Failure here is logged at `WARN` and reconciled by a daily sweeper, not raised to the user.
2. IF Step (a) (the R2 delete) fails, THEN the `documents` row SHALL remain, no audit-log entry SHALL be written, and the response SHALL be `{"error": {"code": "delete_failed", "message": "..."}}` with HTTP 502.
2a. IF Step (a) succeeds but Step (b) (the Postgres transaction) fails, THEN the backend SHALL log a P0 reconciliation event tagged with `(user_id, document_id)` — the R2 object is gone but DB state is stale; the janitor SHALL detect this within 5 minutes and complete the cleanup.
3. WHEN the document does not exist OR belongs to another user, THEN the response SHALL be HTTP 404 (per R10.5) and no R2 or DB action SHALL occur.
4. The `chunks` table SHALL declare `document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE` so chunk cleanup is enforced by the schema, not by application code.
5. The audit-log entry SHALL be retained for 90 days, then purged by a separate scheduled job (out of scope for this spec; tracked in `quota-and-dpdp`).
6. The user-level "delete all my data" cascade is **out of scope for this spec** (lives in `quota-and-dpdp`); this requirement covers per-document deletion only.

---

### Requirement 12 — Quota & usage metering

**User Story:** As a user on the free tier (or paid tier), I want a successful upload to count exactly one against my document quota and ingestion to record a `usage_events` row, so that my quota widget is always accurate, and ingestion-time LLM cost (contextual prefix) is metered for v0.2 paid-tier billing-readiness.

#### Acceptance Criteria

1. BEFORE writing the `documents` row, the upload handler SHALL check the user's document-quota via `services/usage.check_quota(user_id, kind='document')`; if the quota is exhausted, the response SHALL be `{"error": {"code": "quota_exceeded", "kind": "documents", "message": "..."}}` with HTTP 402 (Payment Required) and no R2 object or `documents` row SHALL be created.
1a. WHEN the `documents` row is inserted, THEN the upload handler SHALL also insert a `usage_events` row with `event_type='document_consumed'`, `model=NULL`, in the same Postgres transaction as the `documents` row write — so quota accounting is symmetric with the refund in R12.4 and an interrupted ingestion never leaves a `documents` row without a corresponding consumption event.
2. The quota check SHALL run AFTER auth (`Depends(current_user)`) and AFTER rate-limiting (`Depends(rate_limit)`) but BEFORE any R2 or DB write — per `code-standards.md` §FastAPI.
3. WHEN ingestion completes (sync or async, success or contextual-prefix-skipped), THEN the system SHALL insert one `usage_events` row with `event_type='ingestion'`, `model='gemini-2.5-flash'` (or NULL if contextual prefix was skipped entirely), `tokens_in`, `tokens_out`, and `cost_usd_micro`.
4. WHEN ingestion fails, THEN the `usage_events` row SHALL still be inserted (so partial cost is metered) and document-quota SHALL be **refunded** by inserting a compensating `usage_events` row with `event_type='quota_refund'`.
5. The `users.plan` column SHALL be the source of truth for quota limits; v0.1 free plan SHALL be 5 documents (per product.md pricing table).
6. The metering schema SHALL match `context/spec.md` §5.3 exactly so the v0.2 Dodo Payments integration is a non-refactor — adding `subscriptions` and `webhook/dodo` SHALL be additive.

---

### Requirement 13 — Observability for ingestion

**User Story:** As the operator, I want one Langfuse trace per ingestion plus structlog timing per pipeline stage, so that I can answer "where did the 30 seconds go?" for a slow ingestion and "which stage failed?" for a failed one without redeploying.

#### Acceptance Criteria

1. WHEN ingestion starts, THEN the system SHALL open one Langfuse trace named `ingest_document` with attributes `(user_id, document_id, page_count, byte_size, ingestion_mode)`; the trace SHALL be closed when ingestion ends (success or failure).
2. WHEN each pipeline stage runs (parse, chunk, contextual_prefix, embed, pgvector_write), THEN the system SHALL emit one structlog event with fields `(stage, duration_ms, document_id, user_id, chunk_count_in, chunk_count_out)`.
3. WHEN a contextual-prefix call is made, THEN it SHALL be wrapped in a Langfuse span via `core/observability.py @trace_llm_call` carrying `(prompt_version='contextual.v1', model, tokens_in, tokens_out, cost_usd_micro)`.
4. WHEN ingestion fails, THEN the `failure_reason` SHALL be present in the Langfuse trace AND in the Sentry error AND in the `documents.failure_reason` column — three independent surfaces, all consistent.
5. The final structlog event SHALL include `total_duration_ms`, `chunk_count_total`, and `embedding_dimensions=768`; this is what dashboards key off.
6. NO secrets (R2 keys, provider keys, Clerk JWT) SHALL appear in any log line or trace attribute; the structlog processor SHALL strip them by configuration.

---

### Requirement 14 — Security hardening

**User Story:** As the security-auditor, I need the ingestion path to assume every uploaded PDF is hostile, so that PyMuPDF parsing cannot be turned into RCE, SSRF, or a denial-of-service against the HF Space, and so that the OWASP LLM Top 10 mitigations from `context/spec.md` §8 hold for the ingestion surface.

#### Acceptance Criteria

1. PDF parsing SHALL run in a **subprocess** with `setrlimit` configured for `RLIMIT_AS = 1 GB` and `RLIMIT_CPU = 60 s`; the parent process SHALL kill the subprocess if the wall clock exceeds 60 s.
2. The PDF parser SHALL NOT make any outbound HTTP request during parsing — PDFs containing remote resource references (XFA, embedded URLs) SHALL have those references ignored, not fetched. (SSRF mitigation per spec §8.2.)
3. File-type validation at the server SHALL use **magic-byte sniffing** (first 8 bytes), not the user-supplied `Content-Type` header or filename extension; non-PDF bytes SHALL be rejected with HTTP 415.
4. ALL DB writes during ingestion SHALL use SQLAlchemy parameterized queries; no `f"INSERT ..."` strings anywhere in `rag/` or `services/`.
5. The Inngest webhook endpoint that triggers async ingestion SHALL verify HMAC signatures using the Inngest signing secret; unsigned or wrong-signature requests SHALL return HTTP 401.
6. The contextual-prefix prompt SHALL wrap the chunk content in `<context>...</context>` tags so that prompt-injection attempts in the PDF cannot redefine the prefix prompt's instructions (LLM01 mitigation per spec §8.1).
7. Provider API keys SHALL be loaded from `pydantic-settings`-backed env vars only and SHALL NEVER appear in code, logs, traces, or error messages.
8. The R2 client SHALL use **per-user prefix isolation** (`users/{user_id}/`) so that an accidentally exposed object key cannot reach across users; the R2 client interface SHALL refuse to operate on a key whose prefix does not match the caller's `user_id`.

> **Scope note**: LLM05 (Improper Output Handling) from OWASP LLM Top 10 is **out of scope for ingestion** — output handling lives in the `chat-ui` (markdown sanitization via `react-markdown` + `rehype-sanitize`) and `qa-agent` (output sanitizer in `core/security.py`) specs. Ingestion only writes data; it never renders LLM output to a user surface.

---

## Non-Functional Requirements

### Performance

- **Sync ingestion latency**: ≤ 30 seconds p95 for a 50-page PDF on HF Space CPU Basic (16 GB RAM).
- **Async ingestion latency**: ≤ 3 minutes p95 for a 300-page PDF.
- **Per-chunk embedding latency**: < 50 ms p95 (in-container, batched).
- **Upload-phase response time**: ≤ 2 seconds p95 (the bytes-to-R2 phase, excluding the ingestion pipeline).
- **Embedding model cold start**: ≤ 30 seconds at HF Space wake (mitigated by Singleton load + 25-minute cron ping per `tech.md`).
- **pgvector growth budget**: a single 50-page PDF SHALL produce ≤ 50 chunks; a 300-page PDF SHALL produce ≤ 300 chunks; this caps Supabase storage at ~5M chunks for the 1,000-user v0.2 capacity (per product.md "Capacity & scale targets").

### Security

- **Cross-tenant isolation** is the highest-severity invariant and is enforced at three layers: (1) `WHERE user_id = $1` in every chunk query; (2) `(user_id, document_id)` denormalization on every chunk row; (3) the mandatory CI integration test in R8.2.
- **DPDP residency**: PDFs are stored only in Cloudflare R2 with India-edge endpoint configured; chunks are stored only in Supabase Postgres in the Mumbai region.
- **DPDP right-to-erasure (per-document)**: R2 + chunks + audit-log atomically in one transaction (R11).
- **Threat model coverage**: the OWASP LLM Top 10 items applicable to ingestion (LLM01 prompt injection from PDF content, LLM02 sensitive info disclosure via chunks, LLM05 improper output handling, LLM10 unbounded consumption via parser DoS) all have explicit mitigations in R14.
- **Subprocess isolation**: PyMuPDF runs out-of-process with rlimits (R14.1) — file-upload RCE cannot escalate to the FastAPI process.

### Reliability

- **Idempotency**: re-running the Inngest worker for the same `document_id` SHALL NOT produce duplicate chunks (R4.5).
- **Atomicity**: chunk writes for a single document SHALL be all-or-nothing (R7.6); failed ingestion SHALL leave no orphan chunks (R9.3).
- **Janitor convergence**: stuck `'ingesting'` rows older than 5 minutes SHALL converge to `'failed'` via the cron janitor (R9.5).
- **Failover transparency**: contextual-prefix LLM failure SHALL degrade to identity (R6.4) — ingestion SHALL NOT fail because Gemini is down; the embedding step is the only hard dependency.
- **Quota refund on failure**: failed ingestion SHALL refund the document quota slot via a compensating `usage_events` row (R12.4) so that users do not lose a quota slot to a partial failure.
- **No silent partial state**: every failure mode results in either a fully-ready document or a `'failed'` row with a structured `failure_reason`; the chat router refuses to retrieve from non-`'ready'` documents (R9.4).

### Usability

- **Pre-upload feedback is instant**: client-side validation rejects unsuitable PDFs in < 200 ms before the network call (R1).
- **Reject messages are exact and actionable**: the strings in R1.2/1.3/1.4/1.5 are user-facing copy and SHALL match the design system's empty-state and error-state patterns from `context/design.md` §10–§11.
- **Status is observable, not silent**: the user always sees one of `ingesting | ready | failed`; the failure state always carries a `failure_reason` that the UI maps to a human message.
- **Upload is resumable in spirit**: a duplicate-by-SHA-256 (R3) returns the existing document so a network glitch + retry does not waste a quota slot or require manual cleanup.
- **No surprise quota consumption**: any ingestion failure refunds the quota slot (R12.4); any client-side rejection (R1) consumes neither bandwidth nor quota.
- **Accessibility**: error toasts and document-list status indicators SHALL meet WCAG 2.2 AA (per `tech.md` §Compatibility) — non-color-only status (icon + text), keyboard-accessible delete confirmation.

---

## Out of scope (explicit non-goals for this spec)

| Item | Where it lives instead |
|---|---|
| OCR for scanned PDFs | v0.2 roadmap (LlamaParse premium); client-side rejection in R1.5 is the v0.1 stopgap. |
| Hindi UI strings | v0.2 (Geist + Noto Sans Devanagari); ingestion pipeline already accepts Hindi text-layer PDFs at the parser level. |
| Multi-tenant team workspaces | v0.2; v0.1 is single-tenant per-user only. |
| User-level "delete all my data" cascade | `quota-and-dpdp` spec; this spec covers per-document deletion (R11) only. |
| Quota widget UI | `chat-ui` and `quota-and-dpdp` specs; this spec writes the metering data they read. |
| QA pipeline (retrieve, rerank, generate) | `qa-agent` spec; this spec produces the chunks that spec retrieves. |
| Citation rendering & PDF highlighting | `chat-ui` and `pdf-viewer-citations` specs; this spec only guarantees chunk-level page metadata. |
| Semantic chunking upgrade | v0.2; v0.1 ships with the recursive character splitter (R5.3). |
| Payments / subscriptions | v0.2; v0.1 schema is payment-ready but no `/api/webhook/dodo`. |

---

## Cross-references

- **Codebase analysis summary**: At time of writing, `apps/` and `packages/` directories do not yet exist — this is a greenfield spec. The only existing source code in the repo is under `evals/` (golden set, Ragas runner, Promptfoo provider, DeepEval suite) which is the eval scaffold and is **not reused** by ingestion. Steering documents, ADRs (0001–0005), and `context/spec.md` are the only canonical inputs. Design phase will create `apps/api/src/rag/`, `apps/api/src/models/`, `apps/api/src/services/storage.py`, `apps/api/src/api/routers/documents.py`, and `apps/api/src/workers/ingest_worker.py` per the structure in `.claude/steering/structure.md` §Directory Organization.
- **Steering**: `product.md` §"Core user flows" Flow 1 + Flow 4, §"Most complex parts technically" #1 + #4, §"Risks" cross-tenant + pgvector quota; `tech.md` §Backend layout, §Data Storage, §Performance Requirements, §Security & Compliance; `structure.md` §Directory Organization, §Module Boundaries, §Design Patterns (Singleton, Adapter, Facade).
- **Canonical spec**: `context/spec.md` §3 Stories 1+5, §4 Inputs/Outputs/Failure modes, §5.2 lifecycle, §5.3 schema, §5.4 chunking, §8 OWASP LLM Top 10 + non-LLM threats, §11 Phase 4 deliverable.
- **ADRs**: ADR-0001 (pgvector on Supabase), ADR-0005 (inline citation markers — page metadata invariant from R5).
- **Downstream specs that depend on this**: `qa-agent` (retrieves from `chunks`), `chat-ui` (lists `documents`), `pdf-viewer-citations` (uses page metadata), `quota-and-dpdp` (extends deletion cascade), `observability-and-security` (instruments the spans defined in R13).

---

## Approval

- [ ] Reviewed by user (`/spec-requirements` approval gate)
- [ ] Validated by `spec-requirements-validator` (PASS / NEEDS_IMPROVEMENT / MAJOR_ISSUES)
- [ ] Promoted to `/spec-design document-ingestion`
