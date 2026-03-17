# ADR: Discord Multiplayer Architecture

**Status:** Proposed
**Date:** 2026-03-16
**PRD:** `sprint/planning/prd-discord-multiplayer.md`

## Context

SideQuest needs a Discord frontend for multiplayer. The existing architecture has a clean integration point: `Orchestrator.handle_player_input(text) -> str` accepts a string and returns a string. The TUI and all game logic sit behind this interface.

The challenge is that multiplayer introduces three new concerns the current architecture doesn't handle:
1. **Multiple simultaneous player inputs** (barrier-sync collection)
2. **Structured multi-target output** (shared block + per-player personal blocks)
3. **Discord as an async event-driven I/O layer**

## Decision

### Principle: Don't touch the Orchestrator

The Orchestrator stays unchanged. A new `MultiplayerSession` layer sits between Discord and the Orchestrator, handling multiplayer concerns. This follows the existing pattern: just as the TUI's `SidequestApp` wraps the Orchestrator for terminal I/O, `MultiplayerSession` wraps it for multiplayer I/O.

### Architecture

```
Discord Users (DMs)
       │
       ▼
  DiscordBot (nextcord)
       │
       ▼
  MultiplayerSession
   ├── TurnManager (barrier-sync)
   ├── MessageComposer (prompt formatting)
   └── ResponseParser (shared/personal block extraction)
       │
       ▼
  Orchestrator.handle_player_input(composed_prompt) -> str
       │
       ▼
  Claude Agents (narrator, combat, npc, world_state)
```

### Component Design

#### 1. DiscordBot (`sidequest/discord/bot.py`)

The Discord event handler. Thin layer — receives messages, routes to MultiplayerSession, delivers responses to player DMs.

```python
class SidequestBot:
    """Discord bot — thin I/O layer."""

    def __init__(self, session: MultiplayerSession):
        self.session = session
        self.bot = nextcord.Bot(...)

    # Event handlers:
    # - on_ready: post join message to game channel
    # - on_reaction_add: player joins session
    # - on_message (DM): player submits action → session.submit_action()
    # - slash commands: /start, /save, /map, /roll
    #
    # Delivery:
    # - send_to_player(player_id, shared_block, personal_block, images)
    # - send_to_channel(channel, shared_block)  # optional mirror
```

**Library choice: Nextcord.** Actively maintained, Python 3.12+, consistent API, easy migration path if needed. See Perplexity research in PRD for full rationale.

#### 2. MultiplayerSession (`sidequest/discord/session.py`)

The multiplayer coordination layer. Owns the Orchestrator, TurnManager, and the perception rewrite pipeline.

```python
class MultiplayerSession:
    """Coordinates multiplayer turns over the Orchestrator."""

    def __init__(self, orchestrator: Orchestrator, players: dict[str, Character]):
        self.orchestrator = orchestrator
        self.players = players  # discord_user_id → Character
        self.turn_manager = TurnManager(list(players.keys()))
        self.composer = MessageComposer()
        self.perception = PerceptionRewriter()

    async def submit_action(self, player_id: str, action: str) -> TurnStatus:
        """Player submits an action. Returns whether the turn is complete."""
        self.turn_manager.submit(player_id, action)
        if self.turn_manager.all_submitted():
            return await self._resolve_turn()
        return TurnStatus.WAITING

    async def _resolve_turn(self) -> TurnStatus:
        """All players submitted — compose, send to orchestrator, rewrite if needed."""
        actions = self.turn_manager.get_actions()

        # Compose multiplayer prompt
        prompt = self.composer.compose(actions, self.players)

        # Call orchestrator (blocking subprocess — run in executor)
        loop = asyncio.get_event_loop()
        true_narration = await loop.run_in_executor(
            None, lambda: asyncio.run(self.orchestrator.handle_player_input(prompt))
        )

        # Build per-player narration based on character statuses
        result = await self.perception.rewrite_for_players(
            true_narration, self.players
        )

        self.turn_manager.reset()
        return TurnStatus.RESOLVED, result
```

