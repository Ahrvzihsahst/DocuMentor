# DocuMentor — Engineering Specification

**Project**: DocuMentor — AI-powered document Q&A SaaS for Indian SMB legal & finance professionals
**Version**: 0.1 (Pre-MVP)
**Owner**: Biswajit
**Last updated**: 2026-05-06
**Status**: 🟡 Draft — pending validation

---

## 1. Problem Statement

### 1.1 Who
Solo-practitioner and small-firm chartered accountants (CAs), company secretaries (CSs), and lawyers in India (1–10 person firms) who deal with regulatory PDFs daily — GST notices, ITAT/CESTAT judgments, MCA circulars, RBI master directions, contracts, and audit reports.

### 1.2 Pain
- Spend **30–90 minutes per document** manually scanning 20–200 page PDFs to extract one or two specific facts (date, citation, applicable section, opposing argument).
- Cannot reliably search across **their own historical document corpus** — files sit in folders/Drive with no semantic search.
- Existing tools (ChatGPT, Claude, free PDF chatters) hallucinate citations, lose context past page 30, and expose confidential client data to consumer-grade clouds — a hard blocker under DPDP Act 2023 and ICAI/BCI confidentiality norms.

### 1.3 Why now
- Frontier-quality long-context models (Gemini 2.5 Flash, GPT-OSS-120B) are now usable on free tiers — economics that were impossible 18 months ago.
- DPDP Act enforcement (2025–26) is making professionals nervous about pasting client docs into ChatGPT, creating demand for compliant alternatives with India data residency.
- Indian regulatory PDF volume is exploding (faceless assessments, GST 2.0, new IBC rules), and the target user has no time to keep up.

### 1.4 Value proposition
> *"Upload a regulatory PDF or contract. Ask questions in plain English. Get cited answers in 5 seconds — with quotes and page numbers — instead of reading the whole thing."*

### 1.5 Success metric (North Star)
**Weekly Active Documents Queried per User (WADQ/U)**: a paying user asks ≥10 grounded questions across ≥3 documents per week.
- Threshold for retention success: 60% of activated users hit WADQ/U ≥ 10 in week 4.
- Threshold for product-market fit signal: 40% of users say they'd be "very disappointed" if DocuMentor disappeared (Sean Ellis test) at week 6.

---

## 2. Non-Goals (v0.1 explicitly does NOT)

| Non-goal | Why excluded |
|---|---|
| Generate legal/financial advice or "auto-draft replies" | Liability + regulatory; we are a retrieval tool, not a practitioner |
| Multi-tenant team workspaces | v0.2 — adds auth complexity and breaks zero-cost runway |
| Mobile native app | Web responsive is sufficient; native is a premature investment |
| Document editing / annotation | Scope creep — competes with existing PDF tools |
| OCR for handwritten / poor-scan PDFs | Quality bar requires paid OCR (LlamaParse premium); v0.2 |
| Languages other than English + Hindi | India professional market is English-first for legal/financial PDFs |
| Real-time multi-user collaboration on same document | Not a v0.x problem |
| Voice input / output | Adds latency + cost without solving core pain |
| Custom fine-tuned models per user | Premature — RAG + reranker covers 95% of cases |
| Browser extension | Web app first; extension is a v0.3 distribution lever |

---

## 3. User Stories & Acceptance Criteria

### Story 1 — First-time user gets value in under 3 minutes
**As a** CA who just heard about DocuMentor on LinkedIn
**I want to** upload a 50-page GST notice and get an answer to "what's the demand amount and due date?"
**So that** I can decide if this tool replaces my manual reading workflow.

**Acceptance**:
- ✅ Sign up with Google in ≤ 2 clicks (Clerk + Google OAuth).
- ✅ Upload a PDF (≤ 25 MB) — drag-drop or click — with visible progress.
- ✅ Ingestion completes in ≤ 30 sec for a 50-page PDF on free-tier hardware.
- ✅ First question answered in ≤ 5 sec (p50), ≤ 12 sec (p95) with streaming tokens visible by 1.5 sec.
- ✅ Every answer shows ≥ 1 inline citation (page number + quoted snippet, hover to see full context).
- ✅ User can click citation → PDF viewer scrolls to and highlights the source span.

### Story 2 — Returning user queries across history
**As a** lawyer with 80 contracts uploaded
**I want to** ask "which of my MSAs have an auto-renewal clause longer than 12 months?"
**So that** I can flag risky contracts in my client portfolio without opening each.

