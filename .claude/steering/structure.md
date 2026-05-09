# Project Structure

## Directory Organization

DocuMentor is a pnpm + uv monorepo with two deployable apps and shared packages. The full layout from `context/spec.md` §10 and `context/design.md` §13:

```
documentor/
├── apps/
│   ├── web/                              # Next.js 15 (App Router) — Vercel Hobby
│   │   ├── app/
│   │   │   ├── layout.tsx                # font loading, theme provider, html lang
│   │   │   ├── globals.css               # Tailwind v4 @theme block with all tokens
│   │   │   ├── (marketing)/              # public landing, /pricing, /legal
│   │   │   ├── (app)/                    # authenticated app
│   │   │   │   ├── chat/[id]/page.tsx
│   │   │   │   ├── documents/page.tsx
│   │   │   │   └── settings/page.tsx
│   │   │   └── api/                      # thin proxy to FastAPI; never business logic
│   │   ├── components/
│   │   │   ├── chat/                     # AI Elements wrappers (assistant, user, composer, citation pill, popover, streaming caret, stop button)
│   │   │   ├── pdf/                      # viewer, page-controls, citation-highlighter
│   │   │   ├── shell/                    # top-bar, doc-list-pane, pane-resizer, theme-switcher
│   │   │   ├── ui/                       # shadcn primitives, customized — PROTECTED
│   │   │   └── widgets/                  # quota-widget, upload-zone, empty-state
│   │   ├── lib/
│   │   │   ├── theme.ts                  # next-themes config
│   │   │   ├── tokens.ts                 # token names as TS constants for SVG/charts
│   │   │   └── format.ts                 # date, number, citation formatters
│   │   ├── styles/
│   │   │   └── pdf-overrides.css         # pdf.js theme overrides
│   │   └── package.json
│   │
│   └── api/                              # FastAPI (Python 3.12) — HF Spaces (Docker, 16 GB CPU)
│       ├── src/
│       │   ├── api/
│       │   │   ├── routers/              # one per domain — never import each other
│       │   │   │   ├── chat.py
│       │   │   │   ├── documents.py
│       │   │   │   └── health.py
│       │   │   └── deps.py               # current_user, db, rate_limit, quota
│       │   ├── agents/
│       │   │   ├── qa_graph.py           # LangGraph state machine
│       │   │   └── nodes/                # pure functions over typed state
│       │   │       ├── embed.py
│       │   │       ├── retrieve.py
│       │   │       ├── rerank.py
│       │   │       ├── confidence_gate.py
│       │   │       └── generate.py
│       │   ├── rag/
│       │   │   ├── ingest.py             # PDF → chunks → embeddings → pgvector
│       │   │   ├── chunker.py
│       │   │   └── contextual.py         # contextual retrieval prefix generation
│       │   ├── tools/                    # empty in v0.1, room to grow
│       │   ├── prompts/                  # versioned Markdown — answer.v3.md, contextual.v1.md
│       │   │   └── registry.py           # syncs to Langfuse prompt registry
│       │   ├── core/                     # cross-cutting
│       │   │   ├── config.py             # pydantic-settings
│       │   │   ├── db.py                 # async SQLAlchemy engine
│       │   │   ├── llm_router.py         # LiteLLM with failover chain (Gemini → Groq → Cerebras)
│       │   │   ├── logging.py            # structlog
│       │   │   ├── observability.py      # Langfuse + OTel
│       │   │   └── security.py           # auth helpers, output sanitizer
│       │   ├── models/                   # SQLAlchemy 2.x typed Mapped[...] — single schema source of truth
│       │   ├── schemas/                  # Pydantic request/response — never inline in routers
│       │   ├── services/                 # stateful integrations
│       │   │   ├── usage.py              # quota arithmetic, usage_events writes
│       │   │   └── storage.py            # Cloudflare R2 client
│       │   ├── workers/                  # Inngest functions
│       │   │   └── ingest_worker.py
│       │   └── main.py
│       ├── tests/
│       │   ├── unit/                     # chunker, citation parser, quota arithmetic, llm_router selection
│       │   ├── integration/              # cross-tenant isolation (CI gate), ingestion happy path, chat happy path
│       │   └── conftest.py
│       ├── Dockerfile
│       ├── pyproject.toml
│       └── uv.lock
│
├── packages/
│   ├── shared-types/                     # zod ↔ pydantic mirror — single contract source
│   └── ui/                               # shared design primitives
│
├── prompts/                              # canonical mirror of apps/api/src/prompts (root-level for tooling)
│
├── evals/
│   ├── golden_v1.jsonl                   # 50 rows for v0.1, target 200 by v0.2
│   ├── ragas_runner.py                   # full Ragas run on PR-to-main
│   ├── deepeval_suite.py                 # unit-style + red-team
│   ├── promptfoo.yaml                    # 20-row PR smoke (≤ 90 s)
│   └── deepteam_redteam.yaml             # weekly OWASP LLM Top 10
│
├── infra/
│   └── docker/
│       └── Dockerfile.space              # HF Space-tuned
│
├── .github/
│   ├── CODEOWNERS
│   └── workflows/                        # lint.yml, test.yml, evals.yml, deploy-web.yml, deploy-api.yml
│
├── docs/
│   ├── README.md                         # long-form playbook narrative
│   ├── architecture.md
│   ├── runbook.md
│   ├── adr/                              # Architecture Decision Records — load-bearing decisions only
│   │   ├── 0001-pgvector-over-pinecone.md
│   │   ├── 0002-langgraph-over-crewai.md
│   │   └── 0003-hf-spaces-over-render.md
│   ├── prd/                              # Product Requirements Documents (initiative-level)
│   └── runbooks/                         # operational runbooks — required before /spec-deploy
│
├── scripts/
│   ├── seed_eval_set.py
│   └── ingest_local.py
│
├── context/                              # source-of-truth for steering and design
│   ├── spec.md
│   ├── design.md
│   ├── code-standards.md
│   ├── project-overview.md
│   └── ui-context.md
│
├── .claude/                              # Claude Code workflow
│   ├── steering/                         # product.md, tech.md, structure.md (this file)
│   ├── specs/{feature}/                  # requirements.md, design.md, tasks.md, sub_tasks/, deployment.md
│   ├── bugs/{bug}/                       # report.md, analysis.md, verification.md
│   ├── agents/                           # specialised subagents (validators, executors, reviewers)
│   ├── commands/                         # /spec-* and /bug-* slash commands
│   ├── templates/                        # markdown templates for specs, designs, tasks, bug reports
│   ├── hooks/                            # hook examples
│   ├── settings.json                     # team-wide hooks (committed) — includes block-main-push
│   └── settings.local.json               # per-developer (gitignored)
│
├── .pre-commit-config.yaml
├── pnpm-workspace.yaml
├── turbo.json
├── .env.example
├── CLAUDE.md                             # auto-loaded into every Claude Code session
└── README.md
```

