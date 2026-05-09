# Spec Execute Parallel Command

Execute all pending tasks for a feature by spawning multiple agents in parallel wherever tasks are independent, grouping dependent tasks into sequential waves.

## Usage
```
/spec-execute-parallel [feature-name]
```

## Overview

This command is the parallel counterpart to `/spec-execute`. Instead of executing one task at a time manually, it:

1. Reads all pending tasks — from `sub_tasks/` individual files if they exist, otherwise from `tasks.md`
2. Builds a dependency graph to determine which tasks are safe to run concurrently
3. Groups tasks into **waves** — each wave contains tasks that can run simultaneously
4. Executes each wave by spawning multiple agents **in a single message** (true parallelism)
5. Waits for all agents in a wave to finish before starting the next wave
6. Reports a full summary at the end

Each spawned agent follows the **exact same execution path** as `/spec-execute` for a single task — loading steering context, spec context, task details, implementing the task, marking it complete, and stopping.

> **Tip:** Run `/spec-split-tasks {feature-name}` before this command to pre-split `tasks.md` into the `sub_tasks/` folder. When `sub_tasks/` exists, each agent receives a focused, self-contained task file instead of the full task list, which reduces context noise and improves execution accuracy.

---

## Step 1: Load Context

Use the `Read` tool to load:
- Steering documents (skip any missing): `.claude/steering/product.md`, `.claude/steering/tech.md`, `.claude/steering/structure.md`
- Full specification: `.claude/specs/{feature-name}/requirements.md`, `.claude/specs/{feature-name}/design.md`
- All tasks: `.claude/specs/{feature-name}/tasks.md`

Store all three outputs. Every agent spawned in this session will receive them verbatim.

If no `feature-name` was provided:
- Check `.claude/specs/` for available specs
- If exactly one exists, use it automatically
- If multiple exist, list them and ask the user which one to use

**Check for sub_tasks/ folder:**

After resolving the feature name, check whether `.claude/specs/{feature-name}/sub_tasks/` exists.

- **If `sub_tasks/` exists**: set `TASK_SOURCE = sub_tasks`. Task data will be read from individual files in that folder (Step 2A).
- **If `sub_tasks/` does not exist**: set `TASK_SOURCE = tasks.md`. Task data will be parsed from the single `tasks.md` file (Step 2B).

Report which source is being used:
```
Task source: sub_tasks/ (8 task files found)
```
or
```
Task source: tasks.md (no sub_tasks/ folder — run /spec-split-tasks first for isolated per-agent context)
```

---

## Step 2: Parse All Pending Tasks

Use the path determined by `TASK_SOURCE` in Step 1.

---

### Step 2A — Reading from `sub_tasks/` (when TASK_SOURCE = sub_tasks)

List all `.md` files in `.claude/specs/{feature-name}/sub_tasks/`.

For each file, read the YAML frontmatter and extract:

| Field | Frontmatter key |
|-------|----------------|
| **Task ID** | `task_id` |
| **Description** | First heading `# Task {id} — {description}` |
| **Status** | `status` — skip this task if value is `complete` |
| **Output files** | `output_files` list |
| **Leveraged files** | `leverage_files` list |
| **Requirements** | `requirements` list |
| **Is a parent task** | `type: parent` |
| **Is a sub-task** | `type: sub-task` |
| **Parent task ID** | `parent_task_id` (not `none`) |
| **Explicit continuation** | Scan the task body for phrases: "continue from task", "extend task", "builds on task", "modify existing from task", "picks up from task" |
| **Full task body** | Everything after the frontmatter closing `---` in the file |

Only include tasks where `status: pending`. Skip any file where `status: complete`.

---

### Step 2B — Reading from `tasks.md` (when TASK_SOURCE = tasks.md)

Read `.claude/specs/{feature-name}/tasks.md` and extract every task that is **not yet checked off** (i.e., starts with `- [ ]`).

For each pending task, extract and record:

