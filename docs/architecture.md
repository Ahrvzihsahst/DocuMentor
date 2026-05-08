# DocuMentor — Engineering Architecture

**Version**: 0.1
**Status**: Locked for v0.1 build
**Last updated**: 2026-05-07
**Companion to**: `context/spec.md` (engineering spec) and
`context/architecture.md` (agent-facing summary)

This document is the engineering-team view. It describes
how the system runs in production: components, request
lifecycles, data flow, deployment topology, and
observability. For product scope and user stories, see
`context/spec.md` §1–§3. For the agent-facing rules
distilled from this document, see
`context/architecture.md`.

---

## 1. System Overview

DocuMentor is a single-tenant-per-user document Q&A SaaS.
Users upload PDFs, the backend ingests and embeds them,
and a LangGraph agent answers questions with cited spans
streamed back over SSE. Every component runs on a free
tier; the architecture is designed for graceful upgrades
to paid tiers without rework.

### 1.1 Component map

```
┌──────────────────────────────────────────────────────┐
│  Browser (Next.js 15 on Vercel Hobby)                │
│   ├ AI Elements chat UI (SSE consumer)               │
│   ├ react-pdf viewer with citation highlight         │
│   ├ Clerk auth widgets                               │
│   └ Sentry browser SDK                               │
└────────┬─────────────────────────────┬───────────────┘
         │ HTTPS                       │ HTTPS
         ▼                             ▼
┌────────────────────┐        ┌─────────────────────┐
│ Clerk (auth, MAU)  │        │ FastAPI on HF Space │
└────────────────────┘        │ (Docker, 16 GB CPU) │
                              │  ├ /api/upload       │
                              │  ├ /api/chat (SSE)   │
                              │  ├ /api/documents    │
                              │  └ LangGraph agent   │
                              └────┬────────┬───────┘
                                   │        │
              ┌────────────────────┼────────┼─────────────────────┐
              ▼                    ▼        ▼                     ▼
       ┌─────────────┐   ┌──────────────┐ ┌──────────────┐ ┌─────────────┐
       │ Cloudflare  │   │  Supabase    │ │ LLM router   │ │ Langfuse    │
       │ R2 (PDFs)   │   │  Postgres    │ │ (LiteLLM)    │ │ (traces)    │
       │ 10 GB free  │   │  + pgvector  │ │ Gemini→Groq  │ │ 50K ev/mo   │
       │ $0 egress   │   │  Mumbai      │ │ →Cerebras    │ │ free        │
       └─────────────┘   └──────────────┘ └──────────────┘ └─────────────┘
                                   │
                                   ▼
                          ┌──────────────────┐
                          │  Inngest         │
                          │  (PDF ingestion  │
                          │   worker, cron)  │
                          └──────────────────┘
```

### 1.2 Why this shape

- **Frontend on Vercel, backend on HF Spaces.** Vercel
  for Next.js DX and edge marketing pages; HF Spaces for
  long-running Python work without Lambda cold-start
  pain. ADR-0003.
- **pgvector on Supabase, not Pinecone.** Vectors live
  next to relational data. One backup, one network
  hop, one mental model. ADR-0001.
- **LangGraph, not CrewAI.** The pipeline is a 5-node
  state machine, not a multi-agent crew. Node purity +
  checkpointing + existing skill. ADR-0002.
- **LiteLLM as the only LLM client.** Provider
  diversity (Gemini → Groq → Cerebras) without three
  SDKs and three retry strategies. ADR-0004.
- **Inline citation markers, not tool calls.** Simpler
  to stream, easier to evaluate. ADR-0005.

---

## 2. Request Lifecycles

### 2.1 Chat request (the hot path)

End-to-end target: first token in ≤ 1.5 sec p95, full
answer in ≤ 5 sec p50 / ≤ 12 sec p95.

