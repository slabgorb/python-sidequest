# E9: Discord Bot Foundation -- Epic Context

## 1. Epic Overview

E9 builds the core Discord bot infrastructure that turns SideQuest from a single-operator CLI into a multiplayer game where every player has their own input. Today, one person types while the group watches a shared screen. After E9, each player interacts with the bot from their own Discord client -- reacting to join, selecting or creating a character via DM, and issuing slash commands to manage the session.

This epic is deliberately scoped to the foundation layer only: the bot process, the player join flow, character management, slash commands, and crash recovery. It does not include the turn engine (Epic 10), narrative delivery pipeline (Epic 11), or media embedding (Epic 12). Those epics depend on E9 but are separate concerns.

The guiding architectural principle is **additive, not invasive**. The entire Discord integration lives in a new `sidequest/discord/` package. The Orchestrator, CharacterBuilder, GameState, agents, and renderer pipeline are unchanged. The Discord bot is a thin I/O layer that routes events to the existing game engine, exactly as the TUI wraps the Orchestrator for terminal I/O.

### What "Done" Looks Like

- Host runs `sidequest --discord` and the bot comes online in the Discord server
- Bot posts a "React to join" message in `#slabgorb`; players react to register
- Host types `/start` to begin or resume a session (loads saved state if it exists)
- Each joined player selects an existing character or creates a new one via DM conversation
- `/save` persists the current game state; `/map` shows the current area map
- If the bot crashes, restarting `sidequest --discord` reloads auto-saved state and lets players rejoin
- The TUI (`sidequest` without `--discord`) continues to work exactly as before

## 2. Dependencies

### Hard Dependencies (Must Exist Before E9 Work Starts)

| Dependency | Source | Status | Why |
|---|---|---|---|
| `Orchestrator.handle_player_input()` | `sidequest/orchestrator.py` | Done | Bot routes player input through the existing orchestrator interface |
| `GameState.save()` / `GameState.load()` | `sidequest/game/state.py` | Done | `/start` loads saved state, `/save` persists it, auto-save after each turn |
| `CharacterBuilder` state machine | `sidequest/game/character_builder.py` | Done | Character creation via DM drives `start()`, `apply_choice()`, `apply_freeform()`, `build()` |
| `Character` model | `sidequest/game/character.py` | Done | Player-to-character binding, character selection, display |
| `GenrePackLoader` | `sidequest/genre/loader.py` | Done | Discord entry point loads genre packs the same way the CLI does |

### No Upstream Epic Dependencies

E9 is the foundation of the Discord multiplayer stack. All game engine components it needs already exist. There are no blocking dependencies on other epics.

### Downstream Dependents

| Epic | What It Needs from E9 |
|---|---|
| E10 (Turn Engine) | `SidequestBot` instance, player tracking, `MultiplayerSession` with player-character mapping |
| E11 (Narrative Delivery) | Bot DM delivery methods, player list, perception rewriter integration point |
| E12 (Media Delivery) | Slash command infrastructure (`/map`), bot DM file attachment capability |

### External Dependencies

| Dependency | Version | Why |
|---|---|---|
| `nextcord` | Latest stable (Python 3.12+) | Discord library -- actively maintained fork of discord.py |
| Discord bot token | N/A | `SIDEQUEST_DISCORD_TOKEN` environment variable |
| Discord server | Existing | Uses `#slabgorb` channel -- no programmatic channel creation |

## 3. Design Decisions

### 3.1. Library: Nextcord (Not discord.py, Not Pycord)

**Decision:** Use Nextcord as the Discord library.

**Rationale:** discord.py was abandoned and then revived with inconsistent maintenance. Pycord and Nextcord are the two main forks. Nextcord is actively maintained, supports Python 3.12+, has a consistent API, and provides an easy migration path if the ecosystem shifts. The API surface needed for E9 (bot events, slash commands, DM channels, reactions) is mature and stable in Nextcord.

**Consequence:** Add `nextcord` to `pyproject.toml` dependencies. No other libraries needed for the bot foundation.

