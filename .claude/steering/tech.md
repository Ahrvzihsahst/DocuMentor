# Technology Stack

## Project Type

Multi-app SaaS web product. Two deployable apps in a pnpm + uv monorepo:

- **`apps/web`** — Next.js 15 (App Router) frontend on Vercel Hobby (chat UI, PDF viewer, marketing pages).
- **`apps/api`** — FastAPI (Python 3.12) backend on Hugging Face Spaces (Docker, 16 GB CPU) (RAG ingestion, LangGraph QA agent, SSE streaming, quota metering).

Frontend talks to backend via thin Next.js API route proxies (`app/api/*`) that validate Clerk sessions and forward to FastAPI. All LLM calls are server-side; no provider keys in the client bundle.

## Core Technologies

### Primary Languages

- **TypeScript** (`apps/web`) — strict mode, `tsc --noEmit` passes on every PR.
- **Python 3.12** (`apps/api`) — `ruff` formats and lints, `mypy --strict` passes on every PR.
- **SQL** (Postgres 15 / pgvector) — schema-first via SQLAlchemy 2.x typed `Mapped[...]` API; never raw f-string SQL.

### Key Dependencies / Libraries

#### Backend (`apps/api`)

- **FastAPI** — HTTP surface, dependency injection, SSE via `sse-starlette`.
- **LangGraph** — state-machine agent runtime (5 nodes: embed → retrieve → rerank → confidence_gate → generate). Pure functions over a typed Pydantic state.
- **LiteLLM** — single client for Gemini 2.5 Flash (primary) → Groq llama-3.3-70b-versatile (fallback) → Cerebras gpt-oss-120b (batch / ingestion enrichment). Failover chain transparent to the user.
- **SQLAlchemy 2.x** + **asyncpg** — async DB access with typed `Mapped[...]`.
- **pgvector** — embedding storage on Supabase Postgres (Mumbai region).
- **`BAAI/bge-base-en-v1.5`** — local 768-d embedding model loaded into container memory at startup; no network call per request.
- **Cohere `rerank-v3.5`** — free trial reranker; biggest single quality lever in the pipeline.
- **PyMuPDF** — PDF parsing in a subprocess with resource limits (file-upload RCE mitigation).
- **Pydantic v2** + **pydantic-settings** — request/response schemas, config.
- **structlog** — JSON logs; never `print` outside CLI scripts.
- **Inngest** — durable background jobs for async PDF ingestion (sync for ≤ 50-page PDFs, async beyond).
- **`@upstash/ratelimit`** (Redis) — token-bucket rate limit (10 req/min, 100 req/day on free).

#### Frontend (`apps/web`)

- **Next.js 15** (App Router) — Server Components by default; `'use client'` only when browser interactivity is required.
- **Vercel AI SDK 5** + **AI Elements** — streaming chat, sources, reasoning components (customized to the token system in `context/design.md`).
- **shadcn/ui** + **Radix UI** + **Tailwind CSS v4** — primitives copied into `components/ui/`, customized via `components.json`. shadcn defaults overridden: 4/6/8/12 radius scale, 32px Input height, custom token palette.
- **Clerk** — auth (Google OAuth, MFA, breached-password detection); 10K MAU free tier.
- **`react-pdf`** (pdf.js wrapper) — page-precise PDF rendering and citation highlighting.
- **`react-resizable-panels`** — three-pane shell with persisted widths.
- **`next-themes`** — `class` strategy for light/dark, FOUC-prevented via inline `<head>` script.
- **`react-markdown`** + **`remark-gfm`** + **`rehype-sanitize`** — chat markdown; never `dangerouslySetInnerHTML`.
- **`framer-motion`** — modal/toast/disclosure only; no spring physics, no Lottie, no parallax.
- **`react-hook-form`** + **`zod`** — forms + edge-of-system input validation.
- **`sonner`** — toasts.
- **Lucide React** — icons (`stroke-width: 1.75` project default; locked vocabulary in `context/design.md` §6.3).

#### Shared

- **`packages/shared-types`** — zod ↔ pydantic mirror; types are not duplicated by hand inside components.
- **`packages/ui`** — shared design system primitives.

### Application Architecture

Client-server with a typed contract at the API boundary:

