# ADR-0006: Page-bound chunking for the RAG ingestion pipeline

- **Status**: Accepted
- **Date**: 2026-05-09
- **Deciders**: Biswajit
- **Supersedes**: —
- **Superseded by**: —
- **Related**: ADR-0001 (pgvector on Supabase), ADR-0005 (inline citation markers)

---

## Context

DocuMentor's first product principle is **"Cited or silent."** Every factual claim in an answer must end with `[doc:X, page:Y]` and the click-to-highlight flow in `pdf-viewer-citations` scrolls to *exactly* that page. The accuracy of `page:Y` is determined entirely by what the chunker writes into `chunks.page`. If a chunk spans two pages, the citation either (a) attributes the claim to one of the two pages — guaranteeing a wrong citation half the time the model cites that chunk, or (b) requires per-claim re-attribution at generation time, which puts a non-deterministic hop between retrieval and citation that we cannot eval cheaply.

The orthodox text-chunking strategy in RAG is **token-bound**: split the document into overlapping windows of N tokens (we use N=1000, overlap=150 per `context/spec.md` §5.4), regardless of source-page boundaries. This maximizes recall per chunk (full token budget always used) and is what every public LangChain/LlamaIndex example does.

The forces:

- **Citation correctness must be page-exact** (Product Principle 1, ADR-0005). A wrong page in a court filing or tax response is the failure mode that ends the product (per `product.md` §"What could go wrong" row 1).
- **Recall is the second-biggest quality lever** after the reranker. Page-bound chunks are smaller on average (a regulatory page is typically 400–700 tokens), so the per-chunk context budget is under-used.
- **Operational simplicity.** A page-bound chunk has unambiguous metadata: one `page` integer, one source span. A token-bound chunk needs a `(page_start, page_end, char_offsets)` tuple to carry its provenance, and the citation generator must pick which page to cite per claim.
- **The decision is hard to reverse.** Once chunks are written and embedded, switching strategies requires re-ingesting every PDF in the corpus (5M chunks at v0.2 scale). Schema and embedding cost are sunk.
- **The contextual retrieval prefix** (Anthropic technique) lifts recall ~30% on chunks of any size and is a stronger lever than the within-chunk token budget. Smaller page-bound chunks + contextual prefix is plausibly *higher* recall than bigger token-bound chunks without prefix.

## Decision

We will chunk **strictly within page boundaries**. Every row in `chunks` carries a single `page` integer. A chunk SHALL NOT span more than one source page. When a 1000-token recursive split would cross a page boundary, the splitter SHALL terminate the chunk at the page boundary even if the resulting chunk is shorter than the target token budget. The 150-token overlap applies *within* a page only — overlap never bridges pages.

