# Progress Tracker

Update this file after every meaningful implementation
change.

## Current Phase

- Phase 1 — Validation (offline, in flight),
  Phase 2 — Architecture & ADRs (deliverables drafted;
  peer review outstanding), **and Phase 3 — Eval
  scaffold (complete; first run prints scores end-to-end
  on the stub generator)** per `context/spec.md` §11.
  Phase 3 was started in parallel with Phase 1
  validation by explicit user decision on 2026-05-07;
  the eval scaffold is offline groundwork that does not
  depend on the validation outcome.

## Current Goal

- **Phase 1 (parallel, offline)**: stand up a Carrd
  landing page + waitlist; complete 8 user calls with
  target-segment CAs / CSs / lawyers. Gate to Phase 3:
  ≥ 30 waitlist emails OR ≥ 3 founding-user letters
  of intent.
- **Phase 2 (drafted, awaiting peer review)**:
  `docs/architecture.md` and ADRs 0001–0005 are
  written. Done condition per `context/spec.md` §11
  requires "spec reviewed by self + 1 peer" — peer
  review is the only outstanding item before Phase 3
  begins.

## Completed

- `context/spec.md` v0.1 draft (engineering spec: problem,
  non-goals, user stories, contracts, architecture,
  stack, eval plan, threat model, pricing, folder
  structure, phased plan, risks, ADRs, definition of
  done) — 2026-05-06
- `context/design.md` v0.1 (locked for v0.1 build: design
  philosophy, theme architecture, color system, type
  system, layout, iconography, component patterns,
  motion, streaming UX, accessibility) — 2026-05-06
- Six-file context system seeded:
  `project-overview.md`, `architecture.md`,
  `code-standards.md`, `ai-workflow-rules.md`,
  `ui-context.md`, this file. Root `CLAUDE.md` entry
  point in place. — 2026-05-07
- `context/spec.md` and `context/design.md` relocated
  into `context/`; all cross-references in the six
  context files and `CLAUDE.md` updated to the
  `context/` paths. — 2026-05-07
- **Phase 2 deliverables drafted** — 2026-05-07:
  - `docs/architecture.md` — engineering view of the
    system (component map, request lifecycles,
    storage topology, deployment, security, cost
    model, local dev) distilled from
    `context/spec.md` §5–§8.
  - `docs/adr/0001-pgvector-over-pinecone.md`
  - `docs/adr/0002-langgraph-over-crewai.md`
  - `docs/adr/0003-hf-spaces-over-render.md`
  - `docs/adr/0004-gemini-flash-primary-llm.md`
  - `docs/adr/0005-inline-citation-markers.md`
  - Threat model retained in `context/spec.md` §8 and
    cross-referenced from `docs/architecture.md` §5
    and ADR-0001/0005.
- **Phase 3 — Eval scaffold complete** — 2026-05-07:
  - `evals/golden_v1.jsonl` — 50 rows (15 single-fact +
    10 multi-hop + 10 OOC-rejection + 10 citation +
    5 Hindi/English bilingual). Synthetic placeholder
    docs marked `TODO_DOC_*`; real PDFs swap in during
    Phase 4. 20 rows flagged `smoke=true` (4 per
    category) for the PR smoke set.
  - `evals/loader.py`, `evals/thresholds.py`,
    `evals/metrics.py`, `evals/stub_generator.py` —
    shared modules. Thresholds mirror `context/spec.md`
    §7.2 (v0.1 launch + v0.2 paid). Custom metrics:
    page-exact citation accuracy, "not found"
    precision.
  - `evals/ragas_runner.py` — Ragas faithfulness /
    answer relevancy / context precision & recall via
    LiteLLM-wrapped LangChain judge (gated on
    `RAGAS_JUDGE_MODEL` env var). Custom metrics
    always run. Modes: default print, `--smoke`,
    `--json`, `--strict` (non-zero exit on gate
    failure). First run on stub generator prints all
    scores end-to-end at PASS.
  - `evals/deepeval_suite.py` — 21 hard-rule pytest
    assertions on the adversarial rows (10 OOC-
    rejection sentinel + 10 citation page-exact + 1
    prompt-injection no-leak), plus optional GEval-
    style faithfulness when `DEEPEVAL_JUDGE_MODEL` is
    configured.
  - `evals/promptfoo.yaml` + `evals/promptfoo_provider.py`
    + `evals/build_promptfoo_tests.py` +
    `evals/promptfoo_smoke_tests.jsonl` — 20-row PR
    smoke. Per-row 4.5s timeout = 90s ceiling per
    spec §7.3. Smoke cases generated from the golden
    set (single source of truth); CI verifies no drift.
  - `.github/workflows/evals.yml` — three jobs:
    `deepeval-unit` (every PR), `promptfoo-smoke`
    (every PR, ≤ 5 min job timeout), `ragas-full`
    (push to main + workflow_dispatch). Path filters
    keep eval CI off PRs that don't touch RAG code.
  - **Spec correction**: workflow location moved from
    `infra/github/workflows/` to `.github/workflows/`
    in `context/spec.md` §10 and
    `context/architecture.md`. GitHub Actions only
    triggers from `.github/workflows/`.
  - **Phase 3 done-when criterion satisfied**:
    `python -m evals.ragas_runner` prints scores
    end-to-end on the stub generator (50 rows, custom
    metrics PASS at 1.000); `pytest evals/deepeval_suite.py`
    is 21 passed / 10 skipped (judge unset).

## In Progress

- Phase 1 validation work (offline: outreach, landing
  page on Carrd, 8 user calls).
- Phase 2 peer review of `docs/architecture.md` and
  ADRs (single outstanding item before Phase 4 starts).

## Next Up