### Organising principles

- **Group by layer within an app, group by app at the top.** `apps/web` and `apps/api` are deployable units. Inside each, layers (`api/routers`, `agents`, `rag`, `core`, `models`, `schemas`, `services`, `workers`) are explicit.
- **One purpose per directory.** `core/` is for cross-cutting concerns only; `services/` is for stateful integrations; `agents/nodes/` is for pure-function LangGraph nodes. Don't mix.
- **The `context/` directory is the source of truth.** `.claude/steering/` is a derived working summary for agents. If they conflict, fix `context/` first, then re-run `/spec-steering-setup` to regenerate.

## Naming Conventions

### Files

- **TypeScript components**: `kebab-case.tsx` (e.g., `assistant-message.tsx`, `citation-pill.tsx`).
- **TypeScript utilities/lib**: `kebab-case.ts` (e.g., `format.ts`, `tokens.ts`).
- **Next.js routes**: filesystem convention — `page.tsx`, `layout.tsx`, `route.ts`. Dynamic segments: `[id]`.
- **Python modules**: `snake_case.py` (e.g., `qa_graph.py`, `confidence_gate.py`, `llm_router.py`).
- **Tests**:
  - Python: `test_<module>.py` in `apps/api/tests/{unit,integration}/`.
  - TypeScript: `<filename>.test.ts(x)` adjacent to the file or in `__tests__/` (Playwright e2e in `apps/web/e2e/`).
