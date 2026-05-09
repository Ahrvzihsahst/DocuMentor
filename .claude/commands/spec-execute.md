# Spec Execute Command

Execute specific tasks from the approved task list.

## Usage
```
/spec-execute [task-id] [feature-name]
```

## Phase Overview
**Your Role**: Execute tasks systematically with validation

This is Phase 4 of the spec workflow. Your goal is to implement individual tasks from the approved task list, one at a time.

## Instructions

**Execution Steps**:

**Step 1: Load Context**

Use the `Read` tool to load:
- Steering documents (skip any missing): `.claude/steering/product.md`, `.claude/steering/tech.md`, `.claude/steering/structure.md`
- Specification: `.claude/specs/{feature-name}/requirements.md`, `.claude/specs/{feature-name}/design.md`
- Tasks list: `.claude/specs/{feature-name}/tasks.md` — locate the block for task `{task-id}` (the line starting with `- [ ] {task-id}.` plus its indented sub-bullets) and use that as the "specific task details"

**Check for sub_tasks/ file (Fix 2):**

After resolving the feature name and task ID, check whether `.claude/specs/{feature-name}/sub_tasks/` exists and contains a file for this task.

- Task ID `1` → look for `sub_tasks/task-1.md`
- Task ID `2.1` → look for `sub_tasks/task-2-1.md` (dots replaced with dashes)
- Task ID `4` → look for `sub_tasks/task-4.md`

**If the sub-task file exists:**
- Read it in full (frontmatter + body)
- Check frontmatter `status:` — if `complete`, report "Task {task-id} is already marked complete in sub_tasks/task-{id}.md" and ask if the user wants to re-execute anyway
- Use the frontmatter fields (`output_files`, `leverage_files`, `requirements`) directly — do not re-parse the body for these
- Use the full file content as the Task Details in Step 2

**If the sub-task file does not exist:**
- Use the task block from `tasks.md` as usual (the `- [ ] {task-id}.` line plus its indented sub-bullets)

**Step 2: Execute with Agent**
Use the `spec-task-executor` agent:
```
Use the spec-task-executor agent to implement task {task-id} for the {feature-name} specification.

## Steering Context
[PASTE THE COMBINED CONTENTS OF .claude/steering/product.md, tech.md, and structure.md HERE — skip any that don't exist]

## Specification Context
[PASTE THE COMBINED CONTENTS OF .claude/specs/{feature-name}/requirements.md AND design.md HERE]

## Task Details
[
  If sub_tasks/task-{file-id}.md exists:
    PASTE THE FULL CONTENTS OF THAT FILE HERE (frontmatter + body)
    Note: frontmatter fields output_files, leverage_files, requirements are pre-parsed — use them directly.

  Otherwise:
    PASTE THE TASK BLOCK FROM .claude/specs/{feature-name}/tasks.md HERE
    (the line starting with "- [ ] {task-id}." plus all its indented sub-bullets)
]

## Instructions
- Implement ONLY the specified task: {task-id}
- Follow all project conventions and leverage existing code
- Mark the task complete by editing .claude/specs/{feature-name}/tasks.md — change `- [ ] {task-id}.` to `- [x] {task-id}.`
- If a sub_tasks/task-{file-id}.md file exists, also update its frontmatter: change "status: pending" to "status: complete"
- Provide a completion summary
```


3. **Task Execution**
   - Focus on ONE task at a time
   - If task has sub-tasks, start with those
   - Follow the implementation details from design.md
   - Verify against requirements specified in the task

4. **Implementation Guidelines**
   - Write clean, maintainable code
   - **Follow steering documents**: Adhere to patterns in tech.md and conventions in structure.md
   - Follow existing code patterns and conventions
   - Include appropriate error handling
   - Add unit tests where specified
   - Document complex logic

5. **Validation**
   - Verify implementation meets acceptance criteria
   - Run tests if they exist
   - Check for lint/type errors
   - Ensure integration with existing code

6. **Task Completion Protocol**
When completing any task during `/spec-execute`:
   1. **Mark task complete** by using the `Edit` tool on `.claude/specs/{feature-name}/tasks.md`: change the line for this task from `- [ ] {task-id}.` to `- [x] {task-id}.` (preserve everything after the task ID unchanged). If `sub_tasks/task-{file-id}.md` exists for this task, also flip its frontmatter `status: pending` → `status: complete`.
   2. **Confirm to user**: State clearly "Task X has been marked as complete"
   3. **Stop execution**: Do not proceed to next task automatically
   4. **Wait for instruction**: Let user decide next steps




## Critical Workflow Rules

### Task Execution
- **ONLY** execute one task at a time during implementation
- **CRITICAL**: Mark completed tasks by editing tasks.md (`- [ ]` → `- [x]`) before stopping
- **ALWAYS** stop after completing a task
- **NEVER** automatically proceed to the next task
- **MUST** wait for user to request next task execution
- **CONFIRM** task completion status to user

### Requirement References
- **ALL** tasks must reference specific requirements using _Requirements: X.Y_ format
- **ENSURE** traceability from requirements through design to implementation
- **VALIDATE** implementations against referenced requirements

## Task Selection
If no task-id specified:
- Look at tasks.md for the spec
- Recommend the next pending task
- Ask user to confirm before proceeding

If no feature-name specified:
- Check `.claude/specs/` directory for available specs
- If only one spec exists, use it
- If multiple specs exist, ask user which one to use
- Display error if no specs are found

## Examples
```
/spec-execute 1 user-authentication
/spec-execute 2.1 user-authentication
```

## Important Rules
- Only execute ONE task at a time
- **ALWAYS** mark completed tasks by editing tasks.md (`- [ ]` → `- [x]`)
- Always stop after completing a task
- Wait for user approval before continuing
- Never skip tasks or jump ahead
- Confirm task completion status to user

## Next Steps
After task completion, you can:
- Address any issues identified in the review
- Run tests if applicable
- Execute the next task using `/spec-execute [next-task-id]`
- Check overall progress with `/spec-status {feature-name}`
