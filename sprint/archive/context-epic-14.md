# Epic 14: Discord Session Quality of Life

## Overview

Epic 14 delivers Phase 2 quality-of-life improvements to the Discord multiplayer experience: gentle turn reminders for slow players, a shared channel mirror that posts narration to `#slabgorb` for spectators and session recap, and drop-in/drop-out support so players can join or leave mid-session without disrupting the game. These features transform the Sunday session from "it works" (Phase 1) to "it flows" -- reducing friction around the two persistent pain points of multiplayer turn-based play: waiting and roster changes.

**Priority:** P2
**Repo:** sidequest
**Stories:** 4 (9 points)

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **PRD: Discord Multiplayer Integration** (`sprint/planning/prd-discord-multiplayer.md`) | Phase 2 scope table; FR38 (turn reminders), FR39 (shared channel mirror), FR40 (drop-in/drop-out); User Journey J1 (shared channel mirror context), J4 (mid-session join) |
| **PRD Validation Report** (`sprint/planning/prd-discord-multiplayer-validation.md`) | Validation status for the parent PRD |
| **ADR: Discord Multiplayer Architecture** (`docs/adr-discord-multiplayer.md`) | `SidequestBot` component design (send_to_channel mirror), `TurnManager` barrier-sync state machine, `MultiplayerSession` player dict management |

## Background

### The Problem: Session Friction

Phase 1 of Discord multiplayer (Epics 9-12) establishes the core loop: players join, submit actions via DM, receive narration, repeat. But real Sunday sessions expose three friction points that the MVP does not address:

1. **Stalled turns.** One player walks away to get a drink, and the entire party waits in silence. The bot has a hard timeout (`check_turn_timeout`) that auto-submits a default action, but there is no gentler intermediate step -- no "hey, we're waiting on you" nudge before the nuclear option fires. Players don't know if the system is stuck or if someone is just slow.

2. **No spectator view.** The game happens entirely in DMs. If someone wants to watch, or if a player wants to scroll back through what happened while they were AFK, there is no shared record. The `#slabgorb` channel exists and the bot already posts to `party_channel` during narration delivery, but the current implementation sends raw text plus an embed of the same text -- it is not designed as a deliberate spectator/recap mirror.

3. **Rigid roster.** The `TurnManager` is initialized with a fixed `player_ids` list. If a friend shows up 30 minutes late, the only option is to restart the session. If someone has to leave early, their character blocks the barrier-sync until the timeout fires every single turn. Neither scenario is graceful.

### Current State

The existing codebase already has the bones for these features:

- `SidequestBot.check_turn_timeout()` handles the hard timeout path -- this epic adds the soft reminder that fires before it.
- `SidequestBot._deliver_narration()` already posts to `party_channel` -- this epic refines that into a deliberate shared channel mirror with proper formatting.
- `TurnManager` is a Pydantic `BaseModel` with a mutable `player_ids` list and `actions` dict -- but has no `add_player()` or `remove_player()` methods.
- `MultiplayerSession.players` is a `dict[str, Character]` that could support dynamic mutation, but currently assumes a static roster set at construction.

### Why Now

These are Phase 2 features because they only matter once the core loop works. Epic 14 depends on Phase 1 being complete (bot startup, barrier-sync turns, DM delivery, session save/load). With Phase 1 stable, session quality of life is the highest-impact work for the actual Sunday play experience.

## Technical Architecture

### Component Relationships

```
SidequestBot (bot.py)
    |
    |-- on_message (DM) ---------> MultiplayerSession.submit_action()
    |-- reminder_loop() [NEW] ---> TurnManager.pending_players check
    |                               |-> send reminder DM to pending players
    |-- _deliver_narration() -----> player DMs + shared channel mirror [ENHANCED]
    |-- on_raw_reaction_add() ----> drop-in: add player mid-session [ENHANCED]
    |-- on_raw_reaction_remove() -> drop-out: remove player mid-session [ENHANCED]
    |
    v
MultiplayerSession (multiplayer_session.py)
    |-- add_player(id, character)    [NEW]
    |-- remove_player(id)            [NEW]
    |-- pending_players (property)   [EXISTS]
    |
    v
TurnManager (turn_manager.py)
    |-- add_player(id)               [NEW]
    |-- remove_player(id)            [NEW]
    |-- player_ids (list)            [EXISTS]
    |-- actions (dict)               [EXISTS]
    |-- submit() / reset()           [EXISTS]
```