#### 3. TurnManager (`sidequest/discord/turn_manager.py`)

Pure state machine for barrier-sync. No Discord dependency.

```python
class TurnManager:
    """Barrier-sync turn collection."""

    def __init__(self, player_ids: list[str]):
        self.player_ids = set(player_ids)
        self._actions: dict[str, str] = {}

    def submit(self, player_id: str, action: str) -> None:
        self._actions[player_id] = action

    def all_submitted(self) -> bool:
        return set(self._actions.keys()) == self.player_ids

    def get_actions(self) -> dict[str, str]:
        return dict(self._actions)

    def reset(self) -> None:
        self._actions.clear()

    def pending_players(self) -> set[str]:
        return self.player_ids - set(self._actions.keys())
```

#### 4. MessageComposer (`sidequest/discord/composer.py`)

Formats multiple player actions into a single prompt for the Orchestrator. No special output format instructions needed — the Orchestrator produces a single "true" narration as it always has.

```python
class MessageComposer:
    """Composes multiplayer actions into a single orchestrator prompt."""

    def compose(
        self, actions: dict[str, str], players: dict[str, Character]
    ) -> str:
        lines = []
        for player_id, action in actions.items():
            char = players[player_id]
            lines.append(f'{char.name}: {action}')
        return "[PARTY ACTIONS]\n" + "\n".join(lines)
```

The Orchestrator prepends `[GAME STATE]` automatically. The composer just formats the actions. The response is plain narration — no markers to parse.

#### 5. PerceptionRewriter (`sidequest/discord/perception.py`)

The key innovation. Checks each player's character for perception-altering statuses. Players without statuses all receive the identical "true" narration. Players WITH statuses get a rewritten version that reflects their altered perception.

```python
@dataclass
class PartyResponse:
    """Per-player narration after perception rewrites."""
    narration: dict[str, str]  # player_id → their narration
    true_narration: str        # canonical "what actually happened"

class PerceptionRewriter:
    """Rewrites narration for players with perception-altering statuses."""

    async def rewrite_for_players(
        self,
        true_narration: str,
        players: dict[str, Character],
    ) -> PartyResponse:
        result: dict[str, str] = {}

        # Identify players with active statuses
        affected = {
            pid: char for pid, char in players.items()
            if char.statuses  # non-empty status list
        }

        # Unaffected players get identical true narration
        for pid in players:
            if pid not in affected:
                result[pid] = true_narration

        # Affected players get rewritten narration (can parallelize)
        for pid, char in affected.items():
            rewritten = await self._rewrite(true_narration, char)
            result[pid] = rewritten

        return PartyResponse(narration=result, true_narration=true_narration)

    async def _rewrite(self, narration: str, character: Character) -> str:
        """Ask an LLM to rewrite narration through this character's perception.

        The status is open-ended text. The LLM interprets how it affects
        what the character perceives. Examples:
        - "blinded" → remove visual descriptions, enhance sounds/smells
        - "charmed by Lady Ashworth" → Lady Ashworth appears trustworthy
        - "can read Ancient Runic" → translate any runes in the scene
        - "paranoid delusion" → subtle threatening undertones in everything
        """
        prompt = (
            f"Rewrite this narration as perceived by {character.name}, "
            f"who has the following active conditions: "
            f"{', '.join(character.statuses)}.\n\n"
            f"Keep the same length and style. Change only what their "
            f"condition would alter about their perception.\n\n"
            f"Original narration:\n{narration}"
        )
        # Uses a dedicated ClaudeAgent for perception rewrites
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self._rewrite_agent.send, prompt
        )
```

