# Product Overview

## What this thing actually does

DocuMentor is an AI-powered document Q&A SaaS for Indian legal and finance professionals. A user uploads a regulatory PDF — a GST notice, an ITAT/CESTAT judgment, an MCA circular, an RBI master direction, a contract, an audit report — and asks questions in plain English. The product returns answers with **inline citations** (page number + quoted snippet). Click a citation; the right-pane PDF viewer scrolls to that page and highlights the exact span the answer came from.

Three things distinguish it from "ChatGPT but for PDFs":

1. **Cited or silent.** Every factual claim ends with a `[doc:X, page:Y]` marker traceable to a retrieved chunk. When the reranker top score < 0.65, the system replies *"I couldn't find this in the uploaded documents."* — it never guesses. A fabricated citation in a court filing or a tax response would end this product, so anti-hallucination is a hard product constraint.
2. **DPDP-compliant by construction.** Mumbai data residency (Supabase + Cloudflare R2 India edge), consent timestamp logged on signup, one-click "delete all my data" cascading to R2 + pgvector + Langfuse traces within 24 h. We do not retrofit compliance.
3. **Multi-provider LLM failover.** LiteLLM routes Gemini → Groq → Cerebras transparently. The user sees no error unless all three providers are down simultaneously.

The product replaces 30–90 minutes of manual PDF scanning per document with a 5-second cited answer.

## Who uses it and what they need

**Primary users**: solo-practitioner and small-firm chartered accountants (CAs), company secretaries (CSs), and lawyers in India (1–10 person firms) who deal with regulatory PDFs daily.

| User segment | Volume of regulatory PDFs handled | What they need |
|---|---|---|
| Solo CA running a tax practice | 5–20 GST notices / ITAT orders per week | Fast extraction of demand amount, due date, applicable section, prior-period references |
| Company secretary at a 5-person firm | 10–30 MCA circulars + board-meeting docs per week | Cross-document search ("which of my filings reference section 185?"), audit-trail of what was looked at |
| Litigation lawyer with 100+ contracts | 80+ MSAs and contracts in archive | Aggregated cross-doc queries ("which MSAs auto-renew > 12 months?"), per-doc citations for filings |

What every segment needs:
- **Trustworthy citations** they can paste into a filing or client memo without re-verifying every word.
- **Confidentiality** — pasting a client's PDF into ChatGPT breaches DPDP, ICAI, and BCI norms; this is a hard blocker, not a preference.
- **Speed** — they bill by the hour; a 5-second answer that would have taken 45 minutes is the value proposition.
- **Visual restraint** — the audience reads consumer-AI flash (purple gradients, emoji, "thinking sparkles") as amateur. The UI sits closer to Stripe Dashboard than to consumer products.
- **Quota visibility** — they will not tolerate surprise charges or silent failure. The sidebar widget shows docs and questions remaining; soft warning at 80%, hard stop at 100%.

The product is built for **1,000 active users** at full v0.2 scale (with v0.1 being a 5-user validation phase before scaling). See "Capacity & scale targets" below.

## Core user flows (start to finish)

### Flow 1 — First-time user, first document, first answer (the "< 3 minute" flow)

1. User signs up via Google (Clerk OAuth) in ≤ 2 clicks → DPDP consent timestamp recorded.
2. User lands on the empty-state document list, drags a 50-page GST notice into the dropzone.
3. Client-side: pdf.js detects a text layer (rejects scans up-front with a v0.2 OCR roadmap message); SHA-256 computed.
4. PDF streams to Cloudflare R2; `documents` row created with `status='ingesting'`.
5. Backend ingestion (≤ 30 sec for 50 pages, sync; async via Inngest for > 50 pages):
   PDF → page-aware chunks (1000 tokens, 150 overlap) → contextual prefix (Anthropic technique, Gemini 2.5 Flash) → embeddings (`bge-base-en-v1.5`, in-container) → pgvector with HNSW index, scoped to `(user_id, document_id)`.
6. Document status flips to `ready`; user opens chat for that document.
7. User asks: *"What's the demand amount and due date?"*
8. LangGraph pipeline runs: embed query → pgvector retrieve top-20 (user-scoped) → Cohere rerank-v3.5 top-4 → confidence gate (top score ≥ 0.65?) → generate via LiteLLM (Gemini Flash, with Groq/Cerebras failover).
9. Answer streams via SSE; first token visible by 1.5 s; citation pills materialize after the stream completes (reads as "checked and verified").
10. User clicks a citation pill; right-pane PDF viewer scrolls to page 23 and highlights the source span in `--color-citation-highlight`.