- **Prompts**: `<name>.v<n>.md` (e.g., `answer.v3.md`, `contextual.v1.md`). **Never edit a prompt in place — bump the version and ship with an eval delta.**
- **ADRs**: `adr-<NNNN>-<kebab-title>.md` in `docs/adr/` (zero-padded 4-digit sequence).
- **Spec features**: `kebab-case` directories under `.claude/specs/` (e.g., `document-ingestion`, not `documentIngestion`).
- **Bug names**: `kebab-case` directories under `.claude/bugs/`.

### Code

#### TypeScript (`apps/web`)

- **Components / Types / Interfaces**: `PascalCase` (`AssistantMessage`, `CitationPill`, `ChatRequest`).
- **Functions / variables**: `camelCase` (`formatDate`, `parseCitations`, `userId`).
- **Constants**: `UPPER_SNAKE_CASE` only for true module-level constants (`MAX_PDF_BYTES`, `CONFIDENCE_THRESHOLD`); `camelCase` for everything else, including config objects.
- **Hooks**: `useXxx` (e.g., `useTheme`, `useChatStream`).
- **Zod schemas**: `xxxSchema` (e.g., `chatRequestSchema`); inferred type via `z.infer` named without the `Schema` suffix (`ChatRequest`).

#### Python (`apps/api`)

- **Classes / Pydantic models / SQLAlchemy models**: `PascalCase` (`ChatRequest`, `Document`, `Chunk`).
- **Functions / variables**: `snake_case` (`embed_query`, `rerank_chunks`, `user_id`).
- **Constants**: `UPPER_SNAKE_CASE` (`MAX_PDF_BYTES`, `CONFIDENCE_THRESHOLD`, `EMBEDDING_DIM`).
- **Private**: leading underscore (`_internal_helper`), no `__name_mangled__` outside dunder methods.
- **Async**: every I/O function is `async def` (HTTP, DB, LLM, R2). Sync allowed only for CPU-bound helpers (chunking, hashing).

#### CSS / Styling

- **Tailwind tokens**: kebab-case CSS custom properties (`--color-bg`, `--color-accent`, `--space-4`, `--text-base`).
- **Class names** (where unavoidable): kebab-case BEM-ish (`.chat-pane`, `.citation-pill`).
- **No arbitrary Tailwind escapes** (`bg-[#fff]`, `mt-[13px]`). Use tokens.

## Import Patterns

### Import Order

#### TypeScript

1. External dependencies (`react`, `next`, `clerk`, `zod`).
2. Internal packages (`@documentor/shared-types`, `@documentor/ui`).
3. Absolute internal imports (`@/components/chat/composer`, `@/lib/format`).
4. Relative imports (`./helpers`, `../types`).
5. Style imports (`./component.module.css`).

Configured via `eslint-plugin-import` with auto-fix in pre-commit.

#### Python

1. Standard library (`from datetime import datetime`).
2. Third-party (`from fastapi import FastAPI`, `from langgraph.graph import StateGraph`).
3. First-party — absolute (`from src.core.config import settings`, `from src.agents.qa_graph import qa_graph`).
4. Local relative — sparingly (`from .nodes import embed`).

`ruff` enforces order; `isort` rules built into `ruff` config.

### Module / Package Organisation

- **Absolute imports from project roots**: `apps/web` uses `@/` for `apps/web/`; `apps/api` uses `src.` for `apps/api/src/`.
- **No deep relative imports** (`../../../foo`). If you reach for one, the file is in the wrong place.
- **`packages/shared-types`** is the only place where TS and Python contracts must agree. Generated/maintained via zod schema → pydantic model mirror; do not duplicate inline in components.
- **Routers do not import each other** (`api/routers/chat.py` never imports from `api/routers/documents.py`). Cross-router needs go through `services/`.
- **LangGraph nodes do not import provider SDKs.** All LLM calls go through `core/llm_router.py`. This keeps the failover chain in one place.

