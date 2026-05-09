# DocuMentor

> AI-powered document Q&A SaaS for Indian legal and finance professionals.
> Upload a regulatory PDF. Ask questions in plain English. Get cited answers in 5 seconds — with quotes and page numbers — instead of reading the whole thing.

**Status**: v0.1 (Pre-MVP) · 5 invited users on free-tier infrastructure · designed to scale to 1,000 users on paid tiers.
**Audience**: solo and small-firm chartered accountants, company secretaries, and lawyers (1–10 person firms) in India.
**Compliance**: DPDP Act 2023 · India data residency (Mumbai region) · ICAI/BCI confidentiality norms.

---

## What it does

Three things distinguish DocuMentor from "ChatGPT but for PDFs":

1. **Cited or silent.** Every factual claim ends with `[doc:X, page:Y]`. When the reranker top score < 0.65, the system replies *"I couldn't find this in the uploaded documents."* — it never guesses.
2. **DPDP-compliant by construction.** Mumbai data residency, consent timestamp on signup, one-click "delete all my data" cascading to R2 + pgvector + Langfuse traces within 24 h.
3. **Multi-provider LLM failover.** LiteLLM routes Gemini → Groq → Cerebras transparently.

The product replaces 30–90 minutes of manual PDF scanning per document with a 5-second cited answer.

## Core flow

1. Sign up via Google (Clerk) in ≤ 2 clicks.
2. Drop a PDF (≤ 25 MB, ≤ 300 pages, text layer required) into the upload zone.
3. Ingestion runs in ≤ 30 s for a 50-page PDF: PDF → page-aware chunks → contextual prefix → embeddings (`bge-base-en-v1.5`) → pgvector.
4. Open chat for that document and ask a question.
5. LangGraph pipeline: embed query → pgvector retrieve top-20 (user-scoped) → Cohere rerank top-4 → confidence gate → generate via Gemini 2.5 Flash.
6. Answer streams via SSE; citation pills materialize after the stream; clicking a pill scrolls the right-pane PDF viewer to the cited page and highlights the span.

End-to-end < 3 minutes from signup to first cited answer. Latency budget: p50 ≤ 5 s, p95 ≤ 12 s, first token by 1.5 s.

## Architecture at a glance

```
┌──────────────────────────────────────────────────────┐
│  Browser — Next.js 15 on Vercel                      │
│   ├ AI Elements chat UI (streaming SSE)              │
│   ├ PDF viewer (react-pdf) with citation highlight   │
│   └ Clerk auth widgets                               │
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
       │ $0 egress   │   │  500 MB free │ │ →Cerebras    │ │ free        │
       └─────────────┘   └──────────────┘ └──────────────┘ └─────────────┘
```

## Stack (one-liner)

- **Frontend**: Next.js 15 (App Router) · Vercel AI SDK 5 · shadcn/ui + Tailwind v4 · Clerk · `react-pdf` · `next-themes`.
- **Backend**: FastAPI (Python 3.12) · LangGraph · LiteLLM · SQLAlchemy 2.x async · `BAAI/bge-base-en-v1.5` (in-container) · Cohere `rerank-v3.5` · Inngest.
- **Data**: Supabase Postgres + pgvector (Mumbai region) · Cloudflare R2 · Upstash Redis (rate-limit only).
- **LLMs**: Gemini 2.5 Flash (primary) → Groq llama-3.3-70b-versatile (fallback) → Cerebras gpt-oss-120b (batch / ingestion enrichment).
- **Hosting**: Vercel Hobby (web) · Hugging Face Spaces (Docker, 16 GB CPU, free) — designed to flip to paid tiers when revenue justifies.
- **Observability**: Langfuse (LLM traces + LLM-as-judge) · Sentry (errors) · structlog (JSON logs).
- **Tooling**: `uv` (Python) · `pnpm` (Node) · `turbo` (monorepo) · `ruff` + `mypy --strict` · `eslint` + `tsc --noEmit` · Playwright + `axe-core`.

Full stack rationale lives in [`.claude/steering/tech.md`](.claude/steering/tech.md).

## Repository layout

```
documentor/
├── apps/
│   ├── web/                    # Next.js 15 — chat UI, PDF viewer, marketing
│   └── api/                    # FastAPI — ingestion, LangGraph, SSE streaming
│       └── src/{api,agents,rag,core,models,schemas,services,workers,prompts}
├── packages/
│   ├── shared-types/           # zod ↔ pydantic mirror
│   └── ui/                     # shared design primitives
├── prompts/                    # canonical mirror of apps/api/src/prompts
├── evals/                      # golden_v1.jsonl + Ragas + Promptfoo + DeepEval
├── infra/docker/               # Dockerfile.space (HF Space-tuned)
├── docs/
│   ├── adr/                    # Architecture Decision Records
│   ├── runbooks/               # required before /spec-deploy
│   └── prd/                    # initiative-level Product Requirements Docs
├── context/                    # source-of-truth: spec, design, code-standards
├── .claude/                    # Claude Code workflow (steering, specs, bugs, agents, commands)
├── CLAUDE.md                   # auto-loaded into every Claude Code session
└── README.md                   # this file
```

