# Spec Status Command

Show current status of all specs or a specific spec.

## Usage
```
/spec-status [feature-name]
```

## Instructions
Display the current status of spec workflows.

1. **If no feature-name provided:**
   - List all specs in `.claude/specs/` directory
   - Show current phase for each spec
   - Display completion status

2. **If feature-name provided:**
   - Show detailed status for that spec
   - Display current workflow phase
   - Show completed vs pending tasks
   - List next recommended actions

3. **Status Information:**
   - Requirements: [Complete/In Progress/Pending]
   - Design: [Complete/In Progress/Pending]
   - Tasks: [Complete/In Progress/Pending]
   - Implementation: [X/Y tasks complete]

4. **Task Completion — Read from Both Sources (Fix 8):**

   When counting completed vs pending tasks, check BOTH sources and merge:

   **Source A — `tasks.md` checkboxes:**
   - `- [x]` = complete
   - `- [ ]` = pending

   **Source B — `sub_tasks/` frontmatter** (check if `.claude/specs/{feature-name}/sub_tasks/` exists):
   - `status: complete` = complete
   - `status: pending` = pending

   **Merge rule:** A task is considered complete if it is marked complete in EITHER source. This handles cases where the executing agent updated the `tasks.md` checkbox but the sub-task file's frontmatter was not yet synced, or vice versa.

   Report which sources were used:
   ```
   Status sources: tasks.md + sub_tasks/ (8 task files found)
   ```
   or
   ```
   Status source: tasks.md only (no sub_tasks/ folder)
   ```

5. **Output Format:**
   ```
   Spec: user-authentication
   Phase: Implementation
   Progress: Requirements ✅ | Design ✅ | Tasks ✅
   Implementation: 3/8 tasks complete
   Status source: tasks.md + sub_tasks/
   Next: Execute task 4 - "Implement password validation"
   ```

## Workflow Phases
- **Requirements**: Gathering and documenting requirements
- **Design**: Creating technical design and architecture
- **Tasks**: Breaking down into implementation tasks
- **Implementation**: Executing individual tasks
- **Complete**: All tasks finished and integrated