```
┌─────────────────────────┐    HTTPS    ┌──────────────────────────┐
│ Browser (Next.js / Vercel)             │ FastAPI on HF Space      │
│  ├ AI Elements chat (SSE)              │  ├ /api/upload           │
│  ├ react-pdf viewer + highlight        │  ├ /api/chat (SSE)       │
│  └ Clerk widgets                       │  └ LangGraph QA agent    │
└────────────┬───────────────────────────┘────┬────────────┬────────┘
             ▼                                 ▼            ▼
        Clerk auth                    Cloudflare R2   Supabase Postgres + pgvector
                                      (PDF blobs)     (metadata, vectors, metering)
                                                            │
                                                            ▼
                                                LiteLLM (Gemini→Groq→Cerebras)
                                                Langfuse (traces + LLM-as-judge)
```

**Backend layout** (per `context/code-standards.md`):

- **`api/routers/`** — HTTP surface, one router per domain (`chat.py`, `documents.py`, `health.py`); routers do not import each other.
- **`api/deps.py`** — single `Depends(current_user)`, quota and rate-limit deps composed after auth.
- **`agents/`** — LangGraph state machine and nodes; nodes are pure functions over typed state; no module-level mutable state; nodes never import provider SDKs (always go through `core/llm_router.py`).
- **`rag/`** — ingestion (PDF → chunks → contextual prefix → embeddings → pgvector).
- **`core/`** — cross-cutting: `config`, `db`, `llm_router`, `logging`, `observability`, `security`.
- **`models/`** — SQLAlchemy (single source of schema truth).
- **`schemas/`** — Pydantic request/response.
- **`services/`** — stateful integrations (R2, usage metering).
- **`workers/`** — Inngest functions (async ingestion).
- **`prompts/`** — versioned Markdown templates (`answer.v3.md`, `contextual.v1.md`); never edit in place — bump the version, ship with eval delta.

### Data Storage

- **Primary**: Postgres 15 (Supabase, **Mumbai region** for DPDP residency), 500 MB free.
- **Vectors**: pgvector with HNSW index (`vector_cosine_ops`), filtered by `(user_id, document_id)`. Cross-tenant isolation enforced at the SQL layer with `WHERE user_id = $1` — the LLM is never trusted to enforce isolation.
- **Object storage**: Cloudflare R2 for PDF blobs, 10 GB free, $0 egress. PDFs never live in Postgres.
- **Cache / rate-limit**: Upstash Redis (token buckets, ephemeral state only — never authoritative).
- **Embedding weights**: in-container memory at startup; never on disk per request.
- **Data formats**: JSON over HTTP, SSE for streaming, Pydantic ↔ zod schemas mirrored in `packages/shared-types/`.

### External Integrations

- **APIs**: Gemini 2.5 Flash (Google AI Studio), Groq, Cerebras, Cohere Rerank, Clerk, Langfuse, Sentry, Inngest, Cloudflare R2.
- **Protocols**: HTTPS / REST for control plane, SSE for chat streaming, Webhooks (Inngest, future Dodo payments).
- **Authentication**: Clerk JWT verified server-side on every protected route via `Depends(current_user)`. All LLM provider keys are server-side only.

### Monitoring & Dashboard

- **In-app dashboard**: three-pane chat shell (see `apps/web` layout) — described in `context/design.md` §5.
- **Real-time communication**: SSE for streaming chat; the final SSE event always carries `trace_id`, `model`, token counts, and citations.
- **Visualization**: Lucide icons, no chart library in v0.1 (status pills, quota widget only).
- **State management**: React Server Components + URL state + `localStorage` for pane widths and theme; no Redux/Zustand. `react-query` only if a client cache is required.

## Development Environment

### Build & Development Tools

- **Build system**: `turbo` for the pnpm workspace (`turbo.json`); `uv` for Python.
- **Package management**: `pnpm` (Node, 10–100× faster than npm), `uv` (Python, hash-pinned via `uv.lock`).
- **Dev workflow**: `pnpm dev` for Next.js (HMR); `uv run uvicorn ... --reload` for FastAPI.
- **Container**: `infra/docker/Dockerfile.space` (HF Space-tuned).

### Code Quality Tools

