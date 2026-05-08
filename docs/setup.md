# DocuMentor — Infrastructure & Account Setup

This document covers everything **you (the human)** need to set up outside of
code so the v0.1 stack works end-to-end. It complements `context/spec.md` §6
(stack table) and §11 (phase plan); the order below maps to those phases so you
only set up each service when the code that needs it is about to land.

> **Phase status snapshot (as of 2026-05-07)**
> - Phase 1 (Validation): in flight, offline.
> - Phase 2 (Architecture & ADRs): drafted; peer review outstanding.
> - **Phase 3 (Eval scaffold): code complete, runnable on a stub. The only
>   infra needed *right now* is GitHub + Google AI Studio (for the
>   `ragas-full` job to produce real LLM-judge scores when it next runs on
>   `main`).**
> - Phases 4–9: set up services as you reach each phase.

Use the checkboxes. Each section ends with **"What to put where"** so you do not
have to chase env-var names across files.

---

## 0. Local development prerequisites

These run on your laptop. Install once.

| Tool | Version | Purpose | Install |
|---|---|---|---|
| Git | latest | Source control | https://git-scm.com/downloads |
| Python | 3.12.x | Backend, evals | https://www.python.org/downloads/ |
| `uv` | latest | Python package manager (10–100× pip) | https://docs.astral.sh/uv/getting-started/installation/ |
| Node.js | 20 LTS | Frontend, promptfoo | https://nodejs.org/en/download |
| pnpm | latest | Node workspace manager | https://pnpm.io/installation |
| Docker Desktop | latest | HF Space image testing | https://www.docker.com/products/docker-desktop/ |
| `direnv` *(optional)* | latest | Auto-load `.env` per directory | https://direnv.net/docs/installation.html |
| GitHub CLI `gh` *(optional)* | latest | Manage Actions secrets from terminal | https://cli.github.com/ |

**Quick verification**

```bash
python --version       # 3.12.x
uv --version
node --version         # v20.x
pnpm --version
docker --version
git --version
```

---

## 1. GitHub repo

**Need by**: Phase 3 (today). The eval CI workflow already exists at
`.github/workflows/evals.yml` and will run automatically once the repo is on
GitHub.

- [ ] Create the GitHub repo (`documentor` or whatever name you prefer):
  https://github.com/new — keep it **private** for now.
- [ ] Push the existing local commits.
- [ ] Repo → **Settings → Branches → Add rule** for `main`:
  - Require pull request before merging.
  - Require status checks: `deepeval-unit`, `promptfoo-smoke`. Add `ragas-full`
    once the secrets in §3 below are in place (otherwise the job will skip
    Ragas LLM-judge metrics with a non-failing exit).
  - Require conversation resolution before merging.
- [ ] Repo → **Settings → Actions → General → Workflow permissions**: set
  **Read and write** (artifact uploads need write).
- [ ] **Settings → Secrets and variables → Actions → New repository secret**
  for each secret listed under §3, §4, §5, §10, and §11 below. The eval
  workflow currently expects `RAGAS_JUDGE_MODEL`, `GEMINI_API_KEY`, and
  optionally `GROQ_API_KEY`; the rest get added as later phases land.
- [ ] **Settings → Code security → Dependabot**: enable Dependabot version
  updates with a weekly schedule (per `context/spec.md` §8.1 LLM03 mitigation).

**What to put where**: nothing in `.env`; everything is set via the GitHub UI
or `gh` CLI:

```bash
gh secret set RAGAS_JUDGE_MODEL --body 'gemini/gemini-2.5-flash'
gh secret set GEMINI_API_KEY --body '<paste your key>'
```

Source: https://docs.github.com/en/actions/security-guides/encrypted-secrets

---

## 2. Domain name (defer until Phase 6 frontend MVP)

**Need by**: Phase 6.

- [ ] Register a domain. India-friendly registrars:
  - Cloudflare Registrar (at-cost): https://www.cloudflare.com/products/registrar/
  - Namecheap: https://www.namecheap.com/