### Key Files

| File | Status | Role in Epic 14 |
|------|--------|-----------------|
| `sidequest/discord/bot.py` | Modify | Add reminder loop, enhance shared channel mirror formatting, wire drop-in/drop-out reaction handlers |
| `sidequest/game/turn_manager.py` | Modify | Add `add_player()` and `remove_player()` methods with barrier-sync invariant preservation |
| `sidequest/game/multiplayer_session.py` | Modify | Add `add_player()` and `remove_player()` that delegate to TurnManager and update the players dict |
| `sidequest/game/message_composer.py` | No change | Composes from `actions` dict, naturally handles variable player counts |

### Data Flow

**Turn Reminders (14-1):**
1. A periodic task (asyncio loop or nextcord `tasks.loop`) fires every N seconds during a turn.
2. It checks `MultiplayerSession.pending_players` for players who haven't submitted.
3. For each pending player, it sends a gentle DM reminder (e.g., "The party is waiting on your action!").
4. Reminders fire at a configurable interval (e.g., 30s) and only after some initial grace period.
5. The existing hard timeout (`check_turn_timeout`) remains as the final fallback after reminders.

**Shared Channel Mirror (14-2):**
1. `_deliver_narration()` currently sends `true_narration` to `party_channel` as raw text + embed.
2. Enhanced to post a well-formatted embed with turn number, scene summary, and player action attributions.
3. Must post the **true** narration (not perception-rewritten versions) so the shared channel is the canonical record.
4. Personal/perception-altered content is never mirrored -- DMs only.

**Drop-In (14-3):**
1. A new player reacts to the join message mid-session.
2. `on_raw_reaction_add()` detects the new player and triggers character selection/creation via DM.
3. Once the character is ready, `MultiplayerSession.add_player(id, character)` adds them to the roster.
4. `TurnManager.add_player(id)` adds the player ID to `player_ids`.
5. If a turn is in progress, the new player can submit an action for the current turn, or be excluded until the next turn (design decision per story).
6. The bot announces the new player in `party_channel`.

**Drop-Out (14-4):**
1. A player reacts to leave (remove reaction) or a host command removes them.
2. `MultiplayerSession.remove_player(id)` removes them from the players dict.
3. `TurnManager.remove_player(id)` removes the ID from `player_ids` and removes any pending action.
4. If the removed player was the last pending player, the barrier may now be reached -- the turn resolves immediately.
5. The bot announces the departure in `party_channel`.
6. The character remains in game state (can be picked up by another player or run by the host).

### Interface Contracts

**TurnManager additions:**
```python
def add_player(self, player_id: str) -> None:
    """Add a player to the turn roster. Only valid during PENDING phase."""

def remove_player(self, player_id: str) -> bool:
    """Remove a player from the turn roster. Returns True if barrier is now reached."""
```

**MultiplayerSession additions:**
```python
def add_player(self, player_id: str, character: Character) -> None:
    """Add a player mid-session."""

def remove_player(self, player_id: str) -> TurnResult | None:
    """Remove a player mid-session. Returns TurnResult if removal triggers barrier."""
```

### Invariants

- `TurnManager.player_ids` must always have at least one entry (validated by existing `_validate_player_ids`).
- Removing the last player is an error, not a valid operation.
- `remove_player()` during `ALL_SUBMITTED` phase should raise `InvalidTurnAction` (turn is already resolving).
- `add_player()` during `ALL_SUBMITTED` phase should raise `InvalidTurnAction` (wait for reset).
- The shared channel mirror must never contain perception-rewritten content.

## Cross-Epic Dependencies

**Depends on:**
- Epic 9/10 (Discord Bot Core + Session Management) -- provides `SidequestBot`, `MultiplayerSession`, `TurnManager`, barrier-sync turn loop, DM delivery pipeline. All Phase 1 infrastructure must be in place.
- Epic 11 (Perception & Asymmetric Information) -- the shared channel mirror (14-2) must post true narration, not rewritten narration. The mirror design must account for the `PerceptionRewriter` pipeline so that only the canonical narration reaches `#slabgorb`.
- Epic 12 (Discord Media Delivery) -- image embedding in the shared channel mirror should match image delivery patterns established in Epic 12.

**Depended on by:**
- Epic 15 (Discord Scaling & Distribution) -- drop-in/drop-out (14-3, 14-4) establishes dynamic roster management that Epic 15 extends to support more than 4 concurrent players and multiple sessions.