## Code Structure Patterns

### Module / Class Organisation

Within a single source file:

1. Module docstring (Python) / file-level comment (TS, only when WHY is non-obvious).
2. Imports (ordered as above).
3. Constants (`UPPER_SNAKE_CASE`).
4. Types / Pydantic models / Zod schemas / interfaces.
5. Helper / private functions (leading `_` in Python; not exported in TS).
6. Public API — main exported function/component/class.
7. Test exports (TS) / `if __name__ == "__main__":` (Python, scripts only).

### Function / Method Organisation

- **Validate at the boundary, trust internal code.** Edge-of-system input (HTTP request body, SSE payload, file upload) goes through Pydantic / Zod first. Internal callers do not re-validate.
- **Async-first for I/O**: every HTTP handler, DB call, LLM call, R2 read/write is `async`. CPU-bound helpers (chunking, hashing) stay sync.
- **Single return point preferred** when it improves readability; early returns for guard clauses are fine.
- **Error handling at the layer that can do something about it.** Routers translate domain errors to consistent HTTP shape: `{"error": {"code": str, "message": str}}`. Stack traces never leak. Nodes either short-circuit to a defined error branch or raise — never silently return partial state.
- **Trace every LLM call**: `core/observability.py` wraps `llm_router` calls in a Langfuse span; the final SSE event always carries `trace_id`, `model`, token counts, and citations.

### File Organisation Principles

- **One component per file** in `apps/web/components/` (named export; default export only for Next.js page/layout files).
- **One LangGraph node per file** in `apps/api/src/agents/nodes/`. Each node is a pure function `def node_name(state: GraphState) -> GraphState`.
- **One SQLAlchemy model per file** in `apps/api/src/models/` for top-level entities; small join models can live with their parent.
- **One router per domain** in `apps/api/src/api/routers/`. Routers are thin: validate → forward to service → return schema.

## Code Organisation Principles

1. **Single responsibility.** A LangGraph node, a FastAPI router, or a React component does one thing. Mixing concerns belongs in separate PRs (UI changes, schema migrations, prompt changes ship apart).
2. **Modularity with explicit boundaries.** Cross-domain calls go through `services/` or shared packages, never direct imports between routers or between agent nodes.
3. **Testability.** Every chunker, citation parser, quota function, and LLM-router selection branch has a unit test. Cross-tenant isolation has a mandatory integration test that gates CI.
4. **Consistency.** Patterns established in the codebase (typed `Mapped[...]`, async I/O, named exports, kebab-case files) win over personal preference.
5. **Fix root causes.** No `try/except: pass` over a real bug. No retry loops over a timeout that needs a fix. No "compatibility shims" for behavior that does not yet exist.

## Design Patterns in Use

These are the GoF design patterns that DocuMentor genuinely implements (not patterns we merely consume from frameworks). When you see one of these names in code review, this section is the contract — don't reinvent them, and don't introduce a different pattern in their place without an ADR.

### Creational

#### Singleton

Used for cross-cutting state that must be loaded once and shared across every request.

| Singleton | File | Why |
|---|---|---|
| **Settings** (`pydantic-settings`) | `apps/api/src/core/config.py` | Env-var-backed config loaded on import; passed via `Depends(get_settings)`. Mutating it at runtime is forbidden. |
| **Structlog logger** | `apps/api/src/core/logging.py` | One configured logger per process; `structlog.get_logger(__name__)` returns a bound child. |
| **Embedding model** (`bge-base-en-v1.5`) | `apps/api/src/rag/embed.py` (loaded in `main.py` startup hook) | 768-d model loaded once into container memory at startup. **Per-request reload would blow the latency budget** and the HF Space's 16 GB RAM ceiling. Health check fails if load fails so the orchestrator does not route traffic. |
| **LiteLLM client** | `apps/api/src/core/llm_router.py` | Single client instance with the failover chain wired in; provider keys read once from settings. |
| **Database engine** (async SQLAlchemy) | `apps/api/src/core/db.py` | Connection pool created once; sessions per-request via `Depends(get_session)`. |

