# Implementation Plan

**Feature**: `document-ingestion`
**Spec phase**: 3 / 4 (tasks)
**Owner**: Biswajit
**Last updated**: 2026-05-09
**Status**: 🟡 Draft — pending user approval
**Requirements**: [`requirements.md`](./requirements.md)
**Design**: [`design.md`](./design.md)
**ADR**: [ADR-0006 page-bound chunking](../../../docs/adr/0006-page-bound-chunking.md)
**Runbook**: [`docs/runbooks/document-ingestion.md`](../../../docs/runbooks/document-ingestion.md)

---

## Task Overview

This breakdown turns the design into atomic, agent-executable units. The repo is currently greenfield for `apps/`, `packages/`, and `infra/` — the eval suite at `evals/` is the only existing source code and is not modified by these tasks. The plan therefore starts with monorepo bootstrap (Section 1), lays the schema and models (Section 2), builds the core infra (Section 3), then assembles the pipeline bottom-up so each task has its dependency met by the prior task.

**Execution rules** (per CLAUDE.md):
- Each task touches **1–3 files**, completable in **15–30 minutes** by an experienced developer, with a **single testable outcome**.
- The cross-tenant integration test (task 13.2a) is the **mandatory CI gate** — it must be implemented before any production-bound merge of the chunks-write path.
- The R6 / ADR-0006 page-bound chunking invariant is non-negotiable. Tasks 5.2 and 12.1 enforce it in code and test.
- The Saga pattern (R2/R11) is implemented exactly as drawn in `design.md` — no shortcuts to "single transaction" across R2 and Postgres.
- No task introduces business logic in `apps/web/app/api/*` (per `code-standards.md` §API Routes).
- Every task lists exact paths and the requirement IDs it satisfies.

## Steering Document Compliance

- **`structure.md` directory layout**: every file path below matches §Directory Organization. Modules are `snake_case.py`; React components are `kebab-case.tsx`; SQLAlchemy models are one entity per file.
- **`tech.md` stack**: FastAPI + Pydantic v2 + SQLAlchemy 2.x typed `Mapped[...]` + structlog + LiteLLM + bge-base-en-v1.5 + Cloudflare R2 + Supabase pgvector + HNSW + Inngest + Clerk + Langfuse + Sentry. No alternatives.
- **`code-standards.md`**: type hints on every signature; no `any`/`Any`; no raw f-string SQL; `react-markdown` + `rehype-sanitize` for any markdown surface (out of scope for ingestion); `async def` for I/O.
- **Prompts versioned**: `prompts/contextual.v1.md` is created in this spec; never edited in place — bump to `v2.md` if the prefix prompt is changed (a future spec, not this one).

## Atomic Task Requirements
**Each task must meet these criteria for optimal agent execution:**
- **File Scope**: Touches 1-3 related files maximum
- **Time Boxing**: Completable in 15-30 minutes
- **Single Purpose**: One testable outcome per task
- **Specific Files**: Must specify exact files to create/modify
- **Agent-Friendly**: Clear input/output with minimal context switching

---

## Tasks

### 1. Monorepo bootstrap

- [ ] 1.1 Create the pnpm workspace + Turbo config at the repo root
  - Files: `pnpm-workspace.yaml`, `turbo.json`, `package.json`
  - Define `apps/*` and `packages/*` as workspace globs
  - Add `turbo.json` pipelines: `lint`, `test`, `build`, `dev`, `typecheck`
  - Root `package.json` declares `private: true`, `name: "documentor"`, `packageManager: "pnpm@9"`
  - Purpose: enable monorepo tooling so subsequent tasks can scaffold under `apps/api` and `apps/web`
  - _Leverage: none (greenfield)_
  - _Requirements: structure.md §Directory Organization_

- [ ] 1.2 Create `apps/api/pyproject.toml` with the full dependency set
  - File: `apps/api/pyproject.toml`
  - Declare `[project]` name `documentor-api`, python `>=3.12`, dependencies: `fastapi`, `pydantic>=2`, `pydantic-settings`, `sqlalchemy[asyncio]>=2`, `asyncpg`, `pgvector`, `pymupdf`, `sentence-transformers`, `litellm>=1.50`, `langfuse`, `sentry-sdk`, `structlog`, `inngest`, `clerk-backend-sdk`, `boto3`, `upstash-redis`, `sse-starlette`, `httpx`
  - Dev deps: `pytest>=8`, `pytest-asyncio`, `mypy`, `ruff`, `alembic`
  - Configure `[tool.ruff]` line-length 100, target `py312`; `[tool.mypy]` strict; `[tool.pytest.ini_options]` testpaths `["tests"]`
  - Run `uv lock` in `apps/api/` to produce `apps/api/uv.lock`; commit it
  - Purpose: lock the dependency surface for the ingestion pipeline
  - _Leverage: `evals/pyproject.toml` (style only; do not import)_
  - _Requirements: tech.md §Backend, §Code Quality Tools_

- [ ] 1.3 Create the HF-Space-tuned Dockerfile
  - File: `infra/docker/Dockerfile.space`
  - Multi-stage build: builder stage installs `uv`, syncs `apps/api/uv.lock`; runtime stage copies `apps/api/src/` and starts uvicorn
  - Pre-load the embedding model in the build layer to avoid first-request latency
  - HF Space-tuned: expose port 7860, use Python 3.12 slim base
  - Purpose: container image for HF Space deployment (per ADR-0003)
  - _Leverage: none_
  - _Requirements: tech.md §Deployment & Distribution_

- [ ] 1.4 Create the `.env.example` at the repo root and a copy at `apps/api/.env.example`
  - Files: `.env.example`, `apps/api/.env.example`
  - Enumerate all settings from `design.md` §Components → `core/config.py` (DB, R2, Clerk, Gemini/Groq/Cerebras, Inngest, Langfuse, Sentry, Upstash) — no real secrets, only placeholder strings
  - Add inline comments noting which keys must be `NEXT_PUBLIC_*` (only Clerk publishable + Sentry DSN)
  - Purpose: document the required env surface for new developers and for HF Space secrets config
  - _Leverage: none_
  - _Requirements: R14.7, tech.md §API key hygiene_

- [ ] 1.5 Add the pre-commit config + `.ruff.toml`/`.mypy.ini` if needed
  - Files: `.pre-commit-config.yaml`, optionally `apps/api/ruff.toml` (or rely on `pyproject.toml` `[tool.ruff]`)
  - Hooks: `ruff` (format + lint), `mypy --strict` on `apps/api/src/`, `eslint`/`tsc` on `apps/web/`
  - Wire to run `ruff format` + `ruff check --fix` + `mypy` before commit
  - Purpose: enforce code-quality gates locally before CI
  - _Leverage: none_
  - _Requirements: tech.md §Code Quality Tools_

- [ ] 1.6 Create empty `__init__.py` files for every `apps/api/src/` subpackage
  - Files: `apps/api/src/__init__.py`, `apps/api/src/core/__init__.py`, `apps/api/src/services/__init__.py`, `apps/api/src/rag/__init__.py`, `apps/api/src/workers/__init__.py`, `apps/api/src/schemas/__init__.py`, `apps/api/src/prompts/__init__.py`, `apps/api/src/api/__init__.py`, `apps/api/src/api/routers/__init__.py`, `apps/api/tests/__init__.py`, `apps/api/tests/unit/__init__.py`, `apps/api/tests/integration/__init__.py`
  - Each is a one-line file (e.g. `"""DocuMentor API — core package."""`)
  - Justified deviation from the 1–3 file rule: the outcome is single (`mypy --strict apps/api/src/` does not error on missing packages); each file is trivial
  - Purpose: package discovery for mypy + Python; foundation for every later module
  - _Leverage: none_
  - _Requirements: structure.md §Module Boundaries, tech.md §Code Quality Tools_