- [ ] Decide on subdomains:
  - `app.documentor.in` → Vercel (Next.js)
  - `api.documentor.in` → HF Space (FastAPI), via Vercel proxy route
    (`/api/*` rewrites to keep auth/CORS sane)
  - `www.documentor.in` → marketing/landing
- [ ] DNS host: Cloudflare DNS (free, fast). Move nameservers to Cloudflare
  if your registrar is not Cloudflare.
- [ ] Add DNS records once Vercel + HF Space are deployed (records given by
  Vercel and HF dashboards in Phases 6 and 9).

**What to put where**: domain is just DNS; no env vars yet. Vercel and Clerk
will both need the canonical domain registered in their dashboards in Phase 6.

---

## 3. LLM provider keys

The LiteLLM router (`apps/api/src/core/llm_router.py` in Phase 5) reads these
keys at startup. All three providers below have free tiers that cover the
5-user v0.1 plan per `context/spec.md` §6.

### 3.1 Google AI Studio — Gemini 2.5 Flash (primary LLM)

**Need by**: Phase 3 (for `ragas-full` to produce LLM-judge scores) and
Phase 5 (for production generation).

- [ ] Sign in at https://aistudio.google.com/ with a Google account.
- [ ] Top-left → **Get API key** → **Create API key in new project**.
  Save the key — you will only see it once on creation; you can regenerate
  later.
- [ ] Free tier today: ~1,000 requests/day on Gemini 2.5 Flash; check the
  current limits at https://ai.google.dev/gemini-api/docs/rate-limits before
  Phase 5 launch.
- [ ] Read the **API quickstart**: https://ai.google.dev/gemini-api/docs

**What to put where**

| Place | Var name | Value |
|---|---|---|
| Local `.env` (apps/api) | `GEMINI_API_KEY` | the key |
| GitHub Actions secret | `GEMINI_API_KEY` | same key |
| GitHub Actions secret | `RAGAS_JUDGE_MODEL` | `gemini/gemini-2.5-flash` |
| HF Space secrets (Phase 9) | `GEMINI_API_KEY` | same key |

### 3.2 Groq Cloud — Llama 3.3 70B (failover LLM)

**Need by**: Phase 5.

- [ ] Sign up at https://console.groq.com/ with Google or email.
- [ ] **API Keys → Create API Key** → copy the value.
- [ ] Free tier: rate-limited but generous; current numbers at
  https://console.groq.com/docs/rate-limits.
- [ ] Docs: https://console.groq.com/docs/quickstart

**What to put where**

| Place | Var name | Value |
|---|---|---|
| Local `.env` (apps/api) | `GROQ_API_KEY` | the key |
| GitHub Actions secret | `GROQ_API_KEY` | same key |
| HF Space secrets (Phase 9) | `GROQ_API_KEY` | same key |

### 3.3 Cerebras Cloud — gpt-oss-120b (batch / contextual prefix)

**Need by**: Phase 4 (used by `apps/api/src/rag/contextual.py` for
contextual retrieval prefix generation per `context/spec.md` §5.4).

- [ ] Sign up at https://cloud.cerebras.ai/ (waitlist may apply; if so,
  defer this and use Gemini for contextual prefix temporarily).
- [ ] **API Keys → Create**.
- [ ] Free tier: ~1M tokens/day at the time of writing.
- [ ] Docs: https://inference-docs.cerebras.ai/

**What to put where**

| Place | Var name | Value |
|---|---|---|
| Local `.env` (apps/api) | `CEREBRAS_API_KEY` | the key |
| HF Space secrets (Phase 9) | `CEREBRAS_API_KEY` | same key |

### 3.4 Cohere — `rerank-v3.5` (reranker)

**Need by**: Phase 5 (rerank node in the LangGraph pipeline).

- [ ] Sign up at https://dashboard.cohere.com/ with email or Google.
- [ ] **API Keys → Trial Key** (free, rate-limited) → copy.
- [ ] **Verify the actual free-tier RPM cap with a 100-call burst test**
  before architecture lock-in — this is **Open Question #3** in
  `context/progress-tracker.md`. If rate-limited, fall back to local
  `bge-reranker-v2-m3` (Hugging Face model, runs on the HF Space CPU).
