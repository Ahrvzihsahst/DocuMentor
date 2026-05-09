# Spec Split Tasks Command

Split a feature's `tasks.md` into individual per-task files inside a `sub_tasks/` folder, making each task a standalone, self-contained document ready for isolated agent execution.

## Usage
```
/spec-split-tasks [feature-name]
```

## Why Split Tasks?

`tasks.md` is a single file containing all tasks sequentially. Splitting it gives you:

- **Isolated context per agent** — each spawned agent reads only its own task file, not the entire list
- **Fine-grained status tracking** — each file carries its own `status: pending | complete` in its header
- **Easier manual overrides** — edit or re-run a single task file without touching the main `tasks.md`
- **Required for `/spec-execute-parallel`** — when `sub_tasks/` exists, the parallel command reads from it instead of parsing `tasks.md` directly

The original `tasks.md` is **never modified** — it remains the canonical source. The `sub_tasks/` files are derived artifacts.

---

## Step 1: Resolve Feature Name

If `feature-name` was provided, use it.

If not:
- List all directories inside `.claude/specs/`
- If exactly one spec exists, use it automatically and inform the user
- If multiple exist, list them and ask the user to pick one
- If none exist, stop and tell the user to run `/spec-create` first

---

## Step 2: Check for Existing Sub-Tasks Folder

Check whether `.claude/specs/{feature-name}/sub_tasks/` already exists.

**If it exists and contains files:**

List the existing files and ask:

```
sub_tasks/ already exists for {feature-name} with {N} task files.

Options:
  overwrite   — delete existing files and regenerate from tasks.md
  merge       — only write files for tasks not already present, keep existing ones
  cancel      — stop without making any changes
```

Wait for user choice before proceeding.

**If it does not exist:** proceed directly to Step 3.

---

## Step 3: Load and Parse tasks.md

Read `.claude/specs/{feature-name}/tasks.md` in full.

Parse every task block. A task block begins at a line matching this pattern:

```
- [ ] {id}. {description}
- [x] {id}. {description}
```

Where `{id}` is a number (e.g., `1`, `2`, `4`) or a dotted number (e.g., `2.1`, `4.2`).

A task block ends at the line immediately before the next task block begins (or at end of file).

For each task block, extract:

| Field | Source |
|-------|--------|
| `task_id` | The number immediately after `- [ ]` or `- [x]` |
| `description` | Text on the same line after the task ID and period |
| `status` | `complete` if `- [x]`, `pending` if `- [ ]` |
| `parent_task_id` | If task ID contains a dot (e.g., `4.2`), the integer part (`4`) is the parent. If the parent ID exists as its own task block, record it here. Otherwise `none`. |
| `is_parent` | `true` if this task's ID is a plain integer AND at least one other task has an ID starting with this integer followed by a dot |
| `output_files` | All lines matching `- File: {path}` — the files this task writes to or creates |
| `leverage_files` | All lines matching `_Leverage: {paths}_` — existing files this task reads from |
| `requirements` | All lines matching `_Requirements: {refs}_` |
| `full_body` | The complete raw text of the task block, exactly as it appears in tasks.md |

---

## Step 4: Show Split Preview

Before creating any files, display a preview table:

```
Split Preview — {feature-name}
────────────────────────────────────────────────
File to create                  Task ID   Status   Type
sub_tasks/task-1.md             1         pending  atomic
sub_tasks/task-2.md             2         pending  atomic
sub_tasks/task-2-1.md           2.1       pending  sub-task (parent: 2)
sub_tasks/task-2-2.md           2.2       pending  sub-task (parent: 2)
sub_tasks/task-3.md             3         complete atomic
sub_tasks/task-4.md             4         pending  parent (has sub-tasks: 4.1, 4.2)
sub_tasks/task-4-1.md           4.1       pending  sub-task (parent: 4)
sub_tasks/task-4-2.md           4.2       pending  sub-task (parent: 4)

Total: 8 task files to create
Pending: 7 | Complete: 1 | Parents: 1 | Sub-tasks: 3

Proceed? (yes / cancel)
```

Wait for user confirmation before writing any files.

---

## Step 5: Create the sub_tasks/ Folder and Write Task Files

Create the directory `.claude/specs/{feature-name}/sub_tasks/` if it does not already exist.

For each parsed task, write a file using this naming rule:

| Task ID | File name |
|---------|-----------|
| `1` | `task-1.md` |
| `2` | `task-2.md` |
| `2.1` | `task-2-1.md` |
| `4.2` | `task-4-2.md` |