| Field | How to find it |
|-------|---------------|
| **Task ID** | The number after `- [ ]` (e.g., `1`, `2.1`, `4`) |
| **Description** | The text on the same line as the checkbox |
| **Output files** | Lines starting with `- File:` — these are files the task **writes to or creates** |
| **Leveraged files** | Lines starting with `_Leverage:_` — these are files the task **reads from** |
| **Requirements** | Lines starting with `_Requirements:_` |
| **Is a parent task** | True if the task ID is a plain integer AND sub-tasks with that integer prefix exist (e.g., task `4` is a parent if `4.1` or `4.2` exist in the list) |
| **Is a sub-task** | True if the task ID contains a dot (e.g., `4.1`, `4.2`) |
| **Explicit continuation** | True if the description or body contains phrases like "continue from task X", "extend task X", "modify existing from task X" |
| **Full task body** | The complete raw text of the task block from `tasks.md` |

---

## Step 3: Build the Dependency Graph

For every pair of pending tasks (A, B), task B **depends on** task A if ANY of the following are true:

### Rule 1 — Hierarchy
Task B is a sub-task of task A.
- B depends on A when A is a parent task and B's ID starts with A's ID followed by a dot.
- Example: Task `4.1` depends on task `4`; task `4.2` depends on task `4`. But `4.1` and `4.2` do NOT depend on each other unless another rule applies.

### Rule 2 — File Write Conflict
Both task A and task B write to the same output file.
- A task's output files are all `- File:` entries in its body.
- If `File: src/models/FeatureModel.ts` appears in both A and B, they conflict and must run sequentially (the lower-numbered task runs first).

### Rule 3 — Creation vs. Leverage Conflict
Task B leverages a file that task A **creates** (not just modifies).
- A task **creates** a file if the file did not exist before the feature spec and appears in its `- File:` entry.
- If task A creates `src/services/FeatureService.ts` and task B has `_Leverage: src/services/FeatureService.ts_`, then B depends on A.
- To determine if a file is new (created) vs. existing (modified): if the file path appears **only** in this spec's tasks (not referenced as leverage anywhere before it appears as an output), treat it as a creation.

### Rule 4 — Explicit Continuation
Task B explicitly says it continues from or extends task A.
- Detect phrases: "continue from task A", "extend task A", "builds on task A", "modify existing from task A", "picks up from task A".
- Task B depends on task A in this case.

### Rule 5 — Numeric Order Tie-breaker (Same File, Sequential Block)
If tasks A and B write to the **same file** and no other rule distinguishes order, the lower task ID runs first (e.g., task 2 before task 3).

---

## Step 4: Group Into Waves

Using the dependency graph, group pending tasks into waves using topological ordering:

```
Wave 1 = tasks with no pending dependencies
Wave 2 = tasks whose only dependencies are in Wave 1
Wave 3 = tasks whose only dependencies are in Waves 1-2
... and so on
```

**Rules for wave construction:**
- A task enters Wave N only when every task it depends on is in a previous wave
- Tasks within the same wave have no dependencies on each other
- Minimize the number of waves (maximize parallelism)

**Before executing, display the wave plan to the user:**

```
Parallel Execution Plan — {feature-name}
─────────────────────────────────────────
Wave 1 (parallel): Task 1, Task 5, Task 7
Wave 2 (parallel): Task 2, Task 6
Wave 3 (sequential): Task 3  ← depends on Task 2
Wave 4 (parallel): Task 4.1, Task 4.2
Wave 5 (sequential): Task 8  ← depends on Task 4.1, Task 4.2

Total: 8 tasks across 5 waves
Proceed? (yes / adjust)
```

Wait for the user to confirm or request adjustments before executing. If the user says "adjust", ask which tasks they want moved between waves or made sequential.

---

## Step 4.5: Conflict Scan & Worktree Isolation

Before spawning agents for any wave, run a final conflict scan that goes beyond the dependency graph (which only catches **declared** writes and explicit continuation). Implicit conflicts — two agents both adding imports to a barrel file, both modifying a shared types module, both registering a route — won't appear in the graph but will collide at execution.

### Conflict scan (per wave, before execution)