- [ ] Docs: https://docs.cohere.com/docs/rerank-overview

**What to put where**

| Place | Var name | Value |
|---|---|---|
| Local `.env` (apps/api) | `COHERE_API_KEY` | the key |
| HF Space secrets (Phase 9) | `COHERE_API_KEY` | same key |

---

## 4. Database & vector store: Supabase (Postgres + pgvector)

**Need by**: Phase 4. India data residency under DPDP Act 2023 makes this
non-negotiable.

- [ ] Sign up at https://supabase.com/ (GitHub login is fastest).
- [ ] **New project**:
  - Name: `documentor-prod` (or `-dev` for a dev project — see below).
  - **Region: `ap-south-1` (Mumbai)** — required for DPDP per
    `context/spec.md` §8.3.
  - Database password: generate and store in 1Password / Bitwarden.
  - Plan: Free (500 MB, then upgrade per `context/spec.md` §12).
- [ ] **SQL Editor → New query** → enable pgvector:

  ```sql
  CREATE EXTENSION IF NOT EXISTS vector;
  CREATE EXTENSION IF NOT EXISTS pgcrypto;  -- for gen_random_uuid()
  ```

- [ ] Run the schema from `context/spec.md` §5.3 (or wait for Alembic
  migrations in Phase 4).
- [ ] **Project Settings → Database**: copy the connection string
  (use the **transaction pooler** URL for serverless, **session pooler** for
  long-lived FastAPI). DocuMentor uses the session pooler.
- [ ] Run a second free project (`documentor-dev`) for local development
  unless you want to point local at prod. Free tier allows 2 active projects.
- [ ] Docs: https://supabase.com/docs

**What to put where**

| Place | Var name | Value |
|---|---|---|
| Local `.env` (apps/api) | `DATABASE_URL` | session-pooler connection string |
| Local `.env` (apps/api) | `SUPABASE_URL` | `https://<ref>.supabase.co` |
| Local `.env` (apps/api) | `SUPABASE_SERVICE_ROLE_KEY` | service_role key (server-side only) |
| HF Space secrets | `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | prod values |

> ⚠️ Never expose `SUPABASE_SERVICE_ROLE_KEY` to the browser. It bypasses
> Row-Level Security. Spec §8.2 invariant: only `NEXT_PUBLIC_*` vars are
> client-exposed.

---

## 5. Object storage: Cloudflare R2

**Need by**: Phase 4.

- [ ] Sign up at https://dash.cloudflare.com/sign-up (free Cloudflare account
  works).
- [ ] **R2 → Get Started** → enable R2 (requires payment method on file even
  for free tier; 10 GB / 1M Class A ops free).
- [ ] **Create bucket**:
  - Name: `documentor-pdfs`
  - Location: **Asia Pacific (APAC)** for India edge proximity.
  - Public access: **disabled** (PDFs are private; we serve via signed URLs).
- [ ] **Manage R2 API Tokens → Create API Token**:
  - Permissions: **Object Read & Write**, scoped to the bucket.
  - Save the **Access Key ID** and **Secret Access Key**.
- [ ] Note the **S3-compatible endpoint**:
  `https://<accountid>.r2.cloudflarestorage.com`
- [ ] Docs: https://developers.cloudflare.com/r2/

**What to put where**

| Place | Var name | Value |
|---|---|---|
| Local `.env` (apps/api) | `R2_ACCOUNT_ID` | from R2 dashboard |
| Local `.env` (apps/api) | `R2_ACCESS_KEY_ID` | from token creation |
| Local `.env` (apps/api) | `R2_SECRET_ACCESS_KEY` | from token creation |
| Local `.env` (apps/api) | `R2_BUCKET` | `documentor-pdfs` |
| Local `.env` (apps/api) | `R2_ENDPOINT` | S3-compatible endpoint |
| HF Space secrets | same five vars | prod values |

---

## 6. Auth: Clerk

**Need by**: Phase 6.

