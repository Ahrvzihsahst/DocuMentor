# Hook: Auto-Lint on File Write

Runs your project linter automatically after Claude writes or edits any source file.

## What it does

After every `Write` or `Edit` tool call, checks if the file is a source file and runs the linter on it. Errors are logged but do not block Claude by default.

## Configuration

Add to `.claude/settings.local.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Write",
        "hooks": [
          {
            "type": "command",
            "command": "FILE=$(echo \"$CLAUDE_TOOL_INPUT\" | python3 -c \"import sys,json; d=json.load(sys.stdin); print(d.get('file_path',''))\" 2>/dev/null); if [ -n \"$FILE\" ] && echo \"$FILE\" | grep -qE '\\.(ts|tsx|js|jsx|py|go)$'; then npx eslint \"$FILE\" --fix --quiet 2>&1 | tail -5 || true; fi"
          }
        ]
      }
    ]
  }
}
```

## Customization

Replace `npx eslint` with your linter:

| Language | Command |
|----------|---------|
| Python | `ruff check --fix` |
| Go | `gofmt -w` |
| Rust | `rustfmt` |
| Ruby | `rubocop -a` |

Adjust the file extension regex (`\.ts|\.tsx|...`) to match your stack.

## Making it blocking

Remove `|| true` to make lint failures stop Claude:
```
...npx eslint "$FILE" --fix --quiet 2>&1 | tail -5
```
With this change, if linting fails Claude will see an error and attempt to fix it before continuing.
