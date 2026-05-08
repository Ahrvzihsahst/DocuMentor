# ADR-0003: Host the FastAPI backend on Hugging Face Spaces (Docker), not Render Free

- **Status**: Accepted
- **Date**: 2026-05-07
- **Deciders**: Biswajit
- **Supersedes**: —
- **Superseded by**: —

## Context

DocuMentor's backend needs:

- A long-running Python process (FastAPI + Uvicorn).
- ~600 MB of resident memory for `bge-base-en-v1.5`
  embedding weights cached on startup.
- Sub-second cold-token latency (the streaming UX
  budget is 1.5 sec p95 for first token; an
  unrecoverable cold start blows that budget).
- A free-tier sweet spot at v0.1 (no paid hosting).
- Docker-based deploys (we package PyMuPDF + system
  fonts + Python deps).

Three free-tier hosts were on the table:

- **Render Free** — free Web Service, sleeps after
  **15 minutes idle** with **~50 second cold start**;
  no Docker on the free tier (only buildpacks).
- **Fly.io free allowance** — generous but the free
  allowance has been tightening; small machines
  (256 MB) require quantized models or shared memory
  tricks to fit `bge-base`.
- **Hugging Face Spaces (Docker, CPU Basic)** — 16 GB
  RAM, sleeps only after **48 hours of zero traffic**,
  cold start **10–30 sec**, Docker first-class, secrets
  managed by HF.

## Decision

Host the FastAPI backend on **Hugging Face Spaces**
using a Docker Space on the **CPU Basic** tier (16 GB
RAM). The Dockerfile lives at
`infra/docker/Dockerfile.space`. A GitHub Actions cron
pings `/health` every 25 minutes to keep the container
warm during active development.

## Rationale

1. **Cold start matters for streaming UX.** Render's
   ~50 sec cold start would routinely blow the 1.5 sec
   first-token budget. HF Spaces' 10–30 sec cold start
   is also too slow on a true cold path, but a 25-min
   cron ping holds the container in the warm pool
   indefinitely during dev and v0.1 production
   (5 users; usage is steady enough).
2. **16 GB RAM is plenty.** `bge-base-en-v1.5` fits in
   ~600 MB; FastAPI workers fit comfortably; no need to
   evict and reload model weights between requests.
3. **Docker without paying.** Render's Docker support
   is paid-tier only. HF Spaces ships Docker Spaces as
   a free product.
4. **Secrets managed.** HF Space secrets cover
   Supabase URL, R2 keys, Gemini key, etc. No need to
   wire a separate secret store.
5. **Sleep semantics are forgiving.** 48 hours of
   silence is rare for an active product; Render's
   15-minute sleep is a foot-gun.

## Consequences

### Positive
- Free-tier hosting that doesn't compromise the
  streaming-latency contract.
- Docker-native; the same image runs locally and in
  prod.
- Generous RAM headroom for model caching.

### Negative
- HF Spaces is "AI-niche" infrastructure; expect
  occasional platform-level quirks compared to
  general-purpose hosts.
- The cron-ping warm-keeper is a small operational
  hack; if it fails (GitHub Actions outage), the next
  request pays a 10–30 sec cold start.
- HF Space build logs are less ergonomic than
  Render's; debugging build failures takes a couple
  more clicks.
- HF Spaces has historically gated some features
  behind organization upgrades; v0.1 fits the free
  individual envelope but this could change.

### Re-evaluation triggers
- Cold-token p95 exceeds 1.5 sec for two weeks running
  even with the cron ping.
- Concurrent user count exceeds what a single CPU
  Basic can serve (no clear number; likely > 30
  active concurrent users).
- HF tightens the Docker Space free tier.
- We add GPU-bound work (e.g., local reranker that
  benefits from CUDA) — at that point ZeroGPU on HF
  Spaces is a natural upgrade path; Render would
  require a paid plan with GPU support.

## Alternatives Considered

- **Render Free** — rejected: 15-min sleep + ~50 sec
  cold start kills streaming UX; no free Docker.
- **Render paid ($7/mo Web Service)** — kept as a
  fast-failover option if HF Spaces becomes painful.
  $7/mo is a non-event by then.
- **Fly.io free allowance** — rejected: 256 MB
  machines too small for `bge-base`; scaling up costs
  money fast.
- **Railway** — rejected: free tier ended; minimum
  paid plan is more than the project's $0 budget for
  v0.1.
- **Self-hosted on a $5 VPS** — rejected: ops burden
  unjustified at 5 users; Supabase + R2 + HF Space is
  already three managed dependencies.

## Links

- `context/spec.md` §6 (stack table)
- `docs/architecture.md` §4 (deployment topology)
- `docs/architecture.md` §6.2 (alerts including cron-ping
  failure)
- HF Spaces docs: https://huggingface.co/docs/hub/spaces
