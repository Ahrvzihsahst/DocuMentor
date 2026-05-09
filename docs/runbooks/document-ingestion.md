# Runbook: document-ingestion incidents

**Service**: `apps/api` — RAG ingestion pipeline
**Last reviewed**: 2026-05-09
**Owner**: Biswajit (solo)
**Severity**: P1 Critical (cross-tenant leak, P0 reconciliation, pgvector saturation) | P2 High (high failure rate, stuck rows) | P3 Medium (contextual-prefix degradation)

---

## Overview

This runbook covers operational incidents in the DocuMentor document-ingestion pipeline: the path from `POST /api/documents/upload` through R2 upload, PDF parsing, chunking, contextual prefix, embedding, and pgvector write. It also covers the per-document delete Saga (`DELETE /api/documents/{id}`).

After following the steps in this runbook, the expected outcome is one of: (a) the underlying issue is resolved and the SLO is back in budget, or (b) escalation criteria below are met and the issue is tracked as a P1/P2 incident with a follow-up ticket. This runbook assumes solo operation; "escalate" means "stop the bleeding with an emergency response, then write up a post-mortem before the next deploy."

---

## Prerequisites

Before starting, confirm you have:

- [ ] Supabase project access (Mumbai region) and a `psql` client configured with `DATABASE_URL`
- [ ] Cloudflare R2 dashboard access; `wrangler` or `aws-cli` configured for the R2 bucket
- [ ] HF Space dashboard access; `huggingface-cli` token configured
- [ ] Inngest dashboard access (for stuck-event inspection)
- [ ] Inngest CLI installed (`pnpm dlx inngest-cli`) and configured for the production app
- [ ] Langfuse dashboard access (for ingestion trace inspection)
- [ ] Sentry dashboard access (for stack-trace inspection)
- [ ] Vercel dashboard access (for the Next.js proxy / frontend rollback)
- [ ] Better Stack dashboard access (for SLO + alert state)
- [ ] Local `psql` query templates from `apps/api/scripts/ops/` (pre-written diagnostic queries)

---

## Symptoms / Triggers

This runbook applies when you observe one or more of:

- Better Stack alert: `pgvector_storage_bytes > 6 GiB` (75% of Supabase Pro 8 GB) — see **Resolution C**
- Better Stack alert: `reconciliation_p0_total` rate > 0 over any 5-min window — see **Resolution D**
- Better Stack alert: ingestion failure rate > 10% over 30 min — see **Resolution A**
- User reports `failed` documents that worked before — see **Resolution A**
- Documents stuck in `ingesting` for > 5 min (janitor not converging) — see **Resolution B**
- Cross-tenant integration test fails on a PR (CI gate `cross_tenant_test_pass = 0`) — see **Resolution F (P0)**
- Sentry surge tagged `ingestion` — see **Resolution A**
- 502 `upload_failed` rate spikes — see **Resolution E** (R2 connectivity)
- Contextual-prefix-skipped rate > 10% sustained — see **Resolution G**

---

## Diagnosis Steps

Work through these steps in order. Each step tells you what to check and where to go next.

### Step 1: Verify the symptom and pull the failure-reason histogram

```bash
psql "$DATABASE_URL" -c "
SELECT failure_reason, count(*)
FROM documents
WHERE status = 'failed'
  AND created_at > now() - interval '1 hour'
GROUP BY failure_reason
ORDER BY count DESC;"
```

**Expected (healthy) output**: zero rows, or a small mix of `parse_error` (user-uploaded corrupt PDFs are normal background noise — cap of 1–2 per hour).

- If output shows `parse_error` dominating → cause is user-uploaded bad PDFs; spot-check one or two documents. Usually not a system incident. Track and move on.
- If output shows `embedding_oom` or `provider_unavailable` dominating → go to **Resolution A**.
- If output shows `pgvector_quota` → go to **Resolution C** (capacity incident).
- If output shows `ingestion_timeout` dominating → go to **Resolution B** (stuck rows / janitor).
- If output shows `unknown` dominating → check Sentry; this should be rare. Treat as Resolution A with elevated severity.

### Step 2: Cross-reference with the structlog stage histogram in Langfuse

Open the Langfuse "ingest_document" trace view, filter by `status = failed` and the affected time window. Look at which stage failed most often:

