# Design Document

**Feature**: `document-ingestion`
**Spec phase**: 2 / 4 (design)
**Owner**: Biswajit
**Last updated**: 2026-05-09
**Status**: 🟡 Draft — pending user approval
**Requirements**: [`requirements.md`](./requirements.md)
**ADRs added by this design**: [ADR-0006](../../../docs/adr/0006-page-bound-chunking.md)
**Runbook**: [`docs/runbooks/document-ingestion.md`](../../../docs/runbooks/document-ingestion.md)

---

## Overview

This design implements the RAG backbone of DocuMentor — the path **client-side validation → R2 upload → page-aware chunking → contextual prefix → 768-d embeddings → pgvector + HNSW** — and the document lifecycle (`ingesting → ready | failed`), per-user dedup, cross-tenant isolation, the per-document DPDP deletion cascade, and quota/usage metering.

It addresses every requirement R1–R14 in `requirements.md` and locks in two cross-cutting patterns the rest of v0.1 will inherit:

1. The **R2 ↔ Postgres Saga pattern** for any operation that mutates both the object store and the database (used here in upload R2 and per-document delete R11; will be reused by `quota-and-dpdp` user-level cascade).
2. The **single-tenant SQL filter invariant** (`WHERE user_id = $1`) enforced by integration test, used here for `chunks` retrieval and document listing (will be reused by `qa-agent`).

The functional surface is small but **three classes of failure are hard blockers** and the design treats them as first-class invariants, not as edge cases:
- a missing `WHERE user_id = $1` leaks documents across tenants → enforced by R8 + a mandatory CI integration test
- a wrong page number per chunk produces a fabricated citation → enforced by page-bound chunking (ADR-0006) and a parser unit test on a known-fixture PDF
- a partial deletion violates DPDP right-to-erasure → enforced by the documented Saga in R11.1 with P0 reconciliation logging

---

## Steering Document Alignment

### Technical Standards (`tech.md`)

| Steering directive | How this design honors it |
|---|---|
| Python 3.12 · `ruff` · `mypy --strict` · type hints on every signature | All new modules ship with full type annotations; `Mapped[...]` API on SQLAlchemy 2.x; Pydantic v2 schemas for every router I/O. |
| FastAPI: one router per domain, `Depends(current_user)` on every protected route, quota/rate-limit `Depends` after auth, request/response models in `schemas/` (never inline) | `apps/api/src/api/routers/documents.py` is the only router this spec adds. The dependency chain is `current_user → rate_limit → check_quota` (Chain of Responsibility per `structure.md`). Schemas live in `schemas/documents.py`. |
| LangGraph: nodes are pure, never import provider SDKs | Ingestion is **not** a LangGraph pipeline — it is a linear orchestrator in `rag/ingest.py`. Per `structure.md` "Template Method" pattern: skeleton in one file, each step in its own file. The contextual-prefix LLM call goes through `core/llm_router.py` (R6.2). |
| pgvector on Supabase, HNSW, `(user_id, document_id)` filter, `WHERE user_id = $1` enforced at SQL layer | R7.5 + R8 implement this exactly; mandatory CI integration test in `tests/integration/test_cross_tenant_isolation.py` (R8.3). ADR-0001 is the load-bearing decision. |
| `bge-base-en-v1.5` local Singleton at startup | Loaded in `main.py` lifespan; health check fails if load fails (R7.1–R7.2). Singleton pattern per `structure.md` "Creational/Singleton" section. |
| PyMuPDF in subprocess with rlimits | `rag/parser.py` runs PyMuPDF in a `multiprocessing.Process` worker with `RLIMIT_AS=1 GB`, `RLIMIT_CPU=60s`, parent enforces wall-clock kill (R14.1). |
| Inngest for async ingestion (durable retries, cron, observability) | `workers/ingest_worker.py` for the > 50-page path (R4.2); `workers/janitor.py` for stuck-row cleanup (R9.5). |
| Cloudflare R2 (`$0` egress, India edge), per-user prefix isolation | `services/storage.py` is the Adapter (per `structure.md` "Structural/Adapter"); object keys derived only from `(user_id, document_id)`; client refuses operations on a key whose prefix does not match the caller's `user_id` (R14.8). |
| `structlog` JSON logs; never `print` | `core/logging.py` configures structlog at startup; every pipeline stage emits one event with `(stage, duration_ms, …)` (R13.2). |
| Errors return `{"error": {"code": str, "message": str}}` | Every 4xx/5xx response in this spec uses this shape (R2.1, R2.4, R10.5, R11.2, R12.1). |
| Streaming endpoints return EventSourceResponse with final SSE event carrying trace_id | **Not applicable** — ingestion has no streaming endpoint in v0.1. The chat router does. The polling pattern in R10.3 is the v0.1 substitute for ingestion progress. |

### Project Structure (`structure.md`)

