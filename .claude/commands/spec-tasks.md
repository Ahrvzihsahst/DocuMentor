# Spec Tasks Command

Create or update the implementation task breakdown for a feature spec (Phase 3 of the spec workflow).

## Usage
```
/spec-tasks [feature-name]
```

## Overview

This is **Phase 3** of the spec workflow. It can be run:
- Standalone after `/spec-design` completes Phase 2
- To regenerate tasks after the design has changed

**Requires**: Both `.claude/specs/{feature-name}/requirements.md` and `.claude/specs/{feature-name}/design.md` must already exist.

---

## Step 1: Load Context

Use the `Read` tool to load:
- Steering documents (skip any missing): `.claude/steering/product.md`, `.claude/steering/tech.md`, `.claude/steering/structure.md`
- The spec under construction: `.claude/specs/{feature-name}/requirements.md`, `.claude/specs/{feature-name}/design.md`
- Spec templates: `.claude/templates/requirements-template.md`, `.claude/templates/design-template.md`, `.claude/templates/tasks-template.md`

If no `feature-name` was provided, auto-detect or ask.

Check prerequisites:
- Missing `requirements.md` → tell user to run `/spec-create {feature-name}` first
- Missing `design.md` → tell user to run `/spec-design {feature-name}` first

---

## Step 2: Generate Atomic Task List

Load the tasks template by using the `Read` tool on `.claude/templates/tasks-template.md`.

Break the approved design into atomic, executable coding tasks. Every task **must** meet all of these:

| Criterion | Requirement |
|-----------|------------|
| File scope | Touches 1–3 related files maximum |
| Time box | Completable in 15–30 min by an experienced developer |
| Single purpose | One clear, testable outcome |
| Exact files | Explicit `- File: {exact/path/to/file.ext}` for every file touched |
| Traceability | At least one `_Requirements: X.Y_` reference |
| Leverage | `_Leverage: path/to/file_` for every existing file it reads from |

**Task format:**
```
- [ ] {id}. {description — under 100 characters}
  - File: {exact/path/to/file.ext}
  - {implementation detail}
  - {implementation detail}
  - _Leverage: path/to/existing/file.ts_
  - _Requirements: 2.1, 2.3_
```

**Coverage requirements (non-negotiable):**
- Every component in `design.md` → at least one task
- Every requirement in `requirements.md` → covered by at least one task
- Every layer with new business logic → at least one test task

**Ordering:**
1. Foundation (types, interfaces, schemas)
2. Data layer (models, repositories)
3. Business logic (services)
4. API/controller layer
5. UI/frontend layer
6. Integration and E2E tests

---

## Step 3: Validate Tasks

Invoke the `spec-task-validator` agent:

```
Use the spec-task-validator agent to validate the task breakdown for {feature-name}.

The agent should:
1. Read .claude/specs/{feature-name}/tasks.md
2. Read requirements.md and design.md for coverage verification
3. Validate each task: file scope (≤3 files), time box (15-30 min), single purpose, exact paths
4. Check ALL requirements from requirements.md are covered by tasks
5. Check ALL design components from design.md have corresponding implementation tasks
6. Verify _Requirements:_ and _Leverage:_ references are accurate (files actually exist)
7. Rate overall quality: PASS, NEEDS_IMPROVEMENT, or MAJOR_ISSUES

If not PASS: break down broad tasks, add missing coverage, fix references. Re-validate before presenting.
```

Only present tasks to the user after validation is PASS or after documented improvements are made.

---

## Step 4: Approval Gate

Present the validated task list with:
- Total task count
- Count by layer (foundation, data, service, API, UI, tests)
- Any tasks flagged as sequentially dependent (same-file conflicts)

Ask: **"Do the tasks look good? Each task should be atomic and implementable independently."**

**CRITICAL**: Do not proceed without explicit approval. If feedback is given, revise and re-validate before asking again.

---

## Step 5: Post-Approval Options

After approval, ask:

**Sub-task split:**
```
Would you like to split tasks into individual sub-task files for /spec-execute-parallel? (yes/no)
```
- Yes → run the same logic as `/spec-split-tasks {feature-name}`:
  - Parse each task block from `tasks.md`
  - Create `.claude/specs/{feature-name}/sub_tasks/` directory
  - Write one `task-{id}.md` file per task (dots in IDs become dashes)
  - Each file: YAML frontmatter (task_id, feature, status, type, output_files, leverage_files, requirements) + verbatim task body
  - Confirm how many files were created

---

## Critical Rules

- **Never skip validation** — the user must not see an unvalidated task list
- **Never proceed without explicit approval**
- **Every task needs an exact file path** — vague references like "update the service" are not acceptable
- **Full coverage is mandatory** — every requirement and every design component must appear in at least one task
- **Follow exact template structure**

## Examples

```
/spec-tasks user-authentication
/spec-tasks payment-gateway
```