- `parse` → almost always user-uploaded corrupt PDF; benign.
- `chunk` → indicates a parser regression (text extraction is fine but chunker can't tokenize); look at recent merges to `apps/api/src/rag/chunker.py`.
- `contextual` → LLM provider issue; correlate with Langfuse provider-status panel; usually self-heals via the LiteLLM failover chain. If failover chain is exhausted, go to **Resolution G**.
- `embed` → embedding model OOM or load failure. Go to **Resolution A** with attention to HF Space memory metrics.
- `write` → pgvector / Supabase issue. Go to **Resolution C**.

### Step 3: Pull recent reconciliation events

```bash
# Search structlog (Better Stack log search) for "reconciliation_p0"
# in the affected time window.
```

Any non-zero `reconciliation_p0_total` is a Saga partial-failure. Two kinds:

- `kind=orphan_r2` — R2 has an object whose `documents` row never landed (R2.4a path). Janitor cleans these up within 5 min by re-attempting the R2 delete.
- `kind=orphan_db` — `documents` row exists but R2 object has been deleted (R11.2a path). Janitor finalizes within 5 min by completing the cascade.

If reconciliation events are **growing** rather than draining → janitor is not running. Go to **Resolution D**.

---

## Resolutions

### Resolution A: Generic ingestion failure surge (rate > 10% over 30 min)

**When to use**: Step 1 shows non-`pgvector_quota`, non-`ingestion_timeout` failures dominating.
**Risk level**: Medium — you may need to disable async ingestion temporarily.

```bash
# Step 1 — confirm the HF Space is healthy
curl -fsS https://documentor-api.hf.space/health
# Expected: {"status":"ok","embedder_loaded":true,"db":"connected","r2":"connected"}

# Step 2 — if embedder_loaded=false → Singleton load failed
#   Check HF Space logs for the startup lifespan trace. Most likely OOM at model load.
#   Restart the Space:
huggingface-cli space restart <space-id>

# Step 3 — if provider failures dominate, check LiteLLM failover health:
psql "$DATABASE_URL" -c "
SELECT model, count(*) FILTER (WHERE event_type='ingestion') AS ok,
       count(*) FILTER (WHERE event_type='ingestion' AND model IS NULL) AS skipped
FROM usage_events
WHERE created_at > now() - interval '30 minutes'
GROUP BY model;"
# A skipped count near total → all 3 providers failing simultaneously. Rare.
```

**Verify success**:
```bash
# Watch the failure rate for 10 min after intervention:
watch -n 60 'psql "$DATABASE_URL" -c "SELECT count(*) FROM documents WHERE status=\"failed\" AND created_at > now() - interval \"10 minutes\""'
```
Expected output: failure count drops back to baseline (≤ 2 per 10 min on the 5-user cohort).

**Rollback** (if Space restart makes things worse): the 25-min cron warmup will re-prime the container. If the Space is wedged, redeploy the prior commit:
```bash
gh workflow run deploy-api.yml -f ref=<prior-sha>
```

---

### Resolution B: Stuck `ingesting` rows / janitor not converging

**When to use**: documents older than 5 min still show `status='ingesting'`.
**Risk level**: Low — janitor is designed for exactly this.

```bash
# Step 1 — count stuck rows
psql "$DATABASE_URL" -c "
SELECT count(*) AS stuck
FROM documents
WHERE status='ingesting' AND created_at < now() - interval '5 minutes';"
```

If `stuck > 0` and growing, the janitor cron is not running.

```bash
# Step 2 — check Inngest dashboard for the janitor function
#   "stuck_row_janitor" should have a successful invocation in the last 5 min.
#   If not, trigger it manually from the Inngest dashboard or via the CLI:
inngest run --name stuck_row_janitor
```

**Verify success**:
```bash
# After the janitor runs:
psql "$DATABASE_URL" -c "
SELECT status, failure_reason, count(*)
FROM documents
WHERE created_at < now() - interval '5 minutes'
GROUP BY status, failure_reason;"
```
Expected: zero rows with `status='ingesting'` and `created_at` older than the most recent 5-min window. The previously-stuck rows now show `status='failed', failure_reason='ingestion_timeout'`.

---

### Resolution C: pgvector capacity warning / saturation

**When to use**: `pgvector_storage_bytes > 6 GiB` alert OR `failure_reason='pgvector_quota'` rows appearing.
**Risk level**: High — every new ingestion is failing for affected users.

```bash
# Step 1 — measure
psql "$DATABASE_URL" -c "
SELECT pg_size_pretty(pg_total_relation_size('chunks')) AS total,
       pg_size_pretty(pg_table_size('chunks')) AS table_only,
       count(*) AS chunk_count
FROM chunks;"
```

```bash
# Step 2 — identify heaviest documents
psql "$DATABASE_URL" -c "
SELECT d.id, d.title, count(c.id) AS chunks, pg_size_pretty(sum(octet_length(c.content) + octet_length(coalesce(c.contextual,'')))) AS bytes
FROM documents d
JOIN chunks c ON c.document_id = d.id
GROUP BY d.id, d.title
ORDER BY chunks DESC
LIMIT 10;"
```

**Resolutions in order of preference**:

1. **Drop the contextual prefix on the largest documents** (compact mode per `context/spec.md` §11):
   ```sql
   UPDATE chunks SET contextual = NULL WHERE document_id IN (...);
   -- Re-embed those chunks via the ingestion-rerun script:
   python apps/api/scripts/ops/reembed_documents.py --doc-ids <id1,id2,...>
   ```
2. **Upgrade Supabase Pro** (₹2K/mo, 8 GB Postgres). Provisioning takes ~5 min; no downtime.
3. **Re-chunk to drop the page-bound constraint** (only after escalation; reverses ADR-0006).

**Verify success**: pgvector storage drops below 75% threshold; new ingestions succeed.

**Rollback**: if the compact-mode update degrades retrieval, re-run the contextual-prefix backfill script with the original budget.

---

### Resolution D: Saga reconciliation events not draining

**When to use**: `reconciliation_p0_total` is non-zero AND growing (> 5 min sustained).
**Risk level**: P0 — DPDP exposure: orphan R2 objects that should have been deleted, or DB rows pointing to missing R2 objects. **Page Biswajit immediately if not resolved within 30 min.**

```bash
# Step 1 — list orphan R2 keys (logged by R2.4a)
# In Better Stack, search structlog for: event:"reconciliation_p0" AND kind:"orphan_r2"
# Each event carries the orphan r2_key.

# Step 2 — for each orphan R2 key, attempt the compensating delete manually:
aws s3 rm s3://documentor-pdfs/users/<user_id>/<document_id>.pdf --endpoint-url $R2_ENDPOINT

# Step 3 — list orphan DB rows (logged by R11.2a)
# In Better Stack, search structlog for: event:"reconciliation_p0" AND kind:"orphan_db"
# Each event carries (user_id, document_id).

# Step 4 — for each orphan DB row, complete the cascade:
psql "$DATABASE_URL" -c "
DELETE FROM documents WHERE id = '<document_id>' AND user_id = '<user_id>';
"
# (chunks cascade via FK)
```

**Verify success**:
```bash
# Re-run the listing query above; should return zero rows.
# Confirm the janitor's next run shows zero pending reconciliation events.
```

**Rollback**: not applicable — this is cleanup, not a deploy.

---

### Resolution E: 502 upload_failed surge (R2 connectivity)

**When to use**: upload-phase 502 rate > 5% sustained.
**Risk level**: Medium — users see error toasts; no data integrity impact.

```bash
# Step 1 — check Cloudflare R2 status
curl -fsS https://www.cloudflarestatus.com/api/v2/status.json | jq '.status'

# Step 2 — try a manual R2 round-trip from the Space
# (the deployed health check pings R2 connectivity):
curl https://documentor-api.hf.space/health/r2
```

If R2 is down regionally, no remediation is possible — wait for Cloudflare. Update the status banner on the frontend (`/legal/status`) to inform users.

If only DocuMentor's R2 client is failing, rotate the access key:
```bash
# Provision a new key in Cloudflare R2 dashboard, update the HF Space secret,
# restart the Space.
huggingface-cli space secrets set R2_ACCESS_KEY_ID <new>
huggingface-cli space secrets set R2_SECRET_ACCESS_KEY <new>
huggingface-cli space restart <space-id>
```

**Verify success**: the Space `/health/r2` returns 200; new uploads succeed.

---

### Resolution F: Cross-tenant integration test fails (CI gate) — P0

**When to use**: any CI run reports `cross_tenant_test_pass = 0` or `tests/integration/test_cross_tenant_isolation.py` fails on `main` or any feature branch.
**Risk level**: P0 critical — **never ship**. Block all merges until resolved.

```bash
# Step 1 — confirm the failure locally
cd apps/api
uv run pytest tests/integration/test_cross_tenant_isolation.py -xvs
```

```bash
# Step 2 — identify the offending query
# The test discovery scans apps/api/src/ for queries against `chunks` and asserts
# every one is exercised. The failure message names the file/line.
# Common cause: a new query in qa-agent or chat-ui spec missing `WHERE user_id = $1`.
```

**Resolution**:
1. Add `WHERE user_id = $1` to the offending query.
2. Re-run the integration test until green.
3. Do **not** modify or weaken the integration test itself to make it pass.
4. File a post-mortem entry; this should never reach `main`.

**Verify success**: integration test passes; PR is unblocked.

**Rollback**: if the offending query was in code already deployed to production, revert immediately on `main` (this is the one case where a `main` revert without a follow-up commit is justified — cross-tenant leak is an existential product risk).

---

### Resolution G: Contextual-prefix degradation

**When to use**: `contextual_prefix_skipped_total / total_chunks > 10%` sustained.
**Risk level**: P3 — recall regresses but ingestion succeeds. No data loss.

```bash
# Step 1 — identify the cause
# Inspect Langfuse "contextual.v1" spans in the affected window:
# - All marked failed → LLM provider is down across all 3 fallbacks (Gemini → Groq → Cerebras).
# - Mix of "budget_exceeded" → per-document budget cap is too low for the corpus shape.
```

If provider-down: this self-heals when providers recover. Track in `failover_attempt_total{provider}` metric. If sustained > 1 h, consider raising the per-document budget cap as a stopgap (`PLAN_LIMITS` config; redeploy required).

If budget-exceeded: examine `evals/golden_v1.jsonl` recall on the affected docs. If recall is acceptable without the prefix, no action. If recall regresses: raise the per-document budget cap and backfill the missing prefixes via `apps/api/scripts/ops/reembed_documents.py --backfill-contextual`.

**Verify success**: `contextual_prefix_skipped_total` rate returns below 10% over the next ingestion hour.

---

## Escalation

If you cannot resolve the issue after following this runbook:

1. **Escalate to**: Biswajit (solo operator). For a true P0 (cross-tenant leak, DPDP cascade failure with user-visible exposure):
   - Pause new uploads by toggling the upload-route maintenance mode (Vercel env var `MAINTENANCE_MODE=true`).
   - Notify all 5 invited users by email within 24 h per DPDP breach-notification reflex.
2. **Channel**: post-mortem template in `docs/incidents/{YYYY-MM-DD}-{slug}.md`.
3. **Bring with you**:
   - Which steps you ran and what their output was
   - Current `pgvector_storage_bytes`, `ingestion_success_total{status='failed'}`, `reconciliation_p0_total` values
   - Approximate time the issue started (UTC)
   - Any recent merges to `apps/api/src/rag/`, `apps/api/src/services/storage.py`, or `apps/api/migrations/`
   - Recent ADR changes (any change to ADR-0001 or ADR-0006 is suspicious)

---

## Post-Incident Actions

After the issue is resolved:

- [ ] Confirm `ingestion_success_total{status='failed'}` is back below 5% over a 30-min window
- [ ] Confirm `reconciliation_p0_total` rate is zero
- [ ] Confirm `pgvector_storage_bytes` is below the 75% threshold
- [ ] File an incident report at `docs/incidents/{YYYY-MM-DD}-{slug}.md` if severity was P0/P1
- [ ] Update this runbook if any step was inaccurate or missing — version the runbook in the same PR as the fix
- [ ] Create a follow-up ticket if a permanent fix is needed (e.g., new test, new alert, new automation)
- [ ] If a P0 cross-tenant or DPDP incident: notify users per DPDP breach-notification timeline (≤ 72 h)
- [ ] If a schema-rollback was performed: write/refresh the down-migration; verify locally before next deploy

---

## Related Resources

- Monitoring dashboard: Better Stack — DocuMentor production board (link TBD by `/spec-deploy`)
- Langfuse traces: `https://cloud.langfuse.com/project/<id>/traces?name=ingest_document`
- Sentry: tag `ingestion` filter
- Inngest dashboard: app `documentor`, functions `handle_ingest_requested` and `stuck_row_janitor`
- Related runbooks: (none yet — `qa-agent`, `quota-and-dpdp`, `observability-and-security` will add theirs)
- Architecture docs: `docs/architecture.md`, `.claude/specs/document-ingestion/design.md`
- ADRs: ADR-0001 (pgvector), ADR-0006 (page-bound chunking)

---

*Place this file in `docs/runbooks/`. Required by `/spec-deploy` per CLAUDE.md "Hard rules".*
