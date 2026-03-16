# E10: Multiplayer Turn Engine — Epic Context

## 1. Epic Overview

E10 builds the core multiplayer turn loop: collect blind simultaneous actions from all players, compose them into a single prompt, route through the existing Orchestrator, and deliver narration back to each player's Discord DM. This is the engine that makes SideQuest a multiplayer game rather than a Discord chatbot relaying single-player commands.

The key innovation is **barrier-sync turns** — like planning poker, every player submits their action blind. Nobody sees what anyone else chose until the system has collected all inputs and resolved the turn. When two players reach for the same artifact, or one betrays the party while another covers their back, those decisions are genuinely independent. This is impossible at a physical table (where turn order leaks information) and no existing Discord RPG bot implements it.

The design principle throughout is: **do not modify the Orchestrator.** The Orchestrator already has a clean interface — `handle_player_input(text) -> str`. It accepts a string, routes to the right agent, updates state, and returns narration. The multiplayer layer composes multiple player actions into a single prompt string, calls the same interface, and distributes the response. The Orchestrator never knows it is serving multiple players.

### What "Done" Looks Like

- All active players submit actions via Discord DM; the bot collects them without revealing one player's action to another
- After all players submit, the system composes a `[PARTY ACTIONS]` prompt block and calls `orchestrator.handle_player_input()`
- The Orchestrator's narration response is delivered to each player's DM
- Messages exceeding Discord's 2000-character limit are split cleanly (at paragraph or sentence boundaries, not mid-word)
- Game state auto-saves after each turn resolution
- When a saved session is loaded, each player receives a "Previously on..." recap in their DM
- The TurnManager is a pure Python state machine with zero Discord dependency — fully unit-testable without mocking Discord

### Functional Requirements Covered

| FR | Description | Story |
|---|---|---|
| FR11 | Collect player actions simultaneously via DMs (blind submission) | 10-1, 10-4 |
| FR12 | Track which players have/haven't submitted | 10-1 |
| FR13 | Advance narrative only when all active players have submitted | 10-1, 10-3 |
| FR14 | Players submit actions via natural language DM | 10-4 |
| FR15 | Bot sends narration to each player's DM | 10-4 |
| FR18 | Split messages exceeding 2000-char limit | 10-6 |
| FR27 | Discord bot routes player input to Orchestrator | 10-3, 10-4 |
| FR28 | Orchestrator produces single "true" narration per turn | 10-3 (via existing Orchestrator) |

## 2. Dependencies

### Hard Dependencies (Must Exist Before E10 Work Starts)

| Dependency | Story | Status | Why |
|---|---|---|---|
| `sidequest/discord/` package skeleton | 9-1 | Backlog | All E10 modules live in `sidequest/discord/` |
| Discord CLI entry point (`--discord`) | 9-2 | Backlog | Bot must start before turns can be collected |
| SidequestBot — on_ready, join flow, player tracking | 9-3 | Backlog | 10-4 wires MultiplayerSession to the bot; the bot must exist and track players |
| Orchestrator API (`handle_player_input`) | Existing | Done | MultiplayerSession calls this directly — string in, string out |
| GameState save/load | Existing | Done | Auto-save (10-5) calls `GameState.save()` after each turn |

### Soft Dependencies (Can Develop in Parallel)

| Dependency | Story | Status | Why |
|---|---|---|---|
| Slash commands (`/start`, `/save`) | 9-4 | Backlog | `/start` triggers session load + recap (10-7), but 10-7 can stub the trigger for testing |
| Character selection at session start | 9-5 | Backlog | MultiplayerSession needs a `players: dict[str, Character]` mapping; the mechanism for building that mapping is 9-5, but 10-3 can accept it as a constructor argument |
| Session recovery | 9-7 | Backlog | Recovery loads auto-saved state (10-5 provides the save); the recovery flow itself is 9-7 |

### Downstream Dependents (Epics That Need E10)

| Dependent | Epic | Why |
|---|---|---|
| PerceptionRewriter | E11 | Rewrites narration per-player based on character statuses; hooks into MultiplayerSession's `_resolve_turn()` after the Orchestrator returns |
| Image delivery pipeline | E12 | Images are delivered per-turn alongside narration; needs the turn resolution flow from 10-3/10-4 |

### Timing Recommendation

