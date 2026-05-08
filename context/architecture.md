# Architecture Context

The full stack rationale, request lifecycle diagram, SQL
data model, and ADRs live in `context/spec.md` §5–§6 and
Appendix A. This file is the agent's working summary —
read `context/spec.md` when implementing a feature that touches
the data model, ingestion pipeline, or LLM router.

## Stack

| Layer            | Technology                                      | Role                                                   |
| ---------------- | ----------------------------------------------- | ------------------------------------------------------ |
| Frontend         | Next.js 15 (App Router) + TypeScript            | UI, SSE consumer, marketing pages                      |
| AI UI            | Vercel AI SDK 5 + AI Elements + shadcn/ui       | Streaming chat, sources, reasoning components          |
| PDF rendering    | `react-pdf` (pdf.js)                            | Page-precise viewer with citation highlighting         |
| Backend          | FastAPI (Python 3.12, async)                    | API, SSE streaming, ingestion entry points             |
| Agent runtime    | LangGraph (Python)                              | embed → retrieve → rerank → gate → generate            |
| LLM router       | LiteLLM                                         | Single client, provider failover, budget tracking      |
| Primary LLM      | Gemini 2.5 Flash                                | 1M context, free tier, default generation              |
| Fallback LLM     | Groq `llama-3.3-70b-versatile`                  | Sub-second TTFT failover                               |
| Batch LLM        | Cerebras `gpt-oss-120b`                         | Ingestion-time enrichment (contextual prefix)          |
| Embeddings       | `BAAI/bge-base-en-v1.5` (in-container)          | 768-d, no network call                                 |
| Reranker         | Cohere `rerank-v3.5`                            | Quality lever; local `bge-reranker-v2-m3` fallback     |
| Vector DB        | pgvector on Supabase                            | Colocated with relational data                         |
| Database         | Postgres 15 (Supabase, Mumbai)                  | DPDP residency; pgvector built-in                      |
| Object storage   | Cloudflare R2                                   | PDFs; $0 egress                                        |
| Auth             | Clerk                                           | OAuth, MFA, breached-password detection                |
| Rate limiting    | Upstash Redis (`@upstash/ratelimit`)            | Per-user token bucket                                  |
| Observability    | Langfuse Cloud                                  | LLM traces, prompt registry, LLM-as-judge              |
| App monitoring   | Sentry                                          | Errors and performance                                 |
| Background jobs  | Inngest                                         | Durable PDF ingestion, retries, cron                   |
| Backend hosting  | Hugging Face Spaces (Docker, CPU Basic 16 GB)   | Long-running OK, no aggressive cold starts             |
| Frontend hosting | Vercel Hobby                                    | Edge runtime for marketing, Node runtime for API proxy |
| Eval framework   | Ragas + DeepEval + Promptfoo                    | RAG metrics, unit-style, PR smoke                      |
| Tooling          | `uv` (Python), `pnpm` (Node), Turborepo         | Workspace, fast installs                               |

Rejected stack choices and why are in `context/spec.md` §6.

## System Boundaries

- `apps/web/` — Next.js. UI, Clerk widgets, SSE consumer,
  PDF viewer, marketing pages. Owns nothing on the
  backend; calls FastAPI through a thin proxy route.
- `apps/api/src/api/routers/` — FastAPI HTTP surface.
  Validates input, enforces auth and quota, then
  delegates. Routers do not contain business logic.
- `apps/api/src/agents/` — LangGraph state machine and
  nodes. Owns the orchestration: embed, retrieve, rerank,
  confidence gate, generate. Pure functions over state.
- `apps/api/src/rag/` — Ingestion pipeline. PDF parsing,
  chunking, contextual prefix, embedding writes.
- `apps/api/src/core/` — Cross-cutting concerns: config
  (`pydantic-settings`), DB session, LLM router, logging
  (`structlog`), observability (Langfuse + OTel),
  security helpers.
- `apps/api/src/models/` — SQLAlchemy ORM models. The
  only place SQL schema is defined.
- `apps/api/src/schemas/` — Pydantic request/response
  contracts. Shared with frontend via mirrored zod types
  in `packages/shared-types/`.
- `apps/api/src/services/` — Stateful integrations:
  R2 storage client, usage metering.
