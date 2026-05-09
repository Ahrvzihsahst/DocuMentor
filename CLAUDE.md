# Project context for Claude Code

This file is auto-loaded into every Claude Code session for this repo. Keep it concise and current — every line you add costs tokens on every session start.

## What this repo is

**DocuMentor** — an AI-powered document Q&A SaaS for Indian solo and small-firm chartered accountants, company secretaries, and lawyers. Users upload regulatory PDFs (GST notices, ITAT/CESTAT judgments, MCA circulars, contracts) and ask questions in plain English; the product returns answers with inline page-exact citations.

**Status**: v0.1 (Pre-MVP), 5 invited users on free-tier infrastructure. Architecture is designed to scale to **1,000 active users** on paid tiers (v0.2).

**This is a real product, not a demo.** Hallucinated citations or cross-tenant data leaks would end the product — anti-hallucination guardrails and tenant isolation are non-negotiable.

## Where the canonical context lives

| If you need … | Read |
|---|---|
| Product purpose, users, flows, scale targets, risks | `.claude/steering/product.md` |
| Stack, every dependency, every load-bearing decision | `.claude/steering/tech.md` |
| Folder layout, naming, imports, module boundaries | `.claude/steering/structure.md` |
| Full engineering specification (canonical) | `context/spec.md` |
| Full design system (tokens, components, motion, a11y) | `context/design.md` |
| Coding standards (Python + TS + LangGraph + prompts) | `context/code-standards.md` |
| UI working summary (read before any visual change) | `context/ui-context.md` |
| Architecture Decision Records | `docs/adr/` |
| Operational runbooks (required before /spec-deploy) | `docs/runbooks/` |

If `.claude/steering/` ever conflicts with `context/`, **`context/` wins** — fix the steering file (or re-run `/spec-steering-setup`).

## Workflow conventions

This repo enforces a **spec-driven workflow** for non-trivial features and a **bug-fix workflow** for defects. Both have explicit approval gates.

### Spec workflow (features)
1. `/spec-steering-setup` — create or refresh `product.md`, `tech.md`, `structure.md`. Already done; re-run only when the source-of-truth in `context/` changes.
2. `/spec-requirements {feature}` — Phase 1: user stories + EARS acceptance criteria.
3. `/spec-design {feature}` — Phase 2: architecture + data models + SLOs + ADR cross-links.
4. `/spec-tasks {feature}` — Phase 3: atomic task list (1–3 files per task, 15–30 min each).
5. `/spec-execute {task-id} {feature}` — Phase 4: implement one task at a time. Or `/spec-split-tasks` + `/spec-execute-parallel` for wave-based execution.
6. `/spec-review {feature}` — code-reviewer + security-auditor agents over every changed file.
7. `/spec-deploy {feature}` — staged rollout (stage → canary → prod) with SLO gates and rollback.

Validators run **at each gate** (`spec-requirements-validator`, `spec-design-validator`, `spec-task-validator`). Never present a phase output to the user without validation passing.

The pre-defined v0.1 spec folders are in `.claude/specs/`:
- `document-ingestion` — RAG backbone (PDF → chunks → contextual prefix → embeddings → pgvector)
- `qa-agent` — LangGraph QA pipeline (embed → retrieve → rerank → confidence_gate → generate)
- `chat-ui` — Next.js + AI Elements chat surface, SSE streaming, citation rendering
- `pdf-viewer-citations` — `react-pdf` viewer with citation highlight
- `quota-and-dpdp` — quota widget, soft/hard caps, "delete all my data" cascade
- `observability-and-security` — Langfuse + Sentry + rate limit + prompt-injection guard + output sanitizer

### Bug workflow (defects)
1. `/bug-create {bug-name}` — file the report.
2. `/bug-analyze {bug-name}` — root cause + fix plan + risks. **Approval gate.**
3. `/bug-fix {bug-name}` — implement the approved fix.
4. `/bug-verify {bug-name}` — regression checks + edge cases + closure.

## Hard rules (non-negotiable)