(Replace all dots in the task ID with dashes for the filename.)

### Sub-Task File Format

Each file must follow this exact structure:

```markdown
---
task_id: {task_id}
feature: {feature-name}
status: {pending|complete}
type: {atomic|parent|sub-task}
parent_task_id: {parent_task_id | none}
sub_tasks: [{comma-separated child IDs if parent, otherwise empty}]
output_files:
  - {file path}
leverage_files:
  - {file path}
requirements: [{requirement refs}]
---

# Task {task_id} — {description}

{full_body}
```

**Frontmatter rules:**
- `status` must be `pending` (if `- [ ]` in tasks.md) or `complete` (if `- [x]`)
- `type` must be one of: `atomic` (no dots, no children), `parent` (has sub-tasks), `sub-task` (has a dot in ID)
- `parent_task_id` is `none` for top-level tasks
- `sub_tasks` lists immediate children IDs for parent tasks, empty list otherwise
- `output_files` and `leverage_files` are lists; use empty list `[]` if none found
- `requirements` is a list of the requirement reference strings (e.g., `["1.1", "2.3"]`)

**Body rules:**
- The `{full_body}` is the exact text of the task block from `tasks.md`, reproduced verbatim
- Do not modify, reformat, or summarize the body — copy it exactly

### Example output file — `task-4-1.md`

```markdown
---
task_id: "4.1"
feature: user-authentication
status: pending
type: sub-task
parent_task_id: "4"
sub_tasks: []
output_files:
  - src/routes/authRoutes.ts
leverage_files:
  - src/middleware/auth.ts
  - src/middleware/errorHandler.ts
requirements: ["4.1"]
---

# Task 4.1 — Set up routing and middleware

- Configure application routes
- Add authentication middleware
- Set up error handling middleware
- _Leverage: src/middleware/auth.ts, src/middleware/errorHandler.ts_
- _Requirements: 4.1_
```

---

## Step 6: Validate the Split

After writing all files, run a quick self-check:

- Count files written vs tasks parsed — they must match exactly
- Confirm every task ID from `tasks.md` has a corresponding file in `sub_tasks/`
- Confirm no two files share the same task ID

If any mismatch is found, report the discrepancy and ask the user whether to re-run the split or leave it as-is.

---

## Step 7: Final Report

```
Split Complete — {feature-name}
────────────────────────────────────────────────
Created: .claude/specs/{feature-name}/sub_tasks/
Files written: 8

  task-1.md       Task 1  — Create core interfaces          [pending]
  task-2.md       Task 2  — Create base model class         [pending]
  task-2-1.md     Task 2.1 — Add validation methods         [pending]
  task-3.md       Task 3  — Add CRUD operations             [complete]
  task-4.md       Task 4  — Create API endpoints            [pending] (parent)
  task-4-1.md     Task 4.1 — Set up routing                 [pending]
  task-4-2.md     Task 4.2 — Implement CRUD endpoints       [pending]
  task-5.md       Task 5  — Add frontend components         [pending]

Source tasks.md: unchanged

Next steps:
- Run /spec-execute-parallel {feature-name} to execute tasks using parallel agents
  (the parallel command will now read from sub_tasks/ automatically)
- Edit any task file in sub_tasks/ to adjust scope before execution
- Run /spec-split-tasks {feature-name} again with "overwrite" to regenerate after editing tasks.md
```

---

## Critical Rules

- **Never modify `tasks.md`** — it is the source of truth; sub-task files are derived from it
- **Reproduce task body verbatim** — do not paraphrase, summarize, or restructure the content
- **File naming is deterministic** — always replace dots with dashes in the task ID for the filename
- **Status is derived from the checkbox** — `- [ ]` → `pending`, `- [x]` → `complete`; do not infer status from anything else
- **One file per task, no merging** — parent tasks and their sub-tasks each get their own file
- **Always preview before writing** — never write files without showing the preview table and getting approval

---

## Examples

```
/spec-split-tasks user-authentication
/spec-split-tasks payment-gateway
/spec-split-tasks                        ← auto-detects spec if only one exists
```

---

## Relationship to Other Commands

| Command | Relationship |
|---------|-------------|
| `/spec-create` | Creates `tasks.md` — run `/spec-split-tasks` after this |
| `/spec-execute-parallel` | Reads from `sub_tasks/` if it exists; run `/spec-split-tasks` first for best results |
| `/spec-execute` | Reads from `tasks.md` directly — unaffected by `sub_tasks/` |
| `/spec-status` | Reports task completion from `tasks.md` checkboxes — not from sub-task file frontmatter |
