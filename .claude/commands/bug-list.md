# Bug List Command

List all bugs currently tracked in the project with their phase, severity, and next action.

## Usage
```
/bug-list
```

## Instructions

Scan `.claude/bugs/` for all bug directories and display a structured overview.

---

### Step 1: Scan Bug Directories

List all subdirectories in `.claude/bugs/`. Each subdirectory is one tracked bug. If the directory does not exist or is empty, jump to the empty state output at the end.

---

### Step 2: Determine Phase for Each Bug

For each bug directory, determine its current phase by checking which files exist:

| Files present | Phase |
|---------------|-------|
| No files | Invalid — report as "Empty directory" |
| `report.md` only | Phase 1 — Reported |
| `report.md` + `analysis.md` | Phase 2 — Analyzed (awaiting fix) |
| `report.md` + `analysis.md` + fix applied (no `verification.md`) | Phase 3 — Fixed (awaiting verification) |
| `report.md` + `analysis.md` + `verification.md` | Phase 4 — Closed |

To determine if a fix has been applied for Phase 3: check `analysis.md` for a "Fix Applied" or "Status: Fixed" marker, or check modification timestamps — `analysis.md` modified more recently than `report.md` with no `verification.md` present suggests a fix was attempted.

---

### Step 3: Extract Metadata

For each bug, read `report.md` and extract:
- **Severity**: Look for a `Severity:` field — values: Critical, High, Medium, Low (default to "Unknown" if missing)
- **Summary**: The one-line description at the top of the report
- **Date reported**: A `Date:` field or the file's creation/modification timestamp

---

### Step 4: Display the Overview Table

```
Bug Tracker — {project name from product.md, or current directory name}
─────────────────────────────────────────────────────────────────────
Total: {N}  |  Open: {N}  |  Closed: {N}

 #   Bug Name                  Severity   Phase                   Last Updated
─────────────────────────────────────────────────────────────────────
 1   login-failure             HIGH       Phase 3 — Fixed         2025-01-15
 2   payment-timeout           CRITICAL   Phase 2 — Analyzed      2025-01-14
 3   avatar-upload-crash       MEDIUM     Phase 1 — Reported      2025-01-13
 4   email-duplicate-send      HIGH       Phase 4 — Closed        2025-01-10
─────────────────────────────────────────────────────────────────────
```

Sort order: CRITICAL first, then HIGH, MEDIUM, LOW; within each severity, open phases before closed.

---

### Step 5: Next Action Recommendations

Below the table, list actionable next steps:

```
Next actions:
  /bug-verify login-failure        ← fix applied, ready for verification
  /bug-fix payment-timeout         ← analysis approved, implement fix
  /bug-analyze avatar-upload-crash ← report filed, needs investigation
```

Only suggest the next phase command for each open bug.

---

### Step 6: Attention Flags

After next actions, flag any issues:

```
Attention:
  ⚠ payment-timeout — CRITICAL bug has been in Phase 2 for 3 days without a fix
  ⚠ unknown-bug-dir — directory exists but contains no report.md (invalid state)
```

Flag bugs that have been in the same phase for more than:
- Phase 1 (Reported): > 1 day without analysis
- Phase 2 (Analyzed): > 2 days without a fix
- Phase 3 (Fixed): > 1 day without verification
- CRITICAL severity: any open phase > 4 hours

---

### Empty State

If `.claude/bugs/` does not exist or contains no subdirectories:

```
No bugs tracked yet.

To report a bug: /bug-create {bug-name}
Example: /bug-create login-failure
```

---

## Notes

- This command is **read-only** — it never modifies any files
- Severity and dates are extracted from `report.md` content on a best-effort basis
- Directories with unrecognized structure are listed as "Unknown state" rather than being skipped silently
