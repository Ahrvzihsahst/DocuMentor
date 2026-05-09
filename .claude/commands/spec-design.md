# Spec Design Command

Create or update the design document for a feature spec (Phase 2 of the spec workflow).

## Usage
```
/spec-design [feature-name]
```

## Overview

This is **Phase 2** of the spec workflow. It can be run:
- Standalone after `/spec-create` completes Phase 1 (requirements)
- To redo the design after requirements have changed

**Requires**: `.claude/specs/{feature-name}/requirements.md` must already exist.

---

## Step 1: Load Context

Use the `Read` tool to load:
- Steering documents (skip any missing): `.claude/steering/product.md`, `.claude/steering/tech.md`, `.claude/steering/structure.md`
- The spec under construction: `.claude/specs/{feature-name}/requirements.md`
- Spec templates: `.claude/templates/requirements-template.md`, `.claude/templates/design-template.md`, `.claude/templates/tasks-template.md`

If no `feature-name` was provided:
- Check `.claude/specs/` for available specs
- If exactly one exists, use it automatically
- If multiple exist, ask the user which one

If `requirements.md` does not exist for the resolved feature, stop and tell the user:
```
requirements.md not found for {feature-name}.
Run /spec-create {feature-name} to start from Phase 1.
```

---

## Step 2: Codebase Research (MANDATORY — do not skip)

Before writing a single line of the design, investigate the existing codebase:

- **Map existing patterns**: Find data models, API patterns, component structures relevant to this feature
- **Cross-reference with tech.md**: Ensure planned patterns align with documented standards
- **Catalog reusable utilities**: Find validation functions, helpers, middleware, hooks, base classes
- **Review architecture patterns**: Understand how current features are structured end-to-end
- **Verify against structure.md**: Confirm planned file locations follow project conventions
- **Identify integration points**: Map exactly where the new feature connects to existing auth, DB, APIs

Record findings — they feed directly into the Code Reuse Analysis section of the design.

---

## Step 3: Create the Design Document

Load the design template by using the `Read` tool on `.claude/templates/design-template.md`.

Follow the template structure exactly. The design must include all of these sections:

| Section | What it contains |
|---------|-----------------|
| Overview | What this design covers; alignment with steering documents |
| Code Reuse Analysis | Existing files/components this feature will leverage (from Step 2 research) |
| Delta from Existing System | Behaviour delta, invariants preserved, touch surface, callers/compatibility, migration plan, out-of-scope — **required for any change touching existing files**; mark "N/A — greenfield" for brand-new features |
| Architecture | Mermaid diagram of system/component relationships |
| Component Definitions | Each new file/module: its responsibility, public interface, dependencies |
| Data Models | Schemas, TypeScript interfaces, database tables, or data classes |
| API Contracts | Endpoint signatures, request/response shapes, status codes (if applicable) |
| Error Handling Strategy | How errors are caught, typed, logged, and surfaced to callers |
| Observability | Metrics (SLIs), structured logs, traces, dashboards, alerts |
| Service Level Objectives | SLO targets and error budgets for the feature's SLIs |
| Architecture Decision Records | Links to ADRs in `docs/adr/` for any load-bearing decision in this design |
| Rollout & Rollback | Deploy strategy (flag / canary / direct) and revert procedure (links runbook) |
| Testing Strategy | Unit, integration, and E2E test plan for this feature |

**Rules when writing:**
- Build on existing patterns — do not invent new conventions when existing ones fit
- Follow tech.md — use the documented stack, not alternatives
- Follow structure.md — place files where the project expects them
- Every component in the design must trace back to at least one requirement in `requirements.md`
- Mermaid diagrams are required — not optional
- **Fill in the Delta section** for any change that touches existing files — Behaviour Delta, Invariants Preserved, Touch Surface (including indirect impact), Callers/Compatibility, Migration Plan, and Out-of-scope. The `spec-design-validator` will fail designs that have "Existing Components to Leverage" entries with no corresponding Delta accounting. For brand-new features with zero existing touch points, mark this section "N/A — greenfield"
- **Write an ADR** in `docs/adr/` for any decision that is load-bearing or hard to reverse (new tech, expensive tradeoff, long-term coupling). Link it from the design's Architecture Decision Records section
- **Declare SLOs.** Every feature needs at least an availability and latency SLO. A feature without SLIs is unobservable in production and will be rejected at `/spec-deploy` Step 1
- **Draft the runbook.** If this feature exposes any new operational surface that could page someone, draft `docs/runbooks/{feature-name}.md` from `docs/runbooks/runbook-template.md` before merging — `/spec-deploy` hard-fails without it

---

## Step 4: Validate Design

Invoke the `spec-design-validator` agent:

```
Use the spec-design-validator agent to validate the design document for {feature-name}.

The agent should:
1. Read .claude/specs/{feature-name}/design.md
2. Read .claude/specs/{feature-name}/requirements.md for coverage verification
3. Validate technical soundness, architecture quality, template compliance
4. Check that ALL requirements from requirements.md are addressed in the design
5. Verify alignment with tech.md and structure.md
6. Rate overall quality: PASS, NEEDS_IMPROVEMENT, or MAJOR_ISSUES

If MAJOR_ISSUES or NEEDS_IMPROVEMENT: apply the feedback and re-validate before presenting to user.
```

Only present the design to the user after validation is PASS or after documented improvements are made.

---

## Step 5: Approval Gate

Present the validated design with a brief summary:
- How many existing files will be reused (from Code Reuse Analysis)
- The Mermaid architecture diagram
- A flat list of new files that will be created

Ask: **"Does the design look good? If so, we can move on to creating the implementation tasks."**

**CRITICAL**: Do not proceed without an explicit affirmative — "yes", "approved", "looks good", or equivalent. If the user gives feedback, revise and ask again.

---

## Step 6: Next Steps

After approval:
```
Design approved and saved to .claude/specs/{feature-name}/design.md

Next step: /spec-tasks {feature-name}
  Creates the atomic task breakdown from this design.
```

---

## Critical Rules

- **Never skip codebase research** — a design that ignores existing code will produce bad tasks
- **Never proceed without explicit user approval**
- **Always validate before presenting** — the user should not see an unvalidated design
- **Follow exact template structure** — all sections are required

## Examples

```
/spec-design user-authentication
/spec-design payment-gateway
```
