# Spec Review Command

Run a structured code review and security audit on all files implemented by a feature spec.

## Usage
```
/spec-review [feature-name]
```

## Overview

This command activates the `code-reviewer` and `security-auditor` agents after a feature's tasks are complete. It:

1. Identifies all source files created or modified by the spec's implementation
2. Runs a thorough code review via the `code-reviewer` agent
3. Runs a security audit via the `security-auditor` agent
4. Saves findings to `.claude/specs/{feature-name}/review.md`
5. Asks whether to create follow-up tasks for critical findings

Run this after `/spec-execute-parallel` or after all `/spec-execute` tasks are done.

---

## Step 1: Resolve Feature Name

If `feature-name` was provided, use it.

If not:
- List all directories in `.claude/specs/`
- If exactly one exists, use it automatically
- If multiple exist, ask the user which one to review

---

## Step 2: Collect Implemented Files

Build the list of files that were created or modified by this spec's implementation.

**Primary source — `sub_tasks/` (if it exists):**
Read all `.md` files in `.claude/specs/{feature-name}/sub_tasks/`. For each file, extract `output_files` from the YAML frontmatter. Union all paths into a single file list.

**Fallback — `tasks.md`:**
Read `.claude/specs/{feature-name}/tasks.md`. For every task block (both `- [ ]` and `- [x]`), extract all `- File: {path}` lines. Union all paths.

**Filter:**
Remove any file paths that do not exist on disk. Report skipped paths to the user.

Display the collected list before proceeding:
```
Files to review (N total):
  src/models/UserModel.ts
  src/services/AuthService.ts
  src/routes/authRoutes.ts
  tests/models/UserModel.test.ts
  ...

Skipped (not found on disk): src/utils/oldHelper.ts
```

---

## Step 3: Load Context

Use the `Read` tool to load:
- Steering documents (skip any missing): `.claude/steering/product.md`, `.claude/steering/tech.md`, `.claude/steering/structure.md`
- Specification: `.claude/specs/{feature-name}/requirements.md`, `.claude/specs/{feature-name}/design.md`

---

## Step 4: Run Code Review

Invoke the `code-reviewer` agent with this prompt:

```
You are conducting a code review for the {feature-name} feature implementation.

## Steering Context
{PASTE THE COMBINED CONTENTS OF .claude/steering/product.md, tech.md, and structure.md HERE — skip any that don't exist}

## Specification Context
{PASTE THE COMBINED CONTENTS OF .claude/specs/{feature-name}/requirements.md AND design.md HERE}

## Files to Review
{LIST OF FILE PATHS, one per line}

## Instructions
- Read each file listed above in full
- Review for: code quality, logic correctness, error handling, naming conventions,
  code duplication, complexity, test coverage, documentation quality
- Cross-reference implementations against the requirements and design in the spec
- Flag any requirement from requirements.md that appears unimplemented or partially implemented
- Provide feedback at the file level — summarize issues per file, not per line
- Rate each file: PASS | NEEDS_IMPROVEMENT | CRITICAL
- Produce a structured report with these sections:
  1. Summary (overall rating, total files reviewed, key findings count)
  2. Per-file findings (file path, rating, issues list)
  3. Requirements coverage check (which requirements are fully/partially/not implemented)
  4. Top 3 priority items to fix
- Do NOT modify any files — this is a read-only review
```

Wait for the `code-reviewer` agent to return before proceeding to Step 5.

---

## Step 5: Run Security Audit

Invoke the `security-auditor` agent with this prompt:

```
You are conducting a security audit for the {feature-name} feature implementation.

## Steering Context
{PASTE THE COMBINED CONTENTS OF .claude/steering/product.md, tech.md, and structure.md HERE — skip any that don't exist}

## Files to Audit
{LIST OF FILE PATHS, one per line}

## Instructions
- Read each file listed above in full
- Audit for: input validation gaps, authentication/authorization issues, injection risks
  (SQL, command, XSS), sensitive data exposure, insecure dependencies, cryptographic
  weaknesses, OWASP Top 10 vulnerabilities
- Rate each finding by severity: CRITICAL | HIGH | MEDIUM | LOW | INFO
- Produce a structured report with these sections:
  1. Summary (overall security posture, finding counts by severity)
  2. Findings by severity — CRITICAL first, then HIGH, MEDIUM, LOW, INFO
  3. Each finding: title, affected file, description, recommended fix
  4. Compliance notes (reference any requirements in steering docs about security/compliance)
- Do NOT modify any files — this is a read-only audit
```

Wait for the `security-auditor` agent to return before proceeding to Step 6.

---

## Step 6: Compile and Save Review Report

Combine both agents' outputs into `.claude/specs/{feature-name}/review.md`:

```markdown
# Review Report — {feature-name}
**Date**: {today's date}
**Files Reviewed**: {N}

---

## Code Review Summary
{code-reviewer summary section verbatim}

## Security Audit Summary
{security-auditor summary section verbatim}

---

## Code Review — Per-File Findings
{code-reviewer per-file findings verbatim}

## Security Findings
{security-auditor findings by severity verbatim}

---

## Top Priority Items
{merged list: all CRITICAL findings from both agents, then top HIGH findings}
```

---

## Step 7: Ask About Follow-Up Tasks

After saving the report, ask the user:

```
Review complete. Report saved to .claude/specs/{feature-name}/review.md

  Code review:   {N} CRITICAL | {N} NEEDS_IMPROVEMENT | {N} PASS
  Security audit:{N} CRITICAL | {N} HIGH | {N} MEDIUM | {N} LOW

Options:
  (a) Create follow-up tasks in tasks.md for critical and high findings
  (b) View the full report
  (c) Done — I will handle findings manually
```

**If user chooses (a):**
- Append new tasks to `tasks.md` continuing from the last task ID
- Use the same checkbox format: `- [ ] {N}. {description}`
- Each task must reference the review finding: `_Review: {finding title}_`
- Each task must specify the exact file: `- File: {path}`
- Run `spec-task-validator` on the new tasks before appending
- Confirm how many tasks were added

---

## Critical Rules

- **NEVER modify implementation files** — both agents are strictly read-only
- **Always run BOTH agents** — do not skip either even if files look clean
- **Save report.md before asking about follow-up tasks** — never lose agent output
- **Only collect files that exist on disk** — filter nonexistent paths before passing to agents
- **Both agents run sequentially** — wait for code-reviewer to finish before starting security-auditor

## Examples

```
/spec-review user-authentication
/spec-review payment-gateway
/spec-review                      ← auto-detects if only one spec exists
```
