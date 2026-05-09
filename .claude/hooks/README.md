# Hooks

Hooks are shell commands that Claude Code executes automatically in response to events during a session. They enforce quality gates, log activity, and trigger side effects without requiring manual intervention.

**Official docs**: https://docs.anthropic.com/en/docs/claude-code/hooks

---

## Hook Events

| Event | When it fires | Typical use |
|-------|--------------|-------------|
| `PreToolUse` | Before a tool call executes | Block unsafe commands, validate inputs |
| `PostToolUse` | After a tool call completes | Run linters, log activity, trigger tests |
| `Notification` | When Claude sends a notification | Alert on completion |
| `Stop` | When Claude stops responding | Final cleanup, test runs |

---

## Configuration

Add hooks to `.claude/settings.local.json` (project-level) or `~/.claude/settings.json` (global):

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write",
        "hooks": [
          {
            "type": "command",
            "command": "your shell command here"
          }
        ]
      }
    ]
  }
}
```

**matcher** filters which tool triggers the hook:
- `"Write"` — Write tool only
- `"Edit"` — Edit tool only
- `"Bash"` — Bash tool only
- `""` — all tools

**Exit codes**: A hook that exits non-zero surfaces an error to Claude. Use this intentionally on `PreToolUse` to block an operation.

---

## Available Hook Examples

| File | What it does |
|------|-------------|
| `auto-lint.md` | Run linter after every file write |
| `auto-test.md` | Run tests after each spec task completes |
| `task-log.md` | Log every tool call for session auditing |
| `block-main-push.md` | Prevent accidental git push to main/master |

Copy the JSON from any example file into `.claude/settings.local.json` to activate it.

---

## Tips

- Keep hooks **fast** — they run synchronously and slow hooks break Claude's flow
- Use `|| true` at the end of a hook command to make failures non-blocking (Claude continues)
- Remove `|| true` to make failures blocking (Claude sees an error and stops)
- Test hooks by triggering the relevant event manually before committing to settings
