## Preferred Tmux Layout for Peloton

**Layout:** 2 panes left, N panes right (where N = number of agents in the peloton)

- **Left top:** SM (Claude Code main pane)
- **Left bottom:** TUI (sprint dashboard)
- **Right:** Agent teammates stacked (one pane per peloton agent)

**How to apply:** After spawning teammates, use `tmux join-pane -v -s {tui_pane} -t {sm_pane} -l 12` to dock TUI underneath SM. The right column auto-stacks as teammates spawn.
