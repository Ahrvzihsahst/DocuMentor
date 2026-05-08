# ADR-0004: Use Gemini 2.5 Flash as the primary generation LLM, with Groq and Cerebras failover

- **Status**: Accepted
- **Date**: 2026-05-07
- **Deciders**: Biswajit
- **Supersedes**: —
- **Superseded by**: —

## Context

Generation is the most cost- and quality-sensitive call
in the pipeline. v0.1 is built on free tiers, so the
choice is constrained by free-tier capacity and quality
on Indian regulatory English. Three providers are
available and have meaningfully different shapes:

- **Gemini 2.5 Flash (Google AI Studio free)** —
  ~1K RPD, 1M context window, fast streaming, strong
  on long-context retrieval-augmented prompts.
- **Groq `llama-3.3-70b-versatile`** — sub-second TTFT,
  smaller context window, free tier with daily and
  per-minute caps.
- **Cerebras `gpt-oss-120b`** — 1M tokens/day on the
  free tier, optimized for batch and ingestion-time
  enrichment work, slower on streaming UX than Groq.

DocuMentor needs both **interactive generation** (chat,
must stream fast) and **batch enrichment** (contextual
retrieval prefix during ingestion, latency-tolerant).

## Decision

- **Primary chat LLM**: Gemini 2.5 Flash via LiteLLM.
- **Failover order on 429 / 5xx**: Gemini → Groq Llama
  3.3 70B → Cerebras `gpt-oss-120b`.
- **Batch (ingestion) LLM**: Cerebras `gpt-oss-120b`
  for contextual prefix generation at ingestion time.

All calls go through `apps/api/src/core/llm_router.py`
(LiteLLM); no node imports a provider SDK directly.

## Rationale

1. **1M context unlocks "small PDF, no aggressive
   chunking" mode.** For documents under ~30 pages,
   Gemini 2.5 Flash can take the entire document plus
   the question without any retrieval — a quality
   ceiling we can lean on when chunk recall is
   borderline. Groq's smaller context window forecloses
   this.
2. **Gemini's free RPD covers projected v0.1 load.**
   5 users × 30 questions/day = 150 RPD, well under
   ~1K RPD.
3. **Groq is the speed-failover, not the daily driver.**
   Sub-second TTFT is excellent, but the smaller
   context window and stricter daily cap make it a
   second-line choice for a long-context RAG product.
4. **Cerebras is for batch.** 1M tokens/day is the
   biggest free-tier envelope we have; perfect for
   ingestion-time enrichment that doesn't have a
   1.5-sec UX budget.
5. **Failover is transparent via LiteLLM.** The router
   handles 429/5xx and picks the next provider in the
   chain. This is the only interface code that ever
   changes when a provider tightens its free tier.
6. **Quality bar is enforced by evals, not by
   provider.** Faithfulness, citation accuracy, and
   "not found" precision gates run on the golden set
   regardless of which provider answered. If a swap
   regresses any gate by more than its threshold, the
   PR is blocked.

## Consequences

### Positive
- $0 cost at v0.1 scale with comfortable headroom.
- Long-context fallback path that competing free tiers
  don't offer.
- Provider swaps are one-line edits in
  `core/llm_router.py`.

### Negative
- Three free-tier accounts to manage (Google AI Studio,
  Groq, Cerebras) — three sets of credentials, three
  rate-limit dashboards.
- Gemini's free tier policy has historically tightened
  with little notice; risk register §12 in
  `context/spec.md` calls this out.
- Different providers have different tokenizers; cost
  and token-count metering must reconcile per-provider
  numbers.

### Re-evaluation triggers
- Gemini 2.5 Flash free RPD tightens below projected
  daily load — promote Groq to primary, demote Gemini
  to long-context fallback.
- A measurably better small free-tier model appears
  with both speed and long context (uncommon today).
- We start paying for inference in v0.2 — re-evaluate
  the entire chain against paid Gemini, paid Claude,
  and paid GPT-class models with citation accuracy as
  the primary metric.

## Alternatives Considered

- **Groq Llama 3.3 70B as primary, Gemini as fallback**
  — rejected: Groq's smaller context window forecloses
  the "stuff entire small PDF" pattern.
- **Self-hosted local LLM via vLLM on the HF Space** —
  rejected: HF Space CPU Basic cannot serve a
  generation model with usable latency; even quantized
  7B models would blow the streaming budget.
- **Cerebras as primary** — rejected: streaming
  latency is not its strong suit; better used for batch
  enrichment.
- **Anthropic Claude / OpenAI GPT** — rejected at v0.1
  for cost; revisit when paying.

## Links

- `context/spec.md` §6 (stack table)
- `context/spec.md` §12 (provider-tightening risk)
- `docs/architecture.md` §2.1 (chat lifecycle, LiteLLM
  failover)
- `docs/architecture.md` §7 (cost model and Gemini RPD
  headroom)
- LiteLLM docs: https://docs.litellm.ai/
