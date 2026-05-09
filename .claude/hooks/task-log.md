# Hook: Session Activity Log

Logs every tool call Claude makes to `.claude/activity.log` with a timestamp and tool name. Useful for auditing what Claude did during a long spec execution run.

## What it does

After every tool call of any type, appends a one-line entry to `.claude/activity.log`.

## Configuration

Add to `.claude/settings.local.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "",
        "hooks": [
          {
            "type": "command",
            "command": "TOOL=\"${CLAUDE_TOOL_NAME:-unknown}\"; echo \"$(date -u +%Y-%m-%dT%H:%M:%SZ) [$TOOL]\" >> .claude/activity.log"
          }
        ]
      }
    ]
  }
}
```

## Reading the log

After a session:
```bash
cat .claude/activity.log
```

Example output:
```
2025-01-15T09:12:01Z [Write]
2025-01-15T09:12:04Z [Bash]
2025-01-15T09:12:09Z [Write]
2025-01-15T09:12:15Z [Bash]
```

## Notes

- The empty `matcher` (`""`) means this fires on **all** tool calls
- Log entries are intentionally minimal — just timestamp and tool name — to avoid logging sensitive content like file contents or command arguments
- Rotate or clear `.claude/activity.log` between sessions to keep it manageable
- Combine with `auto-test.md` for a full picture of what ran and whether tests passed