- [ ] Sign up at https://dashboard.clerk.com/ with GitHub or Google.
- [ ] **Create application**:
  - Name: `DocuMentor`.
  - Sign-in options: enable **Google** (primary), keep email/password off
    until needed.
- [ ] **User & Authentication → Multi-factor**: enable **TOTP** (per
  `context/spec.md` §8.2).
- [ ] **User & Authentication → Attack protection**: enable
  **Breached password detection** and **Bot protection**.
- [ ] **Customization → Domains**: add `app.documentor.in` once DNS is set up
  (Phase 6).
- [ ] **API Keys**: copy the **Publishable Key** and **Secret Key**.
- [ ] Free tier: 10K MAU. Docs: https://clerk.com/docs

**What to put where**

| Place | Var name | Value |
|---|---|---|
| Local `.env` (apps/web) | `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | publishable key |
| Local `.env` (apps/web) | `CLERK_SECRET_KEY` | secret key |
| Vercel project env | both vars | same keys, marked `Production` + `Preview` |
| Local `.env` (apps/api) | `CLERK_SECRET_KEY` | for JWT verification in `apps/api/src/api/deps.py` |
| HF Space secrets | `CLERK_SECRET_KEY` | same |

> Only `NEXT_PUBLIC_*` vars are safe in the browser. Spec §8.2 enforces this.

---

## 7. Frontend hosting: Vercel

**Need by**: Phase 6.

- [ ] Sign up at https://vercel.com/signup with GitHub.
- [ ] **Add New Project → Import** the GitHub repo.
- [ ] Framework preset: **Next.js**, root directory `apps/web`.
- [ ] **Environment Variables**: add the Clerk keys, Sentry DSN, and the
  FastAPI base URL (`API_BASE_URL=https://<space>.hf.space`).
- [ ] **Settings → Domains**: add `app.documentor.in`.
- [ ] **Settings → Git**: production branch `main`; preview deployments on
  every PR.
- [ ] Docs: https://vercel.com/docs

**What to put where**