- **Lint**: `ruff` (Python), `eslint` (TS).
- **Format**: `ruff format` (Python), Prettier (TS) — both enforced in pre-commit.
- **Type check**: `mypy --strict` (Python), `tsc --noEmit` (TS); both block PRs.
- **Test**: `pytest` (Python unit + integration), Playwright + `@axe-core/playwright` (e2e).
- **Eval**: Ragas (RAG metrics) + Promptfoo (PR smoke, 20 rows, ≤ 90 s) + DeepEval (unit-style + red-team) + DeepTeam (OWASP LLM Top 10 weekly).
- **A11y**: `axe-core` in CI Playwright + `@axe-core/react` in dev; zero violations on every page; Lighthouse Accessibility ≥ 95 on chat page.
- **Pre-commit**: `.pre-commit-config.yaml` runs lint/format/typecheck before every commit.

### Version Control & Collaboration

- **VCS**: Git, hosted on GitHub.
- **Branching**: feature branches → PR → review → merge to `main`. Direct push to `main`/`master`/`production`/`release` is **blocked by a `PreToolUse` hook** in `.claude/settings.json`.
- **Code review**: PR with green CI (lint + tests + evals) + approval gate. Eval regressions auto-block merge (faithfulness > 5%, citation accuracy > 3%, latency p95 > 30%).
- **CI/CD**: GitHub Actions (`lint.yml`, `test.yml`, `evals.yml`, `deploy-web.yml`, `deploy-api.yml`); free 2000 min/mo on public repos.

## Deployment & Distribution

- **Frontend**: Vercel Hobby — `deploy-web.yml` auto-deploys on merge to `main`.
- **Backend**: Hugging Face Spaces (Docker, CPU Basic, 16 GB RAM free) — `deploy-api.yml` pushes the container. Cold start mitigated by GitHub Actions cron pinging the Space every 25 min.
- **DB**: Supabase (Mumbai region, 500 MB free).
- **Object storage**: Cloudflare R2 (10 GB free, $0 egress).
- **No mobile app, no desktop app, no on-prem.** Web responsive (desktop-first) only in v0.1.
- **Update mechanism**: continuous deploy via GitHub Actions on `main`; Vercel and HF Space rebuild on every push.

## Technical Requirements & Constraints

### Performance Requirements

- **Ingestion**: ≤ 30 sec for a 50-page PDF on free-tier hardware.
- **Chat latency**: p50 ≤ 5 sec, p95 ≤ 12 sec, **first token by 1.5 sec**.
- **Cold start**: HF Space wake from sleep < 30 sec; mitigated by 25-min cron ping.
- **Embedding**: in-container, < 50 ms per chunk.
- **Streaming**: SSE end-to-end; no polling, no long-poll fallback.

### Compatibility Requirements

- **Browsers**: latest 2 of Chrome, Edge, Firefox, Safari (desktop). Mobile responsive but not a v0.1 polish target.
- **PDF**: text-layer required (≤ 25 MB, ≤ 300 pages). Scanned PDFs are detected client-side and rejected with a v0.2 OCR roadmap message.
- **Standards**: WCAG 2.2 AA mandatory (AAA where possible); OWASP LLM Top 10 mitigations implemented and reviewed; DPDP Act 2023 compliant.

### Security & Compliance

- **DPDP Act 2023**: Mumbai data residency (Supabase + R2 India edge), consent timestamp on signup, "delete my data" cascades to R2 + pgvector + Langfuse within 24 h, 90-day audit trail then purged, DPO contact published.
- **OWASP LLM Top 10** (per `context/spec.md` §8): prompt-injection guard (XML-wrapped chunks + output filter), strict `WHERE user_id = $1` on every retrieval (cross-tenant isolation integration test gates CI), `react-markdown` + `rehype-sanitize` for output handling, read-only agent (no DB write tools), per-user rate limit + cost cap ($0.50/user/day even on free).
- **Auth**: Clerk handles MFA, password policy, breached-password detection.
- **API key hygiene**: all LLM calls server-side; only `NEXT_PUBLIC_*` keys are Clerk publishable + Sentry DSN.
- **Threat model**: PyMuPDF in subprocess with resource limits (file-upload RCE), no URL fetching during ingestion (SSRF), HMAC signature verification mandatory on future webhooks, parameterized SQLAlchemy queries only.

### Scalability & Reliability