### 3.2. SidequestBot as Thin I/O Layer

**Decision:** `SidequestBot` handles only Discord events and message delivery. All game logic stays in `MultiplayerSession` and the existing engine.

**Rationale:** This mirrors the existing pattern where `SidequestApp` (the TUI) wraps the Orchestrator for terminal I/O. The bot receives Discord events (`on_ready`, `on_reaction_add`, `on_message`, slash commands), translates them into game operations, and delivers results back to Discord. It does not contain game logic, turn management, or narrative processing.

**Consequence:** `SidequestBot` is straightforward to test -- mock the Discord client, assert that game methods are called with correct arguments. Game logic tests remain independent of Discord.

### 3.3. No Frontend ABC

**Decision:** Do not create a `Frontend` abstract base class shared by TUI and Discord.

**Rationale:** The codebase uses ABCs where there are multiple interchangeable implementations with similar interfaces (Renderer, AudioBackend, SynthesisEngine). The TUI is event-driven with widgets; Discord is message-driven with DMs. A "Frontend" ABC would be a leaky abstraction that adds complexity without value. The Orchestrator is the shared interface. Each frontend wraps it differently.

**Consequence:** The TUI and Discord bot are independent entry points. Code reuse happens at the Orchestrator and GameState level, not at a UI abstraction level.

### 3.4. Ephemeral Player-to-Character Binding

**Decision:** Player-to-character mapping is per-session, not persisted.

**Rationale:** At session start, each player selects which character they want to play. One player can control multiple characters (useful when someone is absent). This mapping lives only in memory for the duration of the session. Character state persists in the game save; player assignment does not.

**Consequence:** Every session starts with a character selection step. This is intentional -- it lets players swap characters between sessions and lets one person cover for an absent player. The `MultiplayerSession.players` dict (`discord_user_id -> Character`) is rebuilt at each session start.

### 3.5. Character Creation Drives Existing CharacterBuilder (No Changes)

**Decision:** Character creation via DM calls the existing `CharacterBuilder` methods (`start()`, `apply_choice()`, `apply_freeform()`, `set_name()`, `generate_stats()`, `build()`) with Discord I/O replacing Rich console prompts.

**Rationale:** The CharacterBuilder is a pure state machine -- it manages scenes, validates choices against genre rules, accumulates mechanical effects, and produces a `Character`. It has no I/O dependencies. The Discord handler simply replaces the terminal prompt loop: it sends scene narration and choices as a DM, waits for the player's response, and calls the appropriate builder method.

**Consequence:** Zero changes to `character_builder.py`. The Discord character creation handler is a thin adapter:

```
Bot DM: scene.narration + numbered choices
Player DM: "2"
Handler: builder.apply_choice(1)  # 0-indexed
Bot DM: next scene...
...
Handler: builder.build() -> Character
```

### 3.6. Foreground Process, No Daemon Mode

**Decision:** `sidequest --discord` runs as a foreground process with logs to stdout/stderr.

**Rationale:** This is a hobby project running on Keith's Mac during Sunday sessions. A daemon/service manager adds complexity with no benefit. The host watches the terminal for errors. If it crashes, they restart it. The auto-save system handles state recovery.

**Consequence:** No systemd units, no launchd plists, no PID files. Just `Ctrl+C` to stop.

### 3.7. Bot Token from Environment Variable

**Decision:** Discord bot token is loaded from `SIDEQUEST_DISCORD_TOKEN` environment variable.

**Rationale:** Simplest secure option. A `.env` file (gitignored) provides local convenience. No config file parsing, no secrets manager, no key vault. The token never touches version control.

**Consequence:** Add `.env` to `.gitignore`. Document the env var in setup instructions. Fail fast with a clear error if the variable is missing at startup.

### 3.8. Uses Existing Channel, No Programmatic Channel Creation

**Decision:** The bot uses the existing `#slabgorb` text channel. It does not create, delete, or modify channels.

**Rationale:** Channel management adds permissions complexity and creates cleanup problems. The server already has the channel. The bot just needs to post messages there and send DMs.

