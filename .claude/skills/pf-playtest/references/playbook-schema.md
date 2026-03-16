# Playbook Schema Reference

A playbook is a sequence of steps that the playtest agent executes against the running sidequest application. Steps are defined inline in the playtest skill (not external YAML).

## Step Structure

Each step has:

| Field | Type | Description |
|-------|------|-------------|
| `name` | string | Human-readable step identifier (e.g., "Launch App") |
| `action` | string | What to send to the pane (`send` text, `wait`, or `verify`) |
| `expect` | string | Substring or pattern expected in pane output after action |
| `timeout` | number | Max seconds to wait for `expect` to appear |
| `on_fail` | string | `"fail"` (default) or `"warn"` — whether a missing expect is fatal |

## Action Types

### `send "text"`
Send text to the pane via `pf tmux send`. Auto-appends Enter.

### `wait`
Just poll the pane until `expect` appears or timeout. No input sent.

### `verify`
Read the pane and check for `expect`. No input, no waiting — instant check.

### `key "KEY"`
Send a special key (e.g., `C-c`, `Escape`, `Up`, `Down`).

## Default Playbook Steps

The default playbook covers a standard sidequest session:

1. **Launch** — `sidequest --genre {genre}` → expect character creation prompt
2. **Enter Name** — send a test character name → expect confirmation or next prompt
3. **Scene Choice** — send a selection (e.g., "1") → expect scene narration
4. **Confirm** — send confirmation → expect game loop prompt
5. **Game Action** — send "look around" → expect narrative response
6. **Second Action** — send "go north" → expect narrative response
7. **Quit** — send "/quit" or Ctrl+C → expect app exit

## Custom Playbooks

To override the default, pass a `--playbook` arg with a YAML file path:

```yaml
steps:
  - name: Launch
    action: 'send "sidequest --genre sci_fi"'
    expect: "character"
    timeout: 15
  - name: Enter Name
    action: 'send "Commander Shepard"'
    expect: "class"
    timeout: 10
```

Custom playbooks follow the same schema but allow testing specific flows (e.g., combat, save/load, edge cases).