End-to-end: < 3 minutes from signup to first cited answer. p50 chat latency ≤ 5 s, p95 ≤ 12 s.

### Flow 2 — Returning user, cross-document search

1. User has 80 contracts uploaded over months; opens chat with scope set to `all_docs`.
2. Asks: *"Which of my MSAs have an auto-renewal clause longer than 12 months?"*
3. Pipeline retrieves across all user-scoped chunks; reranks; generates an aggregated answer with one citation per matching document.
4. Result: a numbered list with per-doc citations; clicking each opens the deep link to that page in the viewer.
5. Optional filters: date range, document tag, custom title.

### Flow 3 — User stays under quota

1. Sidebar quota widget (`47/100 questions · 3/5 docs`) is always visible.
2. At 80% usage, banner appears with upgrade CTA.
3. At 100%, the next request is rejected before any LLM call (quota check via `Depends`); upgrade modal shown.
4. Never silent failure, never surprise charges.

### Flow 4 — User exercises right-to-erasure (DPDP)

1. Settings → Data → "Delete all my documents" → typed confirmation.
2. One transaction cascades: R2 objects purged (per-user prefix listing → batch delete), `documents` and `chunks` rows dropped (ON DELETE CASCADE), Langfuse traces purged via API.
3. Audit log retained 90 days for compliance, then purged.
4. User receives email confirmation of completion.

## Key Features

1. **Cited PDF Q&A** — streaming answers with inline citation pills (`[doc:X, page:Y]`); click jumps PDF viewer to highlighted page span.
2. **Cross-document search** — single doc, all docs, or tagged subset; aggregated answers with per-document citations.
3. **Anti-hallucination guardrail** — confidence gate replies *"I couldn't find this in the uploaded documents."* when reranker top score < 0.65; "Reasons I'm uncertain" footer on borderline faithfulness.
4. **Multi-provider LLM failover** — LiteLLM routes Gemini → Groq → Cerebras transparently.
5. **DPDP-aligned data lifecycle** — Mumbai residency, consent capture, one-click deletion cascading to R2 + pgvector + Langfuse within 24 h.
6. **Quota visibility** — sidebar widget, soft warning at 80%, hard stop at 100%.
7. **Document and conversation management** — per-user document list with title, page count, status, tags; conversation history (≤ 20 turns, FIFO truncation).

## Business Objectives

- v0.1 — validate product-market fit with 5 invited users on $0 infrastructure.
- v0.2 — scale to **1,000 active users** on paid plans (₹999 Starter / ₹2,499 Pro / ₹6,999 Team) via Dodo Payments. Schema and metering are already payment-ready.
- Build a defensible compliance posture (DPDP, India residency, audit logs) that consumer LLM tools cannot match.
- Hold ARR-positive unit economics from the first paid tier — every plan must cover its LLM, infra, and reranker spend with margin.

## Success Metrics

### v0.1 pre-launch gates (must all pass)
- **Time-to-value**: first cited answer in < 3 min end-to-end.
- **Latency**: p50 ≤ 5 s, p95 ≤ 12 s, first token ≤ 1.5 s.
- **Quality**: faithfulness ≥ 0.80, citation accuracy ≥ 0.85, "not found" precision ≥ 0.90 on the 50-row golden set.
- **Compliance**: DPDP delete-my-data endpoint live; cross-tenant isolation integration test passing.
- **Cost**: $0 infra spend.

### v0.2 launch readiness (1,000-user capacity)
- Sustained throughput of ≥ 5 concurrent SSE chat streams without latency regression.
- p95 chat latency ≤ 12 s under 50 concurrent users.
- Cost per active user ≤ ₹40/mo at 100 questions/user/mo (LLM + reranker + infra).
- Cross-tenant isolation integration test extended to 100-user fan-out.
- DPDP delete-my-data SLA: deletion verified < 24 h on 100 sampled cases.

### v0.1 → v0.2 transition (4 weeks post-launch)
- WADQ/U (weekly active documents queried per user) ≥ 10 for ≥ 3 of 5 invited users.
- Sean Ellis test: ≥ 2 of 5 users would be "very disappointed" without DocuMentor.
- Production faithfulness ≥ 0.82 (Langfuse LLM-as-judge nightly average).

## Capacity & scale targets

The architecture must comfortably support **1,000 active users** on the paid tier. Concrete capacity numbers anchor every infrastructure choice:

| Dimension | v0.1 (5 users) | v0.2 (1,000 users) | Implication |
|---|---|---|---|
| Concurrent SSE chat streams | 1–2 | 50 (peak) | FastAPI must support ≥ 50 long-lived SSE connections; HF Space CPU Basic survives this with async I/O |
| Documents stored | < 100 | ~50,000 (avg 50/user × 1K) | R2 ~50–100 GB → paid tier (still cheap, $0 egress) |
| pgvector chunks | < 10K | ~5M (avg ~5K/user) | Supabase Pro at ₹2K/mo (8 GB) — required before public launch |
| Questions / month | < 1K | ~100K (avg 100/user/mo) | Gemini paid tier or Groq paid as primary; LiteLLM failover unchanged |
| Cohere rerank calls / mo | < 1K | ~100K | Cohere paid tier; local `bge-reranker-v2-m3` fallback deployed |
| Inngest steps / mo | < 5K | ~150K (3 steps/ingest × 50K ingests) | Inngest paid tier ($20/mo) |
| Langfuse events / mo | < 10K | ~500K | Langfuse paid tier |
| Clerk MAU | < 100 | ~1,000 | still inside 10K MAU free tier |

The capacity plan is documented but not built end-to-end in v0.1. The only architecture decisions that **lock in** v0.1 (because reversing them would be expensive) are: pgvector colocation, LangGraph as the agent runtime, LiteLLM as the LLM router, and the SSE streaming contract. Everything else is "scale when revenue justifies."

## Most complex parts technically

The product is small in surface area but has four genuinely hard sub-systems. Designing each well is the difference between a working demo and a 1,000-user SaaS:

1. **Streaming UX with citation rendering.** First token must arrive in ≤ 1.5 s p95 (a design budget that constrains the backend, retrieval, and provider choice). Tokens stream via SSE; the citation pills are parsed *post-stream* from inline `[doc:X, page:Y]` markers and materialize all at once with a 120 ms fade-in. Getting this right involves SSE backpressure, partial-message persistence on stop, and never reflowing the message during streaming. See `context/design.md` §9.
2. **Cross-tenant isolation under shared HNSW index.** Every retrieval query MUST filter by `user_id` at the SQL layer. The LLM is never trusted to enforce isolation. A single missing `WHERE user_id = $1` would leak chunks across tenants. A mandatory CI integration test seeds two users and asserts zero cross-leakage; failure blocks merge.
3. **LLM failover chain (Gemini → Groq → Cerebras).** LiteLLM gives a single client interface, but the failover policy (when to retry, when to escalate, how to attribute cost back to the originating user) lives in `core/llm_router.py`. Failover must be transparent to the user but loud in Langfuse traces — silent provider swaps that change citation accuracy would be invisible regressions.
4. **Anti-hallucination via confidence gate + faithfulness eval.** The 0.65 reranker threshold is the single most important number in the product. Tuning it is a tradeoff: too high → "I couldn't find this" on legitimate queries (false negatives); too low → grounded-but-wrong citations (catastrophic). The 50-row golden set + Ragas faithfulness + Langfuse LLM-as-judge are the only signal that this number is right. Faithfulness regression > 5% blocks merge.

Adjacent hard things that earn their complexity:
- **Page-aware chunking with contextual prefix** (Anthropic technique): preserves page metadata for citation generation while lifting recall ~30%.
- **Sync vs. async ingestion split** (≤ 50 pages sync, > 50 async via Inngest) — keeps the < 3 min time-to-value flow tight without losing reliability for big PDFs.
- **DPDP cascade**: deletion must touch R2 + pgvector + Langfuse + audit log atomically and within the 24 h SLA.

