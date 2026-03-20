---
parent: context-epic-26.md
workflow: tdd
---

# Story 26-4: Orchestrator tone injection

## Business Context

Story 26-4 wires the genre alignment axes system into the four agent prompts — this is where tone becomes audible to the player. While earlier stories (26-1, 26-2, 26-3) build the data model, state management, and formatting infrastructure, this story connects that infrastructure to the orchestrator that spawns all game agents.

The orchestrator already composes genre extensions via `compose_prompt()` at init time and injects lore/factions sections. Story 26-4 extends this pattern: after `[GENRE CONTEXT]` is appended, inject a `[TONE]` section containing the interpolated axis modifiers. This ensures all four agents (narrator, combat, NPC, world_state) receive consistent tone guidance that shapes their responses.

Additionally, when axis values change mid-session (via `/tone` command in story 26-6), the orchestrator must include a `[TONE UPDATE]` block in the next message to each agent, following the same pattern as `format_trope_context()` injection for `[ACTIVE TROPES]`. The agent system prompts remain static; per-turn context overrides provide the dynamic adjustment.

## Technical Guardrails

**Key file:** `sidequest/orchestrator.py` (primary concern: `__init__` lines 297-380)

**Pattern to follow:** The orchestrator's prompt composition already follows a proven pattern:
1. Start with base system prompts (e.g., `NARRATOR_SYSTEM_PROMPT`)
2. Call composition functions (`narrator_compose`, `combat_compose`, etc.) to append `[GENRE CONTEXT]`
3. Conditionally inject lore and factions as additional sections via `format_lore_context()` and `format_factions_context()`

Story 26-4 extends this sequence:
- After genre extension appending (lines 352-355), add `[TONE]` injection if `genre_pack` has axes
- Use `format_tone_context()` (from story 26-3, `sidequest/genre/axes.py`) to generate the `[TONE]` text
- Append the formatted text to each agent's prompt before it is finalized

**Static injection (init time):**
```python
# After genre extensions are composed (lines 352-355)
if genre_pack and genre_pack.axes and self.state.axis_values:
    tone_text = format_tone_context(self.state.axis_values, genre_pack.axes)
    if tone_text:
        for agent_name in prompts:
            prompts[agent_name] += f"\n\n{tone_text}"
```

**Dynamic injection (per-turn):**
- When axes change mid-session, detect the change in `apply_patch()` context
- Include a `[TONE UPDATE]` block in the agent message context (similar to how `format_trope_context()` is called per-turn by narrator)
- This follows the exploration document's recommendation: per-turn context overrides without changing the system prompt

**Backward compatibility:**
- If `genre_pack` is None or `genre_pack.axes` is empty/None, no `[TONE]` is injected
- Sessions using packs without axes behave identically to current behavior
- This ensures NFR-5 (backward compatibility): old genre packs work unchanged

**Code references:**
- Review `format_lore_context()` (lines 11-27 in `sidequest/genre/lore.py`) for simple formatting pattern
- Review `format_factions_context()` (lines 30-42 in `sidequest/genre/lore.py`) for optional injection pattern
- Review `format_trope_context()` (lines 184-224 in `sidequest/agents/narrator.py`) for per-turn dynamic injection pattern
- Review `_tension_guidance()` in narrator.py for how existing code handles float-to-text conversion

## Scope Boundaries

**In scope:**
- Modify `Orchestrator.__init__` to inject `[TONE]` section at initialization (story 26-3 dependency ensures `format_tone_context()` exists)
- Per-turn `[TONE UPDATE]` injection when axis values change mid-session
- Backward compatibility: graceful no-op when pack has no axes
- Ensure all four agents receive `[TONE]` consistently
- Proper placement of `[TONE]` after `[GENRE CONTEXT]` and before/alongside other runtime context

**Out of scope:**
- Data model (`AxisDefinition`, `AxisModifier`, `AxisPreset`) — handled by story 26-1
- GameState axis_values storage — handled by story 26-2
- `format_tone_context()` composition logic — handled by story 26-3
- `/tone` command handler and patch application — handled by story 26-6
- Reference implementation axes for low_fantasy pack — handled by story 26-5

## AC Context

**AC 1: [TONE] injected at orchestrator init**

**Given:** GenrePack with axes defined and GameState with axis_values initialized
**When:** Orchestrator.__init__ composes prompts
**Then:**
- Each of the four agent prompts includes a `[TONE]` section after `[GENRE CONTEXT]`
- The `[TONE]` section contains the result of `format_tone_context(game_state.axis_values, genre_pack.axes)`
- All four agents receive identical tone context (narrator, combat, npc, world_state)
- The section appears in the final system prompt that the agent session receives

**AC 2: [TONE UPDATE] included per-turn when axis values change**

**Given:** A session is active with axes injected, and axis_values change (e.g., via patch)
**When:** The next agent message is prepared
**Then:**
- A `[TONE UPDATE]` block is included in the per-turn context (same mechanism as `[ACTIVE TROPES]`)
- The `[TONE UPDATE]` reflects the new axis values
- The agent sees both the original `[TONE]` in system prompt and the `[TONE UPDATE]` in the user/context message
- No system prompt is re-initialized (preserves conversation continuity)

**AC 3: Backward compatibility for packs without axes**

**Given:** A GenrePack with no axes (or axes=None/empty list)
**When:** Orchestrator.__init__ runs
**Then:**
- No `[TONE]` section is injected
- No `[TONE UPDATE]` section is ever added per-turn
- The behavior is identical to current (pre-26-4) orchestrator behavior
- Old genre packs continue to work unchanged