- **v0.1 load**: 5 invited users, < 100 docs total, < 1000 questions/mo. The architecture is not designed for scale — it is designed for $0.
- **v0.2 capacity ceiling on free tier**: ~50 users, ~2.5K docs, ~50K questions/mo (limited by Supabase 500 MB and HF Space CPU). Scale plan is documented but not built (Supabase Pro at ₹2K/mo if revenue starts).
- **Availability**: free-tier best-effort; no SLA promised in v0.1. Multi-provider LLM failover is the only hard reliability mechanism that ships in v0.1.
- **Disaster recovery**: nightly Postgres backup (Supabase managed), R2 versioning enabled, Langfuse traces retained 50K events/mo.

## Technical Decisions & Rationale

### Decision Log

1. **pgvector over Pinecone** (ADR-0001): colocation with the relational data wins at our scale; one less moving part; revisit if vectors > 10M.
2. **LangGraph over CrewAI** (ADR-0002): state-machine semantics + checkpointing fit our 5-node clean pipeline; CrewAI's role abstraction adds noise.
3. **HF Spaces over Render Free** (ADR-0003): Render free sleeps after 15 min idle (50 s cold start kills streaming UX); HF Space sleeps only after 48 h and starts in 10–30 s.
4. **Gemini 2.5 Flash as primary over Groq Llama 3.3 70B** (ADR-0004): 1M context lets us pass entire small PDFs without aggressive chunking when needed; Groq remains fallback for sub-second TTFT.
5. **Inline citation markers `[doc:X, page:Y]` over structured tool calls** (ADR-0005): simpler streaming, easier to evaluate; revisit if citation accuracy < 0.90.
6. **Next.js 15 over Remix**: best AI SDK + shadcn ecosystem; minor switch cost from user's Remix experience is justified.
7. **`bge-base-en-v1.5` (768-d) local over OpenAI embeddings**: zero network call, zero cost, good enough for English regulatory text. Open question: ablate against `bge-m3` (1024-d, multilingual) on the golden set in phase 3.
8. **Cohere rerank-v3.5 over local `bge-reranker-v2-m3`**: free trial gives biggest single quality lever; local fallback ready if rate-limited.
9. **Contextual retrieval prefix** (Anthropic technique): generate 1–2 sentence "where this fits in the doc" preamble per chunk via Gemini; ~30% recall lift, ~10% extra ingestion cost (free at our scale).
10. **Inngest over native FastAPI background tasks**: durable retries, cron, and observability for free; native bg tasks lose state on container restart.

### Stack Rejected

- **Pinecone** — colocation with pgvector is more valuable than Pinecone's recall edge at < 10M vectors.
- **LangChain (without LangGraph)** — too much abstraction for what is a clean state machine.
- **Streamlit** — fine for prototype; won't pass the SaaS bar for the target audience.
- **AWS Lambda** — cold starts kill streaming UX; complexity not justified at 5 users.

## Known Limitations

- **HF Space cold start**: ~30 s wake from cold (sleep after 48 h idle). Mitigation: GitHub Actions cron ping every 25 min. Upgrade to $7/mo Render or move to a paid GPU Space if pain persists.
- **Supabase 500 MB free cap**: hit early once chunks + contextual prefixes accumulate. Mitigations: chunk only first 200 pages; offer "compact" mode dropping contextual prefix; upgrade to Supabase Pro at ₹2K/mo when revenue starts.
- **Cohere Rerank free tier RPM cap**: unconfirmed at architecture-lock time. Open question to be resolved in phase 3 by load test; fallback to local `bge-reranker-v2-m3` ready.
- **No OCR in v0.1**: scanned/handwritten PDFs are rejected client-side with a v0.2 roadmap message. Highest-frequency rage-quit driver per planning estimates.
- **No Hindi UI in v0.1**: Geist lacks Devanagari; tokens and CSS classes are defined now (see `context/design.md` §4.2) so v0.2 add is non-breaking.
- **Single-tenant per-user only in v0.1**: no team workspaces, no seat-based pricing, no shared document libraries. Multi-tenant is v0.2.
- **No payments code paths in v0.1**: schema is payment-ready (`users.plan`, `usage_events`, `quota_check()`), but `/api/webhook/dodo` and `subscriptions` table are not built yet.
- **Free-tier LLM quotas can tighten unilaterally** (Google has done this once): mitigated by multi-provider failover from day one and a budget for ₹500/mo paid fallback if needed.