The contextual retrieval prefix (per `tech.md` Decision Log #9 and `requirements.md` R6) compensates for the loss of cross-page context. The 0.65 reranker confidence gate compensates for the loss of recall on context-dependent questions.

## Considered Options

| Option | Summary | Why not chosen |
|--------|---------|----------------|
| **Token-bound chunking (1000/150 across pages)** | Standard recursive splitter; chunks may span pages. | Citation provenance becomes a `(page_start, page_end, char_offsets)` tuple. The LLM must pick a page per claim at generation time — adds a non-deterministic hop between retrieval and citation. Page-exact eval requires per-claim re-attribution, which we cannot cheaply measure on the 50-row golden set. |
| **Hybrid: token-bound primary + page-bound secondary index** | Two chunk rows per "logical chunk": one token-bound for embedding, one page-bound for citation lookup. | Doubles `chunks` table size (10M rows at v0.2) and complicates the cross-tenant isolation surface (now two query paths instead of one). Operational cost outweighs the recall gain. |
| **Page-as-chunk (one chunk per page, no token splitting)** | Coarser; each page is a single chunk regardless of size. | Loses token-budget shaping; long pages produce chunks above the embedding model's 512-token effective context (BERT-style). Recall regresses at the long-page end. |
| **Chosen: Page-bound chunking with token-budget within page** | Recursive splitter with hard page boundary; chunks fit `≤ 1000 tokens` AND `single page`. | Combines page-exact citations with token-shaped chunks. Recall ceiling is mitigated by the contextual prefix and reranker. |

## Rationale

- **Citation correctness is the existential product invariant.** ADR-0005 commits to inline `[doc:X, page:Y]` markers; that contract is only honored if `chunks.page` is unambiguous. Page-bound chunking is the cheapest schema-level guarantee.
- **The recall delta is recoverable.** The contextual retrieval prefix (R6 in `document-ingestion/requirements.md`) is documented to lift recall ~30% on the Anthropic golden set. This more than compensates for the ~5–15% recall loss expected from sub-1000-token chunks at page boundaries (estimated from `evals/golden_v1.jsonl` distribution).
- **Operational simplicity at scale.** At v0.2 1,000-user scale the `chunks` table is ~5M rows. A single `page int` column is 4 bytes per row vs. ~12 bytes for `(page_start, page_end, offsets)`. ~40 MB at v0.2 — small but free.
- **Eval observability is preserved.** The 50-row golden set has page-exact `expected_citations`; faithfulness and citation-accuracy can be measured directly without the per-claim re-attribution layer that token-bound chunking would force.
- **Reversibility plan if recall plateaus**: re-ingest is documented in the runbook (3-day backfill at v0.1; weeks at v0.2). The decision is reversible, but expensive — hence ADR.

## Consequences

### Positive

- Page-exact citation is a schema-level guarantee, not a generation-time post-process.
- Single-column provenance (`chunks.page int`) keeps the `chunks` table narrow.
- Cross-tenant isolation invariant is unchanged — `WHERE user_id = $1 AND document_id = $2` is the same query regardless of chunking strategy.
- The `pdf-viewer-citations` highlight contract is trivially correct: scroll to `page`, highlight the span derived from `content`.

### Negative

- Sub-1000-token chunks at page boundaries — short pages produce small chunks. Per-chunk recall is below the theoretical maximum.
- Slightly more chunks per document on average (~10–15% more) → slightly higher embedding cost at ingestion (free at v0.1 — embeddings are local; ~10% extra Cohere rerank cost at v0.2 paid tier).
- Contextual prefix carries more weight in the recall budget. If contextual-prefix LLM calls fail (R6.4), the recall floor drops. Mitigation: graceful degradation already specified.

### Risks and Mitigations

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| Recall on the 50-row golden set falls below 0.75 (below v0.1 launch gate from `context/spec.md` §7.2) | Medium | Eval scaffold exists before ingestion (Phase 3 done first per spec.md §11). If first eval run fails, two levers are open before reverting this ADR: (a) tune contextual prefix prompt v1 → v2, (b) try `bge-m3` (1024-d) embeddings — see open question §13 Q2 in spec.md. |
| Long pages (700+ tokens) clip embedding context | Low | bge-base-en-v1.5 effective context is 512 tokens; chunker config caps at 1000 tokens but most regulatory pages are ≤ 600. Long-page case is rare and mitigated by the 150-token overlap. |
| Re-chunking required for v0.2 if this ADR is reversed | Medium | Re-ingestion path is already operationally documented (delete chunks, mark `documents.status='ingesting'`, re-run ingest). Cost: ~3 days at v0.1, ~weeks at v0.2 — but the contract on `chunks.embedding` (768-d, vector_cosine_ops) is stable, so re-chunking does not require a schema migration. |

## Implementation Notes

- The chunker (`apps/api/src/rag/chunker.py`) iterates pages and applies the recursive splitter (separators `["\n\n", "\n", ". ", " "]`) per page. Each chunk carries `page = parsed_page.page` (single integer, never a range).
- The token counter SHALL be the **embedding model's tokenizer** (BERT WordPiece for `bge-base-en-v1.5`), not GPT's `tiktoken`. This satisfies R5.6 (chunking-input limits consistent with embedding-input limits) and prevents the case where the chunker thinks a chunk is 950 tokens but the embedder truncates it at 512 BPE tokens.
- The 150-token overlap is **intra-page only**. Chunk N+1 may overlap chunk N if both come from the same page; never if they come from different pages.
- The `chunks.contextual` column stores the LLM-generated 1–2 sentence prefix; the embedded text is `coalesce(contextual || E'\n', '') || content`. This keeps the prefix separable for analytics and for the v0.2 "compact" mode (drop prefix to halve storage if pgvector saturates) per `context/spec.md` §11 phase risks.

## Review Date

Review at v0.1 → v0.2 transition (4 weeks post-launch, target 2026-06-06). Trigger an earlier review if any of the following:
- Faithfulness on the 50-row golden set falls below 0.80 after prompt + rerank tuning is exhausted.
- Citation accuracy regresses below 0.85 (the launch gate in `evals/thresholds.py`).
- pgvector saturates above 75% of Supabase Pro's 8 GB and the per-chunk overhead from page-bound chunking is identified as a load-bearing factor.
- Production traces show > 5% of "I couldn't find this" rejections trace to context-fragmentation at page boundaries (would indicate the contextual prefix is not sufficiently compensating).

If any trigger fires, the comparison candidate is **token-bound chunking with provenance tuple** (Option A above), evaluated on the 50-row golden set with the same prompts and reranker.

---

*Place this file in `docs/adr/`. Linked from `.claude/specs/document-ingestion/design.md`.*