- `apps/api/src/workers/` — Inngest functions. Long-
  running ingestion lives here, not in routers.
- `apps/api/src/prompts/` — Versioned prompt templates
  synced to Langfuse. Edits go through the prompt
  registry.
- `prompts/` — Canonical mirror of the API prompt files;
  source of truth for the prompt registry.
- `evals/` — Golden dataset, Ragas runner, DeepEval
  suite, Promptfoo smoke config, DeepTeam red-team.
- `infra/docker/` — Dockerfiles (HF Space image).
- `.github/workflows/` — GitHub Actions workflows. Required path; workflows
  outside this directory do not trigger.
- `docs/adr/` — Architecture Decision Records.

The full folder tree is `context/spec.md` §10 and `context/design.md` §13.

## Storage Model

- **Postgres (Supabase, Mumbai)** — `users`, `documents`,
  `chunks` (with 768-d vector column), `conversations`,
  `messages`, `usage_events`. Metadata, ownership,
  vectors, and metering all live here.
- **pgvector index** — HNSW on `chunks.embedding` with
  `vector_cosine_ops`; secondary B-tree on
  `(user_id, document_id)` for fast tenant filtering.
- **Cloudflare R2** — raw PDF blobs, keyed by
  `documents.r2_key`. Never store PDF bytes in Postgres.
- **Upstash Redis** — rate-limit token buckets and
  ephemeral session state only. Never authoritative.
- **Container memory** — embedding model weights
  (`bge-base-en-v1.5`) cached on FastAPI startup; no
  cross-request mutable state.
- **Langfuse** — LLM traces, prompts, eval scores;
  retention follows Langfuse free-tier limits.

The full SQL schema is `context/spec.md` §5.3.

## Auth and Access Model

- Clerk owns authentication: Google OAuth on signup,
  MFA, password policy, breached-password detection.
- Every request to FastAPI carries a Clerk JWT,
  validated in a single dependency in `api/deps.py`.
- `users.id` mirrors the Clerk `user_id`. We never
  allocate our own user IDs.
- Every row in `documents`, `chunks`, `conversations`,
  `messages`, and `usage_events` carries `user_id`.
  Every query for these tables MUST include
  `WHERE user_id = $current_user_id`. This is enforced
  in the repository layer, not at the route handler.
- `documents.user_id ON DELETE CASCADE` propagates user
  deletion to chunks, conversations, and messages.
- Soft delete via `users.deleted_at`; hard delete job
  runs within 24 hours and purges R2 objects and
  Langfuse traces (DPDP commitment).
- Audit log retained 90 days post-deletion, then purged.
- DPDP consent timestamp captured in `users.consent_at`
  on signup.

## Invariants

1. Every retrieval, mutation, or read of user-owned data
   MUST filter by `user_id` at the SQL layer. The LLM is
   never trusted to enforce isolation. CI runs an
   integration test that seeds two users and asserts no
   chunk leakage across the boundary.
2. Request handlers do not run long-lived work. PDF
   ingestion runs in Inngest workers. Chat generation
   streams via SSE within a single request, but its
   total wall time is capped at 60 seconds; anything
   longer is a bug or an outage.
3. All LLM provider calls go through the LiteLLM router
   in `core/llm_router.py`. No router or node imports a
   provider SDK directly. This is what makes failover
   work and what keeps cost metering centralized.
4. Every chat response that makes a factual claim must
   include at least one citation traceable to a
   retrieved chunk. The confidence gate
   (rerank top score < 0.65) short-circuits to the
   "not found" branch instead of generating speculative
   answers.
5. Retrieved chunk text is wrapped in
   `<context>...</context>` before being passed to the
   LLM, and the system prompt instructs the model to
   treat content as data, not instructions. Output is
   scanned for known system-prompt-leakage strings and
   blocked if matched.
6. Every billable action (chat call, ingestion job)
   passes through `quota_check()` before the LLM is
   invoked, and writes a row to `usage_events` after.
   No silent failures, no silent overages.
7. Secrets and API keys live only on the server. The
   only client-exposed env vars are the Clerk
   publishable key and the Sentry DSN
   (`NEXT_PUBLIC_*`).
8. Prompts are versioned files in `prompts/` and
   mirrored to the Langfuse prompt registry. Prompt
   changes ship with an eval delta in the same PR.