**Key properties:**
- **Open-ended statuses** — `character.statuses` is a `list[str]`. Any string works. The rewrite agent interprets it.
- **Cost scales with drama** — most turns: 0 rewrites, 1 LLM call total. A turn where one player is charmed: 1 extra call. Rare.
- **No marker parsing** — no `[SHARED]`/`[PERSONAL]` format to get wrong. The orchestrator outputs plain narration. The rewriter outputs plain narration. Both are just text.
- **Parallelizable** — if multiple players have statuses, rewrites can run concurrently via `asyncio.gather`.
- **Graceful degradation** — if the rewrite fails, fall back to the true narration. The player just doesn't get their altered perception that turn.

#### 6. Image Delivery

The existing `SceneInterpreter` + `RenderQueue` pipeline stays unchanged. The `RenderQueue.on_complete` callback is wired to upload the rendered image to each player's DM via the Discord bot.

```python
async def on_render_complete(result: RenderResult) -> None:
    file = nextcord.File(result.image_path)
    for player_id in session.players:
        user = bot.get_user(int(player_id))
        await user.send(file=file)
```

#### 7. Character Creation via DM

The existing `CharacterBuilder` state machine is driven as a multi-step Discord conversation:

```
Bot DM: "Welcome! Let's create your character."
Bot DM: [scene.narration] + [scene.choices as numbered list]
Player: "2"
Bot: builder.apply_choice(1)  # 0-indexed
Bot DM: [next scene...]
...
Bot DM: "Meet your character: [narrative summary]" + [portrait image]
```

No changes to `CharacterBuilder` needed. The Discord handler just calls `start()`, `apply_choice()`/`apply_freeform()`, and `build()` in sequence.

#### 8. Entry Point (`sidequest/discord/cli.py`)

```python
# sidequest --discord
async def run_discord():
    genre_pack = load_genre_pack(args.genre)
    state = GameState.load(save_path) if save_path.exists() else GameState()
    renderer = create_renderer(...)  # or NullRenderer()
    orchestrator = Orchestrator(state, genre_pack, renderer, save_dir=save_dir)
    session = MultiplayerSession(orchestrator, players={})
    bot = SidequestBot(session)
    bot.run(os.environ["SIDEQUEST_DISCORD_TOKEN"])
```

### What Changes in Existing Code

| File | Change | Why |
|------|--------|-----|
| `pyproject.toml` | Add `nextcord` dependency | Discord library |
| `sidequest/main.py` | Add `--discord` flag | Entry point for Discord mode |
| `.gitignore` | Add `.env` or token config | NFR6/NFR7: token security |

**That's it.** No changes to Orchestrator, agents, GameState, CharacterBuilder, or the renderer pipeline. The entire Discord integration is additive — new files in `sidequest/discord/`.

### What We Reuse (Everything)

| Existing Component | Reuse Strategy |
|-------------------|----------------|
| `Orchestrator.handle_player_input()` | Call directly — string in, string out |
| `CharacterBuilder` | Drive via DM conversation, no changes |
| `GameState.save()`/`load()` | Same save files, same format |
| `SceneInterpreter` + `RenderQueue` | Wire `on_complete` to Discord upload |
| `IntentRouter` | Works on composed party prompt |
| Genre pack system | Same packs, same prompts |
| `AudioMixer` + voice pipeline | Phase 2: swap pygame output for Discord voice adapter |

### Key Architectural Decisions

**1. No Frontend ABC.**

The codebase has ABCs for Renderer, AudioBackend, and SynthesisEngine because those have multiple interchangeable implementations. A "Frontend" ABC would have exactly two implementations (TUI, Discord) with completely different interfaces. The TUI is event-driven with widgets; Discord is message-driven with DMs. An ABC would be a leaky abstraction that adds complexity without value.

Instead: the Orchestrator is the shared interface. Each frontend wraps it differently.

**2. Status-driven perception rewrites, not structured output markers.**

The original design asked the LLM to produce `[SHARED]` and `[PERSONAL: name]` markers in its response. This is fragile (LLM may not follow format) and limited (can only append info, not alter perception).

