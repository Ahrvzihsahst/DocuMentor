# PRD: {Feature Name}

**Version**: 1.0
**Date**: {YYYY-MM-DD}
**Author**: {name}
**Status**: {Draft | In Review | Approved | Archived}
**Related spec**: `.claude/specs/{feature-name}/` *(fill in when spec is created)*

---

## 1. Overview

### Problem Statement
What problem does this feature solve? Who experiences it, how often, and what does it cost them not to have this?

### Solution Summary
One paragraph describing the feature at a high level in user-facing terms. Not technical — describe what users will be able to do.

### Success Metrics

| Metric | Baseline | Target | How measured |
|--------|----------|--------|--------------|
| {metric} | {current value} | {goal} | {method} |

---

## 2. Background

- Why is this being prioritized now?
- What existing features or systems does this touch?
- Are there regulatory, compliance, or contractual drivers?
- What prior attempts were made, if any?

---

## 3. Users and Use Cases

### Primary Users

| User segment | Who they are | What they need |
|-------------|-------------|----------------|
| {segment} | {description} | {need} |

### Use Cases

#### Use Case 1: {Name}
- **Actor**: {who performs this action}
- **Trigger**: {what causes them to use this feature}
- **Goal**: {what they want to accomplish}
- **Success**: {what a good outcome looks like}
- **Failure**: {what happens if it goes wrong}

*(Add more use cases as needed)*

---

## 4. Requirements

### Must Have (P0 — launch blockers)
- [ ] {requirement} — *Acceptance: {how we verify this}*
- [ ] {requirement} — *Acceptance: {how we verify this}*

### Should Have (P1 — important but not blocking)
- [ ] {requirement} — *Acceptance: {how we verify this}*

### Nice to Have (P2 — if time allows)
- [ ] {requirement}

### Non-Functional Requirements

| Category | Requirement |
|----------|------------|
| Performance | {e.g., p95 response time < 200ms under N concurrent users} |
| Security | {e.g., all PII encrypted at rest, authentication required} |
| Availability | {e.g., 99.9% uptime, graceful degradation on dependency failure} |
| Accessibility | {e.g., WCAG 2.1 AA} |
| Scalability | {e.g., handle 10x current load without re-architecture} |

---

## 5. Out of Scope

What is explicitly NOT included in this version — and why.

- {excluded thing} — {reason}
- {excluded thing} — {reason}

---

## 6. Design and UX

- Link to design files or mockups if available
- Key UX principles for this feature
- States that need design attention: empty state, error state, loading state, edge cases

---

## 7. Dependencies and Risks

### Dependencies

| Dependency | Type | Owner | Status |
|------------|------|-------|--------|
| {team or system} | Blocks us / We block them | {owner} | {status} |

### Risks

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| {risk description} | H/M/L | H/M/L | {plan} |

---

## 8. Open Questions

| Question | Owner | Target date | Resolution |
|----------|-------|-------------|------------|
| {question} | {person} | {date} | *(fill when resolved)* |

---

## 9. Changelog

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | {date} | {author} | Initial draft |