Stories 10-1 and 10-2 have **zero external dependencies** — they are pure Python with no Discord imports. Start them immediately, even before E9 stories complete. Story 10-3 depends on 10-1 and 10-2 but can also be built and tested in isolation (it only needs an Orchestrator instance, not a live Discord bot). Story 10-4 is the first story that touches Discord infrastructure and requires 9-3 to be complete.

Recommended sequence:
1. **10-1 + 10-2** in parallel (pure data structures, TDD)
2. **10-3** (wires 10-1 and 10-2 to the Orchestrator)
3. **10-4** (wires 10-3 to the Discord bot — needs 9-3)
4. **10-5, 10-6, 10-7** can follow in any order after 10-3/10-4

## 3. Design Decisions

### Decision 1: Barrier-Sync, Not Round-Robin

**Problem:** How do multiple players submit actions in a multiplayer turn?

**Options considered:**

- **Round-robin turns:** Players take turns in a fixed order. Player B waits for Player A to act. Simple, but leaks information — Player B sees Player A's action before choosing, so "simultaneous" actions are a lie.
- **First-come-first-resolved:** Each player's action is processed immediately as it arrives. Fast, but creates ordering effects and race conditions. Two players reaching for the same item becomes a speed contest, not a dramatic choice.
- **Barrier-sync (chosen):** All players submit blind. The system waits until every active player has submitted, then resolves all actions at once. Like estimation poker — cards face down, reveal together.

**Why barrier-sync:** It creates genuinely independent decisions. Combined with asymmetric information (Epic 11), it produces scenarios impossible at a physical table. Player A knows the artifact is cursed (via a personal perception block), Player B doesn't. Both submit blind. The narration reveals consequences. This is the killer feature of the Discord multiplayer experience.

**Trade-off:** Players who submit early must wait for slower players. Mitigation: the TurnManager exposes `pending_players()` so the bot can send gentle status updates ("Waiting for Sera and Kael to act..."). Turn reminders are Phase 2 (FR38) but the data structure supports them from day one.

### Decision 2: Compose Prompt, Don't Modify Orchestrator

**Problem:** The Orchestrator expects a single `player_input` string. Multiplayer has multiple inputs.

**Decision:** A `MessageComposer` formats all player actions into a single `[PARTY ACTIONS]` block:

```
[PARTY ACTIONS]
Kael: I charge the goblin with my sword
Sera: I try to pick the lock on the chest while the others fight
Brennan: I cast a shield spell on Kael
```

The Orchestrator receives this as its `player_input` argument. It prepends `[GAME STATE]` as it always does. The agents see a party acting simultaneously and narrate accordingly.

**Why not modify the Orchestrator:** The Orchestrator is the stable core of the system. The TUI, the Discord bot, and any future frontend all share it. Keeping multiplayer concerns in a layer above preserves the single-responsibility boundary. The Orchestrator never needs to know whether one player or four submitted the input.

**Risk:** The `IntentRouter` was designed for single-player input. With a composed party prompt, routing accuracy may change. The ADR notes: if problematic, route on the first/primary action or add a party-aware routing mode. This is a playtesting concern, not a blocking design issue.

### Decision 3: TurnManager Is Pure Python — No Discord Imports

**Problem:** Turn state management could be coupled to Discord message events, making it hard to test.

**Decision:** `TurnManager` is a pure state machine. It tracks player IDs (strings), actions (strings), and submission status (set math). It has no knowledge of Discord, asyncio, or any I/O. It exposes:

- `submit(player_id, action)` — record an action
- `all_submitted() -> bool` — check if all players are in
- `pending_players() -> set[str]` — who hasn't acted yet
- `get_actions() -> dict[str, str]` — retrieve all actions for composition
- `reset()` — clear for next turn

This means TurnManager is fully unit-testable with plain pytest — no mocking, no fixtures, no async. Every state transition is deterministic and inspectable.

### Decision 4: Blocking Subprocess Calls in run_in_executor

**Problem:** `ClaudeAgent.send()` calls `subprocess.run()` which blocks. The Discord bot runs an asyncio event loop. A blocking call would freeze the entire bot.

**Decision:** `MultiplayerSession._resolve_turn()` is an `async` method that wraps the blocking orchestrator call in `asyncio.run_in_executor()`:

```python
loop = asyncio.get_event_loop()
true_narration = await loop.run_in_executor(
    None, lambda: asyncio.run(self.orchestrator.handle_player_input(prompt))
)
```