### 2. Database migration & SQLAlchemy models

- [ ] 2.0 Create `models/__init__.py` with `Base` and empty `metadata`
  - File: `apps/api/src/models/__init__.py`
  - `from sqlalchemy.orm import DeclarativeBase` ; `class Base(DeclarativeBase): pass` ; `metadata = Base.metadata`
  - Purpose: provide the import target for Alembic `env.py` (task 2.1) before any model is defined; resolves the chicken-and-egg ordering between Alembic init and model files
  - _Leverage: none_
  - _Requirements: structure.md §Module Boundaries_

- [ ] 2.1 Initialize Alembic in `apps/api/`
  - Files: `apps/api/alembic.ini`, `apps/api/migrations/env.py`
  - Configure `alembic.ini` to read `DATABASE_URL` from env via `pydantic-settings` shim
  - `env.py` imports the SQLAlchemy `metadata` from `apps/api/src/models/__init__.py` (which is empty until task 2.5+)
  - Purpose: bootstrap the migration tooling
  - _Leverage: none_
  - _Requirements: tech.md §Build & Development Tools_

- [ ] 2.2 Create migration `001_documents_chunks.sql` — Part A: `users` + `documents` tables
  - File: `apps/api/migrations/versions/001_documents_chunks.py` (Alembic revision)
  - DDL for `users` (id uuid PK, email unique, plan with CHECK in 'free|starter|pro|team', created_at, consent_at, deleted_at)
  - DDL for `documents` with all CHECK constraints and `UNIQUE (user_id, sha256)`; `failure_reason` constraint uses `IS NULL OR failure_reason IN (...)` (per design Issue #2 fix)
  - B-tree index `documents_user_created_idx ON documents (user_id, created_at DESC)`
  - Down-migration drops both
  - Purpose: foundational schema for users + documents
  - _Leverage: `context/spec.md` §5.3 schema_
  - _Requirements: R2.6, R3.3, R9.1, design.md Data Models_

- [ ] 2.3 Extend migration 001 — Part B: `chunks` table + HNSW + B-tree indexes
  - File: `apps/api/migrations/versions/001_documents_chunks.py` (continue from 2.2)
  - DDL for `chunks` with `embedding vector(768) NOT NULL`, `user_id` denormalized, `page` CHECK > 0
  - `CREATE EXTENSION IF NOT EXISTS vector;` at top of migration
  - HNSW index on `embedding` with `vector_cosine_ops`
  - B-tree index `chunks_user_doc_idx ON chunks (user_id, document_id)`
  - Down-migration drops table + indexes
  - Purpose: vector store with the cross-tenant filter index
  - _Leverage: ADR-0001_
  - _Requirements: R7.4, R7.5, R8.4, R8.5_

- [ ] 2.4 Extend migration 001 — Part C: `usage_events` + `audit_events`
  - File: `apps/api/migrations/versions/001_documents_chunks.py` (continue from 2.3)
  - DDL for `usage_events` with `event_type` CHECK in ('document_consumed','quota_refund','ingestion','chat'); `usage_user_created_idx` index
  - DDL for `audit_events` with `audit_user_occurred_idx` index
  - Down-migration drops both
  - Purpose: metering + DPDP audit substrate
  - _Leverage: spec.md §5.3_
  - _Requirements: R11.1, R12.3, R12.4, R12.6_

- [ ] 2.5 Create `User` SQLAlchemy model
  - File: `apps/api/src/models/user.py`
  - SQLAlchemy 2.x typed `Mapped[...]` syntax; columns match migration 2.2 exactly
  - Relationships: `documents`, `usage_events`, `audit_events`
  - Purpose: ORM mirror of `users` table
  - _Leverage: none_
  - _Requirements: design.md Components → `models/user.py`_

- [ ] 2.6 Create `Document` SQLAlchemy model
  - File: `apps/api/src/models/document.py`
  - Typed `Mapped[...]`; UUID PK; FK to users with `ON DELETE CASCADE`
  - Status as `Mapped[Literal['ingesting','ready','failed']]` via Enum or string + Pydantic-side guard
  - `failure_reason` as nullable enum; `tags` as `Mapped[list[str]]` via ARRAY
  - Purpose: ORM mirror of `documents` table
  - _Leverage: `apps/api/src/models/user.py`_
  - _Requirements: R2.3, R9.1, design.md Data Models_

- [ ] 2.7 Create `Chunk` SQLAlchemy model with `pgvector.sqlalchemy.Vector`
  - File: `apps/api/src/models/chunk.py`
  - `embedding: Mapped[list[float]] = mapped_column(Vector(768), nullable=False)`
  - `document_id` FK with `ON DELETE CASCADE`; `user_id` denormalized as `Mapped[UUID]` (no FK — index-only)
  - `page: Mapped[int]` with CHECK constraint mirrored at the model layer
  - Purpose: ORM mirror of `chunks` table
  - _Leverage: ADR-0001, ADR-0006_
  - _Requirements: R5.4, R7.4, R8.4_

- [ ] 2.8 Create `UsageEvent` and `AuditEvent` SQLAlchemy models
  - Files: `apps/api/src/models/usage_event.py`, `apps/api/src/models/audit_event.py`
  - Typed `Mapped[...]` mirrors of migrations 2.4
  - `UsageEvent.event_type: Mapped[Literal['document_consumed','quota_refund','ingestion','chat']]`
  - Purpose: ORM mirrors of metering + audit tables
  - _Leverage: `apps/api/src/models/user.py`_
  - _Requirements: R11.1, R12.3_

- [ ] 2.9 Update `apps/api/src/models/__init__.py` to re-export all models
  - File: `apps/api/src/models/__init__.py` (continue from 2.0)
  - Append re-exports: `User`, `Document`, `Chunk`, `UsageEvent`, `AuditEvent` (the `Base` and `metadata` already exist from 2.0)
  - Purpose: single import surface for Alembic autogen and tests
  - _Leverage: tasks 2.0, 2.5–2.8_
  - _Requirements: structure.md §Module Boundaries_

### 3. Core infrastructure

- [ ] 3.1 Create `core/config.py` — pydantic-settings Singleton
  - File: `apps/api/src/core/config.py`
  - `Settings(BaseSettings)` with all fields from `design.md` Components → `core/config.py`
  - `PlanLimits` typed model; `PLAN_LIMITS` mapping with v0.1 free = 5 docs / 100 questions
  - `@lru_cache` `get_settings()` returns the Singleton
  - Purpose: central env-var-backed config; prevents key leakage in `repr`
  - _Leverage: none_
  - _Requirements: R12.5, R14.7, structure.md §Singleton_

- [ ] 3.2 Create `core/logging.py` — structlog config + secret-stripping processor
  - File: `apps/api/src/core/logging.py`
  - Configure structlog with JSON renderer, ISO timestamps, request-id binding via contextvars
  - Custom processor: redact any field whose name matches `(api_key|secret|token|password|jwt|cookie|authorization)` regex
  - `configure_logging()` function called once from `main.py`
  - Purpose: structured logs with no secret leakage
  - _Leverage: `core/config.py`_
  - _Requirements: R13.6, R14.7_

- [ ] 3.3 Create `core/db.py` — async SQLAlchemy engine + session factory
  - File: `apps/api/src/core/db.py`
  - `engine = create_async_engine(settings.database_url, …)` (Singleton)
  - `async_session_factory = async_sessionmaker(engine, expire_on_commit=False)`
  - `async def get_session() -> AsyncIterator[AsyncSession]` — FastAPI dependency
  - Purpose: shared DB engine/session for all routers and workers
  - _Leverage: `core/config.py`_
  - _Requirements: structure.md §Singleton_

- [ ] 3.4 Create `core/security.py` — magic-byte sniff + HMAC verify
  - File: `apps/api/src/core/security.py`
  - `assert_pdf_magic_bytes(body: bytes) -> None` — checks first 5 bytes for `%PDF-`, raises `InvalidFileType` otherwise (R14.3)
  - `verify_inngest_signature(body: bytes, signature_header: str, signing_key: str) -> bool` — HMAC-SHA256 (R14.5)
  - Purpose: edge-of-system trust assertions
  - _Leverage: `core/config.py`_
  - _Requirements: R14.3, R14.5_

- [ ] 3.5 Create `core/observability.py` — Langfuse + Sentry init + `@trace_llm_call` decorator
  - File: `apps/api/src/core/observability.py`
  - `init_observability()` — Langfuse client + Sentry DSN init at startup
  - `@asynccontextmanager async def trace(name: str, **fields) -> AsyncIterator[Span]` — opens Langfuse trace bound to structlog context
  - `def trace_llm_call(prompt_version: str)` — decorator factory wrapping LiteLLM completions; emits span with model, tokens_in/out, cost_usd_micro
  - Purpose: one entry-point for observability across all LLM calls
  - _Leverage: `core/config.py`, `core/logging.py`_
  - _Requirements: R13.1, R13.3, R13.4_

- [ ] 3.6 Create `core/llm_router.py` — LiteLLM Facade with the failover chain
  - File: `apps/api/src/core/llm_router.py`
  - `class LLMRouter`: holds `primary='gemini/gemini-2.5-flash'`, `fallback='groq/llama-3.3-70b-versatile'`, `batch='cerebras/gpt-oss-120b'`
  - `async def complete(*, prompt: str, model: Literal['primary','fallback','batch'], max_tokens: int, temperature: float = 0.0) -> Completion`
  - On 429 / 5xx: try next provider in chain; on all-down raise `AllProvidersUnavailable`
  - Wrapped via `@trace_llm_call` from task 3.5
  - Purpose: single LLM client interface; provider transparent
  - _Leverage: `core/config.py`, `core/observability.py`_
  - _Requirements: R6.2, structure.md §Strategy + Facade_

### 4. Services (Adapters)

- [ ] 4.1 Create `services/storage.py` — R2 client + `upload_pdf`
  - File: `apps/api/src/services/storage.py`
  - `class R2Storage`: holds `boto3` S3 client configured for Cloudflare R2 endpoint
  - `async def upload_pdf(user_id: UUID, document_id: UUID, body: bytes) -> str` — constructs key `users/{user_id}/{document_id}.pdf`, uploads, returns key
  - Singleton instance `storage` exported
  - Purpose: per-user-prefix R2 upload with the only `boto3` import in the codebase
  - _Leverage: `core/config.py`_
  - _Requirements: R2.2, R2.7, structure.md §Adapter_

- [ ] 4.2 Add `delete_object` + `list_user_objects` + prefix-mismatch defense
  - File: `apps/api/src/services/storage.py` (continue from 4.1)
  - `async def delete_object(r2_key: str, *, expected_user_id: UUID) -> None` — raises `R2KeyMismatch` if key prefix doesn't match `users/{expected_user_id}/`
  - `async def list_user_objects(user_id: UUID) -> list[str]`
  - `async def get_object(r2_key: str, *, expected_user_id: UUID) -> bytes` — for ingest worker to pull PDF bytes
  - Purpose: complete the R2 Adapter surface with defense-in-depth on prefix isolation
  - _Leverage: `apps/api/src/services/storage.py` (task 4.1)_
  - _Requirements: R11.1, R14.8_

- [ ] 4.3 Create `services/usage.py` — quota arithmetic
  - File: `apps/api/src/services/usage.py`
  - `async def check_quota(session, user_id, kind) -> None` — raises `QuotaExceeded` if at cap
  - `async def consume_quota(session, user_id, kind) -> None` — inserts `usage_events(event_type='document_consumed')` row
  - `async def refund_quota(session, user_id, kind) -> None` — inserts `event_type='quota_refund'` row
  - `async def record_event(session, user_id, event_type, *, model, tokens_in, tokens_out, cost_usd_micro) -> None`
  - Purpose: domain interface for all quota + metering operations
  - _Leverage: `core/db.py`, `core/config.py.PLAN_LIMITS`_
  - _Requirements: R12.1, R12.1a, R12.3, R12.4_

- [ ] 4.4 Add Upstash Redis token-bucket rate-limit to `services/usage.py`
  - File: `apps/api/src/services/usage.py` (continue from 4.3)
  - `class RateLimiter`: holds Upstash REST client; `async def check_rate_limit(user_id: UUID) -> None` — token bucket 10 req/min, 100 req/day on free
  - Singleton `rate_limiter` exported
  - Purpose: per-user rate limit independent of authoritative DB state (R10 of OWASP LLM Top 10)
  - _Leverage: `core/config.py`_
  - _Requirements: tech.md §Rate limiting, NFR Security_

### 5. RAG pipeline

- [ ] 5.1 Create `rag/parser.py` — PyMuPDF in subprocess with rlimits
  - File: `apps/api/src/rag/parser.py`
  - `def parse_pdf(pdf_bytes: bytes, *, wall_clock_s: int = 60, rss_limit_bytes: int = 1*1024**3) -> list[ParsedPage]`
  - Spawns child process via `multiprocessing.Process`; child sets `RLIMIT_AS` + `RLIMIT_CPU` then opens PyMuPDF; parent enforces wall-clock kill via `process.join(timeout)`
  - Returns list of `ParsedPage(page: int, text: str)`
  - Raises `ParseError(reason='parse_error')` on subprocess timeout/OOM/parse fail
  - Purpose: trust-boundary PDF parsing isolated from the FastAPI process
  - _Leverage: `core/security.py.assert_pdf_magic_bytes`_
  - _Requirements: R5.1, R5.2, R5.5, R14.1, R14.2_

- [ ] 5.2 Create `rag/chunker.py` — page-bound recursive splitter
  - File: `apps/api/src/rag/chunker.py`
  - `def chunk_pages(pages: list[ParsedPage], *, target_tokens: int = 1000, overlap_tokens: int = 150) -> list[ChunkInput]`
  - For each page independently: recursive split with separators `["\n\n", "\n", ". ", " "]`, token-bound at `target_tokens` with `overlap_tokens` overlap
  - Tokenizer: BERT WordPiece (matches `bge-base-en-v1.5`) — load via `transformers.AutoTokenizer.from_pretrained('BAAI/bge-base-en-v1.5')`
  - Hard invariant: a chunk's `page` is exactly one source page (ADR-0006)
  - Returns `list[ChunkInput(document_id_placeholder, page, content, token_count)]`
  - Purpose: page-bound chunking that preserves citation invariant
  - _Leverage: ADR-0006_
  - _Requirements: R5.3, R5.4, R5.6_

- [ ] 5.3 Create `prompts/contextual.v1.md` (and mirror at repo root)
  - Files: `apps/api/src/prompts/contextual.v1.md`, `prompts/contextual.v1.md`
  - Prompt body: instruct Gemini to emit a 1–2 sentence "where this fits in the doc" preamble for the given chunk
  - XML-wrap the chunk content in `<context>...</context>` (R14.6 prompt-injection guard)
  - Header comment: prompt-id `contextual.v1`, eval baseline TBD
  - Purpose: versioned prompt for the contextual-prefix call
  - _Leverage: code-standards.md §Prompts_
  - _Requirements: R6.1, R14.6_

- [ ] 5.4 Create `rag/contextual.py` — contextual prefix LLM call with budget cap + degradation
  - File: `apps/api/src/rag/contextual.py`
  - `async def contextual_prefix(chunks: list[ChunkInput], document_summary: str, *, budget_usd_micro: int = 10_000) -> list[ChunkInput]`
  - For each chunk: call `core.llm_router.complete(prompt=load('contextual.v1'), model='primary', max_tokens=120)`
  - Track per-document budget (`budget_usd_micro` default 10_000 µUSD = $0.01 per document, per R6.6); chunks past budget get `contextual=None` + WARN log (R6.6)
  - On LLM failure (any provider chain exhausted): set `contextual=None` for that chunk; do NOT raise (R6.4)
  - Returns chunks with `contextual` populated where call succeeded; None otherwise
  - Purpose: recall-lifting prefix with graceful degradation
  - _Leverage: `core/llm_router.py`, `core/observability.py`, `apps/api/src/prompts/contextual.v1.md`_
  - _Requirements: R6.1–R6.6_

- [ ] 5.5 Create `rag/embed.py` — `Embedder` Protocol + `BgeEmbedder` Strategy
  - File: `apps/api/src/rag/embed.py`
  - `class Embedder(Protocol): async def embed(self, texts: list[str]) -> list[list[float]]`
  - `class BgeEmbedder(Embedder)`: loads `BAAI/bge-base-en-v1.5` via `sentence_transformers.SentenceTransformer`; `embed()` batches at 32; returns 768-d vectors
  - Module-level `embedder: Embedder | None = None` set by `main.py` lifespan (Singleton)
  - `def get_embedder() -> Embedder` raises if not initialized
  - Purpose: in-container embedder loaded once at startup
  - _Leverage: `core/config.py`_
  - _Requirements: R7.1, R7.3, R7.4, structure.md §Strategy + Singleton_

- [ ] 5.6a Create `rag/ingest.py` — Template Method happy path
  - File: `apps/api/src/rag/ingest.py`
  - `async def ingest_document(*, user_id, document_id, r2_key, page_count, session) -> IngestResult`
  - Skeleton (happy path only): pull bytes from R2 → `parse_pdf` → `chunk_pages` → `contextual_prefix` (in batches) → `embedder.embed` → bulk INSERT chunks → UPDATE document.status='ready' → INSERT usage_events('ingestion')
  - Wraps execution in `core.observability.trace('ingest_document', …)` (R13.1)
  - Module docstring includes per-chunk storage estimate (~3.5 KB per chunk → ~17 GB at v0.2 5M-chunk projection); flag against Supabase Pro 8 GB ceiling per R7.7
  - **Failures bubble up** — classification + compensation lives in 5.6b
  - Returns `IngestResult(chunk_count, total_duration_ms, contextual_prefix_skipped, failure_reason=None)`
  - Purpose: happy-path skeleton callable from sync router and Inngest worker
  - _Leverage: tasks 5.1–5.5, `services/storage.py`, `services/usage.py`, `core/observability.py`, `models/chunk.py`_
  - _Requirements: R4.3, R5, R6, R7, R7.7, R9.2, R12.3, R13.1, R13.2_

- [ ] 5.6b Add failure classifier + compensation to `rag/ingest.py`
  - File: `apps/api/src/rag/ingest.py` (continue from 5.6a)
  - Wrap orchestrator body in try/except classifying exceptions into the `failure_reason` enum (parse_error, embedding_oom, pgvector_quota, provider_unavailable, ingestion_timeout, unknown)
  - On any classified failure: in **one Postgres transaction**, UPDATE document SET status='failed', failure_reason=…; DELETE chunks WHERE document_id=$1; INSERT usage_events('quota_refund')
  - Returns `IngestResult(…, failure_reason=…)` so the caller can render the user message
  - Purpose: deterministic failure handling per design.md Error Handling §10–§13
  - _Leverage: task 5.6a, `services/usage.refund_quota`_
  - _Requirements: R4.7, R6.4, R7.6, R9.3, R12.4_

### 6. Pydantic schemas

- [ ] 6.1 Create `schemas/documents.py` — request/response models
  - File: `apps/api/src/schemas/documents.py`
  - `UploadMeta(BaseModel)` with field constraints from R1 (byte_size ≤ 25MB, page_count ≤ 300, sha256 regex)
  - `UploadResponseData`, `DocumentOut`, `DocumentListOut`, `DeleteResponse`, `ErrorBody`, `ErrorEnvelope`, `IngestResult`
  - `FailureReason = Literal['parse_error','embedding_oom','pgvector_quota','provider_unavailable','ingestion_timeout','unknown']`
  - Purpose: typed I/O contracts; never inline in routers (per code-standards.md §FastAPI)
  - _Leverage: `models/document.py`_
  - _Requirements: design.md API Contracts, R2.5, R10.1, R11.1_

### 7. API surface

- [ ] 7.1 Create `api/deps.py` — `current_user` dependency with Clerk JWT verify + lazy upsert
  - File: `apps/api/src/api/deps.py`
  - `async def current_user(request: Request, session: AsyncSession = Depends(get_session)) -> User`
  - Verify Clerk JWT via `clerk-backend-sdk`; extract `sub` (user_id)
  - Lazy upsert: `INSERT INTO users (id, email, plan, consent_at) VALUES (...) ON CONFLICT (id) DO NOTHING` — populates Clerk first-login users on first authenticated request
  - Returns the `User` ORM row
  - Purpose: auth + lazy provisioning at the FastAPI boundary
  - _Leverage: `core/db.py`, `core/config.py`_
  - _Requirements: R2.1, R12.2 (auth ordering), design.md "What's Explicitly NOT Changing"_

- [ ] 7.2 Add `rate_limit` and `check_quota` to `api/deps.py`
  - File: `apps/api/src/api/deps.py` (continue from 7.1)
  - `async def rate_limit(user: User = Depends(current_user)) -> None` — calls `services.usage.rate_limiter.check_rate_limit(user.id)`
  - `def check_quota(kind: Literal['document','question'])` — returns a dependency factory; the returned dep calls `services.usage.check_quota(session, user.id, kind)`
  - Purpose: composable dependency chain; ordering enforced by `Depends` resolution
  - _Leverage: `services/usage.py`_
  - _Requirements: R12.1, R12.2_

- [ ] 7.3a Create `api/routers/documents.py` — POST `/upload` magic-byte sniff + dedup short-circuit
  - File: `apps/api/src/api/routers/documents.py`
  - `@router.post("/upload", response_model=...)` with Depends chain `current_user → rate_limit → check_quota('document')`
  - Steps: `core.security.assert_pdf_magic_bytes(body)` (R14.3) → `SELECT id, status FROM documents WHERE user_id=$1 AND sha256=$2 LIMIT 1`; on hit, return 200 `{document_id, status, duplicate_of_existing: true, ingestion_mode: <existing>}` without touching R2 (R3.1, R3.2)
  - Returns `UploadResponseData` per design.md API Contracts
  - Purpose: the cheap-path early returns — no R2 / no quota consumed on duplicate
  - _Leverage: tasks 4.3, 6.1, 7.1, 7.2, 3.4_
  - _Requirements: R3.1, R3.2, R12.2, R14.3_

- [ ] 7.3b Add R2 upload + DB transaction with Saga compensation to POST `/upload`
  - File: `apps/api/src/api/routers/documents.py` (continue from 7.3a)
  - On dedup miss: call `services.storage.upload_pdf(user_id, document_id, body)` → DB tx INSERT documents (status='ingesting') + INSERT usage_events('document_consumed') in one tx (R2.3, R12.1a)
  - On DB tx fail after R2 success: compensating `services.storage.delete_object(...)` (R2.4a); on compensating-delete-fail: emit `reconciliation_p0` structlog ERROR with the orphan key for the janitor
  - On R2 fail: return 502 `{"error":{"code":"upload_failed",...}}` (R2.4)
  - Purpose: implement the Saga pattern across R2 ↔ Postgres
  - _Leverage: task 7.3a, services/storage, services/usage_
  - _Requirements: R2.2, R2.3, R2.4, R2.4a, R12.1a_

- [ ] 7.3c Add sync vs async ingestion branch to POST `/upload`
  - File: `apps/api/src/api/routers/documents.py` (continue from 7.3b)
  - On `page_count <= 50`: call `rag.ingest.ingest_document` inline within the request handler; return 200 with the resulting `status` (`ready` or `failed`) and `ingestion_mode='sync'` (R4.1, R4.3)
  - On `page_count > 50`: emit Inngest event `ingest.requested` with payload `{user_id, document_id, r2_key, page_count, trace_id}` and `idempotency_key=document_id` (R4.2, R4.4); return 200 `status='ingesting', ingestion_mode='async'`
  - Purpose: the routing decision and call to the orchestrator (or Inngest)
  - _Leverage: task 7.3b, 5.6a, 5.6b, 8.1_
  - _Requirements: R4.1, R4.2, R4.3, R4.4_

- [ ] 7.4 Add GET `/documents` and GET `/documents/{id}` to the router
  - File: `apps/api/src/api/routers/documents.py` (continue from 7.3)
  - `GET /` — list all documents for authenticated user, ordered by `created_at DESC`, with `WHERE user_id = $1` (R8 invariant)
  - `GET /{id}` — single document; 404 if not found OR not owned (R10.5)
  - No quota gate on reads (R10.6)
  - Purpose: document discovery + status polling endpoints
  - _Leverage: task 7.3, `models/document.py`_
  - _Requirements: R10.1, R10.2, R10.4, R10.5, R10.6_

- [ ] 7.5 Add DELETE `/documents/{id}` — Saga implementation
  - File: `apps/api/src/api/routers/documents.py` (continue from 7.4)
  - Step (a): R2 delete → on fail return 502 (R11.2)
  - Step (b): Postgres tx — DELETE documents (cascades to chunks via FK) + INSERT audit_events → on fail log P0 reconciliation event (R11.2a) + return 500 reconciliation_pending
  - Step (c): Langfuse delete-by-tag(document_id) — fire-and-forget, WARN on fail (R11.1 step c)
  - 204 No Content on full success
  - Purpose: per-document DPDP cascade with explicit Saga
  - _Leverage: task 7.4, `services/storage.py`, `core/observability.py`_
  - _Requirements: R11.1, R11.2, R11.2a, R11.3, R11.4_

- [ ] 7.6 Wire the router into the FastAPI app
  - File: `apps/api/src/api/__init__.py`, `apps/api/src/api/routers/__init__.py`
  - Re-export `documents.router`
  - Purpose: clean router registration for `main.py` to mount
  - _Leverage: task 7.5_
  - _Requirements: structure.md §Module Boundaries_

### 8. Workers (Inngest)

- [ ] 8.1 Create `workers/ingest_worker.py` — Inngest async handler
  - File: `apps/api/src/workers/ingest_worker.py`
  - `@inngest.create_function(name="handle_ingest_requested", trigger=inngest.TriggerEvent("ingest.requested"))`
  - Steps: HMAC-verify event (R14.5) → `SELECT 1 FROM chunks WHERE document_id=$1 LIMIT 1` early-exit (R4.5) → call `rag.ingest.ingest_document` → on retry exhaustion flip status to failed with appropriate `failure_reason`
  - Purpose: durable async path for > 50-page PDFs
  - _Leverage: tasks 5.6, 3.4 (HMAC verify), `core/db.py`_
  - _Requirements: R4.2, R4.4, R4.5, R4.6, R4.7, R14.5_

- [ ] 8.2 Create `workers/janitor.py` — stuck-row cron
  - File: `apps/api/src/workers/janitor.py`
  - `@inngest.create_function(name="stuck_row_janitor", trigger=inngest.TriggerCron("*/5 * * * *"))`
  - Query: `UPDATE documents SET status='failed', failure_reason='ingestion_timeout' WHERE status='ingesting' AND created_at < now() - interval '5 minutes'`; in same tx delete partial chunks for those documents
  - Also reconcile orphan-R2 keys: source-of-truth is structlog ERROR events with `event="reconciliation_p0"` (emitted from R2.4a and R11.2a); the janitor reads the last 5 minutes of these events from the structured-log store (Better Stack via API) OR scans `documents` rows in `failed` state with `failure_reason='unknown'` whose R2 object still exists (best-effort; full implementation may defer the log-source path to `observability-and-security` spec)
  - Purpose: convergence safety net
  - _Leverage: `core/db.py`, `services/storage.py`_
  - _Requirements: R9.5_

- [ ] 8.3 Create the Inngest webhook entry-point router
  - File: `apps/api/src/api/routers/inngest.py`
  - `@router.post("/inngest")` — receives Inngest webhooks; verifies HMAC; dispatches to registered functions
  - Purpose: HTTP surface for Inngest invocations
  - _Leverage: tasks 8.1, 8.2, 3.4_
  - _Requirements: R14.5_

### 9. Main entrypoint

- [ ] 9.1 Create `apps/api/src/main.py` with FastAPI app + lifespan
  - File: `apps/api/src/main.py`
  - `@asynccontextmanager async def lifespan(app: FastAPI)`: load `BgeEmbedder` Singleton; if load fails, set health status to "unhealthy" so `/health` returns 503 (R7.2)
  - Initialize Sentry, Langfuse, structlog at startup
  - Mount `documents.router` and `inngest.router`
  - `GET /health` — returns `{status, embedder_loaded, db, r2}` (used by runbook Resolution A)
  - Purpose: app entry-point; orchestrates Singleton initialization
  - _Leverage: tasks 3.1–3.6, 5.5, 7.6, 8.3_
  - _Requirements: R7.1, R7.2_

### 10. Frontend (Next.js)

- [ ] 10.1a Bootstrap `apps/web` — package.json + tsconfig + next.config
  - Files: `apps/web/package.json`, `apps/web/tsconfig.json`, `apps/web/next.config.ts`
  - `package.json` declares Next.js 15, React 19, Tailwind v4, shadcn deps, Clerk, react-pdf, react-resizable-panels per `tech.md`
  - `tsconfig.json` strict mode; path aliases `@/*` → `apps/web/`
  - Purpose: minimum scaffolding that makes `pnpm --filter web dev` resolve
  - _Leverage: tech.md §Frontend_
  - _Requirements: tech.md §Frontend, code-standards.md §TypeScript_

- [ ] 10.1b Create `app/layout.tsx` + `globals.css` with Tailwind v4 `@theme` tokens
  - Files: `apps/web/app/layout.tsx`, `apps/web/app/globals.css`
  - `globals.css` `@theme` block with token names from `context/design.md` §3 (color, space scale `--space-1`..`--space-12`, radius set `4|6|8|12`, text scale)
  - `app/layout.tsx` loads Geist + Geist Mono via `next/font/google`; wraps `<html lang="en">` + `<ThemeProvider>`
  - Purpose: design-token foundation for every component
  - _Leverage: task 10.1a, `context/design.md` §3_
  - _Requirements: code-standards.md §Styling_

- [ ] 10.1c Create `apps/web/middleware.ts` — Clerk session middleware
  - File: `apps/web/middleware.ts`
  - `clerkMiddleware()` from `@clerk/nextjs/server`; protects `/(app)/*` routes; public landing + `/legal/*` open
  - Purpose: auth gate before any route handler runs
  - _Leverage: task 10.1a_
  - _Requirements: tech.md §Auth, code-standards.md §Next.js 15_

- [ ] 10.2 Create `components/widgets/upload-zone.tsx` — pdf.js validation + SHA-256
  - File: `apps/web/components/widgets/upload-zone.tsx`
  - Dropzone using `react-dropzone` or native `<input type="file">`
  - Pipeline: MIME/magic-byte check (first) → size check → page-count check via pdf.js → text-layer detection on first/middle/last page → SHA-256 of file bytes
  - Reject strings exactly per R1.2–R1.5; toasts via `sonner`
  - On all checks pass: POST to `/api/documents/upload` with `{file, meta}` form-data
  - Purpose: client-side gate that catches unsuitable PDFs before any network call
  - _Leverage: `apps/web/components/ui/` (shadcn primitives bootstrapped in 10.1)_
  - _Requirements: R1.1–R1.7_

- [ ] 10.3 Create `components/widgets/document-list.tsx` — listing + status polling
  - File: `apps/web/components/widgets/document-list.tsx`
  - Fetches `GET /api/documents` server-side (Server Component); shows table with title/status/page_count
  - For rows with `status='ingesting'`, renders client-component child that polls `GET /api/documents/{id}` every 2s until terminal (R10.3)
  - Status pills with icon + text (a11y-correct, not color-only — NFR Usability)
  - Delete button → `DELETE /api/documents/{id}` with confirmation dialog
  - Purpose: user surface for document state
  - _Leverage: task 10.1_
  - _Requirements: R10.1, R10.3, R10.4, R11_

- [ ] 10.4 Create Next.js proxy `app/api/documents/upload/route.ts`
  - File: `apps/web/app/api/documents/upload/route.ts`
  - Verify Clerk session; forward `multipart/form-data` to FastAPI `/api/documents/upload`; pass through response unchanged
  - **Zero business logic** per code-standards.md §API Routes
  - Purpose: thin proxy that hides the FastAPI URL from the browser
  - _Leverage: `apps/web/middleware.ts` (task 10.1)_
  - _Requirements: R2.1, code-standards.md §API Routes_

- [ ] 10.5 Create Next.js proxies `app/api/documents/route.ts` + `app/api/documents/[id]/route.ts`
  - Files: `apps/web/app/api/documents/route.ts`, `apps/web/app/api/documents/[id]/route.ts`
  - GET (list), GET (by id), DELETE — each is a thin pass-through with Clerk session validation
  - Purpose: complete the proxy surface for list/get/delete
  - _Leverage: task 10.4_
  - _Requirements: R10, R11_

### 11. Shared types

- [ ] 11.1 Create `packages/shared-types` with zod mirrors
  - Files: `packages/shared-types/package.json`, `packages/shared-types/src/documents.ts`, `packages/shared-types/src/index.ts`
  - Zod schemas mirroring `schemas/documents.py`: `UploadMetaSchema`, `UploadResponseDataSchema`, `DocumentOutSchema`, `ErrorEnvelopeSchema`
  - Inferred types via `z.infer<typeof ...>` exported with the `Schema` suffix dropped
  - Purpose: single contract source between Next.js proxy and FastAPI
  - _Leverage: task 6.1_
  - _Requirements: tech.md §Shared, code-standards.md §TypeScript_

### 12. Tests — unit

- [ ] 12.1 Create `tests/unit/test_chunker.py` — page-bound chunking invariants
  - File: `apps/api/tests/unit/test_chunker.py`
  - Tests: single-page input → all chunks `page == 1`; multi-page input with paragraph crossing page break → no chunk has content from two pages (ADR-0006); 1000/150 math on 5-page synthetic input; empty page → zero chunks
  - Purpose: enforce ADR-0006 invariant in code
  - _Leverage: task 5.2_
  - _Requirements: R5.3, R5.4, R5.5, R5.6_

- [ ] 12.2 Create `tests/unit/test_parser.py` — PyMuPDF subprocess wrapper
  - Files: `apps/api/tests/unit/test_parser.py`, `apps/api/tests/fixtures/sample_50p.pdf` (small known-good fixture)
  - Tests: happy path (correct page count + text); fixture exceeding RSS or wall-clock raises `ParseError(reason='parse_error')`; magic-byte sniff rejects non-PDF
  - Purpose: PDF parser correctness + DoS resistance
  - _Leverage: tasks 5.1, 3.4_
  - _Requirements: R5.1, R5.5, R14.1, R14.3_

- [ ] 12.3 Create `tests/unit/test_storage.py` — R2 Adapter prefix-mismatch defense
  - File: `apps/api/tests/unit/test_storage.py`
  - Mock `boto3` client; assert `upload_pdf` constructs `users/{user_id}/...` key; assert `delete_object` raises `R2KeyMismatch` if key prefix doesn't match `expected_user_id`
  - Purpose: per-user prefix isolation + defense-in-depth
  - _Leverage: tasks 4.1, 4.2_
  - _Requirements: R2.7, R14.8_

- [ ] 12.4 Create `tests/unit/test_usage.py` — quota arithmetic round-trip
  - File: `apps/api/tests/unit/test_usage.py`
  - Tests: `consume → check (count=1) → refund → check (count=0)` round-trip preserves count; 5th doc on free plan succeeds, 6th raises `QuotaExceeded`; ingestion event records cost correctly
  - Purpose: quota math correctness + free-plan boundary enforcement
  - _Leverage: tasks 4.3, 2.5, 2.8_
  - _Requirements: R12.1, R12.1a, R12.4, R12.5_

- [ ] 12.5 Create `tests/unit/test_contextual.py` — graceful degradation
  - File: `apps/api/tests/unit/test_contextual.py`
  - Mock `core.llm_router.complete` to raise `AllProvidersUnavailable` → assert affected chunks return with `contextual=None` (no exception)
  - Mock to exhaust budget mid-batch → assert remaining chunks return with `contextual=None` + WARN event emitted
  - Purpose: R6.4 + R6.6 graceful degradation
  - _Leverage: task 5.4_
  - _Requirements: R6.4, R6.6_

- [ ] 12.6 Create `tests/unit/test_llm_router.py` — failover-chain selection
  - File: `apps/api/tests/unit/test_llm_router.py`
  - Tests: primary 429 → fallback called; fallback 5xx → batch called; all fail → `AllProvidersUnavailable` raised
  - Purpose: failover chain correctness
  - _Leverage: task 3.6_
  - _Requirements: R6.2_

### 13. Tests — integration (Postgres + pgvector)

- [ ] 13.1 Create `tests/integration/conftest.py` — DB + Clerk fixtures
  - File: `apps/api/tests/integration/conftest.py`
  - Pytest fixtures: ephemeral Postgres DB via testcontainers (or `docker-compose.test.yml`); `pgvector` extension installed; migration applied
  - Clerk test JWT fixture for two seeded users (`user_a`, `user_b`)
  - LLM router mock fixture returning deterministic prefixes
  - Purpose: shared test substrate for every integration test
  - _Leverage: task 2.2–2.4 (migration), `core/db.py`_
  - _Requirements: tech.md §Testing_

- [ ] 13.2a Create `tests/integration/test_cross_tenant_isolation.py` — **MANDATORY CI GATE**
  - File: `apps/api/tests/integration/test_cross_tenant_isolation.py`
  - Seed `user_a` and `user_b`; ingest one PDF per user using the real `rag.ingest.ingest_document`; build a vector query whose top-similarity chunk would belong to user B
  - Exercise the helper that `documents` router uses to filter chunks during the delete cascade (the only `chunks` query in v0.1 ingestion)
  - Assert returned set contains zero chunks where `user_id == user_b`
  - Purpose: **mandatory CI gate** — blocks merge on cross-tenant leak (R8.3)
  - _Leverage: task 13.1, task 7.5_
  - _Requirements: R8.1, R8.2, R8.3, R8.4_

- [ ] 13.2b Create `tests/integration/test_chunks_query_coverage.py` — R8.5 source scan
  - File: `apps/api/tests/integration/test_chunks_query_coverage.py`
  - At collection time, walk `apps/api/src/` for `from chunks` / `FROM chunks` / `select(Chunk)` patterns; build the set of files that issue queries against `chunks`
  - Assert every such file is referenced by at least one test in `tests/integration/test_cross_tenant_isolation.py` or a sibling test in the same module
  - This enforces R8.5: any new query against `chunks` automatically blocks merge until the cross-tenant test exercises it
  - Purpose: **machine-enforced R8.5** — prevents future PRs from sneaking in `chunks` queries that bypass the isolation test
  - _Leverage: task 13.2a_
  - _Requirements: R8.5_

- [ ] 13.3 Create `tests/integration/test_ingest_happy_path_sync.py`
  - File: `apps/api/tests/integration/test_ingest_happy_path_sync.py`
  - Real `rag.ingest.ingest_document` against fixture 50-page PDF + real local pgvector + mocked LLM router
  - Asserts: status flips `ingesting → ready`; chunks count matches expected; every chunk's `page` is between 1 and 50; `contextual` populated; `usage_events` has `ingestion` row
  - Purpose: end-to-end sync ingestion against the real DB
  - _Leverage: tasks 13.1, 5.6_
  - _Requirements: R4.1, R4.3, R5, R6, R7, R9.2, R12.3_

- [ ] 13.4 Create `tests/integration/test_ingest_happy_path_async.py`
  - File: `apps/api/tests/integration/test_ingest_happy_path_async.py`
  - Emit Inngest event via Inngest test SDK; assert worker invocation completes with same chunk-count + status assertions as 13.3
  - Test idempotency: emit the same event twice → no duplicate chunks (R4.5)
  - Purpose: async path parity with sync path
  - _Leverage: task 13.3, task 8.1_
  - _Requirements: R4.2, R4.4, R4.5, R4.6_

- [ ] 13.5 Create `tests/integration/test_ingest_failure_paths.py`
  - File: `apps/api/tests/integration/test_ingest_failure_paths.py`
  - Cover each `failure_reason`: corrupt PDF (`parse_error`); mock embedder raises (`embedding_oom`); mock DB raises constraint (`pgvector_quota`); mock router raises across all retries (`provider_unavailable`); manual stuck-row insert + janitor invocation (`ingestion_timeout`)
  - Assert: status='failed'; chunks deleted; quota refunded
  - Purpose: failure-mode coverage matching design.md Error Handling
  - _Leverage: tasks 5.6, 8.2_
  - _Requirements: R4.7, R6.4, R7.6, R9.3, R9.5, R12.4_

- [ ] 13.6 Create `tests/integration/test_dedup.py`
  - File: `apps/api/tests/integration/test_dedup.py`
  - Same SHA-256 + same user → second upload returns existing `document_id` with `duplicate_of_existing: true`, no quota consumed (R3.1, R3.2)
  - Same SHA-256 + different user → two distinct documents (R3.4)
  - Purpose: dedup invariants
  - _Leverage: task 7.3_
  - _Requirements: R3.1, R3.2, R3.3, R3.4_

- [ ] 13.7 Create `tests/integration/test_delete_saga.py`
  - File: `apps/api/tests/integration/test_delete_saga.py`
  - Happy path: DELETE → 204; document gone; chunks gone; audit_events row inserted
  - R2-fail: mock R2 to raise → 502; document still present; no audit_events row
  - R2-ok-but-DB-fail: mock DB tx to raise → 500 reconciliation_pending; P0 log emitted; document still present
  - Purpose: Saga semantics including compensation paths
  - _Leverage: task 7.5_
  - _Requirements: R11.1, R11.2, R11.2a_

- [ ] 13.8 Create `tests/integration/test_quota.py`
  - File: `apps/api/tests/integration/test_quota.py`
  - Boundary test: 5 successful uploads on free plan; 6th returns 402 quota_exceeded
  - Failed-ingestion-refund: ingest a corrupt PDF → status=failed, quota_refund event written, next upload succeeds
  - Duplicate doesn't consume: 2nd upload of same SHA-256 → no consumption
  - Purpose: quota gate + refund correctness
  - _Leverage: tasks 4.3, 7.3_
  - _Requirements: R12.1, R12.1a, R12.4, R3_

### 14. Tests — frontend E2E (Playwright)

- [ ] 14.1 Bootstrap Playwright + axe-core in `apps/web/e2e/`
  - Files: `apps/web/playwright.config.ts`, `apps/web/e2e/fixtures/test_text.pdf`, `apps/web/e2e/fixtures/test_scanned.pdf`
  - Configure Playwright for Chrome + Firefox; install `@axe-core/playwright`
  - **Clerk auth strategy**: install `@clerk/testing`; configure `clerk.setupClerkTestingToken()` in Playwright `globalSetup`. As a fallback, gate `apps/web/middleware.ts` on `process.env.E2E_AUTH_BYPASS === '1'` (only when `NODE_ENV !== 'production'`) and seed a `storageState.json` with a synthetic Clerk session for the test runner. Document the chosen path in `apps/web/e2e/README.md`.
  - Purpose: E2E test substrate that 14.2/14.3/14.4 can rely on; resolves the "how do we log in from Playwright" question up-front
  - _Leverage: task 10.1c (Clerk middleware)_
  - _Requirements: tech.md §Code Quality Tools (a11y), tech.md §Testing_

- [ ] 14.2 Create `e2e/upload-text-pdf.spec.ts` — happy path E2E
  - File: `apps/web/e2e/upload-text-pdf.spec.ts`
  - Drag fixture text PDF → assert progress visible; poll until status='ready'; assert appears in document list; assert `axe-core` reports zero violations on upload zone + document list
  - Purpose: end-to-end browser flow for the golden path
  - _Leverage: tasks 14.1, 10.2, 10.3_
  - _Requirements: R1, R2, R10_

- [ ] 14.3 Create `e2e/upload-scanned-pdf.spec.ts` + `e2e/upload-oversized.spec.ts`
  - Files: `apps/web/e2e/upload-scanned-pdf.spec.ts`, `apps/web/e2e/upload-oversized.spec.ts`
  - Scanned PDF → assert exact R1.5 reject string in toast; assert no network call to `/api/documents/upload`
  - Oversized (30 MB) PDF → assert R1.3 reject string
  - Purpose: client-side rejection paths verified end-to-end
  - _Leverage: task 14.1_
  - _Requirements: R1.3, R1.5, R1.6_

- [ ] 14.4 Create `e2e/delete-document.spec.ts`
  - File: `apps/web/e2e/delete-document.spec.ts`
  - Upload + ingest a doc; click delete + confirm; assert document disappears from list; assert direct URL to `/api/documents/{id}` returns 404
  - Purpose: end-to-end deletion + non-enumerating 404
  - _Leverage: tasks 14.1, 10.3, 10.5_
  - _Requirements: R10.5, R11.1_

### 15. CI wiring

- [ ] 15.1 Create `.github/workflows/lint.yml`
  - File: `.github/workflows/lint.yml`
  - Job: ruff format-check + ruff lint + mypy --strict on `apps/api/src/`; eslint + tsc --noEmit on `apps/web/`
  - Triggers: PR + push to main
  - Purpose: lint/type-check gate
  - _Leverage: task 1.5_
  - _Requirements: tech.md §Code Quality Tools_

- [ ] 15.2 Create `.github/workflows/test.yml` — pytest with the cross-tenant CI gate
  - File: `.github/workflows/test.yml`
  - Job: spin up Postgres + pgvector via service container; run `pytest apps/api/tests/unit/` then `pytest apps/api/tests/integration/`
  - **Mark integration test as required check**: failure of `test_cross_tenant_isolation.py` blocks merge (R8.3)
  - Emit `cross_tenant_test_pass` signal to Better Stack via webhook on each run (per design.md Observability fix)
  - Purpose: backend test gate including the mandatory cross-tenant CI gate
  - _Leverage: tasks 12.1–12.6, 13.1–13.8_
  - _Requirements: R8.3, tech.md §Code Quality Tools_

- [ ] 15.3 Create `.github/workflows/e2e.yml`
  - File: `.github/workflows/e2e.yml`
  - Job: spin up Next.js + FastAPI + Postgres in service containers; run `pnpm playwright test apps/web/e2e/`
  - Triggers: PR + push to main
  - Purpose: E2E test gate
  - _Leverage: tasks 14.1–14.4_
  - _Requirements: tech.md §Code Quality Tools_

---

## Coverage matrix (requirement → task)

| Requirement | Tasks |
|---|---|
| R1 (pre-upload validation) | 10.2, 14.2, 14.3 |
| R2 (R2 upload + Saga) | 4.1, 4.2, 7.3a, 7.3b, 13.5 (R2-fail path), 13.7 |
| R3 (per-user dedup) | 2.2 (UNIQUE constraint), 7.3a, 13.6 |
| R4 (sync vs async routing) | 7.3c, 8.1, 8.3, 13.3, 13.4, 13.5 |
| R5 (page-aware chunking) | 5.1, 5.2, 12.1, 12.2 |
| R6 (contextual prefix) | 3.6, 5.3, 5.4, 12.5 |
| R7 (embedding & vector persistence) | 2.3, 2.7, 5.5, 5.6a, 9.1 (Singleton load) |
| R7.7 (per-chunk storage budget docs) | 5.6a (module docstring) |
| R8 (cross-tenant isolation, **CI gate**) | 2.3 (denormalized + index), 7.4, 13.2a (mandatory), 13.2b (R8.5 source scan), 15.2 |
| R9 (status state machine) | 2.2 (CHECK), 2.6, 5.6a, 5.6b, 8.2 (janitor) |
| R10 (listing + visibility) | 7.4, 10.3, 10.5, 14.4 |
| R11 (per-doc delete Saga) | 7.5, 13.7 |
| R12 (quota + metering) | 2.4, 2.8, 3.1 (PLAN_LIMITS), 4.3, 7.2, 7.3b, 12.4, 13.8 |
| R13 (observability) | 3.2, 3.5, 5.6a (trace wrap), 9.1 (Sentry init) |
| R14 (security hardening) | 3.4, 4.2 (R14.8), 5.1 (R14.1, R14.2), 5.3 (R14.6), 7.3a (R14.3), 8.1 (R14.5), 9.1 (init) |
| NFR Performance | 5.5 (Singleton), 5.6a (batched embed), 13.3 (latency assertions) |
| NFR Security | 13.2a (CI gate) + every R8/R14 task |
| NFR Reliability | 8.1 (idempotency), 8.2 (janitor), 5.6b (atomic write + compensation), 13.5, 13.7 |
| NFR Usability | 10.2 (exact reject strings), 10.3 (status pills + a11y), 14.2 (axe-core) |

---

## What's deliberately deferred

These are **not tasks** in this spec — they live in other specs or v0.2:

- `apps/api/src/prompts/registry.py` (Langfuse prompt-registry sync) — `structure.md` lists it but v0.1 uses static Markdown loading; the registry sync is deferred to `observability-and-security` once a second prompt (`answer.v3.md`) lands in `qa-agent`
- Clerk webhook for first-login user provisioning beyond the lazy upsert in `api/deps.py.current_user` (covered by 7.1 lazy-upsert; full webhook is a `chat-ui`/auth concern)
- Full quota widget UI (lives in `chat-ui` + `quota-and-dpdp`)
- User-level "delete all my data" cascade (lives in `quota-and-dpdp`)
- QA pipeline (`qa-agent` spec — retrieves from `chunks` written here)
- Citation rendering & PDF highlighting (`chat-ui` + `pdf-viewer-citations`)
- Eval gate wiring against `/api/chat` (`qa-agent` is the consumer)
- OCR for scanned PDFs (v0.2)
- Hindi UI strings (v0.2; tokens already in `context/design.md`)
- Multi-tenant team workspaces (v0.2)
- Payments / Dodo webhook (v0.2)

---

## Approval

- [ ] Reviewed by user (`/spec-tasks` approval gate)
- [ ] Validated by `spec-task-validator` (PASS / NEEDS_IMPROVEMENT / MAJOR_ISSUES)
- [ ] Promoted to `/spec-execute {task-id} document-ingestion` (sequential) or `/spec-split-tasks` + `/spec-execute-parallel` (wave-based)