Rule: a Singleton in this codebase is **always loaded at startup, never lazily on first request**. Lazy singletons are a latency landmine for streaming endpoints.

#### Builder

Used to assemble the LangGraph state machine step-by-step.

- **`apps/api/src/agents/qa_graph.py`** assembles the QA pipeline: `graph.add_node(...)` × 5 → `graph.add_edge(...)` → `graph.add_conditional_edges(...)` for the confidence gate → `graph.compile()`. The compiled graph is then a Singleton consumed by `routers/chat.py`. Adding a new node means a new builder step here, not a new branch inside an existing node.

We are a *consumer* of LangGraph's builder API rather than authors of it, but the assembly file is the pattern's home and edits to the pipeline shape live there.

### Structural

#### Adapter

Used to translate vendor SDK shapes into a domain interface our code calls.

- **`apps/api/src/services/storage.py`** adapts the Cloudflare R2 (S3-compatible) `boto3` client into a domain interface (`upload_pdf(user_id, sha256, bytes) -> r2_key`, `delete_user_objects(user_id) -> int`). Routers and the DPDP delete cascade call the domain interface; if we swap R2 for B2 or native S3 later, only this file changes.
- **`apps/api/src/services/usage.py`** adapts Upstash Redis token-bucket primitives into a domain interface (`check_quota(user_id, kind)`, `record_event(user_id, model, tokens, cost)`).

Rule: vendor SDKs are **never** imported outside `services/` or `core/`. Routers, agents, and workers see only domain interfaces.

#### Decorator

Used pervasively to layer cross-cutting concerns onto handlers and LLM calls.

- **FastAPI `Depends`** chain on every protected route — `Depends(current_user)` → `Depends(rate_limit)` → `Depends(check_quota)` → handler. Each is a decorator that adds behavior without touching the handler body.
- **`@trace_llm_call`** in `apps/api/src/core/observability.py` wraps every LiteLLM call with a Langfuse span carrying `trace_id`, model, prompt version, token counts, and cost.
- **Next.js middleware** (`apps/web/middleware.ts`) decorates every request with Clerk session resolution before the route handler runs.
- **Python `@functools.wraps`-based timing decorators** for the slow paths (PDF parse, embed batch, pgvector write) emit structlog events with `duration_ms` for the latency budget audit.

Rule: a decorator either short-circuits with a structured error or augments the call's observability — never both. Mixed-purpose decorators get split.

#### Facade

Used to hide multi-step subsystems behind a one-call interface.

| Facade | What it hides |
|---|---|
| **`core/llm_router.py`** | LiteLLM + the failover chain (Gemini → Groq → Cerebras) + provider-specific kwargs + cost attribution + Langfuse span propagation. Callers do `await router.complete(prompt, model="primary")` and get back a normalized response. |
| **`core/observability.py`** | Langfuse client + OTel span context + structlog binding into one `with trace(name, **fields)` context manager. |
| **`services/storage.py`** | R2 SDK + per-user prefixing + content-type sniffing + retry policy. |
| **`rag/ingest.py`** | The full PDF→chunks→contextual prefix→embeddings→pgvector pipeline behind `await ingest_document(user_id, doc_id, pdf_bytes)`. |

Rule: a facade has a **single entry function** per use case. If you find yourself adding a fourth public function to one, it's becoming a service — split it.

#### Proxy

Used for protection (auth + rate limit) and for transport translation.

- **Next.js `app/api/*` routes** are protection proxies: validate the Clerk session, then forward the request body to FastAPI over HTTPS, then stream the SSE response back unchanged. They hold **zero business logic** (per `code-standards.md` "API Routes"). The browser never gets a FastAPI URL or an LLM provider key.
- **Inngest worker entry points** in `apps/api/src/workers/` are durable proxies: they receive the event, idempotency-check it, then call the underlying `rag.ingest_document(...)`. Retries and dead-letter handling live in the proxy, not in the underlying function.

Rule: a proxy adds no domain semantics. If a proxy has to "decide" something beyond auth/rate-limit/idempotency, it has crossed into being a service or a router.

### Behavioral