```
Browser ─POST /api/chat──▶ Vercel proxy ─▶ FastAPI on HF Space
                                                  │
                          ┌───────────────────────┴──────────────────┐
                          │  api/deps.py                              │
                          │   1. validate Clerk JWT                   │
                          │   2. load user from cache or DB           │
                          │   3. rate limit (Upstash, 10/min)         │
                          │   4. quota check (usage_events)           │
                          └───────────────────────┬──────────────────┘
                                                  │
                                                  ▼
                          ┌──────────────────────────────────────────┐
                          │  LangGraph state machine (qa_graph.py)   │
                          │                                          │
                          │   embed_query                            │
                          │     └─▶ bge-base-en-v1.5 (in-memory)     │
                          │                                          │
                          │   retrieve                               │
                          │     └─▶ pgvector HNSW, WHERE user_id=…   │
                          │         top-20 chunks                    │
                          │                                          │
                          │   rerank                                 │
                          │     └─▶ Cohere rerank-v3.5               │
                          │         top-4 chunks                     │
                          │                                          │
                          │   confidence_gate                        │
                          │     ├─ if max_score < 0.65 ─▶ "not       │
                          │     │   found" branch (stream short      │
                          │     │   refusal)                         │
                          │     └─ else ─▶ generate                  │
                          │                                          │
                          │   generate                               │
                          │     └─▶ LiteLLM(Gemini 2.5 Flash)        │
                          │         on 429/5xx ─▶ Groq, then         │
                          │         Cerebras                         │
                          │         streams tokens via SSE           │
                          │                                          │
                          │   cite_extract (post-stream)             │
                          │     └─▶ parse [doc:X, page:Y] markers,   │
                          │         attach citation objects          │
                          │                                          │
                          └──────────────────┬───────────────────────┘
                                             │
                                             ▼
                          ┌──────────────────────────────────────────┐
                          │  - write usage_events row                │
                          │  - flush Langfuse trace                  │
                          │  - emit final SSE event with metadata    │
                          └──────────────────┬───────────────────────┘
                                             │
                                             ▼
                                       Browser renders
                                       (markdown stream → citation
                                        pills → click pill → PDF
                                        viewer scrolls + highlights)
```

Full sequence with table fields: `context/spec.md` §5.2.

### 2.2 Ingestion request

Synchronous for PDFs ≤ 50 pages (typical case ≤ 30 sec);
queued via Inngest for larger documents. Threshold is
revisited in Phase 4 after measuring p95 on 20 sample
PDFs (open question §13.4 in `context/spec.md`).

```
Browser ─POST /api/upload (multipart)──▶ FastAPI
                                            │
                                            ├─ size + page check (client-side first, server-side again)
                                            ├─ text-layer detection (reject scans with v0.2 OCR message)
                                            ├─ SHA-256 dedup against (user_id, sha256) unique index
                                            ├─ stream upload to R2 ─▶ documents.r2_key
                                            └─ INSERT documents (status='ingesting')
                                                  │
                                                  ▼
                                  ┌──────────────────────────┐
                                  │  Inngest function        │
                                  │  ingest_worker.py        │
                                  │                          │
                                  │   1. fetch from R2       │
                                  │   2. PyMuPDF parse       │
                                  │   3. recursive chunker   │
                                  │      (1000 / 150)        │
                                  │   4. contextual prefix   │
                                  │      (Cerebras batch)    │
                                  │   5. embed (bge-base)    │
                                  │   6. INSERT chunks       │
                                  │   7. UPDATE documents    │
                                  │      status='ready'      │
                                  └──────────────────────────┘
```

PyMuPDF runs in a subprocess with resource limits to
contain malicious PDF parsing (threat LLM05 / file-upload
RCE; see `context/spec.md` §8.2).

### 2.3 Delete-my-data (DPDP)

Triggered from Settings → Data. Cascade is enforced both
at the SQL layer (`ON DELETE CASCADE`) and by an Inngest
worker that purges R2 objects and Langfuse traces within
24 hours of the request. Audit log retained 90 days post-
deletion, then purged.

---

## 3. Data Flow & Storage Topology

| Store              | Lives in              | Holds                                                   | Retention                |
| ------------------ | --------------------- | ------------------------------------------------------- | ------------------------ |
| Postgres           | Supabase, Mumbai      | `users`, `documents`, `chunks` (with vectors),         | Lifetime of account      |
|                    |                       | `conversations`, `messages`, `usage_events`            |                          |
| pgvector index     | Same Postgres         | HNSW on `chunks.embedding`                              | Lifetime of account      |
| R2                 | Cloudflare global     | PDF blobs, keyed by `documents.r2_key`                  | Lifetime of account      |
| Upstash Redis      | Upstash global        | Rate-limit token buckets, ephemeral session state       | TTL ≤ 1 hour             |
| Container memory   | HF Space              | bge-base-en-v1.5 weights, prompt registry cache         | Container lifetime       |
| Langfuse           | Langfuse Cloud        | LLM traces, prompt versions, eval scores                | Free-tier limit          |
| Sentry             | Sentry Cloud          | Errors + perf samples                                   | Free-tier limit          |

The full SQL schema (column types, indexes, FKs,
cascades) is in `context/spec.md` §5.3. New schema
changes require a SQLAlchemy migration; no direct DB
edits.

