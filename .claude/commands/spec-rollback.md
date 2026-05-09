# Spec Rollback Command

Roll a feature spec back to a previous phase, deleting subsequent phase documents so the phase can be re-run cleanly.

## Usage
```
/spec-rollback [feature-name] [target-phase]
```

`target-phase` is one of: `requirements`, `design`, `tasks`

Rolling back to a phase means:
- That phase's document is **deleted** so it can be regenerated fresh
- All documents from later phases are also deleted
- The spec returns to the state just before that phase was started

---

## Phase Cascade

| Roll back to | Files deleted |
|-------------|---------------|
| `requirements` | `requirements.md`, `design.md`, `tasks.md`, `sub_tasks/` folder, `review.md` |
| `design` | `design.md`, `tasks.md`, `sub_tasks/` folder, `review.md` |
| `tasks` | `tasks.md`, `sub_tasks/` folder, `review.md` |

Files from earlier phases are **always kept**. Rolling back to `design` never touches `requirements.md`.

---

## Step 1: Resolve Arguments

**Feature name** — if not provided:
- List specs in `.claude/specs/`
- If exactly one exists, use it; if multiple, ask the user which one

**Target phase** — if not provided, ask:
```
Which phase do you want to roll back to?

  requirements  — delete requirements, design, tasks, sub_tasks, review
  design        — delete design, tasks, sub_tasks, review  (keeps requirements)
  tasks         — delete tasks, sub_tasks, review          (keeps requirements + design)
```

---

## Step 2: Show the Deletion Plan

Before touching any files, show exactly what will happen:

```
Rollback Plan — {feature-name} → {target-phase}
────────────────────────────────────────────────────
Files to DELETE:

  .claude/specs/{feature-name}/design.md         ✓ exists
  .claude/specs/{feature-name}/tasks.md           ✓ exists
  .claude/specs/{feature-name}/sub_tasks/         ✓ exists (8 files)
  .claude/specs/{feature-name}/review.md          ✗ not found (skip)

Files to KEEP:

  .claude/specs/{feature-name}/requirements.md    ✓ kept unchanged

⚠ Source code already written by /spec-execute is NOT removed by this command.
  Use git to revert any implementation changes separately.

Confirm rollback? (yes / cancel)
```

Wait for explicit **"yes"** before proceeding. Any other response cancels with no changes made.

---

## Step 3: Execute the Rollback

After "yes":
1. Delete each file listed in the plan (skip files marked "not found")
2. For `sub_tasks/`, delete all files inside it and the directory itself
3. Report each deletion as it happens

---

## Step 4: Final Report

```
Rollback complete — {feature-name}
────────────────────────────────────────────────
Deleted:
  ✓ design.md
  ✓ tasks.md
  ✓ sub_tasks/ (8 files removed)
  — review.md (skipped — not found)

Kept:
  ✓ requirements.md

Current spec state: Phase 1 complete — requirements approved

Next step: /spec-design {feature-name}
```

---

## Critical Rules

- **Never delete without showing the plan and receiving explicit "yes"**
- **Never touch files outside `.claude/specs/{feature-name}/`**
- **Never roll forward** — this command only moves backward through phases
- **Never delete a file from an earlier phase** — rolling back to `design` keeps `requirements.md`
- **Source code is not touched** — only spec documents are managed by this command

## Important Note on Source Code

This command rolls back **spec documents only**. If `/spec-execute` or `/spec-execute-parallel` already wrote code to your project, that source code is **not removed**. You must use `git` to revert those changes before re-running the spec phases. The `git diff` or `git log` output for the feature branch will show what was implemented.

## Examples

```
/spec-rollback user-authentication design
/spec-rollback payment-gateway tasks
/spec-rollback                           ← interactive — asks for both arguments
```
