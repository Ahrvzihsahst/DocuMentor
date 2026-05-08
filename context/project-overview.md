# DocuMentor

## Overview

DocuMentor is an AI-powered document Q&A SaaS for Indian
solo-practitioner and small-firm chartered accountants,
company secretaries, and lawyers (1–10 person firms). Users
upload regulatory PDFs — GST notices, ITAT/CESTAT judgments,
MCA circulars, RBI master directions, contracts, audit
reports — and ask questions in plain English. The product
returns cited answers with page numbers and quoted
snippets in seconds, replacing 30–90 minutes of manual
scanning per document. v0.1 is built on free-tier
infrastructure for 5 invited users; DPDP Act 2023
compliance and India data residency are foundational, not
features.

## Goals

1. First-time user uploads a 50-page PDF and receives a
   cited answer in under 3 minutes end-to-end.
2. p50 chat latency ≤ 5 sec, p95 ≤ 12 sec, with first
   token streamed by 1.5 sec.
3. Faithfulness ≥ 0.80 and citation accuracy ≥ 0.85 on
   the 50-row golden eval set before launch.
4. Zero infrastructure spend during v0.1; multi-provider
   LLM failover from day one.
5. 3 of 5 invited users hit ≥ 10 grounded questions
   across ≥ 3 documents per week by week 4.

## Core User Flow

1. User signs up via Google (Clerk) in ≤ 2 clicks.
2. User drags a PDF (≤ 25 MB, ≤ 300 pages, text-layer
   required) into the upload zone.
3. Ingestion runs (≤ 30 sec for a 50-page PDF):
   PDF → page-aware chunks → contextual prefix →
   embeddings (`bge-base-en-v1.5`) → pgvector.
4. User opens chat for that document and asks a question.
5. LangGraph pipeline runs: embed query → retrieve
   (pgvector HNSW, user-scoped) → rerank (Cohere) →
   confidence gate → generate (Gemini 2.5 Flash via
   LiteLLM with Groq/Cerebras failover).
6. Answer streams via SSE; citation pills render after
   stream; clicking a pill scrolls the right-pane PDF
   viewer to the cited page and highlights the span.
7. Returning user can scope queries across all their
   documents or a tagged subset; quota widget shows
   remaining usage.
8. User can delete any document or all data; deletion
   cascades to R2, pgvector, and Langfuse traces within
   24 hours.

## Features

### Ingestion

- PDF upload with drag-drop and progress indication
- Client-side text-layer detection (rejects scanned
  PDFs with a clear v0.2 OCR roadmap message)
- Per-user SHA-256 deduplication
- Recursive chunking (1000 tokens, 150 overlap) with
  contextual retrieval prefix and preserved page metadata

### Chat & Retrieval

- Single-document and cross-document scopes
- Streaming answers with inline citation pills
  (`[doc:X, page:Y]` parsed post-stream)
- Confidence gate that returns "I couldn't find this in
  the uploaded documents." when reranker top score < 0.65
- LLM provider failover (Gemini → Groq → Cerebras)
  transparent to the user

### Document & Conversation Management

- Document list with title, page count, status, and tags
- Conversation history (≤ 20 turns, FIFO truncation)
- Tagging and date-range filtering for cross-doc search

### Trust & Compliance

- Per-citation hover popover showing the quoted snippet
  and source context
- "Reasons I'm uncertain" disclosure on borderline
  faithfulness
- Quota widget with soft warning at 80%, hard stop at 100%
- One-click "delete all my data" with audit log
- DPDP-aligned consent capture on signup; Mumbai data
  residency

## Scope

### In Scope (v0.1)

- Single-tenant per-user workspaces
- English text-layer PDFs up to 25 MB / 300 pages
- Web responsive (desktop-first; mobile is v0.2 polish)
- Free-tier-only infrastructure
- 5 invited users, no payments

### Out of Scope (v0.1)

- Generated legal/financial advice or auto-drafted replies
- Multi-tenant team workspaces (v0.2)
- Native mobile app
- Document editing or annotation
- OCR for scanned/handwritten PDFs (v0.2)
- Languages other than English (Hindi deferred to v0.2)
- Real-time multi-user collaboration on a document
- Voice input or output
- Custom fine-tuned models per user
- Browser extension (v0.3)

The full non-goals table with rationale lives in
`context/spec.md` §2.

## Success Criteria

1. All 5 user stories in `context/spec.md` §3 pass acceptance
   criteria via manual QA.
2. Eval gates pass on the 50-row golden set:
   faithfulness ≥ 0.80, citation accuracy ≥ 0.85,
   "not found" precision ≥ 0.90.
3. Cross-tenant isolation integration test passes
   (two seeded users, no chunk leakage).
4. OWASP LLM Top 10 mitigations from `context/spec.md` §8 are
   implemented and reviewed.
5. Privacy policy and DPDP delete-my-data endpoint are
   live before the first invite.
6. Langfuse captures every chat trace with prompt
   version and cost; Sentry has zero unresolved P0/P1
   issues from a week of dogfooding.
7. Five invited users have each completed at least one
   successful question.