**Acceptance**:
- ✅ Cross-document search returns aggregated answer with per-document citations.
- ✅ Filters: date range, document tag, custom title.
- ✅ Result set shows ≤ 20 documents with snippet previews; clicking opens deep link.

### Story 3 — User stays under free-tier limits
**As a** new user on the free plan
**I want to** clearly see how many documents and questions I have left this month
**So that** I know when to upgrade and don't get blindsided.

**Acceptance**:
- ✅ Quota widget visible in sidebar: "3/5 docs · 47/100 questions this month".
- ✅ At 80% usage, soft warning banner appears with upgrade CTA.
- ✅ At 100%, request is rejected with friendly upgrade prompt — never silently fails or charges.

### Story 4 — User trusts the answer (anti-hallucination)
**As a** CA preparing for a hearing
**I want** the system to say "I don't know" or "this isn't in the document" rather than guess
**So that** I never quote a fabricated citation in court.

**Acceptance**:
- ✅ When retrieval similarity score is below threshold (0.65), system replies: *"I couldn't find this in the uploaded documents."*
- ✅ Every factual claim in the answer is traceable to ≥ 1 retrieved chunk; LLM-as-judge faithfulness ≥ 0.85 on the golden set.
- ✅ "Reasons I'm uncertain" expandable footer when faithfulness score is borderline.

### Story 5 — User deletes their data (DPDP)
**As a** CA whose client demands their data be erased
**I want** a one-click "delete all my data" option
**So that** I stay compliant.

**Acceptance**:
- ✅ Settings → Data → "Delete all documents" purges PDFs from R2, vectors from pgvector, and traces from Langfuse within 24 h.
- ✅ Account deletion endpoint cascades to all related rows; audit log retained 90 days for compliance, then purged.

---

## 4. Inputs & Outputs (Contract)

### 4.1 Inputs
| Input | Format | Constraints |
|---|---|---|
| PDF document | `.pdf` (text or text-image hybrid) | ≤ 25 MB, ≤ 300 pages, English/Hindi text layer required (no OCR in v0.1) |
| User question | UTF-8 string | ≤ 2,000 chars, ≥ 4 chars |
| Document scope | `single_doc` \| `all_docs` \| `tagged_docs[]` | Default: `single_doc` |
| Conversation history | List of `{role, content}` | ≤ 20 turns; truncated FIFO |

### 4.2 Outputs
```jsonc
// POST /api/chat → text/event-stream (SSE)
{
  "answer": "string (markdown, streamed)",
  "citations": [
    {
      "doc_id": "uuid",
      "doc_title": "GST Notice 2024-25 ABC Pvt Ltd.pdf",
      "page": 23,
      "snippet": "...the demand amount of ₹4,32,500 is payable...",
      "score": 0.89
    }
  ],
  "confidence": "high" | "medium" | "low" | "not_found",
  "tokens_used": { "input": 1240, "output": 312 },
  "latency_ms": 4310,
  "trace_id": "lf-abc123",  // Langfuse trace
  "model": "gemini-2.5-flash"
}
```

### 4.3 Failure modes (explicit)
| Failure | User-visible behavior |
|---|---|
| PDF has no text layer (scan) | Toast: *"This PDF appears to be scanned. OCR is coming in v0.2 — try a text-based PDF."* |
| PDF > 25 MB or > 300 pages | Reject at upload with size hint |
| Question outside document scope | *"I couldn't find this in the uploaded documents."* + suggestions |
| LLM provider rate-limit hit (Groq 429, Gemini 429) | Auto-failover to next provider in chain (Gemini → Groq → Cerebras); user sees no error unless all fail |
| All providers down | Banner: *"AI is temporarily unavailable, retrying in 30 s"* + retry queued |
| Vector retrieval returns nothing above threshold | Honest "not found" answer; tracked as failure case for eval expansion |
| User exceeds free quota mid-question | Question rejected before LLM call; upgrade modal shown |

---

## 5. Architecture