This runs the blocking subprocess in a thread pool, keeping the Discord event loop responsive. Players can still interact with the bot (e.g., check status, use slash commands) while the turn resolves.

**Note on `asyncio.run` inside executor:** `Orchestrator.handle_player_input` is an `async def` method (see `orchestrator.py` line 357). When running in an executor thread, it needs its own event loop — hence `asyncio.run()`. This is safe because the executor thread has no running event loop.

### Decision 5: Auto-Save Hooks Into Existing Infrastructure

**Problem:** Need to persist game state after each turn without adding new save mechanics.

**Decision:** The Orchestrator already calls `self._auto_save()` after each `handle_player_input()` call (see `orchestrator.py` line 390). This writes to `save_dir / "state.json"`. Story 10-5 simply ensures that `MultiplayerSession` configures the Orchestrator with a `save_dir`, and verifies the save happens after each multiplayer turn resolution.

No new save mechanism needed. The existing `GameState.save()` serializes all state including characters, combat, quest log, and agent sessions. The multiplayer layer adds nothing to the state model — turn tracking is ephemeral per-session.

## 4. The Barrier-Sync Model

This section explains the turn lifecycle in detail, since it is the core mechanic of E10.

### Turn Lifecycle

```
┌─────────────────────────────────────────────────────────┐
│                    COLLECTING PHASE                       │
│                                                           │
│  Player A submits ──→ TurnManager.submit("A", action)    │
│  Player B submits ──→ TurnManager.submit("B", action)    │
│  Player C has not submitted yet                           │
│                                                           │
│  TurnManager.all_submitted() → False                     │
│  TurnManager.pending_players() → {"C"}                   │
│  Bot can message: "Waiting for Player C..."              │
│                                                           │
│  Player C submits ──→ TurnManager.submit("C", action)    │
│  TurnManager.all_submitted() → True                      │
│                                                           │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│                    COMPOSITION PHASE                      │
│                                                           │
│  actions = TurnManager.get_actions()                     │
│  prompt = MessageComposer.compose(actions, players)      │
│                                                           │
│  Produces:                                                │
│  "[PARTY ACTIONS]                                        │
│   Kael: I charge the goblin                              │
│   Sera: I pick the lock                                  │
│   Brennan: I cast shield on Kael"                        │
│                                                           │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│                    RESOLUTION PHASE                       │
│                                                           │
│  narration = orchestrator.handle_player_input(prompt)     │
│                                                           │
│  The Orchestrator:                                        │
│  1. Prepends [GAME STATE] automatically                  │
│  2. Routes to the right agent (narrator/combat/npc)      │
│  3. Agent receives party actions as simultaneous input    │
│  4. Agent narrates what happens when all act at once      │
│  5. World state agent updates game state                 │
│  6. Auto-save fires via existing _auto_save()            │
│                                                           │
│  Returns: plain text narration (no markers, no format)   │
│                                                           │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│                    DELIVERY PHASE                         │
│                                                           │
│  For each player:                                         │
│    → Send narration to their Discord DM                  │
│    → Split if > 2000 chars (10-6)                        │
│    → Attach images if available (E12)                    │
│                                                           │
│  (E11 adds: check character statuses, rewrite narration  │
│   for players with perception-altering conditions)        │
│                                                           │
│  TurnManager.reset()                                     │
│  → Ready for next turn                                   │
│                                                           │
└─────────────────────────────────────────────────────────┘
```

### Edge Cases the TurnManager Must Handle

| Scenario | Behavior |
|---|---|
| Player submits twice before turn resolves | Second submission overwrites the first (player changed their mind) |
| Player disconnects mid-collection | Host can `/skip [player]` or the system times out after a configurable period (Phase 2). For MVP, the turn blocks until all submit. |
| Only one player in session | Barrier-sync degenerates gracefully to single-player mode — submit + immediate resolve |
| Player joins mid-turn | New player is added to the *next* turn's player set, not the current one |
| Action is empty string | Treated as "do nothing" / "wait and observe" — still counts as a submission |

### Why Not a More Complex State Machine?

The TurnManager has only two effective states: **collecting** and **ready to resolve**. There is no explicit "resolving" state because resolution is synchronous from the TurnManager's perspective — `MultiplayerSession._resolve_turn()` calls the orchestrator and resets. A more complex state machine (e.g., with IDLE, COLLECTING, RESOLVING, DELIVERING states) would add formality without value at the MVP scale of 4 players. If Phase 3 scaling (FR41) introduces concurrent sessions or player counts beyond 4, the state machine can be extended then.