- **Cited or silent.** Every factual claim from the QA agent must end with `[doc:X, page:Y]` traceable to a retrieved chunk. When confidence < 0.65, reply exactly *"I couldn't find this in the uploaded documents."* Never invent a citation.
- **Cross-tenant isolation.** Every query against `chunks` filters by `WHERE user_id = $1` at the SQL layer. The LLM is **never** trusted to enforce isolation. The integration test `tests/integration/test_cross_tenant_isolation.py` is a **mandatory CI gate**.
- **Approval gates are sacred.** Never proceed past a gate without explicit user confirmation ("yes" / "approved" / "looks good"). Silence is not approval.
- **Atomicity in `/spec-tasks`.** Each task touches 1–3 files, has a single testable outcome, completable in 15–30 minutes by an experienced developer.
- **Validators are read-only.** They report PASS / NEEDS_IMPROVEMENT / MAJOR_ISSUES, never modify files.
- **Never edit a prompt in place.** Bump the version (`answer.v3.md` → `answer.v4.md`), update callers, ship with an eval delta.
- **Never skip codebase research in `/spec-design`.** A design that ignores existing patterns produces broken tasks.
- **Branch protection.** Direct push to `main`/`master`/`production`/`release` is blocked by a `PreToolUse` hook in `.claude/settings.json`. Use a feature branch and open a PR.
- **No deploy without a runbook.** `/spec-deploy` refuses to run if `docs/runbooks/{feature}.md` does not exist.
- **Eval gates block merge.** Faithfulness regression > 5%, citation accuracy regression > 3%, latency p95 regression > 30% — auto-block.
- **DPDP cascade is one transaction.** Deletion touches R2 + pgvector + Langfuse + audit log atomically; partial deletion is a P0.

## Coding ground rules (the most-broken ones)

The full standards live in `context/code-standards.md`. The high-leverage rules:

- **Python**: 3.12 · `ruff` · `mypy --strict` · type hints on every signature and return · Pydantic v2 · SQLAlchemy 2.x typed `Mapped[...]` · `structlog` (never `print`) · `async def` for all I/O · no raw f-string SQL.
- **TypeScript**: strict mode · `tsc --noEmit` green · no `any` · validate edge-of-system input with `zod` · mirror Pydantic schemas in `packages/shared-types/`.
- **Next.js 15**: Server Components by default · `'use client'` only when needed · `app/api/*` routes are thin proxies (no business logic) · `next/font/google` for Geist + Geist Mono.
- **FastAPI**: one router per domain · `Depends(current_user)` on every protected route · quota and rate-limit deps after auth · request/response models in `apps/api/src/schemas/` (never inline) · streaming endpoints return `EventSourceResponse` with final SSE event carrying `trace_id`, `model`, token counts, citations · errors return `{"error": {"code": str, "message": str}}`.
- **LangGraph**: each node is a pure function over typed Pydantic state · no module-level mutable state · nodes never import provider SDKs (always go through `core/llm_router.py`) · failures short-circuit to a defined branch or raise — never silently return partial state.
- **Styling**: Tailwind v4 with tokens in `apps/web/app/globals.css` `@theme` block · no hardcoded hex · no `bg-[...]` arbitrary escapes · spacing from the `--space-1` to `--space-12` scale · border radius is one of `4`, `6`, `8`, `12` · no purple gradients, glassmorphism, sparkles, or "AI shimmer" (see `context/design.md` §1.3).
- **Icons**: Lucide React only · `stroke-width: 1.75` project default · locked vocabulary in `context/design.md` §6.3 · `Sparkles` and `Bot`/`Cpu` are **forbidden**.
- **Testing**: cross-tenant isolation integration test is a CI gate · unit tests for chunker, citation parser, quota arithmetic, LLM router selection · Playwright + `@axe-core/playwright` on chat page.

## File layout (created on demand by the workflow)

```
.claude/
├── steering/             # product.md, tech.md, structure.md (already populated)
├── specs/{feature}/      # requirements.md, design.md, tasks.md, sub_tasks/, deployment.md
└── bugs/{bug}/           # report.md, analysis.md, verification.md
```

Naming: `kebab-case` feature/bug names (`document-ingestion`, not `documentIngestion`).

## When in doubt

1. **Read `context/spec.md` and `context/design.md` first.** They are the canonical source.
2. **Read the steering files** in `.claude/steering/` for the working summary.
3. **Check `docs/adr/`** for any load-bearing decision rationale before proposing an alternative.
4. **Ask the user** before reversing an architecture decision in an ADR. Document the new decision as a follow-up ADR.
5. **Never delete or rewrite an ADR** — supersede it with a new one and link the supersession.