**Consequence:** The bot needs `Send Messages` and `Add Reactions` permissions in `#slabgorb`, plus the ability to DM server members. Channel ID can be configured via env var or discovered by name at startup.

## 4. Integration Points

### 4.1. Orchestrator Interface

The Discord bot wraps the same `Orchestrator` that the TUI uses. The integration surface is identical:

```python
# Initialization (same as main.py)
genre_pack = loader.load(args.genre)
state = GameState.load(save_path) if save_path.exists() else GameState()
orchestrator = Orchestrator(state=state, genre_pack=genre_pack, save_dir=save_dir)

# Per-turn (same interface, composed multi-player prompt)
response = orchestrator.handle_player_input(composed_prompt)

# State access
orchestrator.state.characters   # Character list for selection
orchestrator.state.to_json()    # For save/load
```

### 4.2. Async Bridge

`Orchestrator.handle_player_input()` is synchronous -- it calls `subprocess.run()` which blocks. The Discord bot runs an async event loop (nextcord is async). Solution: `await loop.run_in_executor(None, ...)`.

```python
loop = asyncio.get_event_loop()
response = await loop.run_in_executor(
    None, lambda: asyncio.run(orchestrator.handle_player_input(prompt))
)
```

This is standard asyncio practice. Each turn blocks a thread for the duration of the Claude subprocess call (10-30 seconds). With 4 players and sequential turns, this is not a concurrency concern.

### 4.3. CharacterBuilder Integration

The handler drives the CharacterBuilder exactly as `run_single_creation()` in `main.py` does, but with Discord DMs instead of Rich prompts:

| CLI Step | Discord Equivalent |
|---|---|
| `Prompt.ask("name?")` | Bot DM: "What is your character's name?" / wait for player DM response |
| `display_scene(scene)` | Bot DM: scene narration + numbered choice list |
| `Prompt.ask("Your choice")` | Wait for player DM (number or freeform text) |
| `display_character_summary()` | Bot DM: formatted character summary embed |
| `Confirm.ask("Accept?")` | Bot DM: "Accept this character? (yes/no)" / wait for response |

The builder methods called are: `set_name()`, `start()`, `apply_choice()` / `apply_freeform()`, `generate_stats()`, `build()`. All are synchronous and return immediately -- no executor needed.

### 4.4. GameState Save/Load

- `/start` checks for an existing save file and calls `GameState.load()` if found
- `/save` calls `state.save()` to the configured save directory
- Auto-save uses `orchestrator._auto_save()` which already runs after every `handle_player_input()` call
- On restart after crash, the bot loads the auto-saved state and players rejoin by reacting

### 4.5. Entry Point Integration

`sidequest/main.py` gets a `--discord` flag. When present, it imports and calls the Discord entry point instead of running the TUI loop:

```python
# In parse_args():
parser.add_argument("--discord", action="store_true", help="Run as Discord bot")

# In main():
if args.discord:
    from sidequest.discord.cli import run_discord
    asyncio.run(run_discord(args))
else:
    # existing TUI flow
```

## 5. File Structure

All new code lives in `sidequest/discord/`:

```
sidequest/discord/
    __init__.py
    bot.py              # SidequestBot -- Discord event handlers, slash commands
    session.py          # MultiplayerSession -- player tracking, orchestrator bridge
    cli.py              # Discord mode entry point (run_discord)
```

Note: `turn_manager.py`, `composer.py`, and `perception.py` from the ADR are Epic 10/11 concerns (barrier-sync turns and narrative delivery). E9 creates the package skeleton and the files needed for bot infrastructure, player join, and session management.

### Files Modified

| File | Change | Why |
|---|---|---|
| `pyproject.toml` | Add `nextcord` dependency | Discord library |
| `sidequest/main.py` | Add `--discord` flag to argparse, conditional import | Entry point for Discord mode |
| `.gitignore` | Add `.env` | Prevent token from being committed |

## 6. Story Breakdown Recommendations

### Story Ordering and Rationale

The stories are already well-ordered in the epic YAML. Here is the recommended approach for each:

