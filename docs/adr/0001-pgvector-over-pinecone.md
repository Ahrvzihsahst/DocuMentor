# ADR-0001: Use pgvector on Supabase as the vector store, not Pinecone

- **Status**: Accepted
- **Date**: 2026-05-07
- **Deciders**: Biswajit
- **Supersedes**: —
- **Superseded by**: —

## Context

DocuMentor's RAG pipeline needs a vector store that
supports tenant-isolated retrieval (filter by `user_id`),
top-k cosine search, and ≥ 5K writes per ingestion job
without rate-limit pain. The two realistic candidates
on free tiers were:

- **Pinecone** — managed, dedicated vector DB. Free
  starter index, mature client SDK, low query latency,
  but a separate system to back up, secure, and reason
  about.
- **pgvector on Supabase** — vector column inside the
  same Postgres that already holds `users`, `documents`,
  `chunks`, and `usage_events`. HNSW index built into
  Postgres 15. Single connection, single backup, single
  network hop.

At v0.1 scale (5 users, ≤ 25K chunks projected,
< 100 MB of embeddings), both options fit free tiers.
The decision is about long-term operability, not
immediate capability.

## Decision

Use **pgvector on Supabase** as the only vector store
for v0.1. Embedding dimension is 768
(`bge-base-en-v1.5`), index is HNSW with
`vector_cosine_ops`, secondary B-tree on
`(user_id, document_id)` for fast tenant filtering.

## Rationale

1. **Colocation with relational data.** Tenant
   isolation is enforced by the same `WHERE user_id = $1`
   clause that protects every other table. With
   Pinecone, the user-id filter has to be replicated in
   metadata and verified in a separate test path.
   Fewer ways to get isolation wrong.
2. **One backup, one PITR window.** Supabase free tier
   includes point-in-time recovery for the relational
   data; pgvector rows are recovered in the same restore.
   Pinecone restores are a separate runbook.
3. **No second client SDK, no second set of credentials.**
   Reduces moving parts that the agent has to know
   about and that the operator has to monitor.
4. **Joins are possible.** `SELECT chunks.*, documents.title
   FROM chunks JOIN documents …` works in one query.
   With Pinecone, hydration is an extra round trip.
5. **Free-tier headroom is sufficient.** §7 of
   `docs/architecture.md` projects ≈ 75 MB of vectors
   inside the 500 MB Supabase envelope. Comfortable for
   v0.1; revisit only if vectors exceed 10M.

## Consequences

### Positive
- Single mental model (everything is Postgres).
- One credential surface, one backup, one set of alerts.
- Cheaper to operate at small scale ($0 vs $0 + future
  Pinecone scale).

### Negative
- HNSW recall is sensitive to `m` and `ef_search`
  parameters; needs tuning during Phase 3 evals.
- Postgres connection pooling becomes the bottleneck if
  we scale to many concurrent users; Supabase pooler
  handles this for v0.1, but it's a known pinch point.
- Some operations (e.g., zero-downtime reindex) are
  more painful in Postgres than in a managed vector DB.

### Re-evaluation triggers
- Vectors exceed **10M** (well past the 500 MB
  Supabase envelope).
- HNSW query p95 exceeds **80 ms** at projected load.
- We add a second vector index (e.g., for image or
  table embeddings) and the relational schema starts to
  fight the vector schema.

## Alternatives Considered

- **Pinecone** — covered above. Rejected: extra system,
  extra credential, no relational join.
- **Qdrant Cloud free tier** — rejected: another
  managed service to monitor for the same gain as
  Pinecone.
- **Weaviate self-hosted** — rejected: ops burden
  unjustified at 5 users.
- **Local FAISS in-process** — rejected: per-container
  rebuild kills cold-start UX; no persistence story.

## Links

- `context/spec.md` §5.3 (SQL schema with vector column)
- `context/spec.md` §6 (stack table)
- `docs/architecture.md` §3 (storage topology)
- pgvector docs: https://github.com/pgvector/pgvector