#### Strategy

Used wherever we need to swap an algorithm or provider at runtime without changing the calling code.

- **LLM provider selection** in `core/llm_router.py`: the failover chain (Gemini → Groq → Cerebras) is implemented as a list of strategies, tried in order. Adding Anthropic as a fallback means appending one strategy entry — no node changes.
- **Embedding model selection** in `rag/embed.py`: a `BgeEmbedder` strategy ships in v0.1; a `BgeM3Embedder` (multilingual, 1024-d) is the v0.2 candidate. The pgvector column dimension is the only schema constraint; the strategy interface (`embed(texts: list[str]) -> list[list[float]]`) is stable.
- **Reranker selection** in `agents/nodes/rerank.py`: `CohereReranker` is primary; `LocalBgeReranker` (running `bge-reranker-v2-m3` in-container) is the fallback strategy if Cohere rate-limits or its free tier is exhausted.

Rule: every strategy interface is a Pydantic model or a Python `Protocol` — duck-typed strategies that share no formal interface get refused in review.

#### Template Method

Used for multi-step pipelines where the skeleton is fixed but each step is overridable.

- **LangGraph QA pipeline** (`agents/qa_graph.py`): the skeleton is `embed_query → retrieve → rerank → confidence_gate → generate`. Each node is a pure function over a typed Pydantic state. Swapping the reranker, tightening the confidence threshold, or adding a new prompt version changes one node without touching the skeleton.
- **Ingestion pipeline** (`rag/ingest.py`): the skeleton is `parse_pdf → chunk → contextual_prefix → embed → write`. The `contextual_prefix` step degrades to identity on per-chunk LLM failure (per the `document-ingestion` spec) — but the skeleton always runs end-to-end.

Rule: the skeleton lives in **one** file per pipeline. If a step grows complex, it moves to its own file but still gets called in the same skeleton order.

#### State

Used to model lifecycles where behavior depends on the current state.

- **`documents.status`** transitions: `ingesting → ready` (happy path) or `ingesting → failed` (with `failure_reason` populated). Routers refuse chat queries against documents not in `ready` state. The cascade-delete cleans up partial state in the same transaction. A janitor worker transitions `ingesting` rows older than 5 min to `failed` with reason `ingestion_timeout`.
- **LangGraph state object** (`agents/state.py`): the typed Pydantic state evolves as it flows through nodes (`query → embedded_query → retrieved_chunks → reranked_chunks → confidence → answer`). Each node's contract is "I receive state with field X populated, I return state with field Y added." Missing required fields are a type error caught at compile time, not a runtime null check.

Rule: every state-machine state has a **terminal** outcome; there are no `pending_review` or `manual_intervention` states in v0.1. Operator actions live in runbooks, not in the schema.

#### Chain of Responsibility

Used where a request walks a chain of handlers, each able to handle, augment, or pass.

- **FastAPI dependency chain** on every protected route: `current_user → rate_limit → check_quota → handler`. Each link can short-circuit with a structured 401/429/402 response — the chat handler is never reached if quota is exhausted, so we don't burn LLM tokens to learn the user is over-quota.
- **LLM failover chain** in `core/llm_router.py`: Gemini handles by default; on `429` or `5xx`, Groq handles; on Groq failure, Cerebras handles; on all-down, the router raises `AllProvidersUnavailable` which the route translates to a banner. Each link logs its attempt and outcome to Langfuse so silent provider swaps are visible in traces.

Rule: every chain is **ordered explicitly** in code (a list, not a dict). Reordering or inserting a link is a code change with a PR — never a config change.

### Patterns we deliberately do NOT use

To prevent over-engineering, the following common patterns are **not** in the codebase and require an ADR before being introduced:

- **Factory Method / Abstract Factory** — Strategy + a small registry dict covers our needs; full factory hierarchies add ceremony for no benefit at our scale.
- **Observer (in-process pub/sub)** — Inngest events handle async cross-component notification with durability; an in-process observer would lose events on container restart.
- **Mediator** — LangGraph's compiled graph already coordinates the nodes; a separate mediator would duplicate that role.
- **Composite, Bridge, Flyweight, Prototype, Iterator, Command** — no current use case justifies them; introduce only with an ADR.