| Place | Var | Value |
|---|---|---|
| Vercel env | `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | from §6 |
| Vercel env | `CLERK_SECRET_KEY` | from §6 (server-side routes only) |
| Vercel env | `API_BASE_URL` | HF Space URL from §8 |
| Vercel env | `NEXT_PUBLIC_SENTRY_DSN` | from §11 |

---

## 8. Backend hosting: Hugging Face Spaces

**Need by**: Phase 9.

- [ ] Sign up at https://huggingface.co/join.
- [ ] **New Space** → SDK: **Docker**, hardware: **CPU Basic** (16 GB RAM,
  free), visibility: Private.
- [ ] Connect the Space to a Git remote (HF gives a Git URL); the Space
  builds from `infra/docker/Dockerfile.space`.
- [ ] **Settings → Variables and secrets**: paste every API key listed in
  §3–§6, §10, §11 (and any future ones). Mark each as **Secret**.
- [ ] **Settings → Sleep time**: leave at default (HF Space sleeps after 48h
  of inactivity per ADR-0003). The cron pinger keeps it warm.
- [ ] Set up **Cron pinger** (GitHub Actions cron in
  `.github/workflows/keepalive.yml`, to be added in Phase 9): hit
  `/api/health` every 25 minutes.
- [ ] Docs: https://huggingface.co/docs/hub/spaces

**What to put where**: every secret from §3–§11 lands here as well, in
addition to local `.env` and GitHub Actions.

---

## 9. Background jobs: Inngest

**Need by**: Phase 4 (durable PDF ingestion) — or Phase 7 if you choose the
sync ingestion path for ≤50-page PDFs (this is **Open Question #4** in
`context/progress-tracker.md`; resolve in Phase 4 by measuring p95 ingestion
on 20 sample PDFs).

- [ ] Sign up at https://app.inngest.com/sign-up with GitHub.
- [ ] **Create Environment**: `production` and `development`.
- [ ] **Manage → Event Keys**: copy the `INNGEST_EVENT_KEY` for production.
- [ ] **Manage → Signing Key**: copy the `INNGEST_SIGNING_KEY`.
- [ ] Free tier: 50K function steps/month. Docs: https://www.inngest.com/docs

**What to put where**

| Place | Var | Value |
|---|---|---|
| Local `.env` (apps/api) | `INNGEST_EVENT_KEY`, `INNGEST_SIGNING_KEY` | dev keys |
| HF Space secrets | same vars | prod keys |

---

## 10. Rate limiting: Upstash Redis

**Need by**: Phase 7.

- [ ] Sign up at https://console.upstash.com/ with GitHub or Google.
- [ ] **Create Database**:
  - Type: Regional (Global is overkill for v0.1).
  - Region: **ap-south-1 (Mumbai)** to match Supabase.
  - Eviction: enable.
- [ ] Copy the **REST URL** and **REST Token** (TLS auth via Bearer).
- [ ] Free tier: 500K commands/month. Docs:
  https://docs.upstash.com/redis

**What to put where**

| Place | Var | Value |
|---|---|---|
| Local `.env` (apps/api) | `UPSTASH_REDIS_REST_URL` | REST URL |
| Local `.env` (apps/api) | `UPSTASH_REDIS_REST_TOKEN` | REST token |
| HF Space secrets | same vars | same |

---

## 11. Observability

### 11.1 Langfuse Cloud (LLM tracing + prompt registry)

**Need by**: Phase 5 (the chat path traces every LangGraph run; the prompt
registry is the source of truth for `apps/api/src/prompts/*.md`).

- [ ] Sign up at https://cloud.langfuse.com/.
- [ ] Choose region: **EU** (closest to India per Langfuse's current options;
  if Langfuse adds an APAC region later, migrate). Confirm with their docs at
  signup time, since this affects DPDP scoping for trace data.
- [ ] **Settings → API Keys**: create a new project key pair (`pk-...` and
  `sk-...`).
- [ ] **Prompts**: import each version of the answer / contextual prompt as
  the corresponding `apps/api/src/prompts/*.md` file lands.
- [ ] Free tier: 50K observations/month. Docs: https://langfuse.com/docs

**What to put where**

| Place | Var | Value |
|---|---|---|
| Local `.env` (apps/api) | `LANGFUSE_PUBLIC_KEY` | `pk-...` |
| Local `.env` (apps/api) | `LANGFUSE_SECRET_KEY` | `sk-...` |
| Local `.env` (apps/api) | `LANGFUSE_HOST` | `https://cloud.langfuse.com` |
| HF Space secrets | same three vars | same |

### 11.2 Sentry (error + performance monitoring)

**Need by**: Phase 7.

- [ ] Sign up at https://sentry.io/signup/.
- [ ] **Create Project** for each: `documentor-web` (Next.js) and
  `documentor-api` (FastAPI / Python).
- [ ] Copy each project's **DSN** from **Settings → Client Keys**.
- [ ] Set **Sample Rate** to 0.5 in production (controls cost).
- [ ] Free tier: 5K errors/month. Docs: https://docs.sentry.io/

**What to put where**

| Place | Var | Value |
|---|---|---|
| Vercel env | `NEXT_PUBLIC_SENTRY_DSN` | web project DSN |
| Local `.env` (apps/api) | `SENTRY_DSN` | api project DSN |
| HF Space secrets | `SENTRY_DSN` | same |

### 11.3 Better Stack (alerting)

**Need by**: Phase 9 (the production faithfulness alert in
`context/spec.md` §7.4 fires here).

- [ ] Sign up at https://betterstack.com/.
- [ ] **Uptime → Heartbeats**: create a heartbeat URL for the nightly
  Langfuse LLM-as-judge job; if it doesn't ping in 26 hours, page you.
- [ ] **Logs**: optional in v0.1; defer.
- [ ] Free tier: enough for 5-user v0.1. Docs:
  https://betterstack.com/docs

**What to put where**

| Place | Var | Value |
|---|---|---|
| GitHub Actions secret | `BETTERSTACK_HEARTBEAT_URL` | heartbeat URL |

---

## 12. Phase 1 only: Carrd landing page + waitlist

**Need by**: Phase 1 (current).

- [ ] Sign up at https://carrd.co/ ($19/year for the Pro plan that allows
  custom domains and Mailchimp/Notion form embeds; free plan also fine for
  pure waitlist).
- [ ] Build a one-page site:
  - Hero, problem statement, three value bullets from
    `context/project-overview.md` §Goals.
  - Single CTA: "Join the waitlist" — capture email.
- [ ] Pipe form submissions to a Notion database, Google Sheet, or Mailchimp
  list (whichever is fastest).
- [ ] Point `www.documentor.in` at Carrd via CNAME once DNS is set up (§2).
- [ ] **Phase 1 gate**: ≥30 waitlist emails OR ≥3 founding-user LOIs before
  Phase 4 starts (per `context/progress-tracker.md`).

No env vars; this is fully external.

---

## 13. Phase 9.5+ (v0.2): Dodo Payments (deferred)

**Need by**: v0.2 paid launch only. Skip for v0.1.

- Sign-up: https://dodopayments.com/ (Merchant of Record, India-friendly,
  handles UPI, GST, global tax).
- Plans table is in `context/spec.md` §9.2.
- Webhook signature verification is mandatory per `context/spec.md` §8.2.

Defer the entire account creation until v0.1 ships and you have ≥3 users
asking to pay.

---

## 14. DPDP Act 2023 compliance setup

**Need by**: Phase 8 (must be live before the first invite).

- [ ] **Privacy policy** at `https://documentor.in/legal/privacy`. Must
  cover:
  - What data is collected (email, document content, query content, traces).
  - Where it is stored (Supabase Mumbai, R2 APAC, Langfuse EU).
  - Retention (audit log 90 days post-deletion; chats indefinite until user
    deletes).
  - User rights under DPDP (access, correction, erasure, grievance).
  - Lawful basis: contract performance + consent (analytics).
- [ ] **DPA / Terms of Service** at `https://documentor.in/legal/terms`.
- [ ] **DPO contact email**: `dpo@documentor.in` (set up via Cloudflare Email
  Routing or Google Workspace, whichever is in place for the domain).
- [ ] **DPDP consent** captured at signup (Clerk `unsafe_metadata.consent_at`
  field is sufficient until a dedicated `users.consent_at` column lands per
  `context/spec.md` §5.3).
- [ ] **"Delete all my data"** endpoint live (Phase 8 deliverable).

Templates / further reading:
- DPDP Act 2023 official text:
  https://www.meity.gov.in/data-protection-framework
- Privacy policy structure (general): https://gdpr.eu/privacy-notice/
  (DPDP follows similar shape; adapt the legal language for India).

---

## 15. Local `.env` files — full layout

Two `.env` files at v0.1, one per app. Both are gitignored. Use `.env.example`
files (committed) as templates.

### `apps/web/.env.local` *(landed in Phase 6)*

```
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_test_...
CLERK_SECRET_KEY=sk_test_...
API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_SENTRY_DSN=https://...@sentry.io/...
```

### `apps/api/.env` *(landed in Phase 4)*

```
# LLM providers
GEMINI_API_KEY=...
GROQ_API_KEY=...
CEREBRAS_API_KEY=...
COHERE_API_KEY=...

# DB
DATABASE_URL=postgresql://postgres:...@aws-0-ap-south-1.pooler.supabase.com:5432/postgres
SUPABASE_URL=https://<ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=...

# Storage
R2_ACCOUNT_ID=...
R2_ACCESS_KEY_ID=...
R2_SECRET_ACCESS_KEY=...
R2_BUCKET=documentor-pdfs
R2_ENDPOINT=https://<accountid>.r2.cloudflarestorage.com

# Auth
CLERK_SECRET_KEY=sk_test_...

# Background jobs
INNGEST_EVENT_KEY=...
INNGEST_SIGNING_KEY=...

# Rate limiting
UPSTASH_REDIS_REST_URL=https://...upstash.io
UPSTASH_REDIS_REST_TOKEN=...

# Observability
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://cloud.langfuse.com
SENTRY_DSN=https://...@sentry.io/...

# Misc
ENVIRONMENT=development
LOG_LEVEL=info
```

---

## 16. Secrets matrix (where every secret lives)

| Secret | Local `.env` | Vercel | HF Space | GitHub Actions |
|---|:-:|:-:|:-:|:-:|
| `GEMINI_API_KEY` | ✅ apps/api | — | ✅ | ✅ |
| `GROQ_API_KEY` | ✅ apps/api | — | ✅ | ✅ |
| `CEREBRAS_API_KEY` | ✅ apps/api | — | ✅ | — |
| `COHERE_API_KEY` | ✅ apps/api | — | ✅ | — |
| `RAGAS_JUDGE_MODEL` | optional | — | — | ✅ |
| `DATABASE_URL` | ✅ apps/api | — | ✅ | — |
| `SUPABASE_URL` | ✅ apps/api | — | ✅ | — |
| `SUPABASE_SERVICE_ROLE_KEY` | ✅ apps/api | — | ✅ | — |
| `R2_*` (5 vars) | ✅ apps/api | — | ✅ | — |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | ✅ apps/web | ✅ | — | — |
| `CLERK_SECRET_KEY` | ✅ both | ✅ | ✅ | — |
| `INNGEST_EVENT_KEY` | ✅ apps/api | — | ✅ | — |
| `INNGEST_SIGNING_KEY` | ✅ apps/api | — | ✅ | — |
| `UPSTASH_REDIS_REST_URL` | ✅ apps/api | — | ✅ | — |
| `UPSTASH_REDIS_REST_TOKEN` | ✅ apps/api | — | ✅ | — |
| `LANGFUSE_PUBLIC_KEY` | ✅ apps/api | — | ✅ | — |
| `LANGFUSE_SECRET_KEY` | ✅ apps/api | — | ✅ | — |
| `LANGFUSE_HOST` | ✅ apps/api | — | ✅ | — |
| `NEXT_PUBLIC_SENTRY_DSN` | ✅ apps/web | ✅ | — | — |
| `SENTRY_DSN` (api) | ✅ apps/api | — | ✅ | — |
| `BETTERSTACK_HEARTBEAT_URL` | — | — | — | ✅ |

> Only `NEXT_PUBLIC_*` vars are safe in the client bundle (spec §8.2). Every
> other key MUST stay server-side.

---

## 17. Phase-keyed setup checklist (do these in order)

### Phase 1 — Validation (today)

- [x] Local dev tooling installed (§0).
- [ ] Carrd landing page live (§12).
- [ ] Waitlist destination wired (Notion / Sheet / Mailchimp).
- [ ] 8 user calls scheduled with target-segment CAs / CSs / lawyers.
- [ ] Domain name registered (§2) — optional in Phase 1; needed by Phase 6.

### Phase 2 — Architecture peer review

- [ ] Architecture doc + 5 ADRs reviewed by 1 peer.

### Phase 3 — Eval scaffold (running today on stub)

- [ ] GitHub repo pushed (§1).
- [ ] Branch protection on `main` configured (§1).
- [ ] Secrets `RAGAS_JUDGE_MODEL` and `GEMINI_API_KEY` set in GitHub Actions
  so the `ragas-full` job emits LLM-judge scores instead of skipping (§1, §3.1).

### Phase 4 — RAG backbone

- [ ] Supabase project + pgvector enabled (§4).
- [ ] R2 bucket + API token (§5).
- [ ] Cerebras key for contextual retrieval (§3.3).
- [ ] Cohere key (§3.4) — and run the 100-call burst test (Open Question #3).
- [ ] Inngest dev environment (§9) if going async-only on ingestion.
- [ ] Replace `TODO_DOC_*` paths in `evals/golden_v1.jsonl` with real public
  PDFs (carry-over from Phase 3, see `context/progress-tracker.md`).
- [ ] Commit `evals/baseline.json` so the §7.4 regression deltas gate against
  a real baseline.

### Phase 5 — LangGraph + FastAPI

- [ ] Langfuse Cloud project + keys (§11.1).
- [ ] Groq key (§3.2).
- [ ] Prompts registered in Langfuse from `apps/api/src/prompts/`.

### Phase 6 — Frontend MVP

- [ ] Domain DNS pointed at Cloudflare (§2).
- [ ] Clerk app + Google OAuth + MFA + breached-password (§6).
- [ ] Vercel project linked to repo, env vars set (§7).
- [ ] DNS record `app.documentor.in` → Vercel.

### Phase 7 — Observability + security

- [ ] Sentry projects (§11.2).
- [ ] Upstash Redis Mumbai (§10).
- [ ] Inngest production environment (§9) if not already.

### Phase 8 — Hardening + DPDP

- [ ] Privacy policy live at `/legal/privacy` (§14).
- [ ] DPA at `/legal/terms` (§14).
- [ ] `dpo@documentor.in` email routable (§14).
- [ ] DPDP consent captured at signup (§14).
- [ ] "Delete all my data" endpoint shipped + tested (code).

### Phase 9 — Deploy + 5 friendly users

- [ ] HF Space created with all secrets (§8).
- [ ] DNS record `api.documentor.in` → HF Space (or Vercel proxy route).
- [ ] Better Stack heartbeat for nightly LLM-judge job (§11.3).
- [ ] GitHub Actions secret `BETTERSTACK_HEARTBEAT_URL`.
- [ ] Send 5 invites.

---

## 18. Pre-launch verification (before the first invite)

A 10-minute smoke that proves the full stack is wired up:

1. `curl -sf https://app.documentor.in/api/health` returns 200.
2. Sign up via Google → Clerk redirects → DocuMentor dashboard loads.
3. Upload a 10-page test PDF → status reaches `ready` in ≤30 s.
4. Ask "what is this document about?" → answer streams within 1.5 s of TTFT,
   completes within 5 s, citation pill renders, click pill scrolls PDF
   viewer to correct page.
5. **Cross-tenant test** (the spec §8.1 LLM02 mitigation): seed a second
   user, upload a different PDF, verify user A cannot retrieve user B's
   chunks. CI's `cross_tenant_isolation_test` (Phase 7 deliverable) is the
   automated version of this.
6. Settings → "Delete all my data" → confirm R2 + pgvector + Langfuse
   purge within 24 h.
7. Trigger 11 questions in 1 minute → 10th passes, 11th returns 429.
8. Disable Gemini key → verify Groq failover transparently picks up.
9. Visit Sentry → confirm no unresolved P0/P1 errors from the past hour of
   self-testing.
10. Visit Langfuse → confirm every chat call has a trace with prompt version
    + cost + latency.

---

## 19. Cost ceiling alerts

All providers offer billing caps or alerts. Even though v0.1 is fully on free
tiers, a misconfigured retry loop can blow through a free quota in minutes.
Set these defensively:

- **Google AI Studio** — no billing alerts on free tier (it just stops
  serving). Plan: track quota in Langfuse and alert via Better Stack.
- **Cloudflare** — billing alert at $5 (you should never hit this):
  https://dash.cloudflare.com/billing/notifications
- **Vercel Hobby** — no upgrade path that costs without your consent; safe.
- **Supabase Free** — same; the database becomes read-only at quota.
- **Langfuse / Sentry / Upstash / Inngest** — all free-tier; service degrades
  but nothing auto-bills.
- **Groq / Cerebras / Cohere** — same.

---

## 20. References

- Engineering spec: `context/spec.md`
- Architecture doc: `docs/architecture.md`
- ADRs: `docs/adr/0001` … `0005`
- Progress tracker: `context/progress-tracker.md`
- DPDP Act 2023: https://www.meity.gov.in/data-protection-framework
- OWASP LLM Top 10: https://owasp.org/www-project-top-10-for-large-language-model-applications/

---

*Update this doc whenever a new service or env var lands. Lockstep with
`context/spec.md` §6 and §10 — if you change the stack, change both files in
the same PR.*