### 3.1 Tenant isolation

Every row in `documents`, `chunks`, `conversations`,
`messages`, `usage_events` carries `user_id`. Every
query for these tables MUST include
`WHERE user_id = $current_user_id` — enforced in the
repository layer, not at route handlers, and verified in
CI by an integration test that seeds two users and
asserts no chunk leakage. This is invariant #1 (see
`context/architecture.md` §Invariants).

---

## 4. Deployment Topology

| Component           | Where                                            | Notes                                                  |
| ------------------- | ------------------------------------------------ | ------------------------------------------------------ |
| Frontend            | Vercel Hobby                                     | Edge for marketing, Node runtime for `/api/*` proxy    |
| Backend             | Hugging Face Spaces (Docker, CPU Basic 16 GB)    | Long-running OK; cron ping every 25 min keeps warm     |
| Database            | Supabase (Mumbai region)                         | DPDP residency; pgvector built-in; PITR on free tier   |
| Object storage      | Cloudflare R2                                    | $0 egress; lifecycle rule purges deleted-user objects  |
| Auth                | Clerk                                            | Google OAuth, MFA, breached-password detection         |
| Rate limit          | Upstash Redis                                    | Edge-friendly                                          |
| Observability       | Langfuse Cloud                                   | LLM traces; LLM-as-judge nightly                       |
| App monitoring      | Sentry                                           | Errors, perf, session replay disabled (cost + privacy) |
| Background jobs     | Inngest                                          | Durable, retried, cron                                 |
| CI/CD               | GitHub Actions                                   | lint → test → evals → deploy                           |

### 4.1 Environments

- **dev** — local Docker compose (Postgres + Redis +
  MinIO standing in for R2). FastAPI runs with `--reload`.
  Next.js runs with `pnpm dev`. Clerk in dev mode.
  Langfuse pointed at the dev project.
- **prod** — single environment for v0.1. Five invited
  users. There is no staging; PRs run the full eval
  suite, and production is monitored via Langfuse +
  Sentry. A staging environment is a v0.2 decision once
  the user count justifies it.

### 4.2 Deploy pipeline

```
PR opened ─▶ lint.yml (ruff + mypy + eslint + tsc)
          ─▶ test.yml (unit + integration + isolation test)
          ─▶ evals.yml (Promptfoo 20-row smoke ≤ 90 s)
                │
                ▼
PR merged to main
          ─▶ evals.yml (full Ragas on golden set ≤ 5 min)
          ─▶ deploy-web.yml  (Vercel)
          ─▶ deploy-api.yml  (HF Space push via Docker registry)
                │
                ▼
Post-deploy
          ─▶ /health smoke check
          ─▶ Langfuse trace appears within 5 min
          ─▶ Better Stack alert if not
```

Hard gates: faithfulness regression > 5%, citation
accuracy regression > 3%, latency p95 regression > 30%.
Full eval policy: `context/spec.md` §7.

---

## 5. Security Architecture

The OWASP LLM Top 10 mitigation table is in
`context/spec.md` §8.1. The key controls:

- **Tenant isolation**: SQL-layer `user_id` filter on
  every query touching user data; CI integration test
  blocks merges on regression.
- **Prompt injection from PDFs**: retrieved chunks
  wrapped in `<context>...</context>`; system prompt
  treats content as data; output scanned for known
  prompt-leakage strings.
- **Output sanitization**: `react-markdown` with
  `rehype-sanitize`; no `dangerouslySetInnerHTML`.
- **Read-only agent tools in v0.1**: only `retrieve`
  and `rerank`. No DB-write tools without an ADR.
- **Secrets**: only `NEXT_PUBLIC_CLERK_*` and
  `NEXT_PUBLIC_SENTRY_DSN` are client-exposed. All
  LLM and DB credentials live server-side in HF Space
  secrets.
- **Rate + cost caps**: 10 req/min, 100 req/day on free
  plan; per-request 8K output tokens; 60 s request
  timeout; $0.50/user/day hard cost ceiling.

DPDP Act 2023 commitments:

- Mumbai data residency (Supabase region + R2 India edge).
- Consent timestamp captured on signup
  (`users.consent_at`).
- Delete-my-data endpoint cascades within 24 hours.
- Privacy policy + DPA at `/legal/privacy` before launch.
- DPO contact email published.

---

## 6. Observability

### 6.1 What we trace

- **Langfuse**: every chat call as a trace; nodes as
  spans; prompt version, model name, token counts, and
  cost on each span; LLM-as-judge faithfulness runs
  nightly on the last 24 hours of production traces.