## 5. Component Architecture

### File Layout

```
sidequest/discord/
├── __init__.py          # (from 9-1)
├── bot.py               # (from 9-3) — SidequestBot, event handlers
├── cli.py               # (from 9-2) — --discord entry point
├── turn_manager.py      # (10-1) TurnManager state machine
├── composer.py          # (10-2) MessageComposer prompt formatting
├── session.py           # (10-3) MultiplayerSession coordination
├── perception.py        # (E11) PerceptionRewriter — future
└── ...
```

### Module Relationships

```
              DiscordBot (bot.py)
                   │
          on_message (DM) handler
                   │
                   ▼
          MultiplayerSession (session.py)
           ┌───────┼───────────┐
           │       │           │
           ▼       ▼           ▼
     TurnManager  MessageComposer  PerceptionRewriter
    (turn_manager.py) (composer.py)   (perception.py)
                       │                    │
                       ▼                    │ (E11 — future)
              Orchestrator                  │
        (orchestrator.py — unchanged)       │
                       │                    │
                       ▼                    │
                  ClaudeAgent.send()        │
                  (subprocess.run)          │
                       │                    │
                       └────────────────────┘
                                │
                                ▼
                        Player DMs (delivery)
```

### Key Interfaces

**TurnManager** (10-1):
```python
class TurnManager:
    def __init__(self, player_ids: list[str]): ...
    def submit(self, player_id: str, action: str) -> None: ...
    def all_submitted(self) -> bool: ...
    def get_actions(self) -> dict[str, str]: ...
    def reset(self) -> None: ...
    def pending_players(self) -> set[str]: ...
```

**MessageComposer** (10-2):
```python
class MessageComposer:
    def compose(
        self,
        actions: dict[str, str],
        players: dict[str, Character],
    ) -> str: ...
```

**MultiplayerSession** (10-3):
```python
class MultiplayerSession:
    def __init__(self, orchestrator: Orchestrator, players: dict[str, Character]): ...
    async def submit_action(self, player_id: str, action: str) -> TurnStatus: ...
    async def _resolve_turn(self) -> tuple[TurnStatus, PartyResponse]: ...
```

## 6. Integration Points

### Orchestrator — The Unchanged Core

The entire multiplayer layer talks to the Orchestrator through one method:

```python
response = await self.orchestrator.handle_player_input(composed_prompt)
```

The `composed_prompt` is a `[PARTY ACTIONS]` block formatted by `MessageComposer`. The Orchestrator prepends `[GAME STATE]` (line 363-366 in `orchestrator.py`) and routes to the appropriate agent via the `IntentRouter`. The response is plain text narration — no markers, no structured output.

The Orchestrator already handles:
- State sync (`_sync_state()` writes game state for agents to read)
- Intent routing (narrator, combat, NPC, world_state)
- World state updates (`_apply_state_update()`)
- Auto-save (`_auto_save()` writes to `save_dir`)
- Scene interpretation and render queue submission

None of this changes for multiplayer.

### GameState — Reads for Composition, Saves for Persistence

`MessageComposer.compose()` needs `Character` objects to map player IDs to character names. These come from `GameState.characters` via the `players: dict[str, Character]` mapping maintained by `MultiplayerSession`.

`GameState.save()` is called by the Orchestrator's existing `_auto_save()` mechanism. Story 10-5 verifies this fires correctly after multiplayer turn resolution and ensures `save_dir` is properly configured when the Discord entry point constructs the Orchestrator.

### DiscordBot — DM Input/Output

Story 10-4 wires MultiplayerSession to the bot's `on_message` handler:

```python
# In bot.py on_message handler (simplified):
if isinstance(message.channel, nextcord.DMChannel):
    player_id = str(message.author.id)
    result = await self.session.submit_action(player_id, message.content)
    if result == TurnStatus.WAITING:
        await message.channel.send("Action received. Waiting for other players...")
    elif result[0] == TurnStatus.RESOLVED:
        party_response = result[1]
        for pid, narration in party_response.narration.items():
            user = self.bot.get_user(int(pid))
            dm = await user.create_dm()
            await dm.send(narration)  # 10-6 handles splitting
```

### PerceptionRewriter — E11 Hook Point