The revised design: the Orchestrator produces a single "true" narration — plain text, no markers. A `PerceptionRewriter` checks each character for active statuses. Characters without statuses get the true narration verbatim. Characters with statuses (blinded, charmed, etc.) get a rewritten version via a second LLM call that interprets how the status alters their perception.

This is superior because:
- Common case (no statuses) requires zero parsing and zero extra calls
- Statuses are open-ended strings — "blinded," "charmed by Lady Ashworth," "can read Ancient Runic" — the LLM interprets them
- A charmed character gets a *completely different scene*, not the real scene plus a footnote
- Graceful degradation: if the rewrite call fails, the player gets the true narration

**3. Multiplayer prompt composition, not Orchestrator modification.**

Rather than teaching the Orchestrator about multiple players, we compose a single prompt that contains all player actions formatted as `[PARTY ACTIONS]`. The Orchestrator processes it like any other input. This keeps the Orchestrator unchanged and single-responsibility.

**4. Blocking subprocess calls wrapped in run_in_executor.**

`ClaudeAgent.send()` uses `subprocess.run` (blocking). The Discord bot runs an async event loop. Solution: `await loop.run_in_executor(None, orchestrator.handle_player_input, prompt)`. This is standard asyncio practice and avoids modifying the agent execution model.

**5. Bot token via environment variable.**

`SIDEQUEST_DISCORD_TOKEN` loaded from env. A `.env` file (gitignored) provides local convenience. No config file parsing needed.

### File Structure

```
sidequest/discord/
├── __init__.py
├── bot.py              # SidequestBot — Discord event handlers, slash commands
├── session.py          # MultiplayerSession — turn coordination, orchestrator bridge
├── turn_manager.py     # TurnManager — barrier-sync state machine
├── composer.py         # MessageComposer — party action prompt formatting
├── perception.py       # PerceptionRewriter — status-driven narration rewrites
└── cli.py              # Discord mode entry point
```

### Phase 2: Audio to Discord Voice

When ready, the AudioMixer's pygame output is replaced with a Discord voice adapter:

```
AudioMixer (existing, 3 channels)
    │
    ▼ PCM audio stream
DiscordVoiceAdapter (new)
    │
    ▼ FFmpeg → Opus encoding
Discord Voice Channel
```

The `DiscordVoiceAdapter` implements `AudioBackend` — same ABC the `AudioMixer` already uses. The existing ducking, crossfade, and effects chain all work unchanged.

## Consequences

**Positive:**
- Zero changes to existing game engine code
- All new code is in `sidequest/discord/` — easy to find, test, remove
- TUI continues to work exactly as before
- Multiplayer logic (TurnManager, PerceptionRewriter) is pure Python with no Discord dependency — fully unit-testable
- Status-driven perception model is open-ended — any status string works without code changes
- Common case (no statuses) has zero overhead — one LLM call, identical output to all players
- Phase 2 audio adapter follows existing `AudioBackend` pattern

**Negative:**
- Perception rewrites add an extra LLM call per affected player per turn (~10-30s each). Parallelizable via `asyncio.gather` but still adds latency when statuses are active.
- `run_in_executor` means each turn blocks a thread for the duration of the Claude subprocess call
- The composed party prompt is larger than a single-player prompt, which may affect agent response quality — needs playtesting
- `Character` model needs a `statuses: list[str]` field added

**Risks:**
- The `IntentRouter` was designed for single-player input. With composed party actions, routing accuracy may change. If problematic, route on the first/primary action or add a party-aware routing mode.
- Perception rewrites depend on LLM quality — a bad rewrite could be confusing rather than immersive. The rewrite prompt needs tuning through playtesting. Fallback is always the true narration.
- Statuses must be managed carefully. Who adds/removes statuses? The world_state agent's JSON patch system already handles character mutations — statuses slot into that existing mechanism.