| Steering directive | How this design honors it |
|---|---|
| `api/routers/` one router per domain; routers do not import each other | Only `documents.py` is added. It calls `services/`, `rag/`, `models/` — never `chat.py` (which doesn't exist yet) or any other router. |
| `agents/` LangGraph; nodes do not import provider SDKs | Untouched by this spec — ingestion is `rag/`, not `agents/`. |
| `rag/` ingestion only; never touches HTTP or auth | `rag/ingest.py`, `rag/parser.py`, `rag/chunker.py`, `rag/contextual.py`, `rag/embed.py` — none of these import `fastapi`, `Clerk`, or `structlog.bind_contextvars`. They take typed inputs and return typed outputs. The router/worker is the only place that calls them. |
| `core/` cross-cutting: config, db, llm_router, logging, observability, security | This spec adds `core/config.py`, `core/db.py`, `core/llm_router.py`, `core/logging.py`, `core/observability.py`, `core/security.py` (some are minimal in v0.1; `chat-ui` and `qa-agent` will extend them). |
| `models/` SQLAlchemy single source of schema truth | `models/user.py`, `models/document.py`, `models/chunk.py`, `models/usage_event.py`, `models/audit_event.py`. |
| `schemas/` Pydantic request/response, never inline | `schemas/documents.py` for upload/list/delete payloads. |
| `services/` stateful integrations | `services/storage.py` (R2 Adapter), `services/usage.py` (quota/metering Adapter). |
| `workers/` Inngest functions | `workers/ingest_worker.py` (async path), `workers/janitor.py` (stuck-row cron). |
| `prompts/` versioned Markdown; never edit in place | `prompts/contextual.v1.md` for the contextual prefix; mirrored to repo-root `prompts/` per `code-standards.md`. |
| `tests/integration/` cross-tenant isolation (CI gate) | `tests/integration/test_cross_tenant_isolation.py` is the mandatory gate (R8.3). |
| `kebab-case` for spec/bug names; `snake_case.py` for Python; `kebab-case.tsx` for TS | Followed: spec is `document-ingestion`, modules are `document.py`/`ingest_worker.py`, frontend component is `upload-zone.tsx`. |
| File size ≤ 300 lines for application code; LangGraph nodes ≤ 80 | Every new module fits this budget by design — see Component Definitions for line estimates. |

---

## Code Reuse Analysis

### Existing Components to Leverage

This is a **greenfield feature for `apps/api/`** — `apps/`, `packages/`, and `infra/` do not yet exist in the repository. The only existing source code is in `evals/`, which is the eval suite and is **not directly reused** by ingestion (eval calls a downstream `qa-agent` endpoint that doesn't exist yet). No `apps/api/src/` modules exist to reuse.

| Existing artifact | How this spec uses it |
|---|---|
| **`evals/loader.py`** (`Citation`, `GoldenRow` dataclasses) | NOT imported by ingestion. Conceptually informs the shape of `schemas/documents.py.CitationOut` (used downstream in `qa-agent`), but the API uses Pydantic models, not the eval frozen dataclasses. We do not import across the `evals/` ↔ `apps/api/` boundary. |
| **`evals/thresholds.py`** (`RERANK_GATE = 0.65`, `NOT_FOUND_SENTINEL`) | NOT used by ingestion. Reserved for `qa-agent`. |
| **`evals/golden_v1.jsonl`** | NOT used by ingestion. The fixture PDFs referenced by golden rows are read by ingestion *tests* (parser/chunker fixtures), but the golden set is the eval contract for `qa-agent`, not ingestion. |
| **`docs/adr/0001-pgvector-over-pinecone.md`** | Locked accepted decision. This design depends on it directly (R7.5 HNSW + B-tree on pgvector). Linked from "Architecture Decision Records" below. |
| **`.claude/steering/structure.md` Design Patterns table** | Singleton (embedding model, settings, DB engine, R2 client), Adapter (`services/storage.py`, `services/usage.py`), Facade (`rag/ingest.py`), Decorator (`@trace_llm_call`, FastAPI `Depends`), Strategy (`BgeEmbedder` + future `BgeM3Embedder`), Template Method (ingest pipeline skeleton), State (`documents.status`), Chain of Responsibility (`Depends` chain) — every named pattern is realized in this design. |

### Integration Points

| Integration point | How this feature connects |
|---|---|
| **Clerk auth** | Via `Depends(current_user)` in `api/deps.py`; this spec creates `deps.py` (it is the first protected route). The `users` table mirrors Clerk user_ids; first-login provisioning is a v0.1 concern but is **out of scope for this spec** — see "What's Explicitly NOT Changing" below; tracked as a prerequisite task in `/spec-tasks`. |
| **Cloudflare R2** | Via `services/storage.py` Adapter — the only place `boto3` is imported. Per-user prefix `users/{user_id}/{document_id}.pdf`. |
| **Supabase Postgres + pgvector** | Via `core/db.py` async SQLAlchemy engine (Singleton). Migration `001_documents_chunks.sql` creates `users`, `documents`, `chunks`, `usage_events`, `audit_events` tables in a single transaction. |
| **LiteLLM (Gemini → Groq → Cerebras)** | Via `core/llm_router.py` Facade for the contextual-prefix call (R6.1–R6.2). This is the first feature to land the LLM router; `qa-agent` extends it. |
| **Inngest** | Via `workers/ingest_worker.py` (async ingestion event handler) and `workers/janitor.py` (cron). HMAC verification on inbound webhook (R14.5). |
| **Langfuse** | Via `core/observability.py` `@trace_llm_call` Decorator on the contextual-prefix call (R13.3); one trace per ingestion (R13.1). |
| **Sentry** | Via `core/observability.py` Sentry SDK init at startup; uncaught exceptions in ingestion auto-report (R13.4). |
| **Frontend (`apps/web`)** | The upload dropzone in `apps/web/components/widgets/upload-zone.tsx` (R1) calls `POST /api/documents/upload` via the Next.js proxy `apps/web/app/api/documents/upload/route.ts`. The proxy is a thin pass-through per `code-standards.md` §API Routes. |

---

## Delta from Existing System

**N/A — greenfield.** No existing `apps/api/src/` modules are modified by this design. No existing API contract is changed (none exists). No data migration is required (the schema is created from empty by this spec's migration).

The single non-greenfield touch surface is the addition of a Next.js proxy route at `apps/web/app/api/documents/upload/route.ts` and a frontend widget — both also greenfield in this repo (`apps/web/` does not yet exist either).

The ingestion test fixtures will reuse `evals/golden_v1.jsonl`'s referenced fixture PDFs (read-only) for parser correctness tests — this is an additive, read-only dependency on `evals/` and does not modify it.

**What's Explicitly NOT Changing**:
- Clerk webhook for first-login user-row provisioning is **out of scope** — provisioning happens lazily on first authenticated request (`api/deps.py.current_user` upserts the `users` row if missing). This is documented in R12 prereqs but the user-provisioning logic itself is a `chat-ui` / auth concern.
- The `qa-agent` LangGraph pipeline is untouched — this spec only writes the `chunks` table that `qa-agent` will retrieve from.
- The `chat-ui` quota widget is untouched — this spec writes `usage_events` rows that the widget will read.
- `evals/` is untouched — it operates against the future `/api/chat` endpoint, not against ingestion.
- `prompts/answer.v3.md` (chat answer prompt) is untouched — this spec only adds `prompts/contextual.v1.md`.

---

## Architecture

### High-level component diagram

```mermaid
graph TD
    subgraph Browser["Browser (apps/web — Next.js 15)"]
        UZ["UploadZone widget<br/>(R1: client-side validation)"]
        DL["Document list page<br/>(R10: listing + status)"]
    end

    subgraph NextProxy["Next.js proxy (apps/web/app/api/*)"]
        PROXY["upload/route.ts · documents/route.ts<br/>(thin pass-through, validates Clerk session)"]
    end

    subgraph FastAPI["FastAPI on HF Space (apps/api)"]
        DEPS["api/deps.py<br/>current_user → rate_limit → check_quota"]
        DOCROUTE["api/routers/documents.py<br/>POST /upload · GET /· DELETE /id"]
        INGEST["rag/ingest.py — Facade<br/>parse → chunk → contextual → embed → write"]
        PARSER["rag/parser.py<br/>(PyMuPDF subprocess + rlimits)"]
        CHUNKER["rag/chunker.py<br/>page-bound 1000/150"]
        CONTEXTUAL["rag/contextual.py<br/>(degrades to identity on LLM failure)"]
        EMBED["rag/embed.py<br/>(bge-base-en-v1.5 Singleton)"]
        WORKER["workers/ingest_worker.py<br/>(Inngest async path)"]
        JANITOR["workers/janitor.py<br/>(5-min cron, stuck rows)"]
        STORAGE["services/storage.py<br/>(R2 Adapter, per-user prefix)"]
        USAGE["services/usage.py<br/>(quota check + usage_events)"]
        ROUTER["core/llm_router.py<br/>(LiteLLM Facade)"]
        OBS["core/observability.py<br/>(Langfuse trace + structlog)"]
    end

    subgraph External["External services"]
        CLERK[("Clerk auth")]
        R2[("Cloudflare R2<br/>India edge")]
        PG[("Supabase Postgres<br/>+ pgvector HNSW<br/>Mumbai")]
        INNGEST[("Inngest<br/>durable jobs + cron")]
        LITE[("LiteLLM<br/>Gemini → Groq → Cerebras")]
        LF[("Langfuse<br/>traces + LLM-as-judge")]
        SENTRY[("Sentry")]
    end

    UZ --> PROXY
    DL --> PROXY
    PROXY --> DEPS
    DEPS --> CLERK
    DEPS --> DOCROUTE
    DOCROUTE --> STORAGE
    DOCROUTE --> USAGE
    DOCROUTE --> INGEST
    DOCROUTE -. ">50 pages: emit Inngest event" .-> INNGEST
    INNGEST --> WORKER
    WORKER --> INGEST
    JANITOR --> PG
    INGEST --> PARSER
    INGEST --> CHUNKER
    INGEST --> CONTEXTUAL
    INGEST --> EMBED
    INGEST --> PG
    STORAGE --> R2
    USAGE --> PG
    CONTEXTUAL --> ROUTER
    ROUTER --> LITE
    ROUTER --> LF
    OBS --> LF
    OBS --> SENTRY
    INGEST --> OBS
    DOCROUTE --> OBS
```

### Sync-path lifecycle (≤ 50 pages)

```mermaid
sequenceDiagram
    autonumber
    participant W as Browser (UploadZone)
    participant P as Next.js proxy
    participant R as FastAPI router (documents.py)
    participant Q as services/usage
    participant S as services/storage (R2)
    participant DB as Postgres
    participant I as rag/ingest
    participant L as core/llm_router
    participant O as core/observability

    W->>W: pdf.js text-layer + size + page-count check (R1)
    W->>W: SHA-256 over file bytes (R1.7)
    W->>P: POST /api/documents/upload {file, page_count, sha256}
    P->>P: Validate Clerk session
    P->>R: Forward request
    R->>R: Depends(current_user) → rate_limit → check_quota (R12.1, R12.2)
    Note over R,DB: Pre-write dedup check
    R->>DB: SELECT id, status FROM documents WHERE user_id=$1 AND sha256=$2
    alt duplicate exists
        R-->>P: 200 {data: {document_id, status, duplicate_of_existing: true}, error: null}  (R3.2)
    else no duplicate
        R->>S: upload_pdf(user_id, document_id, bytes) → r2_key (R2.2)
        alt R2 upload fails
            R-->>P: 502 upload_failed (R2.4)
        else R2 ok
            R->>DB: BEGIN; INSERT documents(...); INSERT usage_events(document_consumed); COMMIT (R2.3, R12.1a)
            alt DB insert fails
                R->>S: compensating delete_object(r2_key)  (R2.4a)
                R-->>P: 502 upload_failed
            else DB ok
                R->>O: open Langfuse trace ingest_document (R13.1)
                R->>I: ingest_document(user_id, document_id, r2_key, page_count)
                I->>I: parse → chunk → for each chunk: contextual via L (R6.1)
                I->>L: complete(prompt=contextual.v1, model=gemini-2.5-flash) — Decorator @trace_llm_call (R13.3)
                I->>I: embed batch (bge-base-en-v1.5, 32-batch, R7.3)
                I->>DB: BEGIN; bulk INSERT chunks; UPDATE documents SET status='ready'; INSERT usage_events; COMMIT (R7.6, R9.2)
                alt ingestion fails (parse_error / embedding_oom / pgvector_quota / etc.)
                    I->>DB: BEGIN; UPDATE documents SET status='failed', failure_reason=...; DELETE chunks WHERE document_id=$1; INSERT usage_events(quota_refund); COMMIT (R9.3, R12.4)
                end
                R->>O: close Langfuse trace
                R-->>P: 200 {data: {document_id, status: 'ready' | 'failed'}, error: null}  (R2.5, R4.1)
            end
        end
    end
    P-->>W: response
```

### Async-path lifecycle (> 50 pages)

```mermaid
sequenceDiagram
    autonumber
    participant R as FastAPI router
    participant I as Inngest
    participant W as workers/ingest_worker.py
    participant ING as rag/ingest
    participant DB as Postgres

    R->>R: same upload steps; status='ingesting' on insert
    R->>I: emit "ingest.requested" {document_id, user_id, r2_key}, idempotency_key=document_id (R4.4)
    R-->>R: respond 200 status=ingesting, ingestion_mode=async (R4.2)
    I->>W: invoke worker (HMAC-signed webhook, R14.5)
    W->>DB: SELECT 1 FROM chunks WHERE document_id=$1 LIMIT 1  (R4.5 idempotency)
    alt chunks already exist
        W->>W: exit, no-op
    else fresh run
        W->>ING: ingest_document(...)
        ING->>DB: writes (same as sync path)
    end
    Note over W,DB: On Inngest retry exhaustion → flip status='failed' + failure_reason (R4.7)
    Note over DB: Janitor cron every 5 min: rows where status='ingesting' AND created_at < now()-5min → 'failed' + ingestion_timeout (R9.5)
```

### Per-document delete Saga (R11)

```mermaid
sequenceDiagram
    autonumber
    participant W as Browser
    participant R as FastAPI router (DELETE /id)
    participant S as services/storage
    participant DB as Postgres
    participant LF as Langfuse

    W->>R: DELETE /api/documents/{id}
    R->>R: Depends(current_user); SELECT documents WHERE id=$1 AND user_id=$2
    alt 404 (not found OR not owned)
        R-->>W: 404 (R10.5, R11.3)
    else owned
        R->>S: delete_object(r2_key)  Step (a)
        alt R2 fails
            R-->>W: 502 delete_failed (R11.2)
        else R2 ok
            R->>DB: BEGIN; DELETE FROM documents WHERE id=$1 (cascades to chunks); INSERT audit_events; COMMIT  Step (b)
            alt DB tx fails
                R->>R: log P0 reconciliation event (orphan-DB) (R11.2a)
                R-->>W: 500 reconciliation_pending
            else DB ok
                R->>LF: Langfuse delete-by-tag(document_id) — fire-and-forget (R11.1 step c)
                R-->>W: 204 No Content
            end
        end
    end
```

---

## Components and Interfaces

> File-by-file: each module's responsibility, public interface, dependencies, and the requirement(s) it covers.

### `apps/api/src/api/routers/documents.py` (~220 lines)
- **Purpose**: HTTP surface for upload, list, get-by-id, delete. Thin handlers — every step delegates to a service or to `rag/ingest`.
- **Public endpoints**: `POST /api/documents/upload`, `GET /api/documents`, `GET /api/documents/{id}`, `DELETE /api/documents/{id}`. See "API Contracts" below for full shapes.
- **Dependencies**: `Depends(current_user)`, `Depends(rate_limit)`, `Depends(check_quota)` (composed in `api/deps.py`); `services.storage`, `services.usage`, `rag.ingest`, `core.observability`, `core.db`.
- **Requirements covered**: R2, R3, R4 (sync branch + Inngest emit), R10, R11, R12.
- **Reuses**: `code-standards.md` §FastAPI dependency-chain pattern; `structure.md` "Chain of Responsibility" pattern.

### `apps/api/src/api/deps.py` (~120 lines)
- **Purpose**: composable FastAPI dependencies. `current_user` validates Clerk JWT, lazy-upserts the `users` row, returns a typed `User`. `rate_limit` consumes from Upstash Redis token bucket. `check_quota` reads `users.plan` + counts active documents and recent usage events.
- **Public dependencies**: `current_user(request) -> User`, `rate_limit(user: User = Depends(current_user))`, `check_quota(kind: Literal['document', 'question'], user: User = Depends(rate_limit)) -> None`.
- **Dependencies**: `clerk-backend-sdk`, `upstash-redis` (via `services/usage`), `core.db`.
- **Requirements covered**: R12.2 ordering invariant; R10.6 read-quota exception (only writes are gated).
- **Note**: this file is added by this spec because ingestion is the first protected feature. `chat-ui` extends it; `qa-agent` consumes it.

### `apps/api/src/services/storage.py` (~140 lines, Adapter pattern per `structure.md`)
- **Purpose**: domain interface over the Cloudflare R2 (S3-compatible) `boto3` client. The only file in `apps/api/` that imports `boto3`.
- **Public interface**:
  ```python
  async def upload_pdf(user_id: UUID, document_id: UUID, body: bytes) -> str  # returns r2_key
  async def delete_object(r2_key: str, *, expected_user_id: UUID) -> None
  async def list_user_objects(user_id: UUID) -> list[str]  # used by quota-and-dpdp later
  ```
- **Dependencies**: `boto3`, `core.config` (for R2 endpoint, access key, region).
- **Requirements covered**: R2.2, R2.7, R11.1 step (a), R14.8.
- **Invariant**: `delete_object` raises `R2KeyMismatch` if the key prefix doesn't match `expected_user_id` — defense-in-depth on the per-user prefix.

### `apps/api/src/services/usage.py` (~150 lines, Adapter pattern)
- **Purpose**: domain interface over Postgres `usage_events` + Upstash Redis token-bucket rate-limit primitives.
- **Public interface**:
  ```python
  async def check_quota(user_id: UUID, kind: Literal['document', 'question']) -> None  # raises QuotaExceeded
  async def record_event(user_id: UUID, event_type: str, *, model: str | None, tokens_in: int = 0, tokens_out: int = 0, cost_usd_micro: int = 0) -> None
  async def refund_quota(user_id: UUID, kind: Literal['document', 'question']) -> None
  async def consume_quota(user_id: UUID, kind: Literal['document', 'question']) -> None
  ```
- **Dependencies**: `core.db`, `upstash-redis`.
- **Requirements covered**: R12.1, R12.1a, R12.3, R12.4, R12.5.
- **Quota math**: `documents` quota = `count(documents WHERE user_id=$1 AND deleted_at IS NULL)`; `questions` quota = `count(usage_events WHERE user_id=$1 AND event_type='chat' AND created_at > now() - interval '30 days')`. Plan limits are read from `core.config.PLAN_LIMITS` (a typed Mapping; v0.1 free = 5 docs / 100 questions per `product.md` §9.2).

### `apps/api/src/rag/ingest.py` (~180 lines, Facade pattern per `structure.md`)
- **Purpose**: single-entry orchestrator for the full pipeline. Callable from both the sync router branch and the async Inngest worker.
- **Public interface**:
  ```python
  async def ingest_document(
      *,
      user_id: UUID,
      document_id: UUID,
      r2_key: str,
      page_count: int,
      session: AsyncSession,
  ) -> IngestResult  # {chunk_count, total_duration_ms, contextual_prefix_skipped, failure_reason | None}
  ```
- **Skeleton (Template Method per `structure.md`)**:
  1. `parse_pdf(r2_bytes) -> list[(page, text)]` (R5.1–R5.5)
  2. `chunk_pages(pages) -> list[ChunkInput]` (R5.3, R5.4)
  3. `for batch in batches(chunks, 32): contextual_prefix(batch) -> list[str | None]` (R6.1–R6.6)
  4. `embed_chunks(chunks_with_prefix) -> list[Vector768]` (R7.3)
  5. `bulk_write(session, document_id, user_id, chunks_with_embeddings) → status='ready'` (R7.6, R9.2)
  6. on any failure → `mark_failed(session, document_id, failure_reason); refund_quota(...)` (R9.3, R12.4)
- **Dependencies**: `rag.parser`, `rag.chunker`, `rag.contextual`, `rag.embed`, `models.chunk`, `services.storage` (to pull bytes), `services.usage`, `core.observability`.
- **Requirements covered**: R4.3 (sync 30s p95), R4.5 (async idempotency), R5–R7, R9.2–R9.3, R13.1–R13.5.

### `apps/api/src/rag/parser.py` (~100 lines)
- **Purpose**: PDF → list of `(page: int, text: str)` tuples. Runs PyMuPDF in a child process with rlimits.
- **Public interface**:
  ```python
  def parse_pdf(pdf_bytes: bytes, *, wall_clock_s: int = 60, rss_limit_bytes: int = 1 * 1024**3) -> list[ParsedPage]
  ```
- **Dependencies**: `pymupdf` (in subprocess only), `multiprocessing`, stdlib `resource` (for `RLIMIT_AS`, `RLIMIT_CPU`).
- **Requirements covered**: R5.1, R5.2, R5.5, R14.1, R14.2.
- **Failure modes**: subprocess timeout / OOM / parse error all raise `ParseError(reason: Literal['parse_error'])`.

### `apps/api/src/rag/chunker.py` (~120 lines)
- **Purpose**: page-aware recursive character splitter. Chunks never cross a page boundary (ADR-0006).
- **Public interface**:
  ```python
  def chunk_pages(pages: list[ParsedPage], *, target_tokens: int = 1000, overlap_tokens: int = 150) -> list[ChunkInput]
  ```
- **Dependencies**: `tiktoken` (or the bge tokenizer — see ADR-0006 Implementation Notes), no I/O.
- **Requirements covered**: R5.3, R5.4, R5.6.
- **Tokenizer choice**: see ADR-0006 — we use the embedding model's tokenizer (`bge-base-en-v1.5` uses BERT WordPiece) for chunking-input limits to ensure consistency with R5.6.

### `apps/api/src/rag/contextual.py` (~110 lines)
- **Purpose**: produce a 1–2 sentence "where this fits in the doc" prefix per chunk via Gemini 2.5 Flash; degrade to identity on LLM failure.
- **Public interface**:
  ```python
  async def contextual_prefix(chunks: list[ChunkInput], document_summary: str, *, budget_usd_micro: int = 10_000) -> list[ChunkInput]
  # returns chunks with `contextual` populated where the LLM call succeeded; None otherwise.
  ```
- **Dependencies**: `core.llm_router`, `core.observability` (for `@trace_llm_call`), `prompts/contextual.v1.md`.
- **Requirements covered**: R6.1–R6.6.
- **Per-document budget**: tracked in a local `_budget_remaining` counter; chunks past the budget are returned with `contextual=None` and the WARN event is emitted (R6.6).

### `apps/api/src/rag/embed.py` (~80 lines, Strategy + Singleton patterns)
- **Purpose**: 768-d embeddings via `BAAI/bge-base-en-v1.5` loaded once at startup.
- **Public interface**:
  ```python
  class Embedder(Protocol):
      async def embed(self, texts: list[str]) -> list[list[float]]
  class BgeEmbedder(Embedder): ...
  embedder: Embedder  # the Singleton instance, set in main.py lifespan
  ```
- **Dependencies**: `sentence-transformers` (or `transformers` + `torch`), CPU-only on HF Space.
- **Requirements covered**: R7.1, R7.3, R7.4.
- **Strategy seam**: ADR notes that `BgeM3Embedder` (1024-d, multilingual) is a future strategy; the dimension is locked at 768 for v0.1 because the `chunks.embedding` column is `vector(768)`. Switching dimensions is a v0.2 migration, not a runtime swap.

### `apps/api/src/workers/ingest_worker.py` (~100 lines)
- **Purpose**: Inngest event handler for the `> 50-page` async path.
- **Public interface**: `@inngest.create_function(...) async def handle_ingest_requested(event, step) -> dict`.
- **Dependencies**: `inngest`, `rag.ingest`, `core.db`, `core.security` (HMAC verification).
- **Requirements covered**: R4.2, R4.4, R4.5, R4.6, R4.7, R14.5.
- **Idempotency key**: `event.data.document_id` (per Inngest's idempotency model) plus a defensive `SELECT 1 FROM chunks WHERE document_id=$1 LIMIT 1` early-exit (R4.5).

### `apps/api/src/workers/janitor.py` (~70 lines)
- **Purpose**: Inngest cron, every 5 minutes, transitions stuck `ingesting` rows to `failed`.
- **Public interface**: `@inngest.create_function(cron='*/5 * * * *') async def stuck_row_janitor(event, step) -> dict`.
- **Dependencies**: `inngest`, `core.db`, `services.storage` (for orphan-R2-key reconciliation logged from R2.4a / R11.2a).
- **Requirements covered**: R9.5; reconciles orphans flagged by R2.4a / R11.2a (P0 reconciliation log lines).

### `apps/api/src/core/config.py` (~80 lines, Singleton via `pydantic-settings`)
- **Purpose**: env-var-backed settings; a single `Settings` instance loaded on import. Mutating it at runtime is forbidden.
- **Settings fields**: `database_url`, `r2_endpoint`, `r2_access_key_id`, `r2_secret_access_key`, `r2_bucket`, `clerk_secret_key`, `gemini_api_key`, `groq_api_key`, `cerebras_api_key`, `inngest_signing_key`, `langfuse_public_key`, `langfuse_secret_key`, `sentry_dsn`, `upstash_redis_url`, `upstash_redis_token`, `plan_limits: dict[str, PlanLimits]`.
- **Requirements covered**: R14.7 (keys never appear in code/logs/traces — `pydantic-settings` redacts them in `repr`).

### `apps/api/src/core/db.py` (~70 lines)
- **Purpose**: async SQLAlchemy engine + session factory; one engine per process (Singleton).
- **Public interface**: `engine`, `async def get_session() -> AsyncIterator[AsyncSession]` (FastAPI dependency).
- **Dependencies**: `sqlalchemy[asyncio]`, `asyncpg`.

### `apps/api/src/core/llm_router.py` (~140 lines, Facade + Strategy)
- **Purpose**: LiteLLM-based unified client with the failover chain Gemini → Groq → Cerebras.
- **Public interface**:
  ```python
  async def complete(*, prompt: str, model: Literal['primary', 'fallback', 'batch'], max_tokens: int, temperature: float = 0.0) -> Completion
  ```
- **Dependencies**: `litellm`, `core.config`, `core.observability` (for `@trace_llm_call`).
- **Requirements covered**: R6.2 (the only LLM call this spec lands).
- **Note**: This spec lands the *interface* and the contextual-prefix call path. `qa-agent` extends it with the `generate` node and SSE streaming.

### `apps/api/src/core/observability.py` (~110 lines, Decorator + Facade)
- **Purpose**: one entry-point Decorator (`@trace_llm_call`) + one context manager (`with trace(name, **fields)`) for Langfuse spans bound to structlog context.
- **Public interface**:
  ```python
  @asynccontextmanager async def trace(name: str, **fields) -> AsyncIterator[Span]
  def trace_llm_call(prompt_version: str): ...  # decorator factory
  ```
- **Dependencies**: `langfuse`, `structlog`, `sentry-sdk`.
- **Requirements covered**: R13.1–R13.5.

### `apps/api/src/core/security.py` (~80 lines)
- **Purpose**: small helpers — HMAC verification for Inngest, magic-byte sniffing for upload, output sanitizer (used by `qa-agent` later but introduced here).
- **Public interface**: `verify_inngest_signature(body, headers) -> bool`, `assert_pdf_magic_bytes(body: bytes) -> None`.
- **Requirements covered**: R14.3, R14.5.

### `apps/api/src/core/logging.py` (~50 lines)
- **Purpose**: structlog configuration; secret-stripping processor; JSON output.
- **Requirements covered**: R13.2, R13.6, R14.7.

### `apps/api/src/models/` (SQLAlchemy 2.x typed `Mapped[...]`)
- `models/user.py` (~50 lines) — minimal user mirror from Clerk; `consent_at`, `plan`, `deleted_at`. Already implied by spec.md §5.3 schema.
- `models/document.py` (~60 lines) — `documents` table; CHECK constraint on `status`; `UNIQUE(user_id, sha256)`.
- `models/chunk.py` (~50 lines) — `chunks` table; `vector(768)` column via `pgvector.sqlalchemy.Vector`; HNSW + B-tree indexes declared.
- `models/usage_event.py` (~40 lines) — already specified in spec.md §5.3.
- `models/audit_event.py` (~30 lines) — added by this spec for R11.1 step (b).

### `apps/api/src/schemas/documents.py` (~120 lines)
- Pydantic v2 request/response models. `UploadRequest`, `UploadResponse`, `DocumentOut`, `DocumentListOut`, `DeleteResponse`, `ErrorEnvelope`.
- Mirrored to `packages/shared-types/` as zod schemas (per `tech.md` §Shared Layer).

### `apps/api/src/prompts/contextual.v1.md`
- Versioned Markdown — the contextual-prefix prompt. XML-wraps the chunk content (R14.6).
- Mirrored to repo-root `prompts/` per `code-standards.md` §Prompts.

### `apps/api/src/main.py` (~80 lines)
- FastAPI lifespan: load `bge-base-en-v1.5` at startup (Singleton); fail health check on load failure (R7.2). Mount routers, install middleware (Sentry, structlog request-id binding).

### `apps/api/migrations/001_documents_chunks.sql`
- Alembic-managed migration creating `users`, `documents`, `chunks`, `usage_events`, `audit_events` tables. CHECK constraint on `documents.status`. UNIQUE on `(user_id, sha256)`. HNSW + B-tree indexes on `chunks`.

### Frontend (`apps/web`) components
- `apps/web/components/widgets/upload-zone.tsx` (~140 lines) — dropzone + pdf.js text-layer detection + size/page-count rejection (R1.1–R1.6) + SHA-256 (R1.7).
- `apps/web/components/widgets/document-list.tsx` (~100 lines) — list rendering with status pills, polling for `ingesting` rows (R10.3).
- `apps/web/app/api/documents/upload/route.ts` + `apps/web/app/api/documents/route.ts` + `apps/web/app/api/documents/[id]/route.ts` — thin Next.js proxies (per `code-standards.md` §API Routes); Clerk session validation, then forward to FastAPI; pass through SSE/polling responses unchanged.

---

## API Contracts

> All shapes are also expressed in `apps/api/src/schemas/documents.py` (Pydantic v2) and mirrored to `packages/shared-types/` (zod). Authoritative source is the Pydantic file.

### `POST /api/documents/upload`

**Request**: `multipart/form-data` with `file` (the PDF), and JSON metadata field `meta`:
```json
{
  "filename": "GST Notice 2024-25 ABC Pvt Ltd.pdf",
  "byte_size": 1843200,
  "page_count": 47,
  "sha256": "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
}
```

**Auth**: Clerk JWT (Bearer). 401 if absent/invalid.
**Quota**: `Depends(check_quota('document'))`. 402 if exhausted.

**Response 200** (success or duplicate):
```json
{
  "data": {
    "document_id": "uuid",
    "status": "ready" | "ingesting" | "failed",
    "ingestion_mode": "sync" | "async",
    "duplicate_of_existing": false,
    "failure_reason": null
  },
  "error": null
}
```

**Errors**: `400 invalid_metadata`, `401 unauthorized`, `402 quota_exceeded`, `415 invalid_file_type`, `502 upload_failed`. All use `{"data": null, "error": {"code": str, "message": str}}`.

**Latency budgets**:
- p95 upload phase (R2.5): ≤ 2 s
- p95 sync ingestion (R4.3): ≤ 30 s for 50-page PDF
- async path returns immediately after Inngest event emit

### `GET /api/documents`
**Auth**: Clerk JWT. **Response 200**:
```json
{
  "data": [
    {
      "id": "uuid",
      "title": "GST Notice 2024-25 ABC Pvt Ltd.pdf",
      "page_count": 47,
      "byte_size": 1843200,
      "status": "ready",
      "failure_reason": null,
      "tags": [],
      "created_at": "2026-05-09T11:23:45Z"
    }
  ],
  "error": null
}
```
Empty list is `{"data": [], "error": null}` (HTTP 200), not an error (R10.4).

### `GET /api/documents/{id}`
**Auth**: Clerk JWT. **Response 200**: same shape as a single element of the list. **404** for not-found-or-not-owned (R10.5, R11.3).

### `DELETE /api/documents/{id}`
**Auth**: Clerk JWT. **Response 204** (No Content). **404** if not-found-or-not-owned. **502** if R2 delete fails. **500 reconciliation_pending** if R2 deleted but DB tx failed (R11.2a).

### Inngest event `ingest.requested`
```json
{
  "name": "ingest.requested",
  "data": {
    "user_id": "uuid",
    "document_id": "uuid",
    "r2_key": "users/{user_id}/{document_id}.pdf",
    "page_count": 247,
    "trace_id": "lf-..."
  }
}
```
Idempotency key: `document_id`. Retry policy: Inngest default (3 retries, exponential backoff). HMAC-verified inbound (R14.5).

**DPDP scoping note**: the event payload carries `(user_id, document_id, r2_key)` to Inngest's durable queue. None of these are personal data under DPDP (the `user_id` is an opaque Clerk UUID, the `r2_key` is a derived prefix path, and the PDF content stays in R2). The mapping `user_id → email` lives only in Supabase. Inngest event retention is bounded by their default policy (events are pruned after retry exhaustion). This is acceptable under our DPDP posture; if we ever need to add user identifiable content to an event payload, that triggers a new ADR and a vendor data-residency review.

---

## Data Models

### `users` (mirror from Clerk)
```sql
CREATE TABLE users (
    id           uuid PRIMARY KEY,             -- Clerk user_id
    email        text UNIQUE NOT NULL,
    plan         text NOT NULL DEFAULT 'free' CHECK (plan IN ('free','starter','pro','team')),
    created_at   timestamptz NOT NULL DEFAULT now(),
    consent_at   timestamptz,                  -- DPDP consent
    deleted_at   timestamptz                   -- soft-delete
);
```

### `documents`
```sql
CREATE TABLE documents (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title           text NOT NULL,
    r2_key          text NOT NULL,
    page_count      int  NOT NULL CHECK (page_count > 0 AND page_count <= 300),
    byte_size       int  NOT NULL CHECK (byte_size > 0 AND byte_size <= 26214400),  -- 25 MB
    sha256          text NOT NULL,
    status          text NOT NULL CHECK (status IN ('ingesting','ready','failed')),
    failure_reason  text CHECK (failure_reason IS NULL OR failure_reason IN ('parse_error','embedding_oom','pgvector_quota','provider_unavailable','ingestion_timeout','unknown')),
    tags            text[] NOT NULL DEFAULT '{}',
    created_at      timestamptz NOT NULL DEFAULT now(),
    deleted_at      timestamptz,                                 -- reserved; v0.2 soft-delete (v0.1 uses hard delete via R11)
    UNIQUE (user_id, sha256)
);
CREATE INDEX documents_user_created_idx ON documents (user_id, created_at DESC);
```

### `chunks`
```sql
CREATE TABLE chunks (
    id              bigserial PRIMARY KEY,
    document_id     uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    user_id         uuid NOT NULL,                               -- denormalized (R8.4)
    page            int  NOT NULL CHECK (page > 0),
    content         text NOT NULL,                               -- raw page text (no prefix concatenation here; see R6.3 note below)
    contextual      text,                                        -- separate column so we can A/B drop the prefix in v0.2 if recall plateaus
    embedding       vector(768) NOT NULL,                        -- bge-base-en-v1.5; tightened from spec.md §5.3 (always computed; contextual=NULL fallback still produces an embedding)
    token_count     int NOT NULL CHECK (token_count > 0)
);
CREATE INDEX chunks_hnsw_idx        ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX chunks_user_doc_idx    ON chunks (user_id, document_id);
```

> **R6.3 implementation note**: The contextual prefix is stored in `chunks.contextual` (separate column for analytics + future A/B), and the *embedded* text is `coalesce(contextual || E'\n', '') || content`. The "what gets embedded" derivation is computed at chunk-write time, not at retrieval; retrieval reads `embedding` directly.

### `usage_events`
```sql
CREATE TABLE usage_events (
    id              bigserial PRIMARY KEY,
    user_id         uuid NOT NULL,
    event_type      text NOT NULL CHECK (event_type IN ('document_consumed','quota_refund','ingestion','chat')),
    model           text,
    tokens_in       int NOT NULL DEFAULT 0,
    tokens_out      int NOT NULL DEFAULT 0,
    cost_usd_micro  bigint NOT NULL DEFAULT 0,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX usage_user_created_idx ON usage_events (user_id, created_at DESC);
```

### `audit_events` (added by this spec)
```sql
CREATE TABLE audit_events (
    id              bigserial PRIMARY KEY,
    user_id         uuid NOT NULL,
    action          text NOT NULL,                               -- e.g. 'document_delete'
    document_id     uuid,                                        -- nullable for non-document actions
    occurred_at     timestamptz NOT NULL DEFAULT now(),
    payload         jsonb                                        -- optional structured detail
);
CREATE INDEX audit_user_occurred_idx ON audit_events (user_id, occurred_at DESC);
```
Audit retention: 90 days, then purged by a separate scheduled job (out of scope for this spec; lives in `quota-and-dpdp`).

### Pydantic mirrors (in `schemas/documents.py`)
Concise sketch — full file is ~120 lines:
```python
class UploadMeta(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    byte_size: int = Field(gt=0, le=26_214_400)
    page_count: int = Field(gt=0, le=300)
    sha256: str = Field(pattern=r'^[a-f0-9]{64}$')

class UploadResponseData(BaseModel):
    document_id: UUID
    status: Literal['ingesting', 'ready', 'failed']
    ingestion_mode: Literal['sync', 'async']
    duplicate_of_existing: bool = False
    failure_reason: FailureReason | None = None

class DocumentOut(BaseModel):
    id: UUID
    title: str
    page_count: int
    byte_size: int
    status: Literal['ingesting', 'ready', 'failed']
    failure_reason: FailureReason | None = None
    tags: list[str] = []
    created_at: datetime

class ErrorEnvelope(BaseModel):
    data: None = None
    error: ErrorBody  # {code: str, message: str}
```

---

## Error Handling

### Error scenarios

1. **PDF lacks text layer** (LB rejection at client, R1.5)
   - **Handling**: client never calls API.
   - **User Impact**: toast: *"This PDF appears to be scanned. OCR is coming in v0.2 — try a text-based PDF."* No quota consumed.

2. **PDF > 25 MB or > 300 pages** (R1.3, R1.4)
   - **Handling**: client rejects pre-upload. Defense-in-depth: server CHECK constraints on `documents.byte_size` and `documents.page_count` reject any bypass.
   - **User Impact**: toast with size/page hint.

3. **Magic-byte sniff rejects non-PDF** at server (R14.3)
   - **Handling**: 415 `invalid_file_type`. Client shouldn't reach here (R1.2 catches it first), but the server is the trust boundary.
   - **User Impact**: error toast with code `invalid_file_type`.

4. **Duplicate (per-user SHA-256)** (R3.1, R3.2)
   - **Handling**: short-circuit before R2 upload; return existing `document_id`.
   - **User Impact**: silent — UI navigates straight to the existing document. No "duplicate" warning by design.

5. **R2 upload fails** (R2.4)
   - **Handling**: 502 `upload_failed`. No DB writes, no quota consumed.
   - **User Impact**: error toast; user can retry.

6. **R2 ok, DB insert fails** (R2.4a — Saga compensation)
   - **Handling**: compensating R2 delete; if that fails, log P0 reconciliation event with the orphan key for the janitor.
   - **User Impact**: 502 `upload_failed`. User retries (next attempt either dedups or starts fresh).

7. **PyMuPDF subprocess timeout/OOM/parse error** (R5.1, R5.5, R14.1)
   - **Handling**: `failure_reason='parse_error'`; status flips to `failed`; chunks deleted; quota refunded (R12.4).
   - **User Impact**: document shows `failed` with human message *"We couldn't parse this PDF. It may be corrupt or password-protected."* User can delete + retry with a different file.

8. **Contextual prefix LLM unavailable** (R6.4)
   - **Handling**: graceful degradation — chunks persisted with `contextual=NULL`; ingestion succeeds.
   - **User Impact**: invisible. Recall may be slightly lower for these chunks; flagged in observability (count of `contextual_prefix_skipped` in trace).

9. **Per-document contextual budget exceeded** (R6.6)
   - **Handling**: remaining chunks embedded without prefix; WARN log line emitted.
   - **User Impact**: invisible.

10. **Embedding OOM** (R7.6)
    - **Handling**: `failure_reason='embedding_oom'`; status `failed`; chunks deleted; quota refunded.
    - **User Impact**: rare on 16 GB HF Space; document shows `failed`.

11. **pgvector at quota / `vector(768) NOT NULL` constraint fail** (R7.6)
    - **Handling**: `failure_reason='pgvector_quota'`; status `failed`; quota refunded; **operator paged via Better Stack alert** (this is a capacity-saturation event, not a per-user error).
    - **User Impact**: error toast; runbook step "pgvector capacity warning" triggers.

12. **Inngest exhausts retries** (R4.7)
    - **Handling**: terminal flip to `failed` with appropriate `failure_reason`; janitor reconciles within 5 min if the worker never reported back.
    - **User Impact**: document shows `failed`; user can delete + retry.

13. **Stuck `ingesting` rows** (R9.5)
    - **Handling**: janitor cron flips to `failed` with `ingestion_timeout`; deletes any partial chunks.
    - **User Impact**: document shows `failed` after 5 min timeout.

14. **Cross-tenant query attempt** (R8)
    - **Handling**: query without `WHERE user_id = $1` triggers integration test failure → CI blocks merge. **Production-time defense**: every retrieval-side query is constructed via a typed helper that requires `user_id` as a named arg.
    - **User Impact**: never reaches production.

15. **Quota exhausted at upload-time** (R12.1)
    - **Handling**: 402 `quota_exceeded` before any R2 or DB write.
    - **User Impact**: upgrade modal (UI lives in `chat-ui` spec).

16. **Per-document delete: R2 ok, DB tx fails** (R11.2a)
    - **Handling**: P0 reconciliation log line; janitor finalizes within 5 min; user receives 500 `reconciliation_pending`.
    - **User Impact**: document shows `failed`/orphaned briefly until janitor cleans up; deletion eventually succeeds.

All 4xx/5xx responses return `{"data": null, "error": {"code": str, "message": str}}` per `code-standards.md` §FastAPI.

---

## Observability

### Metrics (SLIs)

| Metric | Source | Type | Used by |
|---|---|---|---|
| `ingestion_success_total{status, ingestion_mode, failure_reason}` | structlog event `ingest.complete` | counter | Availability SLO |
| `ingestion_duration_seconds{stage, ingestion_mode}` (parse, chunk, contextual, embed, write, total) | structlog event per stage (R13.2) | histogram | Latency SLO; runbook diagnosis |
| `ingestion_chunk_count_total{document_id}` | structlog event `ingest.complete` | counter | Capacity planning; pgvector growth |
| `contextual_prefix_skipped_total{reason}` (`provider_unavailable` \| `budget_exceeded`) | structlog event in `rag/contextual.py` | counter | Recall regression early-warning |
| `pgvector_storage_bytes` | nightly Postgres `pg_table_size('chunks')` query | gauge | Capacity SLO; runbook trigger |
| `r2_object_count{user_id_bucket}` | nightly R2 list-objects rollup | gauge | Capacity planning; orphan detection |
| `cross_tenant_test_pass` | CI signal — surfaced from GitHub Actions check status via the `evals.yml` workflow webhook to Better Stack | gauge (1 = pass) | Mandatory CI gate; alert fires on transition `1 → 0` |
| `ingestion_quota_402_total` | structlog event in `services/usage` | counter | Pricing-pressure signal |
| `inngest_retry_exhausted_total{failure_reason}` | structlog event in `workers/ingest_worker` | counter | Reliability SLO |
| `reconciliation_p0_total{kind}` (`orphan_r2`, `orphan_db`) | structlog ERROR event from R2.4a / R11.2a | counter | Pages oncall |

### Logs

Every pipeline stage emits one structlog event:
```json
{
  "event": "ingest.stage",
  "stage": "parse" | "chunk" | "contextual" | "embed" | "write",
  "document_id": "uuid",
  "user_id": "uuid",
  "duration_ms": 1234,
  "chunk_count_in": 47,
  "chunk_count_out": 47,
  "ingestion_mode": "sync" | "async"
}
```
Final event:
```json
{
  "event": "ingest.complete",
  "document_id": "uuid",
  "user_id": "uuid",
  "status": "ready" | "failed",
  "failure_reason": null | "...",
  "total_duration_ms": 18234,
  "chunk_count_total": 47,
  "embedding_dimensions": 768,
  "contextual_prefix_skipped": 0,
  "ingestion_mode": "sync"
}
```
**Secret stripping**: structlog processor in `core/logging.py` redacts any field whose name matches `(api_key|secret|token|password|jwt|cookie|authorization)` (R13.6, R14.7).

### Traces (Langfuse)

- One `ingest_document` trace per ingestion (R13.1) with attributes `(user_id, document_id, page_count, byte_size, ingestion_mode)`.
- Each contextual-prefix LLM call is a child span via `@trace_llm_call('contextual.v1')` carrying `(model, tokens_in, tokens_out, cost_usd_micro)` (R13.3).
- Trace ID export: for chat, `messages.trace_id` carries the Langfuse trace ID. For ingestion (no per-event user surface), the trace ID is captured in the structlog `ingest.complete` event payload — `usage_events` does not store it because ingestion has no user-visible message to correlate against.

### Dashboards & Alerts

| Dashboard / Alert | Threshold | Owner |
|---|---|---|
| **Better Stack Uptime** — HF Space `/health` ping | 5xx for 2 min → page | oncall |
| **Better Stack alert** — `pgvector_storage_bytes > 6 GiB` (75% of Supabase Pro 8 GB) | warn at 75%, page at 90% | oncall |
| **Better Stack alert** — `reconciliation_p0_total` rate > 0 over 5 min | page immediately | oncall |
| **Better Stack alert** — `ingestion_success_total{status='failed'}` / total > 10% over 30 min | page | oncall |
| **Langfuse dashboard** — ingestion-trace duration p95, contextual-prefix cost trend | weekly review | self |
| **Sentry** — uncaught exceptions tagged `ingestion` | any new issue → email | self |

Dashboard links will be filled in by `/spec-deploy`; the IDs above are the contract.

---

## Service Level Objectives

> SLO targets reflect the v0.1 capacity (5 invited users, free-tier infra). v0.2 tightens these per `product.md` "v0.2 launch readiness" — see Review Date in ADR-0006.

| SLI | Definition | SLO target (v0.1) | Error budget (30d) |
|---|---|---|---|
| **Upload-phase availability** | `2xx upload responses / total non-quota-rejected upload requests` | ≥ 99.0% | 7h 12m / 30d |
| **Sync ingestion latency p95** | duration from upload-handler start to `ingest.complete` for `page_count ≤ 50` | ≤ 30 s | not-budgeted-as-time; regression > 30% blocks merge per `tech.md` §CI |
| **Async ingestion latency p95** | duration from `ingest.requested` event to `ingest.complete` for `page_count > 50` | ≤ 3 min | regression > 30% blocks merge |
| **Per-chunk embedding latency p95** | `embed.embed()` per-chunk inside the batch | ≤ 50 ms | regression > 30% blocks merge |
| **Cross-tenant isolation** | `tests/integration/test_cross_tenant_isolation.py` pass rate on every PR | 100% | **0** — any failure blocks merge |
| **Ingestion success rate** | `1 - (failed_ingestions / total_ingestions)` excluding user-error (parse_error on user-uploaded corrupt PDF counts; pgvector_quota does NOT — that's a capacity incident) | ≥ 95% | 36h / 30d |
| **DPDP per-document delete completeness** | `deletes that completed all 3 Saga steps / total deletes` | ≥ 99.5% | 3.6h / 30d; reconciliation events count as failures until cleanup |

A feature without declared SLOs is unobservable in production. These will be reviewed at v0.2 launch readiness against the targets in `product.md` §"v0.2 launch readiness".

---

## Architecture Decision Records

| ADR | Title | Status | Why it matters here |
|---|---|---|---|
| [ADR-0001](../../../docs/adr/0001-pgvector-over-pinecone.md) | pgvector on Supabase, not Pinecone | Accepted | This design depends on it directly: HNSW + B-tree on `chunks` (R7.5), single-DB transaction for chunk writes (R7.6). |
| [ADR-0002](../../../docs/adr/0002-langgraph-over-crewai.md) | LangGraph over CrewAI | Accepted | Not directly invoked by ingestion (ingestion is linear, not a graph), but ADR-0002 informs the boundary: ingestion is `rag/`, not `agents/`. |
| [ADR-0006](../../../docs/adr/0006-page-bound-chunking.md) | Page-bound chunking strategy | **NEW — added by this design** | Load-bearing: this commits the `chunks` row shape (one chunk per source page) for the lifetime of v0.1. Reversing it requires re-ingesting every PDF in the corpus. The `chat-ui`/`pdf-viewer-citations` highlight contract depends on `chunks.page` being page-exact. |

The R2↔Postgres Saga pattern (R2.3+R2.4a, R11.1) is documented inline in this design and in the runbook; it will be promoted to a separate ADR if a third feature in v0.1 needs to inherit it (likely `quota-and-dpdp` user-level cascade).

---

## Rollout & Rollback

### Rollout strategy

Direct deploy on merge to `main` — no feature flag in v0.1 (per `tech.md` §Module Boundaries: "No feature flags or experimental code paths in v0.1"). The 5-user invited cohort is the canary.

Rollout sequence (driven by `/spec-deploy`):
1. **Stage**: deploy migration `001_documents_chunks.sql` to Supabase staging (a Mumbai-region branch project). Run integration tests including cross-tenant isolation. Manual QA: upload a 50-page test PDF; confirm chat retrieval (after `qa-agent` is also deployed). Required before canary.
2. **Canary**: deploy to production HF Space + Vercel. Send invites to 1 of the 5 invited users first. Monitor `ingestion_success_total{status='failed'}` and `reconciliation_p0_total` for 24 h. SLO gate: success rate ≥ 95% over 24 h, zero P0 reconciliations.
3. **Full rollout**: send remaining 4 invites. Daily Langfuse trace review for first 7 days.

### Rollback plan

`document-ingestion` is the foundation feature — there is no "previous version" to roll back to in v0.1 (this is the first feature shipping). The rollback procedure is therefore:

1. **Schema**: `001_documents_chunks.sql` is reversible via the paired down-migration (`alembic downgrade`). Dropping `chunks`, `documents`, `usage_events`, `audit_events` is safe before any user data exists; **after** users have ingested documents, schema rollback is a destructive incident, not a routine rollback — see runbook.
2. **Application**: revert the merge commit on `main`; Vercel + HF Space redeploy on the prior commit. The 25-min cron ping continues warming the prior container.
3. **Inngest**: cancel any in-flight `ingest.requested` events via the Inngest dashboard.
4. **Reconciliation**: any in-flight uploads that completed R2 but not the DB tx will leave orphan R2 keys → janitor reconciles within 5 min.

Operational runbook: [`docs/runbooks/document-ingestion.md`](../../../docs/runbooks/document-ingestion.md) — required to exist before `/spec-deploy` will run (per CLAUDE.md "Hard rules"). Drafted as part of this design.

---

## Testing Strategy

### Unit tests (`apps/api/tests/unit/`)

- **`test_chunker.py`** — page-bound chunking invariants:
  - Single-page input → all chunks `page == 1`
  - Multi-page input with paragraph at page boundary → never a single chunk spanning two pages (ADR-0006 invariant)
  - 1000-token / 150-overlap math on a synthetic 5-page input
  - Empty page → produces zero chunks for that page (R5.5)
- **`test_parser.py`** — PyMuPDF subprocess wrapper:
  - Happy path on a known fixture PDF (page count, text content checks)
  - Fixture PDF crafted to exceed RSS / wall-clock → raises `ParseError(reason='parse_error')`
  - Magic-byte assert rejects non-PDF bytes (R14.3)
- **`test_storage.py`** — R2 Adapter:
  - `upload_pdf` constructs the per-user prefix correctly (R2.7)
  - `delete_object` raises `R2KeyMismatch` if the key prefix doesn't match `expected_user_id` (R14.8)
- **`test_usage.py`** — quota arithmetic:
  - `check_quota` ↔ `consume_quota` ↔ `refund_quota` round-trip preserves count
  - Plan-limits table correctly drives 402 at the boundary (5 docs for free plan)
- **`test_contextual.py`** — graceful degradation:
  - Mock LLM router returning `provider_unavailable` → returns `contextual=None` for affected chunks (R6.4)
  - Per-document budget exhaustion → remaining chunks have `contextual=None` (R6.6)
- **`test_llm_router.py`** — failover-chain selection logic (basic; expanded in `qa-agent`).

### Integration tests (`apps/api/tests/integration/`)

- **`test_cross_tenant_isolation.py`** — **mandatory CI gate (R8.3)**:
  - Seed two distinct user rows. Ingest one PDF per user. Issue a retrieval query (using a stub `qa-agent` retrieve helper) for user A, where the highest-cosine match against the joint corpus would belong to user B. Assert the returned chunks contain zero rows with `user_id == user_B`.
  - Assert that any new query against `chunks` introduced in the same PR is exercised by this test (test discovery scans `apps/api/src/` for queries against `chunks` and fails if a new one isn't covered) — implements R8.5.
- **`test_ingest_happy_path_sync.py`** — full pipeline against a real fixture PDF, real local pgvector, mocked LLM router (returns deterministic prefixes). Asserts `status='ready'`, chunk count, page-exact citations, `contextual` populated.
- **`test_ingest_happy_path_async.py`** — emits Inngest event via the Inngest test SDK; worker invocation completes with same assertions as sync.
- **`test_ingest_failure_paths.py`** — covers each `failure_reason`: parse_error (corrupt PDF), embedding_oom (mock embedder raises), pgvector_quota (mock DB raises constraint), provider_unavailable (mock router raises across all retries), ingestion_timeout (manually inserted stuck row + janitor invocation).
- **`test_dedup.py`** — same SHA-256 same user → returns existing `document_id`; same SHA-256 different user → two distinct documents (R3.4).
- **`test_delete_saga.py`** — happy path, R2-fail (no DB change), R2-ok-but-DB-fail (P0 log emitted, document still present, janitor reconciles).
- **`test_quota.py`** — quota at boundary (5th doc succeeds, 6th 402s); failed ingestion refunds (R12.4); duplicate doesn't consume (R3).

### End-to-end tests (`apps/web/e2e/` Playwright + `@axe-core/playwright`)

- **`upload-text-pdf.spec.ts`** — drag a 50-page text PDF; assert progress visible, status flips `ingesting → ready` (poll), document appears in list, no axe violations on the upload zone or document list.
- **`upload-scanned-pdf.spec.ts`** — drag a scanned PDF (no text layer); assert exact reject string from R1.5 appears as a toast; assert no network request was made.
- **`upload-oversized.spec.ts`** — drag a 30 MB PDF; assert R1.3 reject string.
- **`delete-document.spec.ts`** — delete a document; assert it disappears from the list; assert the document_id is no longer reachable via direct URL (404).

### Eval gates (existing `evals/` suite — not modified by this spec)

The Promptfoo PR smoke and Ragas runner act on the `qa-agent` `/api/chat` endpoint, not on ingestion directly. Once `qa-agent` ships, the eval thresholds in `evals/thresholds.py` (faithfulness ≥ 0.80, citation accuracy ≥ 0.85, "not-found" precision ≥ 0.90) become the ultimate validators that ingestion produced correct chunk-level page metadata. **Until `qa-agent` ships, ingestion correctness is verified by the unit + integration tests above.**

---

## Approval

- [ ] Reviewed by user (`/spec-design` approval gate)
- [ ] Validated by `spec-design-validator` (PASS / NEEDS_IMPROVEMENT / MAJOR_ISSUES)
- [ ] ADR-0006 written and linked
- [ ] Runbook drafted at `docs/runbooks/document-ingestion.md`
- [ ] Promoted to `/spec-tasks document-ingestion`
