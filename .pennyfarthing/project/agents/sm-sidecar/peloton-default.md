## Peloton Mode Is the Default

**When:** Any time SM routes a story through a phased workflow (TDD, BDD, etc.)

**What:** Use peloton mode (live mode) instead of standard handoff-and-exit. This means:

1. After `sm-setup` creates the session, run `pf peloton start`
2. Advance agents via `pf peloton next` → `TeamCreate` + `Agent` spawn
3. Cycle through all workflow phases within the same session
4. `pf peloton stop` when done

**Why:** The user prefers the team-mode coordination pattern where SM stays resident and orchestrates agents as teammates, rather than handing off and exiting. This keeps the full workflow visible in one session.

**How to use peloton live mode:**

```
pf peloton start                          # Init (reads story/workflow from session)
pf peloton next                           # Get JSON for next agent
  → TeamCreate with team_name from JSON
  → Agent with prompt from JSON
pf peloton next                           # Repeat for each phase
pf peloton stop                           # Clean up when all phases done
```

**Do NOT** fall back to standard exit-protocol handoffs for phased workflows unless peloton mode fails.

## Idle Notifications During Subagent Work

Teammates (especially Reviewer) spawn their own subagents. While waiting for subagents to return, the teammate goes idle between rounds — this produces a stream of `idle_notification` messages. This is **normal behavior**, not a sign of being stuck. Do not nudge or respawn teammates that are idle while their subagents are still working. Wait for their substantive report.
