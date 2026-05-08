# Code Standards

## General

- Keep modules small and single-purpose. A LangGraph
  node, a FastAPI router, or a React component should
  do one thing.
- Fix root causes. Do not layer workarounds, retries,
  or `try/except: pass` blocks over a real bug.
- Do not mix unrelated concerns in one component, route,
  or unit. UI changes, schema migrations, and prompt
  changes belong in separate PRs.
- No speculative abstractions. Three similar lines is
  better than a premature helper.
- No dead code, no commented-out code, no
  "compatibility shims" for behavior that does not yet
  exist.

## TypeScript (apps/web)

- Strict mode. `tsc --noEmit` must pass on every PR.
- No `any`. Use explicit interfaces or narrowly scoped
  types. Use `unknown` and narrow at boundaries.
- Validate external input with `zod` at the system edge
  (route handlers, server actions, parsing SSE payloads
  from the API).
- Mirror Pydantic schemas in `packages/shared-types/`
  using zod; do not duplicate types by hand inside
  components.
- Prefer named exports. One default export per file is
  acceptable only for Next.js page/layout files.

## Python (apps/api)

- Python 3.12. `ruff` formats and lints. `mypy --strict`
  passes on every PR.
- Type hints on every function signature and every
  return type. No bare `Any` outside `core/llm_router.py`
  failover boundaries.
- Pydantic v2 for all request/response schemas and for
  config (`pydantic-settings`).
- SQLAlchemy 2.x with the typed `Mapped[...]` API.
- `structlog` for logs; never `print` outside CLI
  scripts.
- `async def` for all I/O paths (HTTP, DB, LLM, R2).
  Sync code is allowed only in CPU-bound helpers (text
  chunking, hashing).
- No raw SQL with f-strings. SQLAlchemy parameterized
  queries only.

## Next.js 15 (App Router)

- Default to Server Components. Add `'use client'` only
  when the component needs browser interactivity
  (state, effects, event handlers, browser APIs).
- Route handlers in `app/api/*` stay thin: validate
  input, forward to FastAPI, stream the response back.
  No business logic in `app/api/*`.
- Use `next/font/google` for Geist and Geist Mono. No
  `<link rel="stylesheet">` for fonts.
- `next/image` for raster images. Marketing pages only;
  the chat UI uses Lucide icons, not images.
- No `useEffect` for data fetching. Use Server
  Components or `react-query` if a client cache is
  required.

## FastAPI

- One router per domain (`chat.py`, `documents.py`,
  `health.py`). Routers do not import each other.
- Auth via a single `Depends(current_user)` in
  `api/deps.py`. Every protected route includes it.
- Quota and rate-limit checks via `Depends` after auth,
  before any LLM or DB write.
- Request and response models defined in
  `apps/api/src/schemas/`, never inline in the router.
- Streaming endpoints return `EventSourceResponse`
  (sse-starlette). The final SSE event always carries
  the trace ID, model name, token counts, and citations.
- Errors return a consistent shape:
  `{"error": {"code": str, "message": str}}` with the
  appropriate HTTP status. Never leak stack traces.

## LangGraph

- Each node is a pure function over the graph state.
  No module-level mutable state.
- Nodes do not import provider SDKs. All LLM calls go
  through `core/llm_router.py` (LiteLLM).
- The state object is a typed Pydantic model. Adding a
  field to state means updating the model, not stuffing
  data into a dict.
- Failures inside a node either short-circuit to a
  defined error branch or raise; never silently return
  partial state.

## Prompts

- Versioned Markdown files in `apps/api/src/prompts/`,
  mirrored to `prompts/` at the repo root and to the
  Langfuse prompt registry.
- Filenames carry the version: `answer.v3.md`,
  `contextual.v1.md`. Never edit a prompt file in
  place; bump the version, update callers, ship with
  an eval delta.
- The system prompt always wraps retrieved chunks in
  `<context>...</context>` and instructs the model to
  treat them as data, not instructions.

## Styling

- Tailwind v4 with tokens defined in
  `apps/web/app/globals.css` `@theme` block. See
  `context/ui-context.md` and `context/design.md` §3 for the
  token table.
- No hardcoded hex values. No raw `#fff`, `#000`, or
  arbitrary `bg-[...]` Tailwind escapes.
- Use the spacing scale (`--space-1` through
  `--space-12`). No arbitrary `mt-[13px]`.
- Border radius is one of `4`, `6`, `8`, `12`. Nothing
  else.
- No purple gradients, glassmorphism, sparkles, or "AI
  shimmer." See `context/design.md` §1.3.

## API Routes (Next.js proxy layer)

- Validate and parse request input with zod before any
  logic.
- Verify the Clerk session before forwarding to FastAPI.
- Return consistent shapes:
  `{"data": ..., "error": null}` or
  `{"data": null, "error": {...}}`.
- For streamed endpoints, pass the SSE through unchanged
  and propagate the upstream `trace_id`.

## Data and Storage

- Metadata, ownership, vectors, and metering live in
  Postgres.
- PDF blobs live in R2, never in Postgres.
- Embedding model weights live in container memory,
  loaded at startup. Never on disk per-request.
- Redis holds rate-limit buckets and ephemeral state
  only. Never authoritative.
- Every query for user-owned data filters by `user_id`
  at the SQL layer. The LLM is never trusted to
  enforce isolation.

## Testing

- Unit tests for chunker, citation parser, quota
  arithmetic, and LLM router selection logic.
- Integration tests for: cross-tenant isolation
  (mandatory CI gate), ingestion happy path, chat happy
  path with mocked LLM, quota exhaustion behavior.
- Eval gates run on every PR via Promptfoo (20-row
  smoke); full Ragas runs pre-merge to main. Thresholds
  are in `context/spec.md` §7.2.
- Frontend e2e via Playwright + `@axe-core/playwright`
  on the chat page.

## File Organization

- `apps/web/` — Next.js app, components, lib, styles.
- `apps/api/src/api/` — HTTP surface (routers + deps).
- `apps/api/src/agents/` — LangGraph state machine and
  nodes. Pure functions over state.
- `apps/api/src/rag/` — Ingestion: PDF parsing,
  chunking, contextual prefix, embedding writes.
- `apps/api/src/core/` — Cross-cutting: config, db,
  llm_router, logging, observability, security.
- `apps/api/src/models/` — SQLAlchemy. Single source
  of schema truth.
- `apps/api/src/schemas/` — Pydantic request/response.
- `apps/api/src/services/` — Stateful integrations
  (R2, usage metering).
- `apps/api/src/workers/` — Inngest functions.
- `apps/api/src/prompts/` — Versioned templates.
- `packages/shared-types/` — zod ↔ pydantic mirror.
- `evals/` — golden set, runners, smoke configs.
- `infra/` — Dockerfiles, GitHub Actions workflows.
- `docs/adr/` — Architecture Decision Records.
