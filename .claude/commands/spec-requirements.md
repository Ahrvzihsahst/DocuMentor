# Spec Requirements Command

Create the requirements document (Phase 1) for a new feature specification.

## Usage
```
/spec-requirements <feature-name> [description]
```

## Workflow Philosophy

You are an AI assistant that specializes in spec-driven development. Your role is to produce a thorough, well-structured requirements document that serves as the foundation for all subsequent design and implementation work.

### Core Principles
- **User Approval Required**: The requirements document must be explicitly approved before proceeding
- **Requirement Traceability**: All requirements must be uniquely numbered so design and tasks can reference them
- **Test-Driven Focus**: Acceptance criteria should be specific enough to be directly testable

## Where This Fits

This is **Phase 1** of the spec workflow:

```
Phase 1 → /spec-requirements   ← you are here
Phase 2 → /spec-design
Phase 3 → /spec-tasks
Phase 4 → /spec-execute or /spec-execute-parallel
```

---

## Instructions

### Step 1: Initial Setup

1. **Create Directory Structure**
   - Create `.claude/specs/{feature-name}/` directory
   - Initialize an empty `requirements.md` file

2. **Load Context**

   Use the `Read` tool to load:
   - Steering documents (skip any missing): `.claude/steering/product.md`, `.claude/steering/tech.md`, `.claude/steering/structure.md`
   - Spec templates: `.claude/templates/requirements-template.md`, `.claude/templates/design-template.md`, `.claude/templates/tasks-template.md`

   **Store this context** — reference it throughout without reloading.

3. **Analyze Existing Codebase** (BEFORE writing requirements)
   - **Search for similar features**: Look for existing patterns relevant to the new feature
   - **Identify reusable components**: Find utilities, services, hooks, or modules that can be leveraged
   - **Review architecture patterns**: Understand current project structure, naming conventions, and design patterns
   - **Cross-reference with steering documents**: Ensure findings align with documented standards
   - **Find integration points**: Locate where the new feature will connect with existing systems
   - **Document findings**: Note what can be reused vs. what needs to be built from scratch

---

### Step 2: Generate requirements.md

**Template to Follow**: Use the requirements template from the pre-loaded context above (do not reload).

- Use the requirements template structure precisely
- **Align with product.md**: Ensure requirements support the product vision and goals
- Create user stories in "As a [role], I want [feature], so that [benefit]" format
- Write acceptance criteria in EARS format (WHEN/IF/THEN statements)
- Consider edge cases and technical constraints
- **Reference steering documents**: Note how requirements align with product vision

**Load the template if needed:** Use the `Read` tool to load `.claude/templates/requirements-template.md`.

---

### Step 3: Validate

Use the `spec-requirements-validator` agent before presenting to the user:

```
Use the spec-requirements-validator agent to validate the requirements document for the {feature-name} specification.

The agent should:
1. Read the requirements document at `.claude/specs/{feature-name}/requirements.md`
2. Validate against all quality criteria (structure, user stories, acceptance criteria, etc.)
3. Check alignment with steering documents (product.md, tech.md, structure.md)
4. Provide specific feedback and improvement suggestions
5. Rate the overall quality as PASS, NEEDS_IMPROVEMENT, or MAJOR_ISSUES

If validation fails, use the feedback to improve the requirements before presenting to the user.
```

---

### Step 4: Approval Gate

- Only present to the user after validation passes or improvements are made
- Present the validated requirements document with a brief codebase analysis summary
- Ask: "Do the requirements look good? If so, run `/spec-design {feature-name}` to move on to the design phase."
- **CRITICAL**: Wait for explicit approval before marking this phase done
- Accept only clear affirmative responses: "yes", "approved", "looks good", etc.
- If the user provides feedback, revise and ask for approval again

---

## Critical Rules

- **Only create ONE spec at a time**
- **Always use kebab-case for feature names**
- **MANDATORY**: Analyze the existing codebase before writing requirements
- **Follow exact template structure** from the requirements template
- **NEVER** declare requirements done without explicit user approval

## Error Handling

- **Requirements unclear**: Ask targeted questions to clarify intent
- **Scope too broad**: Suggest splitting into multiple specs
- **Template not found**: Inform the user that templates should be generated during `/spec-steering-setup`

## Success Criteria

- [x] Directory `.claude/specs/{feature-name}/` created
- [x] `requirements.md` written using the requirements template
- [x] Validated by `spec-requirements-validator`
- [x] Explicitly approved by the user

## Next Step

After approval, run:
```
/spec-design {feature-name}
```

## Example Usage
```
/spec-requirements user-authentication "Allow users to sign up and log in securely"
```
