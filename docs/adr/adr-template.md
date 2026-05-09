# ADR-{NUMBER}: {Short Title}

**Date**: {YYYY-MM-DD}
**Status**: {Proposed | Accepted | Deprecated | Superseded by ADR-N}
**Deciders**: {names or roles of people involved in the decision}

---

## Context

What is the issue motivating this decision?

Describe the forces at play — technical, business, or organizational. These forces are often in tension. Be specific: what constraints exist, what requirements must be met, what tradeoffs are unavoidable.

## Decision

What is the change we are proposing or have agreed to implement?

State it clearly and directly using active voice: "We will use X" not "X was chosen."

## Considered Options

| Option | Summary | Why not chosen |
|--------|---------|----------------|
| Option A | Brief description | Reason rejected |
| Option B | Brief description | Reason rejected |
| **Chosen: Option C** | Brief description | — (this is the decision) |

## Rationale

Why is this the best option given the context?

- How does it satisfy the constraints in Context?
- What tradeoffs are accepted, and why are they acceptable?
- Reference any data, benchmarks, or prior art that informed the decision.

## Consequences

### Positive
- {expected benefit}
- {expected benefit}

### Negative
- {accepted tradeoff}
- {known limitation}

### Risks and Mitigations

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| {description} | High / Medium / Low | {plan} |

## Implementation Notes

Specific guidance for implementing this decision, if applicable.

- File structure changes required
- Migration steps for existing code or data
- Dependencies to add or remove
- Configuration changes needed

## Review Date

If this decision should be revisited after a specific event or timeframe (e.g., "review after 6 months", "revisit if load exceeds 10k req/s"), note it here.

---

*Place this file in `docs/adr/`. Name it `ADR-{NUMBER}-{short-title}.md` — example: `ADR-001-use-postgresql.md`.*
