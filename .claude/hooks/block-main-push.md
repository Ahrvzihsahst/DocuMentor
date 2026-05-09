# Hook: Block Git Push to Main

Prevents Claude from accidentally running `git push` to `main` or `master`.

## What it does

Intercepts every `Bash` tool call before it runs. If the command looks like a push to a protected branch, exits with code 1 — which surfaces an error to Claude and stops the push before it happens.

## Configuration

Add to `.claude/settings.local.json`:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "CMD=$(echo \"$CLAUDE_TOOL_INPUT\" | python3 -c \"import sys,json; d=json.load(sys.stdin); print(d.get('command',''))\" 2>/dev/null); if echo \"$CMD\" | grep -qE 'git push.*(main|master|production|release)'; then echo 'BLOCKED: Direct push to a protected branch is not allowed. Use a feature branch and open a PR.' >&2; exit 1; fi"
          }
        ]
      }
    ]
  }
}
```

## Customization

Add branch names to the regex to protect additional branches:
```
git push.*(main|master|production|release|stable)
```

## How it works

- Uses `PreToolUse` — the command is intercepted **before** it runs, so no damage is done
- Exit code 1 signals an error to Claude; Claude will see the message and stop
- Claude will typically explain that it was blocked and suggest creating a PR instead