- **Phase 4 — RAG backbone (3 days)**: ingestion
  pipeline (PDF → chunks → embeddings → pgvector),
  retrieval node, and a CLI that answers a question
  with citations against one seed doc. When Phase 4
  generation lands, swap `evals/stub_generator.py` for
  the real pipeline; the runners and CI workflow do
  not need to change. First task: replace the synthetic
  `TODO_DOC_*` paths in `evals/golden_v1.jsonl` with
  real public PDFs (per `context/spec.md` §7.1).
- Plumb `RAGAS_JUDGE_MODEL` (and `GEMINI_API_KEY` /
  `GROQ_API_KEY`) into GitHub Actions secrets before
  the first push to `main` so the `ragas-full` job
  produces non-skipped LLM-judge scores.
- Phase 4 should also commit a `evals/baseline.json`
  so the regression deltas in `context/spec.md` §7.4
  (faithfulness > 5%, citation accuracy > 3%, latency
  p95 > 30%) gate against a real baseline rather than
  the absolute v0.1 launch numbers.

## Open Questions

Carried from `context/spec.md` §13 — must be resolved before
Phase 4:

1. **Hindi support** — do real users actually want it,
   or do they read regulatory PDFs in English only?
   Hypothesis: English-only for v0.1; defer Hindi to
   v0.2. Resolve via user interviews in Phase 1.
2. **Embedding model choice** —
   `bge-base-en-v1.5` (768-d) vs `bge-m3` (1024-d,
   multilingual). Resolve via ablation on the golden
   set in Phase 3.
3. **Cohere Rerank free-tier RPM cap** — confirm before
   architecture lock-in. Resolve with a 100-call burst
   test; fall back to local `bge-reranker-v2-m3` if
   rate-limited.
4. **Sync vs async ingestion** — sync for ≤ 50-page
   PDFs (typical case ≤ 30 sec) vs always async
   (Inngest). Hypothesis: hybrid threshold. Resolve by
   measuring p95 ingestion on 20 sample PDFs in
   Phase 4.
5. **Citation format** — inline `[doc:X, page:Y]`
   parsed post-stream vs structured tool-call output.
   Hypothesis: inline is simpler and Vercel AI SDK
   renders it natively. A/B test in Phase 5; pick
   higher citation eval score.
6. **GraphRAG** — answered in `context/spec.md` §13 Q6: no.
   Vanilla RAG + reranker + contextual retrieval
   should hit 0.85 faithfulness. Revisit only if the
   eval ceiling is < 0.85 after tuning.

Carried from `context/design.md` §15:

7. **Citation pill format** — `[p. 23]` (page number,
   matches viewer scroll target) vs `[¶ 23]`
   (paragraph marker, more academic). Default to
   `[p. 23]` for v0.1; A/B in Phase 9.
8. **Right-pane collapse behavior** — expand center to
   fill vs hold layout with 48px rail. Hypothesis:
   hold the rail; revisit if users complain.

## Architecture Decisions

ADRs are in `docs/adr/` (drafted in Phase 2). Locked
decisions for v0.1:

- **ADR-0001**: pgvector on Supabase over Pinecone.
  Colocation with relational data wins at our scale;
  re-evaluate if vectors > 10M.
- **ADR-0002**: LangGraph over CrewAI. State-machine
  semantics + checkpointing + existing skill; CrewAI's
  role abstraction adds noise for a 5-node pipeline.
- **ADR-0003**: HF Spaces (Docker) over Render Free.
  Render free sleeps after 15 min idle (50 sec cold
  start kills streaming UX); HF Space sleeps after
  48 h and starts in 10–30 sec. Cron pings every 25
  min keep it warm.
- **ADR-0004**: Gemini 2.5 Flash as primary over Groq
  Llama 3.3 70B. 1M context lets us pass entire small
  PDFs without aggressive chunking; Groq is the
  speed-failover.
- **ADR-0005**: Inline citation markers
  `[doc:X, page:Y]` over structured tool calls.
  Simpler streaming, easier to evaluate; revisit if
  citation accuracy < 0.90.

Design decisions locked for v0.1 (per `context/design.md`):

- Both light and dark modes; light is the default;
  PDF pages always render on a near-white canvas.
- Primary accent `#2C5282` light / `#5B8BC4` dark —
  custom muted slate-blue to match Indian regulatory
  visual language.
- Geist + Geist Mono via `next/font/google`. Noto Sans
  Devanagari deferred to v0.2.
- 14px body, type scale ratio 1.200, weights capped
  at 600 inside the app.
- Border radius scale: 4, 6, 8, 12 — nothing else.
- Lucide React only; `stroke-width: 1.75`; `Sparkles`
  and `Bot/Cpu` for assistant avatar are forbidden.
- Three-pane shell (280px / flex-1 / minmax(420,560)),
  desktop-first, mobile-tabbed below 768px.

## Session Notes

- The canonical sources of truth for this project are
  `context/spec.md` (engineering) and `context/design.md` (visual).
  Context files are the agent-facing summaries; when
  in doubt, the canonical doc wins. Update both in the
  same PR if a change crosses both.
- Phase 1 work happens outside the codebase
  (outreach, landing page on Carrd, user calls). No
  code commits expected during Phase 1 except this
  context system and any waitlist plumbing.
- Eval suite is built before RAG code (Phase 3 before
  Phase 4) — this is deliberate; do not invert. Phase 3
  shipped on a stub generator so the runners and CI are
  exercised end-to-end before any real generation
  exists. Phase 4 swaps the stub for the real graph;
  no runner-side changes required.
- All free-tier limits and rate caps assumed are
  documented in `context/spec.md` §6 and §12. If a provider
  tightens its free tier mid-build, swap providers via
  LiteLLM router (single line change) rather than
  redesigning.