1. Collect every file each task in the wave will write to (`output_files`) **and** read from (`leverage_files`)
2. Flag the wave as conflict-prone if **any two tasks share a file** in either set, with special attention to:
   - Barrel / index files (`index.ts`, `__init__.py`, `mod.rs`)
   - Router / registry files (`routes.ts`, `urls.py`, `app.module.ts`)
   - Shared types or schema files (`types/index.ts`, `schema.prisma`, `*.proto`)
   - Test setup / fixture files
3. Surface the result to the user before executing:

```
Wave 2 conflict scan:
  ⚠ tasks 3 and 6 both reference src/types/index.ts (3 writes, 6 reads)
  ⚠ tasks 4 and 7 both write to src/router.ts

Recommended: enable worktree isolation for this wave.

Choose:
  isolate    — spawn each agent in its own git worktree, merge after wave
  split      — split wave 2 into 2a and 2b with conflicting tasks separated
  proceed    — run as-is (only safe if you've verified the conflicts are benign)
```

Wait for the user to choose before executing.

### Worktree isolation

When isolation is chosen, spawn each agent with `isolation: "worktree"`. Each agent runs against a temporary git worktree, so concurrent edits cannot collide.

After the wave completes, the orchestrator merges each worktree's changes back into the main worktree **in dependency order**, resolving any conflicts before the next wave starts. If a merge conflict cannot be auto-resolved, **halt the parallel run and surface the conflict to the user** — do not silently take either side.

### When to enable isolation by default

- Wave has ≥ 3 parallel agents
- Any task in the wave modifies a barrel/index, router/registry, or shared types module
- Any task in the wave reads a file that another task in the wave writes (Rule 3 should have caught this; treat as belt-and-braces)

### When isolation is unnecessary

- Wave has only one agent (sequential)
- All output files are unique and disjoint (typical greenfield feature with mostly new files)
- No shared cross-cutting files appear in any task's output set

---

## Step 5: Execute Waves

Process waves one at a time. For each wave:

### If the wave contains more than one task — Parallel Execution

Spawn all agents for the wave **in a single message** using the Task tool with `subagent_type: spec-task-executor`. Do not send them as separate messages — they must all be in one message so they run simultaneously.

Each agent invocation receives this prompt (fill in the specifics per task):

```
You are executing task {task-id} for the {feature-name} specification.
Follow the spec-task-executor agent protocol exactly.

## Steering Context
{PASTE THE COMBINED CONTENTS OF .claude/steering/product.md, tech.md, and structure.md HERE — skip any that don't exist}

## Specification Context
{PASTE THE COMBINED CONTENTS OF .claude/specs/{feature-name}/requirements.md AND design.md HERE}

## Task Details
{
  If TASK_SOURCE = sub_tasks:
    PASTE THE FULL CONTENTS OF .claude/specs/{feature-name}/sub_tasks/task-{file-id}.md HERE
    (the complete file — frontmatter + body)

  If TASK_SOURCE = tasks.md:
    PASTE FULL TASK BLOCK FOR THIS SPECIFIC TASK FROM tasks.md HERE
}

## Task Source
{
  If TASK_SOURCE = sub_tasks:
    "This task was loaded from sub_tasks/task-{file-id}.md.
     The frontmatter contains pre-parsed metadata (output_files, leverage_files, requirements).
     Use them directly — do not re-parse the body."

  If TASK_SOURCE = tasks.md:
    "This task was loaded from tasks.md. Parse File:, _Leverage:_, and _Requirements:_ lines
     from the body to identify output files, leverage files, and requirements."
}

## Instructions
- Implement ONLY task {task-id} — do not implement any other tasks
- Follow all project conventions from the steering documents
- Leverage existing code as specified in the task's _Leverage_ references
- Write clean, tested code following the design document
- After completing implementation, mark the task complete by editing `.claude/specs/{feature-name}/tasks.md`: change `- [ ] {task-id}.` to `- [x] {task-id}.`
- Confirm completion: state "Task {task-id} has been marked as complete"
- Stop after marking complete — do not proceed to other tasks
- Provide a brief summary of what was implemented
```

Wait for **all agents in the wave to return** before proceeding to the next wave.

### If the wave contains exactly one task — Sequential Execution

Invoke a single Task tool call with the same prompt as above. Wait for it to complete before moving on.