`MultiplayerSession._resolve_turn()` is designed with E11 in mind. After the Orchestrator returns the "true" narration, `_resolve_turn()` will call `self.perception.rewrite_for_players(true_narration, self.players)`. For E10, the PerceptionRewriter can be a no-op stub that returns the true narration for all players. E11 fills in the actual rewrite logic.

### Message Splitting — 10-6

Discord's message limit is 2000 characters. Story 10-6 implements a `split_message(text: str, limit: int = 2000) -> list[str]` utility that:

1. Splits at paragraph boundaries (`\n\n`) first
2. Falls back to sentence boundaries (`. `) if a paragraph exceeds the limit
3. Falls back to word boundaries as a last resort
4. Never splits mid-word

This is a pure function with no Discord dependency — testable with plain string assertions.

### "Previously on..." Recap — 10-7

When a session loads from a save file, each player receives a recap of recent events. This uses `GameState.narrative_log` (the list of narrative log entries maintained by the world_state agent) to construct a summary. Implementation options:

1. **Simple:** Concatenate the last N narrative log entries and send them verbatim
2. **LLM-powered:** Send the narrative log to a ClaudeAgent with a "summarize the recent events for a returning player" prompt

Recommendation: start with option 1 (simpler, no extra LLM call). If the raw log entries are too verbose or disjointed, switch to option 2. The story should support either approach behind a clean interface.

## 7. Story Breakdown Recommendations

### Story 10-1: TurnManager (2 pts)

**What to build:** `sidequest/discord/turn_manager.py` — the barrier-sync state machine.

**Test-first targets:**
- Submit actions for 3 players, verify `all_submitted()` is False after 2, True after 3
- `pending_players()` returns the correct set at each stage
- `get_actions()` returns all submitted actions
- `reset()` clears all actions; `all_submitted()` is False again
- Submitting twice overwrites the previous action
- Submitting from an unknown player_id raises an error (or is ignored — make a design choice and test it)
- Single player: `all_submitted()` is True after one submission

**No Discord imports.** No asyncio. Pure synchronous Python.

### Story 10-2: MessageComposer (2 pts)

**What to build:** `sidequest/discord/composer.py` — format party actions into a prompt.

**Test-first targets:**
- Compose 3 player actions into `[PARTY ACTIONS]\nKael: action\nSera: action\nBrennan: action`
- Character names come from the `players` dict, not the player_id strings
- Single player action produces `[PARTY ACTIONS]\nKael: action`
- Empty actions are included (player chose to do nothing)
- Special characters in actions are preserved (quotes, newlines within an action)

**Key design question:** Should the composer include character metadata (class, HP) in the prompt? The ADR says no — the Orchestrator already prepends `[GAME STATE]` which includes full character data. The composer only needs names and actions.

### Story 10-3: MultiplayerSession (3 pts)

**What to build:** `sidequest/discord/session.py` — the coordination layer.

**Test-first targets:**
- `submit_action()` returns `WAITING` until all players submit
- After all submit, `_resolve_turn()` is called and returns `RESOLVED` with narration
- The composed prompt passed to the Orchestrator matches `MessageComposer` output
- After resolution, `TurnManager` is reset (ready for next turn)
- The Orchestrator is called exactly once per turn (not once per player)

**Testing strategy:** Mock the Orchestrator — `handle_player_input()` returns a canned narration string. This avoids needing Claude CLI for unit tests. The integration test (with a real Orchestrator) is a separate concern for playtesting.

**Async considerations:** The tests need to be async (`pytest-asyncio`). The `run_in_executor` call wrapping the Orchestrator should be tested to verify it does not block the event loop.

### Story 10-4: Wire to DiscordBot (3 pts)

**What to build:** Connect `MultiplayerSession` to the bot's DM message handler and delivery pipeline.

**Depends on:** 9-3 (bot exists with player tracking) and 10-3 (session exists).

**Implementation:**
- Bot's `on_message` handler checks if message is a DM from a tracked player
- Calls `session.submit_action(player_id, message.content)`
- On `WAITING`: send acknowledgment ("Action received. Waiting for others...")
- On `RESOLVED`: deliver narration to each player's DM
- Show a "thinking" indicator or typing status while the Orchestrator processes

**Testing:** Use nextcord's test utilities or mock the Discord client. The real integration test is running the bot against a test Discord server.

### Story 10-5: Auto-Save (1 pt)

**What to build:** Verify auto-save fires after each multiplayer turn.

