# Design Document

## Overview

[High-level description of the feature and its place in the overall system]

## Steering Document Alignment

### Technical Standards (tech.md)
[How the design follows documented technical patterns and standards]

### Project Structure (structure.md)
[How the implementation will follow project organization conventions]

## Code Reuse Analysis
[What existing code will be leveraged, extended, or integrated with this feature]

### Existing Components to Leverage
- **[Component/Utility Name]**: [How it will be used]
- **[Service/Helper Name]**: [How it will be extended]

### Integration Points
- **[Existing System/API]**: [How the new feature will integrate]
- **[Database/Storage]**: [How data will connect to existing schemas]

## Delta from Existing System

> Required if this design modifies any existing file or behaviour. For brand-new features with zero touch points in the existing codebase, write **"N/A — greenfield"** here and skip to Architecture.

This section forces explicit before/after framing for enhancement work. Every "Existing Component to Leverage" listed above must appear in the Touch Surface or Behaviour Delta below — or be explicitly listed under "What's NOT changing".

### Behaviour Delta

Describe every user-visible or system-observable behaviour this change alters:

| Behaviour | Before (today) | After (this change) | Trigger |
|-----------|----------------|---------------------|---------|
| [e.g., Login response shape] | Returns `{token}` | Returns `{token, refreshToken}` | Every login |
| [...] | | | |

If this change is purely internal with no observable behaviour shift, state that explicitly: "No user-visible behaviour change — internal refactor only."

### Invariants Preserved

What must continue to be true after this change? List every assumption in the existing system that this design must NOT violate:

- **[Invariant 1]:** [e.g., User records are never hard-deleted — soft-delete only, for GDPR compliance]
- **[Invariant 2]:** [e.g., Order numbers remain monotonically increasing per merchant]
- **[Invariant 3]:** [e.g., Webhook delivery is at-least-once; consumers must remain idempotent]

If you can't list any invariants, you don't yet understand the existing system well enough to change it safely. Grep the codebase for `TODO`, `HACK`, `DO NOT`, read relevant ADRs in `docs/adr/`, and check with whoever shipped the original code before proceeding.

### Touch Surface

| Category | Files |
|----------|-------|
| **Modified** (existing files this design changes) | `path/a.ts` — what changes; `path/b.ts` — what changes |
| **Added** (new files) | `path/new.ts` — purpose |
| **Deleted** (only if applicable) | `path/old.ts` — why removed and what replaces it |
| **Indirect impact** (files that import the modified ones — verify they don't break) | `path/caller.ts` — relationship |

The "Indirect impact" row is the most commonly skipped and the most dangerous to skip. Run a `grep -r` for every modified symbol/file before declaring this list complete.

### Callers and Compatibility

Who depends on the code being changed?

| Caller | Type | Compatibility plan |
|--------|------|---------------------|
| [e.g., Mobile app v3.x+] | External, deployed | Maintain old response shape until 2026-09 sunset |
| [e.g., webhook subscribers] | External, third-party | Versioned endpoint required |
| [e.g., AdminDashboard.tsx] | Internal | Updated in this spec (task #N) |

External or deployed callers (mobile apps, public APIs, third-party integrations) require an explicit Migration Plan below.

### Migration Plan

Required if data shape, API contract, or persistent storage format changes. Otherwise write "No migration needed — additive change."

- **Data migration:** [old shape → new shape; online backfill / lazy migration / dual-write / one-shot offline; how to verify success; how to roll back if migration fails partway]
- **API/contract migration:** [versioning approach; compatibility window length; sunset date; how external consumers will be notified]

### What's Explicitly NOT Changing

To prevent scope creep and clarify for reviewers, list anything a reasonable reader might assume changes but actually doesn't:

- [e.g., Auth middleware rate-limit logic remains unchanged]
- [e.g., Admin user creation flow is out of scope for this spec]
- [e.g., Existing email templates are not modified]

## Architecture

[Describe the overall architecture and design patterns used]

```mermaid
graph TD
    A[Component A] --> B[Component B]
    B --> C[Component C]
```

## Components and Interfaces

### Component 1
- **Purpose:** [What this component does]
- **Interfaces:** [Public methods/APIs]
- **Dependencies:** [What it depends on]
- **Reuses:** [Existing components/utilities it builds upon]

### Component 2
- **Purpose:** [What this component does]
- **Interfaces:** [Public methods/APIs]
- **Dependencies:** [What it depends on]
- **Reuses:** [Existing components/utilities it builds upon]

## Data Models

### Model 1
```
[Define the structure of Model1 in your language]
- id: [unique identifier type]
- name: [string/text type]
- [Additional properties as needed]
```

### Model 2
```
[Define the structure of Model2 in your language]
- id: [unique identifier type]
- [Additional properties as needed]
```

## Error Handling

### Error Scenarios
1. **Scenario 1:** [Description]
   - **Handling:** [How to handle]
   - **User Impact:** [What user sees]

2. **Scenario 2:** [Description]
   - **Handling:** [How to handle]
   - **User Impact:** [What user sees]

## Observability

### Metrics
- [Key SLIs: latency p50/p95/p99, error rate, throughput, saturation]
- [Where each is emitted from and how it's collected]

### Logs
- [Structured log fields and levels for this feature]
- [Sensitive-data considerations — what gets redacted]

### Traces
- [Spans to add and propagation context across service boundaries]

### Dashboards & Alerts
- [Link to dashboard once created]
- [Alert thresholds and the SLO they protect]

## Service Level Objectives

| SLI | Definition | SLO target | Error budget (30d) |
|-----|-----------|-----------|--------------------|
| Availability | [success / total requests] | [e.g., 99.9%] | [e.g., 43m / 30d] |
| Latency p95 | [endpoint or operation scope] | [e.g., < 250ms] | [budget] |
| [Other SLI] | [...] | [...] | [...] |

A feature without declared SLOs is unobservable in production. If you cannot define at least an availability and latency SLO, surface that as a blocker before moving to `/spec-tasks`.

## Architecture Decision Records

If this design includes a load-bearing decision (a new tech choice, a pattern that's hard to reverse, a tradeoff with long-term cost), record it as an ADR in `docs/adr/` using the template, then link it here:

- [ADR-XXX: Decision title](../../docs/adr/adr-XXX-decision-title.md)

## Rollout & Rollback

### Rollout strategy
- [Feature flag / canary / blue-green / direct]
- [Rollout stages and the success criteria for advancing each stage]

### Rollback plan
- [How to disable / revert this feature without data loss]
- [Reference the operational runbook in `docs/runbooks/{feature-name}.md` — required before `/spec-deploy` will run]

## Testing Strategy

### Unit Testing
- [Unit testing approach]
- [Key components to test]

### Integration Testing
- [Integration testing approach]
- [Key flows to test]

### End-to-End Testing
- [E2E testing approach]
- [User scenarios to test]
