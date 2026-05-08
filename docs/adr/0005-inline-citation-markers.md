# ADR-0005: Use inline citation markers in the model output, not structured tool-call citations

- **Status**: Accepted
- **Date**: 2026-05-07
- **Deciders**: Biswajit
- **Supersedes**: —
- **Superseded by**: —

## Context

Every factual claim in a DocuMentor answer must be
traceable to a retrieved chunk with a page-precise
citation. There are two reasonable shapes for getting
citations out of the LLM:

- **Inline markers** — instruct the model to end every
  factual sentence with `[doc:{doc_id}, page:{page}]`.
  Stream the answer as plain markdown; parse the
  markers post-stream into a separate `citations[]`
  payload that the UI renders as pills.
- **Structured tool-call output** — define a `cite`
  tool the model "calls" to attach citations to
  spans, returning a structured JSON shape that the
  client renders without parsing prose.

Both shapes are workable. The decision pivots on
streaming UX, evaluability, and complexity.

## Decision

Use **inline citation markers** of the form
`[doc:{doc_id}, page:{page}]` in the model's prose
output. Parse them in `cite_extract` after the stream
completes; attach the resulting citation objects to
the final SSE event. The UI renders them as pills
that materialize together with a 120 ms fade-in once
streaming finishes.

## Rationale

1. **Streaming is simpler.** Inline markers ride along
   in the token stream as plain text. The user sees
   the answer materialize naturally; pills appear at
   the end as a "checked and verified" beat (per
   `context/design.md` §9).
2. **Tool-calling fragments the stream.** Structured
   tool calls force the client to assemble the answer
   from interleaved tool outputs and prose tokens.
   This is doable but introduces reflow during stream
   and costs us the 1.5 sec first-token-paint window
   in the worst case.
3. **Parser is small and testable.** The marker grammar
   is a regex; `cite_extract` is ~30 lines and has
   golden-set tests. A structured-output mode would
   depend on each provider's tool-call dialect and
   need per-provider adapters.
4. **Evaluable.** Citation accuracy on the golden set
   is computed by parsing the same markers the
   production code parses. One implementation, one
   place to test.
5. **Vercel AI SDK renders inline markers natively.**
   AI Elements has a custom-marker pattern that fits
   our shape with minimal glue.
6. **The model is good at the task.** Both Gemini 2.5
   Flash and Llama 3.3 70B follow the marker
   instruction reliably with the system prompt in
   `apps/api/src/prompts/answer.v3.md`. Rare
   marker-format errors are caught by `cite_extract`
   and logged as failure cases for the eval set.

## Consequences

### Positive
- Single-stream UX with no mid-stream reflow.
- Simple, version-controlled prompt + parser.
- Provider-agnostic: works with any LLM that follows
  format instructions.
- Easy to evaluate against the golden set.

### Negative
- Relies on the model following format instructions —
  rare slips happen and need a retry strategy.
- Markers are visible in the raw model output; the UI
  must strip them when rendering, and the eval code
  must use the same parser.
- Long answers with many citations can carry meaningful
  marker overhead in the token budget (small in
  practice, ~5 tokens per citation).

### Re-evaluation triggers
- Citation accuracy on the production trace LLM-as-
  judge falls below **0.90** for two consecutive weeks.
- A provider releases a structured-citation primitive
  with measurable quality gain on the golden set.
- We add a feature where citations need to attach to
  arbitrary spans rather than full sentences (e.g.,
  highlighting a single phrase) — markers may not
  carry enough positional information.

## Alternatives Considered

- **Structured tool-call citations** — covered above.
  Rejected: stream complexity and per-provider tool-
  call dialect handling.
- **Post-hoc citation generation by a second LLM call**
  — rejected: adds latency, adds cost, and divorces
  the citation from the generation reasoning.
- **Span-level citations using model logprobs** —
  rejected: not portable across providers; not all
  free-tier providers expose logprobs.

## Links

- `context/spec.md` §5.5 (prompt structure with marker
  format rule)
- `context/spec.md` §13 Q5 (open question A/B-tested in
  Phase 5; default decision recorded here)
- `context/design.md` §7.1 (citation pill component
  pattern)
- `context/design.md` §9 (streaming UX rules including
  pill timing)
- `docs/architecture.md` §2.1 (chat lifecycle including
  `cite_extract` node)