**Implementation:** The Orchestrator's `_auto_save()` already runs after `handle_player_input()`. This story ensures:
- The Discord CLI entry point passes `save_dir` to the Orchestrator constructor
- After a multiplayer turn resolves, the save file exists and contains current state
- The save file is loadable via `GameState.load()`

**Testing:** Call `submit_action()` for all players, verify `state.json` exists in `save_dir` with updated content.

### Story 10-6: Message Splitting (1 pt)

**What to build:** `split_message()` utility function.

**Test-first targets:**
- Message under 2000 chars returns a single-element list
- Message over 2000 chars splits at `\n\n` boundary
- Paragraph over 2000 chars splits at sentence boundary
- Sentence over 2000 chars splits at word boundary
- Empty string returns `[""]` or `[]` (design choice)
- Exactly 2000 chars is not split
- Split messages preserve all content (join should equal original minus whitespace adjustments)

### Story 10-7: "Previously on..." Recap (2 pts)

**What to build:** Generate a recap from saved state and deliver to each player on session load.

**Implementation:**
- Read `GameState.narrative_log` for recent entries
- Format into a "Previously on..." block with a heading
- Deliver to each player's DM when `/start` loads a save
- Include character name, location, and last known situation for context

**Depends on:** 10-4 (delivery mechanism to player DMs).

## 8. Risks and Open Questions

### Risks

| Risk | Severity | Mitigation |
|---|---|---|
| IntentRouter misclassifies party prompts | Medium | The `[PARTY ACTIONS]` format is unfamiliar to the router. Test with sample party prompts during 10-3. If routing degrades, route on the first action or add a "party" intent override. |
| Slow players block everyone | Medium | `pending_players()` enables status messages. Turn timeout is Phase 2 but the data model supports it. For MVP (4 friends on Sundays), social pressure is sufficient. |
| `run_in_executor` thread exhaustion | Low | Default thread pool is 5+ threads. With 1 orchestrator call per turn, contention is impossible at 4 players. |
| Orchestrator response quality degrades with multi-player prompt | Medium | The agents have never seen `[PARTY ACTIONS]` format. Playtesting will reveal whether the narration handles simultaneous actions well. If not, the narrator system prompt may need a multiplayer addendum — but this is a prompt-tuning fix, not an architecture change. |
| Race condition: two players submit at exactly the same time | Low | `TurnManager.submit()` is synchronous Python dict assignment. The Discord event loop is single-threaded (asyncio). There is no true concurrency in the collection phase — messages are processed sequentially by the event loop. |
| Message splitting breaks markdown formatting | Low | Discord supports markdown. Splitting at paragraph boundaries preserves most formatting. Edge case: a code block spanning the split point. Test with markdown-heavy narration. |

### Open Questions

1. **Action editing.** Can a player change their submitted action before the turn resolves? The TurnManager supports this (second `submit()` overwrites the first), but the UX needs design. Should the bot confirm the overwrite? Should it show the previous action? Recommend: allow overwrites silently for MVP. The bot acknowledges the new action without mentioning the old one.

2. **Turn timeout.** What happens if one player walks away? For MVP, the turn blocks indefinitely — the host can DM the absent player or kick them from the session. Phase 2 adds configurable timeouts (FR38). The TurnManager's `pending_players()` method already provides the data needed for timeout logic.

3. **Spectator mode.** Should non-players be able to watch the game in `#slabgorb`? The ADR mentions optional channel mirroring. For E10, narration goes only to player DMs. Channel mirroring is a follow-up story (FR39, Phase 2).

4. **Player count changes mid-turn.** If a player joins or leaves while a turn is being collected, what happens to `TurnManager.player_ids`? Recommendation: the player set is locked for the duration of a turn collection. Changes take effect on the next turn. `TurnManager` should expose `update_players(new_player_ids)` that is only callable between turns.

5. **Recap depth.** How many narrative log entries should the "Previously on..." recap include? Too few and returning players are lost. Too many and it is a wall of text. Recommend: last 5 entries or the entries since the last save, whichever is fewer. Make the count configurable.

6. **Composed prompt ordering.** Does the order of player actions in the `[PARTY ACTIONS]` block matter? If the narrator tends to give more narrative weight to the first action listed, that creates a subtle unfairness. Recommendation: randomize action order in the composed prompt each turn. This is a one-line change in `MessageComposer.compose()` and eliminates any ordering bias.