**9-1: Add nextcord dependency and package skeleton (1 pt, P0)**

Smallest possible story. Add `nextcord` to `pyproject.toml`, create `sidequest/discord/__init__.py`, verify the import works. This unblocks all other stories.

- AC: `from sidequest.discord import bot` does not raise ImportError
- AC: `nextcord` appears in project dependencies
- Test: import test, dependency resolution test

**9-2: Discord CLI entry point (2 pts, P0, depends on 9-1)**

Add `--discord` flag to `main.py`. When set, call `run_discord()` from `sidequest/discord/cli.py`. The entry point loads the genre pack, initializes the Orchestrator, reads `SIDEQUEST_DISCORD_TOKEN` from env, and starts the bot. Fail fast with a clear error if the token is missing.

- AC: `sidequest --discord` starts the bot process (connects to Discord gateway)
- AC: `sidequest` (without `--discord`) still runs the TUI as before
- AC: Missing `SIDEQUEST_DISCORD_TOKEN` prints a clear error and exits with non-zero code
- Test: mock nextcord, verify bot.run() is called with the token; verify missing token raises SystemExit

**9-3: SidequestBot -- on_ready, join message, player tracking (3 pts, P0, depends on 9-2)**

The core bot class. On `on_ready`, post a join message to `#slabgorb` with a reaction emoji. On `on_reaction_add`, track the player (Discord user ID) as joined. Maintain a `joined_players: set[int]` of Discord user IDs who have reacted.

- AC: Bot posts "SideQuest is ready -- react to join" in the configured channel on startup
- AC: Reacting to the join message adds the user to the joined players set
- AC: Removing the reaction removes the user from joined players
- AC: Bot ignores its own reactions
- Test: mock Discord events, verify player tracking state

**9-4: Slash commands -- /start, /save, /map (3 pts, P1, depends on 9-3)**

Register three slash commands. `/start` loads the save file (if it exists), sends each joined player a DM confirming the session is active, and transitions the session to "active." `/save` calls `state.save()` and confirms in the channel. `/map` is a stub that acknowledges the command (full implementation in E12).

- AC: `/start` loads saved state, DMs each joined player, posts confirmation in channel
- AC: `/start` with no save file starts a fresh session
- AC: `/save` persists state and confirms in channel
- AC: `/map` responds with "Map coming soon" or similar placeholder
- AC: Commands are only usable by the host (permission check)
- Test: mock interactions, verify state load/save calls, verify DM delivery

**9-5: Character selection at session start via DM (2 pts, P1, depends on 9-3)**

After `/start`, each joined player receives a DM listing available characters from the loaded GameState. The player replies with a number to select their character. One player can select multiple characters. The session tracks the `discord_user_id -> Character` mapping.

- AC: Player receives DM with numbered character list after `/start`
- AC: Player replies with a number and is bound to that character for the session
- AC: Player can select a second character (for absent players)
- AC: Invalid selection (out of range, non-numeric) prompts retry
- Test: mock DM exchange, verify player-character binding

**9-6: Character creation via DM (3 pts, P1, depends on 9-5)**

If a player has no existing character (or chooses "create new"), the bot drives character creation via DM using the CharacterBuilder state machine. Scene narration and choices are sent as DMs. Player responses are routed to `apply_choice()` or `apply_freeform()`. On completion, the character is added to the GameState and announced in `#slabgorb`.

- AC: "Create new character" option appears in the character selection DM
- AC: Full character creation flow works via DM (name, scenes, stats, confirmation)
- AC: Completed character is added to `GameState.characters`
- AC: Bot announces new character in the game channel
- AC: Player can reject and restart creation (matching CLI behavior)
- Test: mock DM conversation through full creation flow, verify Character produced matches builder output

**9-7: Session recovery (2 pts, P1, depends on 9-4)**

On restart, the bot loads the auto-saved state, reconnects to Discord, posts a "Where were we?" message, and lets players rejoin by reacting. The session resumes from the last auto-save point.