- **Sentry**: backend exceptions + frontend errors +
  perf samples (10% sample rate to stay in free-tier
  envelope).
- **structlog**: JSON logs with `trace_id`, `user_id`,
  `request_id` correlation. Logs ship to HF Space
  stdout; tailed manually for v0.1, replaced by a log
  aggregator if free-tier scale demands it.

### 6.2 Alerts

| Signal                                          | Channel       | Policy                                |
| ----------------------------------------------- | ------------- | ------------------------------------- |
| 5xx error rate > 1% over 5 min                  | Better Stack  | Page                                  |
| p95 chat latency > 15 s over 10 min             | Better Stack  | Page                                  |
| Production faithfulness < 0.75 for 24 h         | Langfuse      | Page                                  |
| Quota approaching (Supabase DB > 80%, R2 > 80%) | Daily digest  | Triage next morning                   |
| Cron-warm ping fails                            | GitHub Action | Email                                 |

---

## 7. Capacity & Cost Model (v0.1)

Designed to fit free tiers for 5 users at projected
WADQ/U ≥ 10 (≥ 50 questions/week across the cohort).

| Resource             | Free tier               | Headroom at projected v0.1 use     |
| -------------------- | ----------------------- | ---------------------------------- |
| Vercel Hobby         | Generous for hobby      | Plenty                             |
| HF Space CPU Basic   | 16 GB RAM, always-on    | Single container suffices          |
| Supabase Postgres    | 500 MB DB               | ~50 docs × ~500 chunks × ~5 KB     |
|                      |                         | ≈ 125 MB. Safe.                    |
| pgvector             | Same DB envelope        | 768-d × 25K chunks ≈ 75 MB         |
| Cloudflare R2        | 10 GB storage, 0 egress | 50 PDFs × ~5 MB avg = 250 MB       |
| Clerk                | 10K MAU                 | 5 users                            |
| Upstash Redis        | 500K commands/mo        | < 50K projected                    |
| Langfuse             | 50K events/mo           | ~5K projected                      |
| Sentry               | 5K errors/mo            | ~0 projected if green              |
| Inngest              | 50K steps/mo            | ~1K projected                      |
| Gemini 2.5 Flash     | ~1K RPD                 | 5 users × 30/day = 150 RPD         |
| Cohere Rerank        | Trial                   | 150 RPD; under cap                 |

Headroom is comfortable. The first thing to fail will
likely be Supabase DB size (if vector growth outpaces
estimates) or Gemini RPD (if usage spikes). Both have a
single-line LiteLLM swap or a $25/mo Supabase Pro
upgrade as the escape hatch.

Full risk matrix: `context/spec.md` §12.

---

## 8. Local Development

```
git clone …
cd documentor
cp .env.example .env       # Clerk, Supabase, R2, etc.
pnpm install               # workspace install
docker compose up -d       # Postgres + Redis + MinIO

# Backend
cd apps/api
uv sync
uv run alembic upgrade head
uv run uvicorn src.main:app --reload --port 8000

# Frontend
cd apps/web
pnpm dev                   # http://localhost:3000

# Eval
cd evals
uv run python ragas_runner.py --golden golden_v1.jsonl
```

The local stack uses MinIO instead of R2 (S3-compatible,
identical client) and pgvector inside the dev Postgres.
LLM calls go to live providers in dev — there is no
local LLM. Cost is bounded by per-day per-user caps
(see §5).

---

## 9. Cross-Document Index

- Product scope, user stories, contracts:
  `context/spec.md` §1–§4
- Full SQL schema, chunking strategy, prompt template:
  `context/spec.md` §5
- Stack rationale and rejected alternatives:
  `context/spec.md` §6
- Eval plan, golden set, metrics, cadence:
  `context/spec.md` §7
- Threat model (OWASP LLM Top 10 + non-LLM + DPDP):
  `context/spec.md` §8
- Pricing and SaaS conversion path:
  `context/spec.md` §9
- Folder tree:
  `context/spec.md` §10 and `context/design.md` §13
- Phased delivery plan:
  `context/spec.md` §11
- Risk register:
  `context/spec.md` §12
- Open questions:
  `context/spec.md` §13 and `context/design.md` §15
- Definition of done (engineering):
  `context/spec.md` §14
- Definition of done (design):
  `context/design.md` §16
- Design system (tokens, components, motion, a11y):
  `context/design.md`
- Agent-facing rules distilled from this document:
  `context/architecture.md`
- ADRs:
  `docs/adr/`
