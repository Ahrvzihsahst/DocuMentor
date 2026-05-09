# Spec Deploy Command

Deploy a completed spec to production through a staged rollout, with explicit gates and a rollback path.

## Usage
```
/spec-deploy [feature-name]
```

## Overview

This is the **post-merge phase** of the spec workflow. It runs after `/spec-execute` (or `/spec-execute-parallel`) has completed all tasks and the feature's PR has merged to `main`.

`/spec-deploy` does not write feature code. It orchestrates a controlled rollout:

1. **Verify deployment readiness** — all tasks complete, tests passing, runbook exists, SLOs declared
2. **Stage** — deploy to staging and validate against acceptance criteria
3. **Canary** — promote to a small percentage of production traffic
4. **Production** — full rollout once canary metrics are healthy
5. **Verify SLOs** — confirm the new feature is meeting its declared SLO targets
6. **Document** — record deployment outcome in the spec

Each gate requires explicit user confirmation. Never auto-promote between stages.

---

## Step 1: Verify Deployment Readiness

Run all of the following checks. If any fails, stop and report — do not proceed.

| Check | How to verify | Failure action |
|-------|---------------|----------------|
| All tasks complete | Every line in `.claude/specs/{feature-name}/tasks.md` starts with `- [x]` | Tell the user which tasks are still pending |
| PR merged to main | `gh pr list --state merged --search "{feature-name}"` returns the feature PR | Ask the user to merge first |
| Runbook exists | `docs/runbooks/{feature-name}.md` is present | **Hard fail.** Features without runbooks do not reach production. Tell the user to draft one using `docs/runbooks/runbook-template.md` |
| SLOs declared | `.claude/specs/{feature-name}/design.md` has a non-empty Service Level Objectives section | Strongly discourage proceeding; ask the user to amend the design first |
| CI green | Most recent main commit has all required checks passing (`gh run list --branch main --limit 1`) | Tell the user to wait for CI or fix the failing build |

If any check fails:
```
Cannot deploy {feature-name}:
- [list failing checks]

Resolve these and re-run /spec-deploy {feature-name}.
```

---

## Step 2: Stage Deployment

Coordinate the staging deploy. The exact command depends on the project's deploy tooling — read `tech.md` and `structure.md` for guidance, or ask the user for the staging deploy command if it isn't documented.

After staging:
- Run the feature against the acceptance criteria from `requirements.md`
- Spot-check observability — metrics emitting, logs structured, traces propagating
- Verify any new endpoint/UI surface manually

**Approval gate:** "Staging looks good — proceed to canary?"

Wait for explicit confirmation. Do not assume silence is approval.

---

## Step 3: Canary Deployment

Promote to a small slice of production (typical: 1%, 5%, or one region/cell). Document the canary configuration in the deployment log (Step 6).

Watch for at least one full traffic cycle (typically 10–30 minutes). Track:
- Error rate vs. baseline (per the SLOs in `design.md`)
- Latency p95 / p99 vs. SLO target
- Saturation of any new resource (DB connections, queue depth, memory)

**Auto-rollback rule:** if any SLI breaches its declared target during the canary window, immediately execute Step 5 (Rollback). Do not ask the user — rollback first, report after.

If the canary stays healthy:

**Approval gate:** "Canary metrics healthy — promote to full production?"

---

## Step 4: Production Rollout

Promote to 100% of production traffic. Continue watching SLOs for the next traffic cycle (typically 30 minutes minimum).

If SLIs hold, the feature is live. Proceed to Step 6.

If SLIs degrade post-rollout, execute Step 5 (Rollback).

---

## Step 5: Rollback (If Needed)

At any stage, if the rollout breaches an SLO, surfaces a user-visible regression, or the user requests stop:

1. Execute the rollback steps from `docs/runbooks/{feature-name}.md`
2. Confirm metrics return to baseline (watch for at least 10 minutes)
3. Open a bug to track root cause:
   ```
   /bug-create rollback-{feature-name}
   ```
4. Update the deployment log: `Status: rolled-back`, with the reason and timestamp

Do not retry deployment until the bug is fixed and a new spec or amendment is approved.

---

## Step 6: Document Outcome

Append a deployment log to `.claude/specs/{feature-name}/deployment.md`. Create the file if it doesn't exist:

```markdown
# Deployment Log: {feature-name}

## Attempt {N} — {YYYY-MM-DD}
- {timestamp} — Staged successfully
- {timestamp} — Canary at 5% — error rate +0.01%, p95 latency 180ms (SLO 250ms) ✓
- {timestamp} — Promoted to 100%
- {timestamp} — 24h SLO check: all targets met

### SLO compliance (first 24h)
| SLI | Target | Actual | Status |
|-----|--------|--------|--------|
| Availability | 99.9% | 99.97% | ✓ |
| p95 latency | < 250ms | 184ms | ✓ |

### Notes
{any observations, follow-ups, or anomalies worth recording}
```

If deployment was rolled back, record that attempt as failed and reference the bug ID opened in Step 5.

---

## Critical Rules

- **Never promote without explicit user approval at each gate.** Stage → Canary, Canary → Prod.
- **Never deploy a feature without a runbook in `docs/runbooks/`.** Hard fail in Step 1.
- **Never silence an SLO breach.** Auto-rollback during canary, then ask the user why.
- **Always document outcome.** Successful or not, write it to `deployment.md`.
- **Never skip stages.** Stage and canary exist for a reason; do not promote straight to prod even if "the change is small".

## Examples

```
/spec-deploy user-authentication
/spec-deploy payment-gateway
/spec-deploy                      ← auto-detects spec if only one is in a deployable state
```

## Next Steps

After successful deployment:
- Monitor SLOs for 7 days; record any incidents in the runbook
- If incidents occur, run `/bug-create` to track and `/spec-deploy` again after the fix lands
- Update `product.md` if this feature changes the product surface materially
- Consider writing a follow-up ADR if the deployment surfaced architectural lessons
