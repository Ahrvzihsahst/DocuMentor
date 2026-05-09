# Runbook: {Operation or Incident Name}

**Service**: {service or component this runbook covers}
**Last reviewed**: {YYYY-MM-DD}
**Owner**: {team or individual}
**Severity**: {P1 Critical | P2 High | P3 Medium | P4 Low}

---

## Overview

What does this runbook cover, and when should an operator use it?

Describe the operation or incident scenario in one paragraph. State what the expected outcome is after following this runbook.

---

## Prerequisites

Before starting, confirm you have:

- [ ] Access to {system or tool}
- [ ] Access to {system or tool}
- [ ] {environment variable or credential} configured
- [ ] Escalation contact for {team} if needed: {contact placeholder}

---

## Symptoms / Triggers

This runbook applies when you observe one or more of:

- {observable symptom — e.g., error rate above 5% in the payments service}
- {observable symptom — e.g., latency p99 above 2000ms}
- {monitoring alert name — e.g., "HighDatabaseConnectionPool"}

---

## Diagnosis Steps

Work through these steps in order. Each step tells you what to check and where to go next.

### Step 1: Verify the symptom

```bash
{command to check current state}
```

**Expected (healthy) output**: {what normal looks like}

- If output matches expected → this runbook may not apply. Check {other runbook or system} instead.
- If output is abnormal → go to Step 2.

### Step 2: Identify the root cause

```bash
{diagnostic command}
```

- If you see `{pattern A}` → cause is {X}. Go to **Resolution A**.
- If you see `{pattern B}` → cause is {Y}. Go to **Resolution B**.

### Step 3: {Additional diagnostic step if needed}

*(Add as many steps as the diagnosis requires)*

---

## Resolutions

### Resolution A: {Name}

**When to use**: {condition identified in diagnosis}
**Risk level**: Low / Medium / High — {brief note on what could go wrong}

```bash
# Step 1 — {what this does}
{command}

# Step 2 — {what this does}
{command}
```

**Verify success**:
```bash
{verification command}
```
Expected output: {what success looks like}

**Rollback** (if this resolution makes things worse):
```bash
{rollback command}
```

---

### Resolution B: {Name}

*(Same structure as Resolution A)*

---

## Escalation

If you cannot resolve the issue after following this runbook:

1. **Escalate to**: {team name or on-call rotation}
2. **Channel**: {Slack channel, PagerDuty policy, or phone tree}
3. **Bring with you**:
   - Which steps you ran and what their output was
   - Current system metrics or screenshots
   - Approximate time the issue started
   - Any recent deployments or config changes

---

## Post-Incident Actions

After the issue is resolved:

- [ ] Confirm service metrics have returned to normal baselines
- [ ] File an incident report if severity was P1 or P2
- [ ] Update this runbook if any step was inaccurate or missing
- [ ] Create a follow-up ticket if a permanent fix is needed

---

## Related Resources

- Monitoring dashboard: {link}
- Related runbooks: {links}
- Architecture docs: {links}
- On-call schedule: {link}

---

*Place this file in `docs/runbooks/`. Name it descriptively: `{service}-{operation}.md` — example: `payments-high-error-rate.md`.*
