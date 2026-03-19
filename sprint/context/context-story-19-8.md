---
parent: context-epic-19.md
workflow: tdd
---

# Story 19-8: Wire Discord character creation and selection flows

## Business Context

Discord character creation and selection are fully built (`CharacterCreationDM` in `character_create.py`, `CharacterSelector` in `character_select.py`) but never imported or referenced by `SidequestBot`. Players joining via Discord have no way to create or select characters -- the flows are dead code. This is blocking for the Sunday game session and Epic 14 (Discord Session QoL), which assumes per-player character creation works in multiplayer.

The wiring gap is narrow: `SidequestBot.on_message()` currently ignores DMs unless they start with `/turn`. Character creation and selection DMs are never dispatched to their handlers.

## Technical Guardrails

- **Minimal new code.** The subsystems are built and tested. This story imports them into `bot.py` and adds routing logic -- no new game mechanics.
- **DM-based flows stay in DMs.** Character creation and selection happen via Discord DM to keep asymmetric info out of the game channel. Only the final "X has entered the world" announcement goes to the game channel.
- **State ownership.** `CharacterCreationDM` already appends the completed character to `GameState.characters`. `CharacterSelector.confirm_selection()` already assigns `player_name`. The bot just needs to track which users have active flows.
- **Render queue and game channel passthrough.** `CharacterCreationDM` accepts optional `render_queue` and `game_channel` params for portrait rendering and public announcements. Wire these from the bot's existing `self.orchestrator.render_queue` and `self.game_channel`.
- **Genre pack dependency.** Both flows require a `GenrePack`. Source it from `self.orchestrator.genre_pack`.
- **No slash command registration.** This story wires DM message routing, not slash commands. Story 19-13 handles slash command routing separately.

## Scope Boundaries

### In Scope

- Import `CharacterCreationDM` / `start_character_creation_dm` and `CharacterSelector` / `start_character_selection` into `bot.py`
- Add a `dict[int, CharacterCreationDM | CharacterSelector]` tracker on `SidequestBot` for active DM flows per user
- Route non-`/turn` DMs to active creation/selection flows via `handle_response()`
- Add a method to initiate character creation for a user (called when a new player joins or types "new" during selection)
- Add a method to initiate character selection for a user (called at session start for players with existing characters in the roster)
- Handle the `CharacterSelector` returning `"CREATE_NEW"` by transitioning the user into `CharacterCreationDM`
- Clean up the flow tracker entry when creation/selection completes
- Tests for all new routing logic (TDD)

### Out of Scope

- Multiplayer session orchestration changes (existing `setup_multiplayer_session` is untouched)
- Slash command integration for `/create` or `/select` (that is 19-13)
- Changes to `CharacterCreationDM` or `CharacterSelector` internals
- Character persistence beyond what `GameState` already provides
- Voice channel or audio pipeline changes

## AC Context

### AC 1: Bot imports and tracks active character flows

`SidequestBot.__init__()` gains an `_active_flows: dict[int, CharacterCreationDM | CharacterSelector]` mapping user IDs to their active DM flow. When a flow completes (character built or selected), the entry is removed.

**Key files:** `sidequest/discord/bot.py`

### AC 2: DM messages route to active flows

`on_message()` checks `_active_flows` before the `/turn` check. If a user has an active flow, their DM text is dispatched to the flow's `handle_response()`. This means creation/selection takes priority over `/turn` while a flow is active.

**Key files:** `sidequest/discord/bot.py`

### AC 3: Character creation can be initiated for a user

A method like `start_creation(user)` creates a `CharacterCreationDM` with the orchestrator's `genre_pack`, `state`, `render_queue`, and `game_channel`, stores it in `_active_flows`, and calls `flow.start()`.

**Key files:** `sidequest/discord/bot.py`, `sidequest/discord/character_create.py`

### AC 4: Character selection can be initiated for a user

A method like `start_selection(user)` creates a `CharacterSelector` with the orchestrator's `state` and stores it in `_active_flows`. Presents the roster via DM. If the user responds with "new"/"create", the selector returns `"CREATE_NEW"` and the bot transitions them into character creation (AC 3).

**Key files:** `sidequest/discord/bot.py`, `sidequest/discord/character_select.py`

### AC 5: Completed characters are announced in game channel

When `CharacterCreationDM` completes, it already handles the game channel announcement internally (via the `game_channel` param). The bot just needs to pass `self.game_channel` when constructing the flow. Verify this works end-to-end in an integration test.

**Key files:** `sidequest/discord/bot.py`, `sidequest/discord/character_create.py`

### AC 6: Selection-to-creation transition works

When `CharacterSelector.handle_response()` returns `"CREATE_NEW"`, the bot removes the selector from `_active_flows` and calls `start_creation(user)` to begin the creation flow. This must be seamless from the player's perspective.

**Key files:** `sidequest/discord/bot.py`

## Assumptions

- `self.orchestrator` is set and has `.genre_pack`, `.state`, and `.render_queue` attributes by the time character flows are initiated. The bot already guards on `self.orchestrator is not None` in `on_message()`.
- `CharacterCreationDM` signals completion when `self.builder.state == BuilderState.COMPLETE` -- subsequent calls to `handle_response()` are no-ops. The bot can detect completion by checking `flow.builder.state == BuilderState.COMPLETE` after dispatching.
- `CharacterSelector.handle_response()` returns a `Character` object on successful selection, `"CREATE_NEW"` for new character request, or `None` for invalid input. The bot uses the return value to decide next steps.
- The `start_character_selection()` free function in `character_select.py` handles the initial DM presentation (roster listing). The bot can either call this or replicate the pattern inline.
- No concurrent flow conflicts: a user can only have one active flow at a time. Starting a new flow for a user who already has one should replace the old flow.

## Key Source Files

| File | Role |
|------|------|
| `sidequest/discord/bot.py` | Primary modification target -- add imports, flow tracker, DM routing |
| `sidequest/discord/character_create.py` | `CharacterCreationDM`, `start_character_creation_dm()` |
| `sidequest/discord/character_select.py` | `CharacterSelector`, `start_character_selection()` |
| `sidequest/game/character_builder.py` | `BuilderState` enum (for completion detection) |
| `sidequest/game/state.py` | `GameState.characters` list (mutated by flows) |
| `sidequest/game/character.py` | `Character` model |
