---
parent: 43-context.md
workflow: tdd
---
# Story 43-2: Character selection and "Previously on..." recap

## Business Context

Returning players who connect to an existing session need two things: a way to select which character they're playing today, and a narrative catch-up so they remember where the party left off.

The "Previously on..." recap is one of the PRD's named features (FR6). It sets the tone for the session before the first action, and ensures players who missed the last session aren't lost. The character selection flow integrates naturally into the narrative panel — not a separate screen.

## Technical Guardrails

- **Server-side:** On `SESSION_CONTROL {"command": "join"}` when `GameState` has existing characters, send `CHARACTER_CREATION {"state": "select", "characters": [{"name": str, "class": str, "level": int, "id": str}, ...]}` to the joining player.
- **Selection response:** Client sends `SESSION_CONTROL {"command": "creation_response", "response": character_id}` (the character's `id` field). Server validates the ID and calls `session.add_player(player_id, character)`.
- **"Previously on..." recap:** Triggered on session load (Story 41-3 already sends `SESSION_EVENT {"event": "loaded", "recap": str}`). The client `SESSION_EVENT` handler checks for `event == "loaded"` and calls `narrative_view.append_narration()` with the recap text, styled with `.recap-block` CSS class (visually distinct — perhaps slightly dimmer or with a "Previously on..." header).
- **Recap CSS:** Add `.recap-block { opacity: 0.85; border-left: 3px solid var(--secondary); padding-left: 1em; margin-bottom: 2em; }` to the base HTML in `NarrativeView`.
- **Character selection rendering:** Show character options as a formatted list in the narrative panel, same pattern as creation choices. When only one character exists, auto-select it (send `creation_response` automatically, no prompt needed).
- **Selection confirmation:** After selection, display a brief "You are playing {name}" message in the narrative panel before the session begins.
- **No modal:** Character selection is inline in the narrative panel. Do not show a separate dialog or window.
- **Reference:** `sidequest/discord/character_select.py` `CharacterSelector` for the server-side pattern.

## Scope Boundaries

**In scope:**
- Server: send `CHARACTER_CREATION {"state": "select"}` when joining with existing characters
- Server: handle `creation_response` with a character ID (not a scene index)
- Client: render character selection in narrative panel
- Client: auto-select when only one character available
- Client: `.recap-block` CSS class in `NarrativeView` base HTML
- Client: `SESSION_EVENT loaded` handler calls `append_narration()` with recap text

**Out of scope:**
- Creating a new character from the selection screen (if no character matches, fall through to 43-1 creation flow)
- Swapping characters mid-session
- Multiple character control (one player, multiple characters) — future feature

## AC Context

1. **Selection prompt shown:** A player joining a session with two existing characters receives `CHARACTER_CREATION {"state": "select", "characters": [{...}, {...}]}` and sees the character list in the narrative panel.

2. **Selection assigns character:** Sending `creation_response` with a valid character ID results in `session.players[player_id]` being set to that character.

3. **Auto-select on single character:** When only one character exists, no prompt is shown and that character is automatically assigned.

4. **Previously on rendered:** When `SESSION_EVENT {"event": "loaded", "recap": "Last time..."}` arrives, the recap text appears in the narrative panel with `.recap-block` styling.

5. **Recap styled distinctly:** The `.recap-block` element has a left border in `var(--secondary)` color and slightly reduced opacity compared to normal narration blocks.

6. **Confirmation message:** After character selection, "You are playing {character_name}" appears in the narrative panel before normal turns begin.

## Assumptions

- Character IDs are the `Character.id` field (already exists on the Character model)
- Recap text is generated server-side (by `generate_snapshot()` on `MultiplayerSession` or hardcoded from the last narration) — client just renders whatever string arrives
- If a player sends an invalid character ID, the server re-sends the selection prompt
