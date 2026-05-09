# Hook: Run Tests After Each Task Completes

Automatically runs the test suite after Claude marks a spec task as complete.

## What it does

After every `Bash` tool call that contains `--mode complete` (the signal that a task finished), runs the test suite and appends results to `.claude/test-results.log`.

## Configuration

Add to `.claude/settings.local.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "CMD=$(echo \"$CLAUDE_TOOL_INPUT\" | python3 -c \"import sys,json; d=json.load(sys.stdin); print(d.get('command',''))\" 2>/dev/null); if echo \"$CMD\" | grep -q 'mode complete'; then echo \"\\n--- Tests after task completion: $(date) ---\" >> .claude/test-results.log; npm test 2>&1 | tail -20 >> .claude/test-results.log || true; fi"
          }
        ]
      }
    ]
  }
}
```

## Customization

Replace `npm test` with your test runner:

| Stack | Command |
|-------|---------|
| Python | `pytest -x -q` |
| Go | `go test ./...` |
| Rust | `cargo test --quiet` |
| Java | `./mvnw test -q` |

## Reviewing results

After a parallel run completes:
```bash
cat .claude/test-results.log
```

## Making failures blocking

Remove `|| true` to stop Claude if tests fail:
```
...npm test 2>&1 | tail -20 >> .claude/test-results.log
```
Claude will see the test failure as an error and attempt to fix it before marking any further tasks complete.