## Module Boundaries

### Backend (`apps/api`)

- **`api/` (HTTP) → `services/` → `models/`** is the allowed dependency direction. Models never import services; services never import routers.
- **`agents/nodes/` → `core/llm_router.py`** is the only path to LLM providers. Nodes never import `litellm`, `google-generativeai`, `groq`, etc. directly.
- **`rag/` → `models/`** for chunk and document writes; `rag/` never touches HTTP or auth (those belong to routers).
- **`workers/` (Inngest) → `services/` and `rag/`** for background work. Workers never import routers.

### Frontend (`apps/web`)

- **`app/` → `components/`** for UI; `app/api/` is a thin proxy and never holds business logic.
- **`components/ui/` is protected.** shadcn primitives are customized via `components.json` and Tailwind tokens, not by editing primitive files in place. Future shadcn additions inherit our customizations.
- **`components/chat/`, `components/pdf/`, `components/shell/`, `components/widgets/`** depend on `components/ui/` and `lib/`, but never on each other across these subfolders.

### Cross-app

- **`packages/shared-types/`** is the only contract layer between `apps/web` and `apps/api`. Types are generated/mirrored, not hand-duplicated.

### Other boundaries

- **Stable vs experimental.** No feature flags or experimental code paths in v0.1 — direct change-the-code wins for a 5-user release. Experimental flags are deferred to v0.2.
- **Public API vs internal.** Routers and SSE event shapes are public contract; everything else is internal and refactorable.

## Code Size Guidelines

- **File size**: aim ≤ 300 lines for application code; > 500 is a strong signal to split. LangGraph nodes are typically ≤ 80 lines.
- **Function/method size**: aim ≤ 40 lines; > 80 needs justification.
- **Class/module complexity**: cyclomatic complexity ≤ 10 per function (enforced by `ruff` lint rule `C901` and ESLint equivalent).
- **Nesting depth**: max 4 levels. Reach for early-return guards when nesting grows.
- **Component size** (React): ≤ 150 lines including JSX; split if state surface grows > 5 useState/useReducer hooks (consider Server Component).

## Spec & Bug Workflow Structure (created on demand)

The `.claude/specs/` and `.claude/bugs/` directories grow with the workflow:

```
.claude/specs/{feature-name}/
├── requirements.md        # Phase 1 — user stories + EARS acceptance criteria
├── design.md              # Phase 2 — architecture, data models, SLOs, ADR links
├── tasks.md               # Phase 3 — atomic tasks (1–3 files, 15–30 min each)
├── sub_tasks/             # optional — split tasks for parallel execution
│   └── *.md
├── review.md              # /spec-review output (severity-ranked findings)
└── deployment.md          # /spec-deploy log (canary results, SLO verification)

.claude/bugs/{bug-name}/
├── report.md              # /bug-create — repro, severity, environment
├── analysis.md            # /bug-analyze — root cause, affected files, fix plan, risks
└── verification.md        # /bug-verify — regression checks, edge cases
```

**Naming**: kebab-case feature/bug names (`document-ingestion`, not `documentIngestion`).

## Documentation Standards

- **Public API documentation**: every router endpoint has Pydantic schemas with `Field(..., description=...)`; OpenAPI is generated from these. Every exported TS function has a JSDoc one-liner only when the WHY is non-obvious.
- **Inline comments are the exception, not the default.** Never explain WHAT the code does — well-named identifiers do that. Add a comment only for hidden constraints, subtle invariants, or workarounds for specific bugs.
- **README per major module**: `apps/web/README.md`, `apps/api/README.md`, `evals/README.md`. Top-level `README.md` is the playbook entry.
- **ADRs** for every load-bearing decision (new tech, hard-to-reverse pattern). Link from the corresponding `design.md`.
- **Runbooks** in `docs/runbooks/{feature}.md` are mandatory before `/spec-deploy` will run.
- **Prompts** are versioned Markdown with a header noting eval baseline scores; bump the version, ship with an eval delta.
