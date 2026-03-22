---
workflow: tdd
---

# Story 41-2: World state agent — include current state context on every call, not just first

## Business Context

During the 2026-03-22 playtest, the game state file showed `location: "The Ping Bridge"` for the entire 2-hour session despite the party traveling for 3 days, restoring a village spring, fighting toll soldiers, and arriving at Fen Dao. The world_state agent returned empty responses on its last two calls, and after server reboots its Claude CLI session reset to a fresh UUID with zero context about the game.

The root cause: the world_state agent's Claude session carries all its understanding of the game schema and state in conversation memory. When that session resets (stale UUID, reboot), the agent receives a bare prompt — `"Given this player action and Narrator response, output ONLY a JSON patch"` — with no knowledge of what game this is, what the patch schema looks like, or what the current state contains. It returns garbage or nothing.

Meanwhile, the lore_established array (197 entries) DID get populated, suggesting that some state patching works when the session is warm. The failure mode is specifically: cold/reset session + no grounding context = empty patches.

## Technical Guardrails

- **Modify:** `sidequest/orchestrator.py` — `_bg_state_update()` method (~line 1298). The message sent to the world_state agent must include the current state as structured context, not just the action/response pair.
- **Read:** `sidequest/agents/world_state.py` — `format_world_state_context()` already exists and formats the state beautifully. Use it.
- **Read:** `sidequest/agents/world_state.py` — `WorldStatePatch` model defines the JSON schema the agent should return. Include this schema in the prompt.
- **Do NOT** change the `WorldStatePatch` model or `_apply_state_update()` validation — the schema is fine, the agent just doesn't know about it after a reset.
- **Do NOT** make the state context call synchronous or blocking — it must remain a background task via `_bg_state_update()`.

## Scope Boundaries

**In scope:**
- Include `format_world_state_context()` output in every world_state agent call
- Include the `WorldStatePatch` JSON schema in the prompt so the agent knows what to output
- Include the current location explicitly so the agent can detect location changes
- Tests proving a fresh (session_id=None) world_state agent still produces valid patches

**Out of scope:**
- Changing how Claude CLI sessions are managed (session persistence is a separate concern)
- Modifying the WorldStatePatch schema
- Changing which fields get patched (that's content, not plumbing)
- Making the narrator aware of state (it already gets world context separately)

## AC Context

1. **Every world_state call includes current state:** The prompt sent to the world_state agent contains the formatted current game state (location, characters, quest log, etc.) on every call, not just the first. Verify by logging the prompt on a fresh session.

2. **Patch schema included in prompt:** The prompt tells the agent the exact JSON fields it can output (location, hp_changes, inventory_add, etc.) with types. Verify by checking the prompt contains field names from WorldStatePatch.

3. **Fresh session produces valid patches:** When the world_state agent's session_id is reset to a new UUID (simulating a reboot), the next call still produces a parseable WorldStatePatch. Verify by resetting the session and sending an action that changes location.

4. **Location updates after travel narration:** When the narrator describes arriving at a new location, the world_state agent's patch includes a `location` field update. Verify end-to-end with a narrator response mentioning arrival at a named place.

## Assumptions

- `format_world_state_context()` output is small enough to include in every call without hitting Claude CLI token limits
- The world_state agent's system prompt (set on first call) already describes its role — adding state context to each message is additive, not redundant
- The background task pattern (`_bg_state_update`) tolerates slightly larger prompts without impacting game latency
