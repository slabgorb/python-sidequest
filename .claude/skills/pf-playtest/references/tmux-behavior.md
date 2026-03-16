# tmux send/read Behavior Reference

Findings from manual testing of `pf tmux` commands. Use this as the authoritative reference when writing playtest automation.

## `pf tmux send <ref> "text"`

- **Auto-appends Enter:** Yes. Every `pf tmux send` call appends a newline/Enter keystroke automatically. Do NOT add `Enter` or `\n` to the command text.
- **Special keys:** Supported via tmux key syntax. Examples:
  - `pf tmux send <ref> "C-c"` — sends Ctrl+C
  - `pf tmux send <ref> "C-d"` — sends Ctrl+D (EOF)
  - `pf tmux send <ref> "Escape"` — sends Escape
  - `pf tmux send <ref> "Up"` / `"Down"` — arrow keys
  - `pf tmux send <ref> "Enter"` — sends bare Enter (useful for confirming prompts)
- **Empty string:** `pf tmux send <ref> ""` sends just Enter (confirm/continue).

## `pf tmux read <ref>`

- **ANSI codes:** Stripped. Output is clean text, no escape sequences.
- **History flag:** `pf tmux read <ref> --history N` captures the last N lines of scrollback. Default captures visible pane content only.
- **Empty pane:** Returns empty string if pane has no content yet.
- **Rich/Textual output:** Box-drawing characters (borders, tables) are preserved as Unicode. Color codes are stripped. Content is readable.

## `pf tmux list --json`

- Returns JSON array of all panes with fields: `pane_id`, `title`, `role`, `status`, `command`, `size`.
- Use for programmatic pane discovery instead of raw `tmux list-panes`.

## Polling Patterns

| Scenario | Initial wait | Backoff | Max wait |
|----------|-------------|---------|----------|
| Rich UI render | 1s | none | 2s |
| Shell command output | 1s | none | 3s |
| LLM response (orchestrator) | 3s | +2s per poll | 30s |
| App startup | 2s | +1s per poll | 10s |

## Gotchas

1. **Don't double-Enter:** Since `send` auto-appends Enter, sending `"echo hello\n"` would produce TWO newlines.
2. **Timing:** After `send`, always `sleep` or poll before `read` — tmux updates are async.
3. **Pane references:** Use role (`script`, `worker`) or title — pane IDs (`%N`) can change across sessions.
4. **Protected panes:** `claude` and `tui` panes reject `send` and `close` commands.
