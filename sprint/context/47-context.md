# E47: Custom Client: Secret Notes -- Epic Context

## 1. Epic Overview

Epic 47 delivers **inbound asymmetry**: the ability for a player to privately communicate something to the Narrator alongside their public action. A rogue palms a ruby while "helping search the room." A charmed player secretly tells the Narrator they're resisting. The other players see only the public action; the Narrator sees both.

This is the counterpart to Epic 46's outbound asymmetry (whisper TTS to individual players). Together they complete the asymmetric information loop that makes the custom client meaningfully different from Discord.

The feature has two layers:
1. **Backend plumbing** — `TurnManager.submit()` accepts an optional `aside` string; `MessageComposer.compose()` emits a `[PRIVATE NOTES]` section in the prompt only the Narrator agent sees.
2. **Client UI** — a secondary input field that expands via Shift+Enter, visually distinct but unobtrusive.

### What "Done" Looks Like

- Player submits action "I help search the room" with aside "I'm palming the ruby while pretending to search."
- Other players' books show only the public action in turn resolution.
- The Narrator prompt includes a `[PRIVATE NOTES]` section with the aside, invisible to all other agents and all other players.
- The Narrator weaves the secret naturally into narration ("The party searches thoroughly. You find sapphires and emeralds, but nothing red.").
- No UI indicator, no signal, no chrome — the note is invisible to everyone except the Narrator.

## 2. Dependencies

### Hard Dependencies

| Dependency | File | Status | Why |
|---|---|---|---|
| `TurnManager` | `sidequest/game/turn_manager.py` | Done | Must extend `submit()` signature |
| `MessageComposer` | `sidequest/game/message_composer.py` | Done | Must add `[PRIVATE NOTES]` section |
| WebSocket game server (E50) | `sidequest/server/app.py` | Depends on E50 | Server must pass `aside` from protocol to `submit()` |
| PySide6 client shell (E42) | `sidequest/client/` | Depends on E42 | Input bar widget must exist before adding secondary field |
| WebSocket message protocol (E50) | `sidequest/server/protocol.py` | Depends on E50 | `PLAYER_ACTION` message type must include `aside` field |

### Downstream Dependents

| Epic/Story | What It Needs from E47 |
|---|---|
| Any future "Narrator tools" epic | `aside` storage in turn record if we ever want to surface history |

### External Dependencies

None. This epic touches only Python backend and PySide6 UI.

## 3. Design Decisions

### 3.1. `aside` Lives in TurnManager Alongside the Action

`TurnManager` currently stores `actions: dict[str, str]`. We add `asides: dict[str, str]` — a parallel dict populated only when a player provides an aside. Both are cleared on `reset()`. The aside is never broadcast; it only flows into `MessageComposer`.

Rationale: keeps the aside co-located with the action for the same turn cycle, using the same player-ID keying pattern already established.

### 3.2. `[PRIVATE NOTES]` Is a Separate Section, Not Inline

The aside is formatted as a separate `[PRIVATE NOTES]` block at the end of the composed prompt, after `[PARTY ACTIONS]`. Each note is labeled by player name. This gives the Narrator clear separation: party actions are what happened, private notes are what was secretly intended.

```
[PARTY ACTIONS]
Kael: I help search the room
Lyra: I keep watch at the entrance

[PRIVATE NOTES]
Kael: I'm palming the ruby while pretending to search.
```

The section is omitted entirely when no player submitted an aside.

### 3.3. Shift+Enter Expands the Note Field; Enter Submits the Note Field

In the client, the primary action input sends on Enter. Shift+Enter expands a secondary note field. While the note field is expanded, Enter sends nothing — the player types their aside, then tabs back to the main input or presses Escape to collapse. The action is submitted normally via the primary field.

This keeps the default path (Enter = submit action) unchanged while making the note feature discoverable but non-intrusive.

### 3.4. No Changes to Orchestrator or Agents

The Narrator agent receives a richer prompt but the orchestration layer is unchanged. The `aside` is purely a prompt formatting concern. No agent needs to know it exists.

## 4. Story Breakdown

| Story | Points | Priority | Description |
|---|---|---|---|
| 47-1 | 2 | P1 | `aside` parameter on `TurnManager.submit()` + `[PRIVATE NOTES]` in `MessageComposer` |
| 47-2 | 2 | P1 | Note-to-Narrator input UI — Shift+Enter expand, secondary field in client input bar |

**Total: 4 points**

Story 47-1 is pure backend with no UI dependency and can ship before the client UI is complete. Story 47-2 depends on the client input bar widget from Epic 42.

## 5. Risk & Mitigation

| Risk | Severity | Mitigation |
|---|---|---|
| Narrator leaks aside info to all players in shared narration | Medium | Prompt engineering: test that Narrator distributes secret consequence as revelation, not broadcast. Add to Narrator system prompt: "Private notes are for your context only — never directly quote them in narration seen by all players." |
| Player accidentally submits aside as public action | Low | Client makes aside field visually distinct (muted color, "Note to Narrator" placeholder). No auto-expand on Enter. |
| `asides` dict grows across turns if not cleared | Low | `TurnManager.reset()` clears both `actions` and `asides`. |
| MessageComposer test suite needs updating | Low | 47-1 is TDD — tests cover both with-aside and without-aside compose paths. |

## 6. Testing Strategy

**Story 47-1:**
- Unit tests on `TurnManager`: submit with aside, submit without aside, asides cleared on reset, aside for unknown player raises, aside after barrier raises.
- Unit tests on `MessageComposer`: compose with no asides omits `[PRIVATE NOTES]` section entirely, compose with one aside includes section, compose with multiple asides lists each player.

**Story 47-2:**
- Qt widget test: Shift+Enter expands note field, Escape collapses it, Enter while note field active does not submit.
- Integration test: action submitted with aside produces correct `PLAYER_ACTION` WebSocket message with `aside` field populated.
- Visual: note field has distinct placeholder ("Note to Narrator") and muted styling.