- AC: Restarting `sidequest --discord` loads the auto-saved state
- AC: Bot posts a recovery message in the channel with a react-to-rejoin prompt
- AC: Players who rejoin are prompted to re-select their characters
- AC: Total recovery time (restart to playable) is under 2 minutes
- Test: simulate crash/restart cycle, verify state continuity

### Sprint Plan

All 7 stories fit in a single sprint (16 points total). The dependency chain is:

```
9-1 -> 9-2 -> 9-3 -> 9-4 -> 9-7
                  |-> 9-5 -> 9-6
```

Stories 9-4 and 9-5 can be worked in parallel after 9-3 completes. Stories 9-6 and 9-7 can be worked in parallel after their respective dependencies.

## 7. Risks and Open Questions

### Risks

| Risk | Severity | Mitigation |
|---|---|---|
| Nextcord breaks Python 3.12+ compatibility in a future release | Low | Pin version. Nextcord is actively maintained with good release discipline. Migration to another fork is straightforward -- the API surface used (events, slash commands, DMs) is standard across forks. |
| Discord rate limits during player join/DM flow | Low | 4 players means at most ~10 API calls during setup. Discord's rate limit is 50 req/sec. Not a concern at this scale. |
| Bot token leaks into git history | High | `.env` in `.gitignore` from story 9-1. Fail-fast if token is loaded from a non-env source. CI should not need a real token (all tests mock the Discord client). |
| Character creation DM conversation gets confused with game input | Medium | Track per-player state: `CREATING_CHARACTER`, `SELECTING_CHARACTER`, `PLAYING`. Only route DMs to the CharacterBuilder when the player is in creation state. |
| `run_in_executor` blocks a thread per orchestrator call | Low | With 4 players and sequential turns, only one thread is blocked at a time. The default executor has enough threads. Not a concern until player count scales past MVP. |
| Channel ID discovery fails (channel renamed, bot lacks permissions) | Medium | Fail fast at startup if the configured channel is not found. Log a clear error: "Cannot find channel #slabgorb -- check bot permissions." |

### Open Questions

1. **Channel discovery: by name or by ID?** Finding `#slabgorb` by name is fragile (rename breaks it). Using a channel ID env var (`SIDEQUEST_CHANNEL_ID`) is more robust but less convenient. Recommendation: support both -- try env var first, fall back to name-based discovery, fail fast if neither works.

2. **Host permissions: how to identify the host?** The `/start` and `/save` commands should be host-only. Options: (a) the user who started the bot process registers their Discord ID, (b) check for a Discord role, (c) first player to react is the host. Recommendation: pass the host's Discord user ID as an env var (`SIDEQUEST_HOST_ID`) or use the server owner as the default host.

3. **Multi-character assignment UX.** When a player controls multiple characters, how do they indicate which character is acting? This is an E10 (turn engine) concern, but E9 needs to set up the data structure correctly. Recommendation: `MultiplayerSession.players` should be `dict[int, list[Character]]` (one player to many characters) rather than `dict[int, Character]`.

4. **Bot intents and permissions.** Nextcord requires declaring which Gateway Intents the bot uses. E9 needs: `GUILD_MESSAGES`, `GUILD_MESSAGE_REACTIONS`, `DIRECT_MESSAGES`, `MESSAGE_CONTENT`. The `MESSAGE_CONTENT` intent requires verification for bots in 100+ servers, but this bot runs in one private server. Document the required intents and permissions in setup instructions.

5. **Testing strategy for async Discord code.** The bot event handlers are async. Unit tests should mock the nextcord client entirely and test the handler logic in isolation. Integration tests (if needed) can use nextcord's built-in test utilities or a local Discord mock server. Recommendation: keep the bot layer thin enough that unit tests on `MultiplayerSession` and the character creation handler cover the important logic without needing a real Discord connection.

6. **Save file location for Discord sessions.** The CLI currently uses a default save directory. Discord sessions should save to the same location (or a Discord-specific subdirectory). Recommendation: use `~/.sidequest/saves/discord/` to keep Discord saves separate from TUI saves, since they may have different session histories.