## What could go wrong (top product risks)

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **Hallucinated citation in a court filing or tax response** | Medium | Catastrophic | Confidence gate (0.65) + LLM-as-judge in production + visible "verify before relying" footer + citation accuracy eval gate (≥ 0.85) blocking merge |
| **Cross-tenant chunk leak** (one user retrieves another's data) | Low | Catastrophic | `WHERE user_id = $1` enforced at SQL layer; mandatory CI integration test with two seeded users; security review on every PR touching `rag/` or `agents/` |
| **Free-tier LLM quotas tighten unilaterally** (Google has done this once) | Medium | High | Multi-provider failover from day 1; LiteLLM lets us swap providers in 1 line; budget for paid fallback before scale |
| **HF Space cold start hurts UX** (~30 s wake) | High | Medium | GitHub Actions cron pings every 25 min; warm container has model loaded; upgrade to paid GPU Space if pain persists |
| **pgvector at 500 MB free cap faster than expected** | Medium | Medium | Chunk only first 200 pages; offer "compact" mode dropping contextual prefix; upgrade to Supabase Pro at ₹2K/mo before scale to 1,000 |
| **User uploads scanned PDF and rage-quits** | High | Medium | Detect "no text layer" client-side via pdf.js BEFORE upload; clear v0.2 OCR roadmap message |
| **Prompt injection from a malicious PDF in cross-doc search** | Low | High | XML-wrap retrieved chunks; system prompt instructs model to treat content as data not instructions; output filter scans for system-prompt leakage |
| **DPDP deletion misses one store** (e.g., R2 cascade fails silently) | Medium | High | Single transaction across stores; verification job; audit log of every delete with completion timestamp |
| **Indian SMB users won't pay for SaaS** | Medium | High | Validate with 5 pre-LOIs before building paid tier; ₹999×10 annual = ₹9,990 (20% discount); UPI via Dodo |
| **Streaming UX feels cheap or anxious** | Medium | Medium | First-token budget (≤ 1.5 s p95); no skeleton if first token < 1.5 s; no "thinking sparkles"; citation pills appear post-stream as "checked" |
| **Over-engineering temptation** (multi-agent, GraphRAG) | High | Medium | Resist multi-agent until single-agent fails an eval; resist GraphRAG until vanilla RAG hits a recall ceiling; document the temptation in `docs/adr/` if invoked |

The full risk register lives in `context/spec.md` §12 and the OWASP LLM Top 10 mitigation table in §8.

## Technology decisions and why

The detailed stack table is in `.claude/steering/tech.md`. The **load-bearing** decisions — the ones that would be expensive to reverse — are summarized here with rationale:

| Decision | Why this, not the alternative |
|---|---|
| **pgvector on Supabase** over Pinecone | Colocation with relational data wins at < 10M vectors; one less moving part; India-region Mumbai bundled with Postgres + auth. Revisit if vectors > 10M. (ADR-0001) |
| **LangGraph** over CrewAI / raw LangChain | State-machine semantics + checkpointing fit our 5-node clean pipeline; CrewAI's role abstraction adds noise; LangChain is over-abstracted for a deterministic graph. (ADR-0002) |
| **HF Spaces (Docker)** over Render Free | Render free sleeps after 15 min idle (50 s cold start kills streaming UX); HF Space sleeps after 48 h and starts in 10–30 s. (ADR-0003) |
| **Gemini 2.5 Flash** as primary over Groq Llama 3.3 70B | 1M context lets us pass entire small PDFs without aggressive chunking; Groq remains fallback for sub-second TTFT. (ADR-0004) |
| **Inline citation markers `[doc:X, page:Y]`** over structured tool calls | Simpler streaming; easier to evaluate; SDK renders natively. Revisit if citation accuracy < 0.90. (ADR-0005) |
| **LiteLLM** as the single LLM client | One interface for Gemini/Groq/Cerebras failover + budget tracking + Langfuse hooks; replacing it later would touch every node. |
| **`bge-base-en-v1.5` local** over OpenAI / Cohere embeddings | Zero network call per request; zero embedding spend; in-container memory; 768-d is sufficient for English regulatory text. Open question: ablate against `bge-m3` (1024-d, multilingual) for v0.2 Hindi. |
| **Cohere `rerank-v3.5`** | Biggest single quality lever in the pipeline (recall lift); free trial in v0.1; paid tier at scale; local `bge-reranker-v2-m3` ready as fallback. |
| **Contextual retrieval prefix** (Anthropic technique) | ~30% recall lift, ~10% extra ingestion cost; free at our scale; preserves page metadata for citations. |
| **Next.js 15 (App Router)** over Remix | Best Vercel AI SDK + shadcn ecosystem; minor switch cost from Remix justified. |
| **Clerk** over self-managed auth | 10K MAU free; MFA + breached-password detection out of the box; saves 2 weeks of auth work. |
| **Cloudflare R2** for PDF blobs | $0 egress (vs. S3); 10 GB free; India edge; never store PDF bytes in Postgres. |
| **Inngest** for async ingestion | Durable retries, cron, observability for free; native FastAPI bg tasks lose state on container restart. |
| **`uv` (Python) + `pnpm` (Node)** | 10–100× faster than pip/npm; hash-pinned lockfiles; workspace-aware; cuts CI time. |

### Stack rejected

- **Pinecone** — colocation with pgvector is more valuable than Pinecone's recall edge at < 10M vectors.
- **LangChain (without LangGraph)** — too much abstraction for what is a clean state machine.
- **Streamlit** — fine for a prototype; won't pass the SaaS bar for the target audience.
- **AWS Lambda** — cold starts kill streaming UX; complexity not justified.
- **Pinecone, Weaviate, or any standalone vector DB** — see pgvector rationale above.

## Product Principles

1. **Cited or silent.** Every factual claim is traceable to a retrieved chunk with a page-exact citation. When confidence is below threshold, the system says *"I couldn't find this in the uploaded documents."* — never guesses.
2. **Compliance is not a feature.** DPDP residency, consent, and right-to-erasure are foundational. We do not retrofit compliance.
3. **Free-tier discipline scaling to paid-tier discipline.** Until users prove they want this, every architectural choice favors $0 infrastructure. As we scale to 1,000 users, every paid-tier upgrade must be cost-justified by metering data, not by anxiety.
4. **Trust through restraint.** The audience reads visual flash as amateur. The UI is closer to Stripe Dashboard than to consumer AI products.
5. **Evals before code.** The 50-row golden set and Ragas runner exist before the RAG backbone. No prompt change ships without an eval delta.

## Monitoring & Visibility

- **Dashboard**: web responsive (desktop-first; mobile is v0.2 polish). Three-pane shell — doc list (left, 280 px) · chat (center, flex-1) · PDF viewer (right, 420–560 px).
- **Real-time**: SSE for chat streaming; the final SSE event always carries `trace_id`, `model`, token counts, and citations.
- **User-facing surfaces**: per-conversation citation count and confidence; quota widget (docs and questions remaining); per-doc status (`ingesting | ready | failed`).
- **Operator visibility**: Langfuse captures every chat trace with prompt version, cost (µUSD), and LLM-as-judge faithfulness; Sentry catches errors and performance regressions; Better Stack alerts page on production faithfulness < 0.75 for 24 h.
- **Sharing**: none in v0.1 (single-tenant per-user). Multi-tenant team workspaces with shared document libraries are v0.2.

## What is explicitly out of scope

### Out of scope for v0.1
- Generated legal/financial advice or auto-drafted replies (liability + regulatory).
- Multi-tenant team workspaces (auth complexity + zero-cost runway breakage).
- Native mobile app (web responsive is sufficient).
- Document editing or annotation (scope creep — competes with PDF tools).
- OCR for scanned/handwritten PDFs (quality bar requires paid OCR; v0.2).
- Languages other than English (Hindi deferred to v0.2; tokens defined now to avoid refactor).
- Real-time multi-user collaboration on same document.
- Voice input or output.
- Custom fine-tuned models per user (premature — RAG + reranker covers 95% of cases).
- Browser extension (v0.3 distribution lever).
- Public free tier or paid plans (v0.2; v0.1 is 5 invited users only).

### Permanently out of scope (will not build, ever)
- Storage of client PDFs outside India residency.
- Use of consumer-grade LLM endpoints that retain user data for training.
- Marketing claims of "legal advice" or any positioning that would invoke practitioner liability.
- Free-text answers without citations (the product is "cited or silent" — there is no third mode).
- Selling user data, enrichment, or analytics derived from PDF content to any third party.

The full non-goals table with rationale lives in `context/spec.md` §2.

## Future Vision

v0.1 is a deliberately narrow MVP for 5 invited users on $0 infra. The 4-week post-launch decision is: public launch (v0.2) yes/no, based on WADQ/U and Sean Ellis signal.

### Roadmap (v0.2, gated on v0.1 traction — designed for 1,000-user scale)
- **Public free tier + paid plans** (Free / Starter ₹999 / Pro ₹2,499 / Team ₹6,999) via Dodo Payments.
- **Supabase Pro + Cohere paid + Inngest paid + Langfuse paid** — the capacity plan in the table above.
- **OCR for scanned PDFs** (LlamaParse premium) — currently the most common rage-quit driver.
- **Hindi UI and bilingual answers** — Geist + Noto Sans Devanagari already specified; tokens defined.
- **Multi-tenant team workspaces** with shared document libraries and seat-based pricing.
- **Browser extension** for one-click ingestion from regulator portals (v0.3 distribution lever).
- **Semantic chunking** upgrade once recall plateaus on the golden set.

The product reaches 1,000 active users with the same code shape — no rewrite. The infrastructure tier flips, the SLOs tighten, and the cross-tenant isolation test grows from 2 users to 100, but the architecture decisions made in v0.1 carry through.