---

## Step 6: Handle Agent Results

After each wave completes, collect each agent's result and check:

- **Success**: Agent reported "Task X has been marked as complete" — record as done, then sync status:
  - If `TASK_SOURCE = sub_tasks`: open the corresponding sub-task file (`sub_tasks/task-{id}.md`), read its contents, replace the line `status: pending` with `status: complete` in the frontmatter, and write the file back. This keeps sub-task files in sync with the `tasks.md` checkboxes that the executing agent already updated.
- **Partial / Error**: Agent reported an issue, could not complete, or did not mark complete — record as failed. Do NOT update any sub-task file status for failed tasks.

If any task in a wave **failed**:
- Do not start the next wave automatically
- Report which tasks failed and why (use the agent's output)
- Ask the user how to proceed:
  - `retry` — re-run the failed task(s) before continuing
  - `skip` — skip the failed task(s) and continue with next wave (not recommended)
  - `stop` — halt the parallel run so the user can investigate manually

---

## Step 7: Final Summary Report

After all waves complete (or execution is stopped), output a full summary:

```
Parallel Execution Summary — {feature-name}
─────────────────────────────────────────────
Wave 1: ✅ Task 1 | ✅ Task 5 | ✅ Task 7
Wave 2: ✅ Task 2 | ✅ Task 6
Wave 3: ✅ Task 3
Wave 4: ✅ Task 4.1 | ✅ Task 4.2
Wave 5: ✅ Task 8

Result: 8/8 tasks complete
Status: All tasks implemented

Task source used: {sub_tasks/ | tasks.md}

Next steps:
- Run /spec-status {feature-name} to confirm overall spec progress
- Run your test suite to verify all tasks integrate correctly
- Address any failed tasks individually using /spec-execute {task-id} {feature-name}
- If tasks were read from sub_tasks/, you can edit individual task files and re-run
  /spec-execute-parallel to re-execute only the still-pending ones
```

---

## Critical Rules

### Parallelism Safety
- **NEVER** run two tasks that write to the same file in the same wave — this causes merge conflicts
- **NEVER** run a sub-task before its parent task has been marked complete
- **NEVER** run a task before a task it explicitly continues from has finished
- **ALWAYS** send all agents for a wave in a single message — not sequentially

### Fidelity to spec-execute
- Each agent uses the **spec-task-executor** agent — the same agent used by `/spec-execute`
- Each agent receives **full steering context** and **full spec context** — not just the task
- Each agent **marks the task complete** by editing `tasks.md` (`- [ ]` → `- [x]`) before stopping
- Each agent implements **only its assigned task** — nothing else

### User Control
- Always show the wave plan and get approval before executing
- Never skip the approval step even if all tasks appear independent
- Stop and report if any agent fails — do not silently continue
- Allow the user to request manual execution (`/spec-execute`) for any specific task at any time

### Scope
- Only execute tasks that are **pending**
  - When reading from `sub_tasks/`: skip files where frontmatter `status: complete`
  - When reading from `tasks.md`: skip lines starting with `- [x]`
- Do not re-execute tasks that a previous wave already completed in this session

---

## Examples

```
/spec-execute-parallel user-authentication
/spec-execute-parallel payment-gateway
/spec-execute-parallel                      ← auto-detects spec if only one exists
```

---

## When NOT to Use This Command

Use `/spec-execute` (single task) instead when:
- You want to review each task's code before the next one runs
- A previous parallel run had failures that need careful investigation
- The spec has only 1–2 tasks remaining
- Tasks are heavily sequential with no parallelism possible (the wave plan will tell you this)

## Recommended Workflow with sub_tasks/

For the best parallel execution experience, run commands in this order:

```
/spec-create {feature-name}           # generates tasks.md
/spec-split-tasks {feature-name}      # splits tasks.md → sub_tasks/*.md
/spec-execute-parallel {feature-name} # reads from sub_tasks/, builds waves, runs agents
```

If you run `/spec-execute-parallel` without splitting first, it falls back to `tasks.md` automatically — nothing breaks, but agents receive slightly more context noise (the full task list rather than a single focused file).