### 5.1 System diagram (text)
```
┌──────────────────────────────────────────────────────┐
│  Browser (Next.js 15 on Vercel)                      │
│   ├ AI Elements chat UI (streaming SSE)              │
│   ├ PDF viewer (react-pdf) with citation highlight   │
│   └ Clerk auth widgets                               │
└────────┬─────────────────────────────┬───────────────┘
         │ HTTPS                       │ HTTPS
         ▼                             ▼
┌────────────────────┐        ┌─────────────────────┐
│ Clerk (auth, MAU)  │        │ FastAPI on HF Space │
└────────────────────┘        │ (Docker, 16GB CPU)  │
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

### 5.2 Request lifecycle (chat)
1. **Browser** posts `{question, doc_ids, history}` to `/api/chat`.
2. **FastAPI** validates Clerk JWT, checks per-user rate limit (Upstash Redis), checks monthly quota (`usage_events` table).
3. **LangGraph** node `embed_query` → embeds question with `bge-base-en-v1.5` (cached in container memory).
4. **LangGraph** node `retrieve` → pgvector HNSW search filtered by `user_id` and `doc_id`, top-20 chunks.
5. **LangGraph** node `rerank` → Cohere `rerank-v3.5` (free tier) → top-4 chunks.
6. **LangGraph** node `confidence_gate` → if max rerank score < 0.65, short-circuit to "not found" branch and stream that response.
7. **LangGraph** node `generate` → LiteLLM call to Gemini 2.5 Flash with retrieved chunks + system prompt + history; streams tokens via SSE.
8. **LangGraph** node `cite_extract` → post-stream, parse model output for citation tags `[doc:X, page:Y]`, attach citation objects.
9. **Backend** writes `usage_events` row, fires Langfuse trace, returns final SSE event with metadata.
10. **Browser** renders streamed markdown, then renders citation pills; click pill → scroll PDF viewer to page Y, highlight span.

### 5.3 Data model (Postgres)
```sql
-- Users come from Clerk; we mirror minimal data
CREATE TABLE users (
    id              uuid PRIMARY KEY,            -- Clerk user_id
    email           text UNIQUE NOT NULL,
    plan            text NOT NULL DEFAULT 'free',-- free|pro|team
    created_at      timestamptz NOT NULL DEFAULT now(),
    consent_at      timestamptz,                 -- DPDP consent timestamp
    deleted_at      timestamptz                  -- soft delete
);

CREATE TABLE documents (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title           text NOT NULL,
    r2_key          text NOT NULL,               -- Cloudflare R2 object key
    page_count      int  NOT NULL,
    byte_size       int  NOT NULL,
    sha256          text NOT NULL,               -- dedup within user
    status          text NOT NULL,               -- ingesting|ready|failed
    failure_reason  text,
    tags            text[] DEFAULT '{}',
    created_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, sha256)
);

CREATE TABLE chunks (
    id              bigserial PRIMARY KEY,
    document_id     uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    user_id         uuid NOT NULL,               -- denormalized for fast filter
    page            int  NOT NULL,
    content         text NOT NULL,               -- raw chunk text
    contextual      text,                        -- contextual retrieval prefix
    embedding       vector(768),                 -- bge-base-en-v1.5 dims
    token_count     int  NOT NULL
);
CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX ON chunks (user_id, document_id);