Naming: `kebab-case` for files in `apps/web` and feature directories; `snake_case` for Python; `PascalCase` for TS components and Pydantic models. Full conventions in [`.claude/steering/structure.md`](.claude/steering/structure.md).

## Quick start (developer)

```bash
# Install
pnpm install
uv sync --directory apps/api

# Environment
cp .env.example .env.local      # fill in Clerk, Supabase, R2, Gemini, Cohere, Langfuse keys

# Database
pnpm db:migrate                 # applies SQL migrations to Supabase

# Run both apps (web + api)
pnpm dev                        # turbo runs apps/web and apps/api with hot reload

# Tests
pnpm test                       # vitest + pytest
pnpm test:e2e                   # Playwright + axe-core
pnpm eval:smoke                 # Promptfoo 20-row PR smoke (≤ 90 s)
pnpm eval:full                  # Ragas full 50-row golden set (≤ 5 min)
```

The full local-run guide and golden-set seeding live in `scripts/ingest_local.py` and `scripts/seed_eval_set.py`.

## Workflow — how features and bugs ship

DocuMentor is built using the **Claude Code Engineering Playbook** workflow — spec-driven, gated, eval-protected. The summary:

### Spec workflow (features)
1. `/spec-steering-setup` — one-time, creates `.claude/steering/{product,tech,structure}.md`.
2. `/spec-requirements {feature}` — Phase 1: user stories + EARS acceptance criteria.
3. `/spec-design {feature}` — Phase 2: architecture, SLOs, ADR cross-links.
4. `/spec-tasks {feature}` — Phase 3: atomic tasks (1–3 files, 15–30 min each).
5. `/spec-execute {task-id} {feature}` — Phase 4: implement one task at a time. (Or `/spec-split-tasks` + `/spec-execute-parallel` for wave-based parallel execution.)
6. `/spec-review {feature}` — code-reviewer + security-auditor agents over every changed file.
7. `/spec-deploy {feature}` — staged rollout with SLO gates and rollback.

Validators run at every gate (`spec-requirements-validator`, `spec-design-validator`, `spec-task-validator`). Approval is explicit ("yes" / "approved" / "looks good") — never silent.

### Bug workflow (defects)
```
/bug-create {bug-name}  →  /bug-analyze {bug-name}  →  /bug-fix {bug-name}  →  /bug-verify {bug-name}
```

### Hard rules
- Direct push to `main`/`master`/`production`/`release` is **blocked** by a `PreToolUse` hook in `.claude/settings.json`.
- `/spec-deploy` refuses to run if `docs/runbooks/{feature}.md` does not exist.
- Eval regressions auto-block merge: faithfulness > 5%, citation accuracy > 3%, latency p95 > 30%.
- Atomicity in `/spec-tasks` is non-negotiable: each task touches 1–3 files, one testable outcome, 15–30 min.
- Validators are read-only — they report PASS / NEEDS_IMPROVEMENT / MAJOR_ISSUES, never modify files.

The pre-defined v0.1 spec folders live in `.claude/specs/` (one per feature: `document-ingestion`, `qa-agent`, `chat-ui`, `pdf-viewer-citations`, `quota-and-dpdp`, `observability-and-security`).

## Quality gates

| Gate | Threshold | Where |
|---|---|---|
| `tsc --noEmit` | green | every PR |
| `mypy --strict` | green | every PR |
| `ruff check` + `eslint` | green | every PR |
| Cross-tenant isolation integration test | green | every PR (mandatory) |
| Promptfoo PR smoke (20 rows) | ≤ 90 s, no critical regression | every PR |
| Ragas faithfulness | ≥ 0.80 (v0.1) / ≥ 0.90 (v0.2) | pre-merge to main |
| Ragas citation accuracy | ≥ 0.85 (v0.1) / ≥ 0.95 (v0.2) | pre-merge to main |
| Ragas "not found" precision | ≥ 0.90 (v0.1) / ≥ 0.95 (v0.2) | pre-merge to main |
| Latency p95 chat | ≤ 12 s | nightly Langfuse trace eval |
| `axe-core` accessibility | zero violations | every PR (Playwright) |
| Lighthouse Accessibility (chat page) | ≥ 95 | weekly |
| OWASP LLM Top 10 (DeepTeam) | clean | weekly |

## Key references

| If you want to … | Read |
|---|---|
| Understand the product positioning + scale targets | [`.claude/steering/product.md`](.claude/steering/product.md) |
| Understand the stack, every dependency, every decision | [`.claude/steering/tech.md`](.claude/steering/tech.md) |
| Understand the file layout + naming + import patterns | [`.claude/steering/structure.md`](.claude/steering/structure.md) |
| Read the full engineering specification (canonical) | [`context/spec.md`](context/spec.md) |
| Read the full design system specification | [`context/design.md`](context/design.md) |
| See the workflow Claude Code follows | [`CLAUDE.md`](CLAUDE.md) |
| See the eval rubric and golden set | [`evals/`](evals/) |
| See architecture decision records | [`docs/adr/`](docs/adr/) |
| See operational runbooks (required before deploy) | [`docs/runbooks/`](docs/runbooks/) |

## Contributing

This is a private v0.1 build. Contribution surface and CONTRIBUTING.md will open with the v0.2 public launch.

## License

MIT — see [LICENSE](LICENSE).
