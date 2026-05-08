# AI Workflow Rules

## Approach

Build DocuMentor incrementally using a spec-driven
workflow. The canonical sources of truth are:

- `context/spec.md` — engineering specification
- `context/design.md` — design system specification
- `context/*.md` — agent-facing summary and rules

Implement against these documents. Do not infer or
invent product behavior. If a spec is silent on a
detail, treat that as a missing requirement, not a
license to improvise.

The build proceeds in 9 phases (see `context/spec.md` §11).
Each phase has a deliverable and a "done when"
condition. Every unit within a phase is small enough
to verify end-to-end in a single session.

## Scoping Rules

- Work on one unit at a time. A unit produces one
  visible, verifiable result.
- Stay within one system boundary per unit. Do not
  combine UI changes with schema migrations, or chat
  changes with ingestion changes, in the same unit.
- Prefer small, verifiable increments over large
  speculative changes.
- Install dependencies just in time. Do not add a
  package until the unit that first uses it. Pinned
  via `uv lock` (Python) or `pnpm` lockfile (Node).

## When to Split Work

Split a unit if it combines:

- UI changes and background-task or worker changes
- Multiple unrelated API routers
- Schema changes and the feature that consumes them
- Prompt changes and code that depends on the new prompt
  (ship the prompt + eval delta first, then the feature)
- Behavior the spec does not clearly define

If a change cannot be verified end-to-end quickly, or
if the diff touches more than one folder under
`apps/api/src/`, the scope is too broad — split it.

## Handling Missing or Ambiguous Requirements

- Do not invent product behavior not defined in
  `context/spec.md`, `context/design.md`, or `context/*.md`.
- If a requirement is ambiguous, resolve it in the
  relevant context file (or in `context/spec.md` / `context/design.md`
  if it touches the data model, eval gates, or design
  tokens) before writing code.
- If a requirement is missing, add it to
  `progress-tracker.md` under "Open Questions" with a
  hypothesis and a way to resolve it. Do not proceed
  on a guess.
- If the user asks for something that conflicts with an
  invariant in `architecture.md` or a non-goal in
  `project-overview.md`, surface the conflict before
  implementing.

## Protected Files

Do not modify the following without an explicit
instruction that names the file:

- `apps/web/components/ui/*` — shadcn-generated
  primitives. Customizations live in wrappers, not in
  the generated files. shadcn defaults are overridden
  via `components.json` and the Tailwind token system,
  not by editing the primitive in place.
- `apps/api/src/prompts/*.md` — versioned prompts.
  Bump the version filename instead of editing in
  place. Ship the new version with an eval delta in
  the same PR.
- `evals/golden_v1.jsonl` — golden eval set. Append
  new rows; never edit or remove existing rows. New
  failure cases promoted from production traces are
  added by the weekly trace-review process, not ad hoc.
- `infra/docker/Dockerfile.space` — HF Space-tuned
  image. Changes here can break the deployed backend;
  require a stated reason and a smoke test plan.
- Generated migration files under
  `apps/api/migrations/` — never edited after merge.
  Schema changes require a new migration.
- Lockfiles (`uv.lock`, `pnpm-lock.yaml`) — modified
  only by their respective tooling, never by hand.

## LLM and Provider Discipline

- All provider calls go through `core/llm_router.py`.
  No node, no router, no helper imports a provider SDK
  directly.
- Do not add a new provider without an ADR in
  `docs/adr/`.
- Prompt edits are version bumps. Never edit
  `answer.v3.md` in place; create `answer.v4.md`,
  update the registry, ship with an eval delta showing
  faithfulness, citation accuracy, and latency.

## Eval Discipline

The eval suite is a hard gate, not a guideline:

- Every PR runs Promptfoo 20-row smoke (≤ 90 sec).
- Pre-merge to `main` runs full Ragas on the 50-row
  golden set.
- Faithfulness regression > 5% blocks the merge.
- Citation accuracy regression > 3% blocks the merge.
- Latency p95 regression > 30% blocks the merge.

Full thresholds and metrics are in `context/spec.md` §7.2 and
§7.4. If a unit changes anything in the RAG pipeline
(chunker, embedder, reranker, prompt, generation
model), it must include eval results in the PR
description.

## Security Discipline

The OWASP LLM Top 10 mitigations in `context/spec.md` §8 are
non-negotiable. In particular:

- Cross-tenant isolation: every query for user-owned
  data filters by `user_id` at the SQL layer. CI runs
  a two-user isolation test that must pass.
- Retrieved chunks are wrapped in
  `<context>...</context>` before reaching the LLM.
- Output is sanitized via `react-markdown` +
  `rehype-sanitize` and scanned for known
  system-prompt-leakage strings.
- LLM agent in v0.1 has only `retrieve` and `rerank`
  tools — read-only. No write tools without an ADR.
- All API keys live server-side. The only client env
  vars are Clerk publishable + Sentry DSN
  (`NEXT_PUBLIC_*`).

## Keeping Docs in Sync

Update the relevant context file whenever
implementation changes:

- System architecture, boundaries, or invariants →
  `architecture.md` and `context/spec.md` §5
- Storage model or data schema → `architecture.md`,
  `context/spec.md` §5.3, plus a new ADR if the decision
  reverses a previous one
- Code conventions → `code-standards.md`
- Feature scope → `project-overview.md` and
  `context/spec.md` §1, §2, §3
- Design tokens or component patterns → `ui-context.md`
  and `context/design.md`
- Phase progress, decisions, open questions →
  `progress-tracker.md` (after every meaningful change)

## Before Moving to the Next Unit

1. The current unit works end-to-end within its
   defined scope.
2. No invariant in `architecture.md` was violated.
3. The unit-specific verification checklist in its
   spec file is satisfied.
4. `progress-tracker.md` reflects the completed work,
   any decisions made, and any new open questions.
5. Lint and type checks pass: `ruff`, `mypy --strict`,
   `eslint`, `tsc --noEmit`.
6. `pnpm build` (web) and `uv run pytest` (api) both
   pass locally.
7. If RAG behavior changed, eval results are in the PR
   description and gates are green.
8. If UI changed, the design review checklist in
   `context/design.md` §14 is satisfied.