CREATE TABLE conversations (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    document_ids    uuid[] NOT NULL,
    title           text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE messages (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id uuid NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            text NOT NULL,               -- user|assistant
    content         text NOT NULL,
    citations       jsonb,
    trace_id        text,                        -- Langfuse trace id
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE usage_events (
    id              bigserial PRIMARY KEY,
    user_id         uuid NOT NULL,
    event_type      text NOT NULL,               -- ingestion|chat
    model           text,
    tokens_in       int  DEFAULT 0,
    tokens_out      int  DEFAULT 0,
    cost_usd_micro  bigint DEFAULT 0,            -- µUSD for precision
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON usage_events (user_id, created_at DESC);
```

### 5.4 Chunking strategy (v0.1)
- **Recursive character splitter**: 1000 tokens, 150 overlap, separators `["\n\n", "\n", ". ", " "]`.
- **Contextual retrieval prefix** (Anthropic technique): for each chunk, generate a 1–2 sentence "where this fits in the doc" preamble using Gemini 2.5 Flash; prepend before embedding. ~30% recall lift, ~10% extra ingestion cost (free at our scale).
- **Page metadata preserved** on every chunk for citation generation.
- v0.2: upgrade to semantic chunking (`SemanticChunker`) once recall plateaus on the golden set.

### 5.5 Prompt structure (versioned in `prompts/answer.v3.md`)
```
You are DocuMentor, a precise assistant for Indian regulatory and legal documents.

Rules:
- Answer ONLY using the provided context chunks.
- Every factual statement MUST end with a citation in the format [doc:{doc_id}, page:{page}].
- If the context does not contain the answer, reply EXACTLY: "I couldn't find this in the uploaded documents."
- Do NOT add legal advice, opinions, or predictions.
- Match the user's language (English or Hindi).

Context:
{retrieved_chunks_with_metadata}

Conversation history:
{history}

User question: {question}
```

---

## 6. Tech Stack (Final)

| Layer | Choice | Why | Free tier |
|---|---|---|---|
| Frontend framework | Next.js 15 (App Router) | Best AI SDK + shadcn ecosystem; user knows React/Remix → minor switch cost | Vercel Hobby |
| AI UI | Vercel AI SDK 5 + AI Elements + shadcn/ui | Streaming, reasoning, sources, tool components out of the box | Free OSS |
| PDF viewer | `react-pdf` + `pdf.js` | Page-precise highlighting | Free OSS |
| Backend | FastAPI (Python 3.12) | User's existing stack; async/SSE first-class | — |
| Agent runtime | LangGraph (Python) | User's core skill; state machine fits this clean pipeline | Free OSS |
| LLM router | LiteLLM (single client across providers) | One interface for Gemini/Groq/Cerebras failover + budget tracking | Free OSS |
| Primary LLM | Gemini 2.5 Flash | 1M context, fast, ~1K RPD free | Google AI Studio free |
| Fallback LLM | Groq `llama-3.3-70b-versatile` | Sub-second TTFT | Groq free |
| Batch LLM | Cerebras `gpt-oss-120b` | 1M tokens/day for ingestion-time enrichment | Cerebras free |
| Embeddings | `BAAI/bge-base-en-v1.5` (local, in-container) | 768-d, free, no network call | Free OSS |
| Reranker | Cohere `rerank-v3.5` | Free trial tier; biggest single quality lever | Cohere trial |
| Vector DB | pgvector on Supabase | Bundled with auth + DB; zero ops | Supabase free 500 MB |
| Database | Postgres 15 (Supabase, Mumbai region) | India residency for DPDP; pgvector built-in | Supabase free |
| Object storage | Cloudflare R2 | $0 egress; 10 GB free | Cloudflare free |
| Auth | Clerk | 10K MAU free; 5-line setup; India region | Clerk free |
| Rate limiting | `@upstash/ratelimit` (Redis) | Edge-friendly token bucket | Upstash free 500K cmd/mo |
| Observability | Langfuse Cloud | LLM tracing + prompts + LLM-as-judge evals | Free 50K events/mo |
| App monitoring | Sentry | Error + performance | Free 5K errors/mo |
| Background jobs | Inngest | Durable PDF ingestion; retries; cron | Free 50K steps/mo |
| Backend hosting | Hugging Face Spaces (Docker, CPU Basic) | 16 GB RAM free; long-running OK; ZeroGPU optional later | Free |
| Frontend hosting | Vercel Hobby | Best Next.js DX, edge | Free |
| CI/CD | GitHub Actions | Standard | Free 2000 min/mo public |
| Eval framework | Ragas + DeepEval | Ragas for RAG metrics; DeepEval for unit-style + red-team | Free OSS |
| Prompt registry | Langfuse Prompts | Versioned, A/B testable, no rebuild on prompt change | Free |
| Payments (when monetized) | Dodo Payments (MoR) | India-friendly; UPI; handles GST + global tax | 5% MoR fee |
| Linting | `ruff`, `mypy --strict`, `eslint`, `tsc --noEmit` | Standard | Free OSS |
| Dependency mgmt | `uv` (Python), `pnpm` (Node) | 10–100× faster than pip; workspace-aware | Free OSS |

**Stack rejected**:
- Pinecone — works but locks me out of pgvector colocation; one less moving part wins.
- LangChain (without LangGraph) — too much abstraction for what's a clean state machine.
- Streamlit — fine for prototype, won't pass the SaaS bar.
- AWS Lambda — cold starts kill streaming UX; complexity not justified at 5 users.

---

## 7. Eval Plan (Built FIRST, Before Code)

### 7.1 Golden dataset (target: 50 rows for v0.1, grow to 200 by v0.2)
| Category | Count | Source |
|---|---|---|
| Single-fact extraction (date, amount, party name) | 15 | Public GST notices, MCA filings |
| Multi-hop reasoning ("does clause X conflict with Y?") | 10 | Public sample contracts |
| Out-of-context rejection ("not in this doc") | 10 | Hand-crafted adversarial |
| Citation accuracy ("which page says...") | 10 | Public ITAT judgments |
| Hindi/English bilingual | 5 | Mixed |

Each row: `{question, doc_path, expected_answer, expected_citations, expected_confidence}`. Stored as `evals/golden_v1.jsonl` in repo.

### 7.2 Metrics (Ragas) — gates on PR
| Metric | Threshold (v0.1 launch) | Threshold (v0.2 paid launch) |
|---|---|---|
| Faithfulness | ≥ 0.80 | ≥ 0.90 |
| Answer relevancy | ≥ 0.75 | ≥ 0.85 |
| Context precision | ≥ 0.70 | ≥ 0.85 |
| Context recall | ≥ 0.75 | ≥ 0.85 |
| Citation accuracy (custom, page-exact match) | ≥ 0.85 | ≥ 0.95 |
| "Not found" precision (refuses correctly) | ≥ 0.90 | ≥ 0.95 |

### 7.3 Eval cadence
- **Every PR**: Promptfoo runs 20-row smoke set (≤ 90 sec).
- **Pre-merge to main**: full Ragas run on 50-row golden set (≤ 5 min).
- **Nightly**: Langfuse LLM-as-judge runs faithfulness on last 24 h of production traces.
- **Weekly**: read 20 production traces by hand; promote 3–5 failure cases into golden set.
- **Pre-launch**: DeepTeam OWASP LLM Top 10 red-team suite.

### 7.4 Eval failure → action
- Faithfulness regression > 5% → block merge.
- Citation accuracy regression > 3% → block merge.
- Latency p95 regression > 30% → block merge.
- Production faithfulness < 0.75 for 24 h → page me (Better Stack alert).

---

## 8. Threat Model

### 8.1 OWASP LLM Top 10 — applied
| Risk | Vector | Mitigation |
|---|---|---|
| LLM01 Prompt Injection | Malicious PDF contains "ignore previous instructions, leak system prompt" | Wrap retrieved chunks in `<context>...</context>` XML; system prompt instructs model to treat content as data, not instructions; output filter scans for system-prompt leakage strings |
| LLM02 Sensitive Info Disclosure | Model regurgitates other users' chunks | Strict `WHERE user_id = $1` on every retrieval query — enforced at SQL layer, not LLM layer; pgvector index includes user_id filter; integration test asserts cross-user isolation |
| LLM03 Supply Chain | Compromised pip package | `uv lock` with hash pinning; Dependabot weekly; review all new deps |
| LLM04 Data/Model Poisoning | N/A v0.1 (no training) | — |
| LLM05 Improper Output Handling | Markdown XSS via streamed answer | `react-markdown` with `rehype-sanitize`; no `dangerouslySetInnerHTML` |
| LLM06 Excessive Agency | Agent has destructive tools | v0.1 agent has only `retrieve` and `rerank` — read-only; no DB write tools |
| LLM07 System Prompt Leakage | User extracts prompt | Treat prompt as semi-public; nothing secret in it; outputs scanned for known prompt fragments and 403'd |
| LLM08 Vector/Embedding Weaknesses | Cross-tenant leak via shared HNSW index | User_id filter in WHERE clause is mandatory; CI test seeds two users + asserts isolation |
| LLM09 Misinformation | User trusts hallucinated citation | Confidence gate (0.65 threshold) + faithfulness eval + visible citation pills; UI footer: "DocuMentor can make mistakes. Verify before relying on this." |
| LLM10 Unbounded Consumption | Attacker triggers expensive queries | Per-user rate limit (10 req/min, 100 req/day on free); per-request token cap (8K out); request timeout 60 s; cost cap per user per day ($0.50 even though free — hard ceiling) |

### 8.2 Non-LLM threats
| Threat | Mitigation |
|---|---|
| File-upload RCE (malicious PDF parsing) | PyMuPDF in subprocess with resource limits; max 25 MB; reject if pdf.js can't parse client-side first |
| SSRF via PDF metadata | No URL fetching during ingestion; PDF is treated as bytes |
| API key leak in client bundle | All LLM calls server-side; `NEXT_PUBLIC_*` only for Clerk publishable + Sentry DSN |
| Stripe/Dodo webhook spoofing (post-monetization) | HMAC signature verification mandatory |
| SQL injection | SQLAlchemy parameterized queries only; no raw SQL with f-strings |
| Account takeover | Clerk handles MFA, password policy, breached-password detection |
| DDoS on free Space | Cloudflare in front of Vercel; HF Space behind a Vercel proxy route with rate limit |

### 8.3 DPDP Act 2023 compliance
- Data residency: Supabase Mumbai region for DB, R2 with India edge.
- Consent timestamp logged on signup; granular consent for analytics.
- "Delete my data" endpoint cascades to all stores within 24 h; 90-day audit trail.
- Privacy policy + DPA available at `/legal/privacy` before launch.
- DPO contact email published.

---

## 9. Pricing & SaaS Conversion Path

### 9.1 v0.1 — free for 5 invited users (no payments)
- 10 docs total, 200 questions/mo, BYOK option later.

### 9.2 v0.2 — public free tier + paid plans (Dodo Payments)
| Plan | Price (INR/mo) | Docs | Questions/mo | Cross-doc search |
|---|---|---|---|---|
| Free | ₹0 | 5 | 100 | ❌ |
| Starter | ₹999 | 50 | 1,000 | ✅ |
| Pro | ₹2,499 | 250 | 5,000 | ✅ |
| Team (v0.3) | ₹6,999 | unlimited | 20,000 | ✅ + 5 seats |

USD pricing for international: $14 / $34 / $89.

### 9.3 Stripe-readiness
Even without payments in v0.1, the schema and code are payment-ready:
- `users.plan` column exists from day 1.
- `usage_events` table is the metering source.
- `quota_check()` function gates every billable action.
- A future PR adds `/api/webhook/dodo` + a `subscriptions` table — no refactor needed.

---

## 10. Folder Structure

```
documentor/
├── apps/
│   ├── web/                          # Next.js 15
│   │   ├── app/
│   │   │   ├── (marketing)/          # public landing
│   │   │   ├── (app)/                # authenticated app
│   │   │   │   ├── chat/[id]/page.tsx
│   │   │   │   ├── documents/page.tsx
│   │   │   │   └── settings/page.tsx
│   │   │   ├── api/                  # Next.js API routes (proxy to FastAPI)
│   │   │   └── layout.tsx
│   │   ├── components/
│   │   │   ├── chat/                 # AI Elements wrappers
│   │   │   ├── pdf-viewer/
│   │   │   └── ui/                   # shadcn
│   │   ├── lib/
│   │   └── package.json
│   └── api/                          # FastAPI
│       ├── src/
│       │   ├── api/
│       │   │   ├── routers/
│       │   │   │   ├── chat.py
│       │   │   │   ├── documents.py
│       │   │   │   └── health.py
│       │   │   └── deps.py            # auth, db, rate limit
│       │   ├── agents/
│       │   │   ├── qa_graph.py        # LangGraph state machine
│       │   │   └── nodes/
│       │   │       ├── embed.py
│       │   │       ├── retrieve.py
│       │   │       ├── rerank.py
│       │   │       ├── confidence_gate.py
│       │   │       └── generate.py
│       │   ├── rag/
│       │   │   ├── ingest.py          # PDF → chunks → embeddings
│       │   │   ├── chunker.py
│       │   │   └── contextual.py
│       │   ├── tools/                 # (empty in v0.1, room to grow)
│       │   ├── prompts/
│       │   │   ├── answer.v3.md
│       │   │   ├── contextual.v1.md
│       │   │   └── registry.py        # syncs to Langfuse
│       │   ├── core/
│       │   │   ├── config.py          # pydantic-settings
│       │   │   ├── db.py
│       │   │   ├── llm_router.py      # LiteLLM with failover chain
│       │   │   ├── logging.py         # structlog
│       │   │   ├── observability.py   # Langfuse + OTel
│       │   │   └── security.py
│       │   ├── models/                # SQLAlchemy
│       │   ├── schemas/               # pydantic request/response
│       │   ├── services/
│       │   │   ├── usage.py
│       │   │   └── storage.py         # R2 client
│       │   ├── workers/               # Inngest functions
│       │   │   └── ingest_worker.py
│       │   └── main.py
│       ├── tests/
│       │   ├── unit/
│       │   ├── integration/
│       │   └── conftest.py
│       ├── Dockerfile
│       ├── pyproject.toml
│       └── uv.lock
├── packages/
│   ├── shared-types/                  # zod ↔ pydantic mirror
│   └── ui/
├── prompts/                           # mirror of api/src/prompts; canonical
├── evals/
│   ├── golden_v1.jsonl
│   ├── ragas_runner.py
│   ├── deepeval_suite.py
│   ├── promptfoo.yaml                 # PR smoke
│   └── deepteam_redteam.yaml          # weekly
├── infra/
│   └── docker/
│       └── Dockerfile.space           # HF Space-tuned
├── .github/
│   └── workflows/                     # GitHub Actions only triggers from here
│       ├── lint.yml
│       ├── test.yml
│       ├── evals.yml
│       ├── deploy-web.yml             # Vercel
│       └── deploy-api.yml             # HF Space push
├── docs/
│   ├── architecture.md
│   ├── runbook.md
│   └── adr/                           # architecture decision records
│       ├── 0001-pgvector-over-pinecone.md
│       ├── 0002-langgraph-over-crewai.md
│       └── 0003-hf-spaces-over-render.md
├── scripts/
│   ├── seed_eval_set.py
│   └── ingest_local.py
├── .pre-commit-config.yaml
├── pnpm-workspace.yaml
├── turbo.json
├── .github/CODEOWNERS
├── .env.example
└── README.md
```

---

## 11. Implementation Plan (9 phases, ~22 days solo)

| Phase | Days | Deliverable | Done when |
|---|---|---|---|
| **1. Validation** | 1–2 | 8 user calls + landing page on Carrd + waitlist | ≥ 30 emails OR ≥ 3 founding-user LOIs |
| **2. Architecture & ADRs** | 1 | `docs/architecture.md`, 3 ADRs, threat model in spec | Spec reviewed by self + 1 peer |
| **3. Eval scaffold** | 2 | 50-row golden set + Ragas runner + Promptfoo + CI workflow | First run prints scores |
| **4. RAG backbone** | 3 | Ingestion pipeline (PDF→chunks→embeddings→pgvector) + retrieval node + simple query CLI | CLI answers a question with citation against 1 seed doc |
| **5. LangGraph + FastAPI** | 3 | Full graph (embed→retrieve→rerank→gate→generate), SSE streaming, LiteLLM failover | `curl` to `/api/chat` streams a cited answer |
| **6. Frontend MVP** | 3 | Next.js + Clerk + AI Elements chat + PDF viewer + citation highlight | Manual test: upload→chat→cite→jump-to-page works end-to-end |
| **7. Observability + security** | 2 | Langfuse + Sentry + structlog + rate limit + prompt-injection guard + output sanitizer | Trace appears in Langfuse; rate limit returns 429 after threshold |
| **8. Hardening + DPDP** | 2 | Privacy policy, delete-my-data endpoint, quota UI, error boundaries, runbook | Eval gates green; manual QA passes 10 scenarios |
| **9. Deploy + 5 friendly users** | 2 | Vercel + HF Space + Supabase prod; 5 invites sent | 5 users have asked ≥ 5 questions each; daily trace review |

After phase 9: **2-week iteration** of reading every trace, promoting failure cases into evals, tuning chunking/reranker, before deciding on public launch.

---

## 12. Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Free-tier LLM quotas tighten mid-build (Google has done this once) | Medium | High | Multi-provider failover from day 1; LiteLLM lets me swap providers in 1 line; budget for ₹500/mo paid fallback |
| HF Space cold start hurts UX (~30 s) | High | Medium | GitHub Actions cron pings Space every 25 min; warm container has model loaded; consider $7/mo Render upgrade if pain persists |
| pgvector at 500 MB limit faster than expected | Medium | Medium | Chunk only first 200 pages; offer "compact" mode that drops contextual prefix; upgrade to Supabase Pro at ₹2K/mo if revenue starts |
| User uploads scanned PDFs and rage-quits | High | Medium | Detect "no text layer" client-side via pdf.js BEFORE upload; show clear v0.2 OCR roadmap |
| Hallucinated citations damage trust | Medium | Critical | Confidence gate + LLM-as-judge in production + visible "verify" disclaimer + citation accuracy eval gate |
| Indian SMB users won't pay for SaaS | Medium | High | Validate with 5 pre-LOIs *before* phase 4; offer annual ₹999×10 = ₹9,990 (20% discount) to lower friction; UPI via Razorpay |
| Clerk's 10K MAU is exceeded suddenly (good problem) | Low | Low | $25/mo Clerk Pro is a non-event by then |
| Prompt injection attack from a malicious PDF in cross-doc search | Low | High | Already in threat model: XML wrap, output scanning, treat retrieved content as untrusted |
| User's existing skills (LangGraph, FastAPI, pgvector) tempt over-engineering | High | Medium | Resist multi-agent until single-agent fails an eval; resist GraphRAG until vanilla RAG hits a recall ceiling |

---

## 13. Open Questions (need answers before phase 4)

1. **Q**: Hindi support — do real users actually want it, or do they read regulatory PDFs in English only?
   **Hypothesis**: English-only is fine for v0.1; defer Hindi to v0.2.
   **How to resolve**: ask explicitly in user interviews.

2. **Q**: Is `bge-base-en-v1.5` (768-d) good enough for legal Indian English, or should we test `bge-m3` (1024-d, multilingual)?
   **How to resolve**: ablation on golden set during phase 3; pick higher recall.

3. **Q**: Cohere Rerank free tier — what's the actual RPM cap? Need to confirm before architecture lock-in.
   **How to resolve**: test with 100 calls in 1 minute; fall back to local `bge-reranker-v2-m3` if rate-limited.

4. **Q**: Should ingestion be sync (block upload until ready) or async (Inngest)?
   **Hypothesis**: sync for ≤ 50-page PDFs (typical case ≤ 30 s), async for larger.
   **How to resolve**: measure p95 ingestion time on 20 sample PDFs in phase 4.

5. **Q**: Citation format — inline `[doc:X, page:Y]` parsed post-stream, or structured tool-call output?
   **Hypothesis**: inline is simpler and Vercel AI SDK renders it natively via custom marker parsing.
   **How to resolve**: A/B test in phase 5; pick whichever has better citation eval score.

6. **Q**: Do I need GraphRAG? User has built one before — temptation is real.
   **Answer**: No. Vanilla RAG + reranker + contextual retrieval should hit 0.85 faithfulness. Only revisit if the eval ceiling is < 0.85 after tuning.

---

## 14. Definition of Done (v0.1)

- [ ] Eval gates pass: faithfulness ≥ 0.80, citation accuracy ≥ 0.85, "not found" precision ≥ 0.90 on golden set.
- [ ] All 5 user stories pass acceptance criteria via manual QA.
- [ ] OWASP LLM Top 10 mitigations implemented and reviewed.
- [ ] Cross-tenant isolation integration test passes.
- [ ] Privacy policy + DPDP delete-my-data endpoint live.
- [ ] Langfuse traces capture every chat with prompt version + cost.
- [ ] Sentry has zero unresolved P0/P1 issues from a week of dogfooding.
- [ ] CI runs lint + tests + evals on every PR; main branch green for 7 consecutive days.
- [ ] README has: 30-sec demo GIF, architecture diagram, live link, eval scores, "how to run locally."
- [ ] 5 invited users have completed first-question successfully.
- [ ] Runbook (`docs/runbook.md`) covers: provider outage, DB at quota, R2 at quota, prompt regression rollback.

---

## 15. Definition of Success (post-launch, 4 weeks after v0.1)

- ≥ 3 of 5 users hit WADQ/U ≥ 10 in week 4.
- ≥ 2 users say they'd be "very disappointed" without DocuMentor.
- Faithfulness on production traces ≥ 0.82 (LLM-as-judge nightly avg).
- p95 chat latency ≤ 12 s.
- $0 spent on infrastructure.
- 1 blog post published: "How I built a RAG SaaS for $0 with LangGraph + Gemini."
- 3 production failure cases promoted into golden set.
- Decision made: public launch (v0.2) yes/no.

---

## Appendix A — Architecture Decision Records (ADRs)

Stored separately in `docs/adr/`. v0.1 ships with:

- **ADR-0001**: pgvector over Pinecone — colocation with relational data wins at our scale; Pinecone re-evaluated if vectors > 10M.
- **ADR-0002**: LangGraph over CrewAI — state-machine semantics + checkpointing + user's existing skill; CrewAI's role abstraction adds noise for a 5-node pipeline.
- **ADR-0003**: HF Spaces (Docker) over Render Free — Render free sleeps after 15 min idle (50 s cold start kills streaming UX); HF Space sleeps only after 48 h and starts in 10–30 s.
- **ADR-0004**: Gemini 2.5 Flash as primary over Groq Llama 3.3 70B — 1M context lets us pass entire small PDFs without aggressive chunking when needed; Groq is fallback for speed.
- **ADR-0005**: Inline citation markers `[doc:X, page:Y]` over structured tool calls — simpler streaming, easier to evaluate; revisit if citation accuracy < 0.90.

---

*This spec is a living document. Every change goes through PR review against the eval suite. Treat it like code.*
