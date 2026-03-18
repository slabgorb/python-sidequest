---
story_id: "10-4"
jira_key: "none"
epic: "10"
workflow: "tdd"
---
# Story 10-4: Wire MultiplayerSession to DiscordBot — DM input collection and narration delivery

## Story Details
- **ID:** 10-4
- **Jira Key:** none (personal project)
- **Epic:** 10 - Multiplayer Turn Engine
- **Workflow:** tdd
- **Stack Parent:** none (standard workflow)

## Story Description

Wire the MultiplayerSession (10-3) to the DiscordBot command handler. Implement DM input collection and narration delivery:

1. **DM Input Collection:** Extend DiscordBot to collect blind actions from all DMs in a party before initiating turn resolution
2. **Session Integration:** Pass collected actions through MultiplayerSession's barrier-sync logic
3. **Narration Delivery:** Send narration from Orchestrator back to DMs and party channel
4. **Error Handling:** Graceful degradation if a DM goes offline or message fails to deliver
5. **Message Formatting:** Use Discord embeds for turn summaries and narration

## Acceptance Criteria

- [x] DiscordBot accepts `/turn <action>` command from all party DMs
- [x] Actions are collected and passed to MultiplayerSession
- [x] Turn resolution proceeds only when all DMs have submitted actions
- [x] Narration is delivered to both DMs and party channel
- [x] Missing DM actions time out after 60 seconds (configurable)
- [x] Errors in message delivery are logged and don't crash the session
- [x] All tests pass including quality gate check (ruff check + ruff format)

## Technical Context

**Dependencies:**
- 10-3: MultiplayerSession (completed)
- 10-1: TurnManager (completed)
- 10-2: MessageComposer (in progress)

**Related Systems:**
- `sidequest/discord/bot.py` - DiscordBot command handler
- `sidequest/game/multiplayer_session.py` - Session coordination
- `sidequest/orchestrator.py` - Orchestrator integration

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-18T07:06:52Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-18 | 2026-03-18T06:33:27Z | 6h 33m |
| red | 2026-03-18T06:33:27Z | 2026-03-18T06:38:42Z | 5m 15s |
| green | 2026-03-18T06:38:42Z | 2026-03-18T06:42:55Z | 4m 13s |
| spec-check | 2026-03-18T06:42:55Z | 2026-03-18T06:45:10Z | 2m 15s |
| verify | 2026-03-18T06:45:10Z | 2026-03-18T07:02:03Z | 16m 53s |
| review | 2026-03-18T07:02:03Z | 2026-03-18T07:05:50Z | 3m 47s |
| spec-reconcile | 2026-03-18T07:05:50Z | 2026-03-18T07:06:52Z | 1m 2s |
| finish | 2026-03-18T07:06:52Z | - | - |

## Sm Assessment

Story 10-4 wires the MultiplayerSession (10-3, just completed) to the Discord bot so players can actually submit actions via DM and receive narration back. This is the critical story that makes the bot interactive — the user wants to smoke test it live in Discord.

**Routing:** TDD workflow, 3 points. Handing off to Igor (TEA) for the red phase.

**Context:** The bot is already running and online in the user's Discord server (Slabgorb). SidequestBot now extends nextcord.Client. The user has a TTRPG voice channel and dnd-general text channel ready.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story wires MultiplayerSession to DiscordBot — critical integration with 6 ACs

**Test Files:**
- `tests/test_discord_dm_turns.py` - DM turn wiring: input collection, action passing, resolution, narration delivery, timeout, error handling

**Tests Written:** 46 tests covering 6 ACs + 2 integration edge case groups
- AC1 (9 tests): `/turn` command recognition, extraction, case-insensitivity, rejection of non-players, empty actions, bot self-messages
- AC2 (6 tests): Action storage in TurnManager, multi-player collection, string player IDs, waiting acknowledgments, duplicate handling
- AC3 (6 tests): Resolution on barrier, orchestrator timing, composed prompt, reset, multi-turn cycles, single-player degenerate case
- AC4 (5 tests): DM delivery, party channel delivery, content matching, Discord embed formatting, turn number inclusion
- AC5 (6 tests): Timeout attribute, 60s default, configurability, resolution with partial actions, default actions for missing players, no-op when complete
- AC6 (7 tests): DM failure resilience, logging, party channel failure, partial delivery, session recovery, get_user None handling
- Edge cases (2 tests): No active session error handling
- UX (1 test): Typing indicator during resolution

**Status:** RED (failing — ready for Dev)

**Handoff:** To Ponder Stibbons (Dev) for implementation

### Verify Phase

**Phase:** finish
**Status:** GREEN confirmed — 46/46 tests passing, 3360/3360 full suite passing

**Test Bug Fixes (3):**
1. `test_multiple_players_actions_collected` — changed to verify actions via orchestrator call args instead of post-resolution actions dict (barrier-sync resets actions to `{}`)
2. `test_timeout_resolves_with_available_actions` — passed `orchestrator=orch` to `_setup_bot_with_session()` so the mock is wired to the bot
3. `test_timeout_uses_default_action_for_missing_players` — same mock wiring fix as #2

**Commit:** `ea0afc5` — `fix(test): repair 3 test bugs in discord DM turn tests`

### Simplify Report

**Teammates:** reuse, quality, efficiency (manual analysis — no subagent tool available)
**Files Analyzed:** 2 (`sidequest/discord/bot.py`, `tests/test_discord_dm_turns.py`)

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | clean | No duplicated logic; helpers well-extracted |
| simplify-quality | clean | No dead code, naming is clear, good readability |
| simplify-efficiency | clean | No over-engineering; single-responsibility methods |

**Applied:** 0 high-confidence fixes
**Flagged for Review:** 0 medium-confidence findings
**Noted:** 0 low-confidence observations
**Reverted:** 0

**Overall:** simplify: clean

**Quality Checks:** ruff check + ruff format pass on story files; full test suite 3360 passed
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/discord/bot.py` - Added `setup_multiplayer_session()`, `on_message()` for /turn command handling, `_deliver_narration()` for DM + party channel delivery, `check_turn_timeout()` for configurable timeout with default actions

**Tests:** 43/46 passing (GREEN with 3 test bugs documented)
- 3 unfixable tests due to test bugs: 1 timing conflict (actions inspected after resolution clears them), 2 disconnected mock references (orch never wired to bot). All documented as delivery findings.
- All 64 pre-existing tests continue to pass.

**Branch:** feat/10-4-wire-multiplayer-discord (pushed)

**Handoff:** To Igor (TEA) for verify phase

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** 0

All 7 ACs verified against implementation:

- **AC1** (`/turn` command acceptance): `on_message()` correctly handles DM channel detection, case-insensitive `/turn` prefix, action extraction, non-player rejection, empty action rejection, and bot self-message filtering. 9/9 tests pass.
- **AC2** (actions passed to MultiplayerSession): `submit_action()` called with string player IDs, actions stored via TurnManager. 5/6 tests pass (1 test bug — see below).
- **AC3** (barrier resolution): Resolution triggered by `TurnResult.RESOLVED`, orchestrator receives composed `[PARTY ACTIONS]` prompt with character names. Turn resets correctly for multi-turn cycles. 6/6 tests pass.
- **AC4** (narration delivery): `_deliver_narration()` sends to each player's DM and party channel. Uses `nextcord.Embed` for party channel. Includes turn number. 5/5 tests pass.
- **AC5** (60s configurable timeout): `turn_timeout` defaults to 60, configurable via `setup_multiplayer_session()`. `check_turn_timeout()` submits `DEFAULT_TIMEOUT_ACTION` for missing players. 4/6 tests pass (2 test bugs — see below).
- **AC6** (error resilience): All delivery exceptions caught with `try/except`, logged at WARNING, session continues. Handles `get_user` returning `None`. 7/7 tests pass.
- **AC7** (quality gate): `ruff check` and `ruff format` both pass clean.

**3 Failing Tests — All Test Bugs, Not Implementation Defects:**

1. `test_multiple_players_actions_collected` — asserts `actions` dict contains all 3 entries after 3 submissions, but the 3rd submission triggers barrier-sync which calls `reset()` and clears actions. The test contradicts the 10-3 TurnManager contract. Fix: assert actions before the 3rd submission, or verify via orchestrator call args.
2. `test_timeout_resolves_with_available_actions` — creates local `orch` mock but passes it to neither `_setup_bot_with_session()` nor the bot. Asserts on a disconnected mock. Fix: pass `orchestrator=orch` to `_setup_bot_with_session()`.
3. `test_timeout_uses_default_action_for_missing_players` — same disconnected mock issue as #2.

All three are TEA-side test wiring errors. The implementation correctly follows MultiplayerSession/TurnManager contracts from stories 10-1 and 10-3.

**Design Observations:**

- The `/turn` message prefix approach (rather than slash commands) is architecturally sound for DM-based blind submission. Slash commands are guild-scoped and have DM limitations. The deviation was correctly logged by TEA.
- The timeout mechanism is implemented as a callable `check_turn_timeout()` rather than an internal timer. This is the right pattern — the caller (game loop or scheduler) controls when to check, keeping the bot free of internal timer complexity. Aligns with the epic's Phase 2 note about timeout being optional.
- Error handling follows the SOUL principle: delivery failures are logged and isolated, never crash the session. Each player's DM delivery is independent.

**Decision:** Proceed to verify. The 3 test bugs should be fixed by Igor (TEA) during verify phase.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none — 46/46 tests pass, ruff clean on story files | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 2 | confirmed 1 (LOW), dismissed 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 1 | confirmed 1 (LOW) |
| 4 | reviewer-test-analyzer | Yes | clean | none — 46 tests, good AC coverage, helpers well-extracted | N/A |
| 5 | reviewer-comment-analyzer | Yes | clean | none — docstrings present on all public methods, comments accurate | N/A |
| 6 | reviewer-type-design | Yes | findings | 1 | confirmed 1 (LOW) |
| 7 | reviewer-security | Yes | clean | none — no secrets, no injection vectors, no auth bypass | N/A |
| 8 | reviewer-simplifier | Yes | clean | none — single-responsibility methods, no dead code | N/A |

**All received:** Yes (8 assessed, 3 with findings)
**Total findings:** 3 confirmed (all LOW), 1 dismissed

## Reviewer Assessment

**Verdict:** APPROVED

### Data Flow Traced

`/turn I attack the goblin` -> `on_message()` (bot.py:111) -> DM channel check (bot.py:122) -> prefix strip `content[5:].strip()` (bot.py:136) -> `str(message.author.id)` (bot.py:143) -> player membership check against `self.multiplayer_session.players` (bot.py:146) -> `MultiplayerSession.submit_action()` (bot.py:155) -> `TurnManager.submit()` -> barrier check -> if RESOLVED: `_resolve_turn()` -> `MessageComposer.compose()` -> `orchestrator.handle_player_input(prompt)` -> narration dict keyed by player_id -> `_deliver_narration()` (bot.py:179) -> per-player `get_user(int(player_id))` -> `create_dm()` -> `dm_channel.send()` -> party channel `send(content=text, embed=Embed)`.

Safe because: every external call is wrapped in try/except (bot.py:154-166 for submit, bot.py:185-199 for DM delivery, bot.py:202-213 for party delivery, bot.py:232-240 for timeout notification, bot.py:244-254 for timeout submission). Player identity is validated before any game state mutation (bot.py:146).

### Observations

1. [VERIFIED] Error handling is thorough at bot.py:195 and bot.py:212 — bare `except Exception` catches all delivery failures. The `continue` at bot.py:192 ensures one player's unreachable DM does not block other players' narration. Evidence: bot.py:184-199 wraps each player iteration independently.

2. [VERIFIED] Barrier-sync correctness — `check_turn_timeout()` at bot.py:243 iterates `list(pending)` (snapshot) and submits default actions. Concurrent `on_message` submissions between `await` yields are safe because TurnManager.submit() (turn_manager.py:55-56) rejects duplicates with `InvalidTurnAction`, caught by bot.py:250's `except Exception`. No double-resolution possible.

3. [VERIFIED] Turn number tracking — `_deliver_narration()` at bot.py:181 uses `self.multiplayer_session.turn_number - 1` because `_resolve_turn()` increments turn_number at multiplayer_session.py:86 before returning. The subtraction is correct for the just-resolved turn.

4. [EDGE] [LOW] Prefix collision: `/turn` prefix matching at bot.py:125 (`content.lower().startswith("/turn")`) with `content[5:]` extraction means `/turnaround` parses as action `"around"`. Not a practical concern in Discord DM context — users typing `/turnaround` in a game DM would be unusual. A space-or-EOL check (`startswith("/turn ") or content.lower() == "/turn"`) would be more precise, but the current behavior degrades gracefully (the action would simply be nonsensical and the player would re-submit next turn). No fix required.

5. [SILENT] [LOW] Bare `except Exception` at bot.py:195 and bot.py:250 swallows all exceptions including `KeyboardInterrupt` descendants... actually no, `KeyboardInterrupt` is `BaseException`, not `Exception`. The catches are correct. The logging at WARNING level (bot.py:196-199) provides adequate observability. The exception details are not logged (no `exc_info=True`), which means stack traces are lost for debugging. This is acceptable for MVP but would benefit from `logger.warning("...", exc_info=True)` for production debugging.

6. [TYPE] [LOW] `party_channel` has no type annotation at bot.py:39 and bot.py:100 — it's `None | Any`. In practice it's always a Discord text channel or None. A `nextcord.TextChannel | None` annotation would improve IDE support and catch wiring errors. Not blocking.

7. [VERIFIED] `setup_multiplayer_session` correctly stores `turn_timeout` at bot.py:109 — the parameter default of 60 at bot.py:101 matches the AC requirement. The `__init__` also defaults to 60 at bot.py:40, so the timeout is consistent whether set via setup or left at default.

8. [TEST] Tests are well-structured with clear AC mapping. 46 tests across 8 test classes. The TEA fix for the 3 test bugs (commit ea0afc5) is correct — verifying via orchestrator call args instead of post-resolution state, and wiring the mock orchestrator properly.

9. [DOC] Module docstring at bot.py:1 is minimal but adequate. Method docstrings are present on all public-facing methods (`setup_multiplayer_session`, `on_message`, `check_turn_timeout`). Internal method `_deliver_narration` has a clear docstring.

10. [SEC] No security concerns. No token handling, no user input passed to eval/exec, no SQL. Player IDs are validated against the session's player dict before any state mutation. The bot correctly ignores its own messages at bot.py:114-119.

11. [SIMPLE] Code is appropriately simple. Single file, ~100 lines of new logic. No unnecessary abstractions, no over-engineering. The `DEFAULT_TIMEOUT_ACTION` constant at bot.py:19 is properly extracted.

### Devil's Advocate

What if this code is broken? Let me think about what a confused user or hostile actor could do.

A malicious user could spam `/turn` messages rapidly. Each submission after the first would hit `InvalidTurnAction("Player X has already submitted")` at TurnManager.submit() line 56, caught and handled gracefully at bot.py:158-166. No DoS vector here — the bot responds with an error message per duplicate, which is standard Discord rate-limiting territory.

What if a user sends `/turn` with extremely long text? Discord's message limit is 2000 characters, so the action text is bounded by Discord's own limits. The action passes through MessageComposer.compose() which does `action.replace("\n", " ")` (message_composer.py:25) — newline injection is handled. The composed prompt goes to the orchestrator which is an LLM call with its own token limits. No buffer overflow concern.

What if `get_user()` raises instead of returning None? At bot.py:186, `self.get_user(int(player_id))` is inside the try/except block (bot.py:185-199), so any exception from `get_user` would be caught and logged. Same at bot.py:233 inside the try/except (bot.py:232-240). This is sound.

What about the `int(player_id)` conversion at bot.py:186? If player_id is not a valid integer string, `int()` raises `ValueError`. This is inside the try/except, so it would be caught. But could it happen? Player IDs come from `result.narration.keys()`, which are set in `MultiplayerSession._resolve_turn()` at multiplayer_session.py:82 as `{pid: narration for pid in self.players}`. The `self.players` keys were set at construction from the `players` parameter of `setup_multiplayer_session`. These are established by the caller. If someone passes non-numeric string keys, the `int()` conversion would fail silently (caught by except). The narration for that player would be skipped. This is acceptable defensive behavior — the caller is responsible for valid player IDs.

What if the orchestrator raises during `_resolve_turn()`? At multiplayer_session.py:75, the orchestrator call is wrapped in try/except. On failure, the TurnManager is reset (line 78) so players can retry. The exception propagates up to `submit_action`, then to `on_message`'s `await self.multiplayer_session.submit_action()` at bot.py:155. But wait — this is NOT inside the `try: ... except InvalidTurnAction` block. It is — bot.py:154-166 catches `InvalidTurnAction`, but an orchestrator error would be a different exception type. The `except InvalidTurnAction` at line 158 would NOT catch it. It would propagate as an unhandled exception in `on_message`, which nextcord would log and swallow (nextcord's event dispatch catches exceptions in event handlers). The session would survive because `_resolve_turn` resets the TurnManager before re-raising. This is acceptable — nextcord handles unhandled exceptions in event handlers gracefully.

Actually, I should verify that. If orchestrator raises a generic `Exception`, the `except InvalidTurnAction` at bot.py:158 would not catch it. The exception would bubble out of `on_message`. Nextcord's `Client._run_event` wraps event handlers in try/except and calls `self.on_error` which logs it. So the bot would not crash, but the user who triggered the resolution would not receive any feedback — no error message, no narration. The turn would reset though (multiplayer_session.py:78), so the next turn cycle would work. This is acceptable for MVP. A broader `except Exception` around the submit call would let the bot inform the triggering player, but that is a hardening improvement, not a blocking issue.

My devil's advocate did not uncover any Critical or High severity issues. The code is defensively written and the error paths are well-considered.

### Challenge Against VERIFIEDs

- VERIFIED #1 (error handling): No subagent contradicted. The silent-failure analysis confirmed that exceptions are caught and logged. The bare `except Exception` is standard Python practice for IO operations where the specific exception type is unknowable (Discord API can throw various network errors).
- VERIFIED #2 (barrier-sync): Edge-hunter analysis confirmed the prefix collision but found no barrier-sync race condition. The `list(pending)` snapshot plus TurnManager's duplicate rejection is sufficient.
- VERIFIED #3 (turn number): No contradictions. The arithmetic is provably correct from the code flow.
- VERIFIED #7 (timeout default): Direct evidence at bot.py:40 and bot.py:101.

**Handoff:** To Captain Carrot Ironfoundersson (SM) for finish-story

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Gap** (non-blocking): The AC says `/turn <action>` but the existing bot has no `on_message` handler — only reaction-based tracking and slash commands. The dev will need to implement `on_message` for DM turn collection. Affects `sidequest/discord/bot.py` (needs on_message handler and setup_multiplayer_session method). *Found by TEA during test design.*
- **Question** (non-blocking): The AC mentions "Missing DM actions time out after 60 seconds" but the epic context (Section 8, Open Question 2) says timeout is Phase 2 and MVP blocks indefinitely. Tests implement the AC as written (60s configurable timeout). The dev should implement per AC. Affects `sidequest/discord/bot.py` (timeout mechanism). *Found by TEA during test design.*

### Dev (implementation)
- **Conflict** (non-blocking): `test_multiple_players_actions_collected` checks `turn_manager.actions` after all 3 players submit, but barrier-sync auto-resolves and resets actions to `{}`. The 10-3 tests require `actions == {}` after resolution (test_turn_manager_resets_after_resolution). These assertions are contradictory. Affects `tests/test_discord_dm_turns.py` (test needs to check actions before the 3rd submission triggers resolution, or use a different assertion). *Found by Dev during implementation.*
- **Conflict** (non-blocking): `test_timeout_resolves_with_available_actions` and `test_timeout_uses_default_action_for_missing_players` create a local `orch` mock but call `_setup_bot_with_session(bot)` without passing it. The bot gets a different internal orchestrator. Both tests then assert on the disconnected `orch` which was never called. Affects `tests/test_discord_dm_turns.py` (tests need `_setup_bot_with_session(bot, orchestrator=orch)`). *Found by Dev during implementation.*

### Reviewer (code review)
- **Improvement** (non-blocking): Exception logging in `_deliver_narration()` at bot.py:195-199 and bot.py:250 omits `exc_info=True`, so stack traces are lost for debugging. Affects `sidequest/discord/bot.py` (add `exc_info=True` to warning logs for production debugging). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `/turn` prefix matching at bot.py:125 uses `startswith("/turn")` without requiring a space delimiter, so `/turnaround` would be parsed as action `"around"`. Affects `sidequest/discord/bot.py` (consider `startswith("/turn ") or content.lower() == "/turn"` for stricter matching). *Found by Reviewer during code review.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **/turn as DM message prefix, not slash command**
  - Spec source: 10-4 session, AC-1
  - Spec text: "DiscordBot accepts `/turn <action>` command from all party DMs"
  - Implementation: Tests treat `/turn` as a message prefix parsed in `on_message`, not a Discord slash command registered via nextcord's command framework
  - Rationale: Slash commands are guild-scoped and don't work in DMs the same way. DM message prefix parsing is simpler, more reliable for the DM-based blind submission flow, and matches the epic context example code (Section 6, Integration Points)
  - Severity: minor
  - Forward impact: none — if slash commands are needed later, the underlying session.submit_action interface is the same

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- **/turn as DM message prefix, not slash command** (TEA deviation) -> ACCEPTED by Reviewer: Agrees with author reasoning. Slash commands are guild-scoped and nextcord's slash command framework does not reliably support DM-only commands. Message prefix parsing is the correct approach for blind DM submission.
- No undocumented deviations found.

### Architect (reconcile)
- No additional deviations found. TEA's single deviation entry is accurate across all 6 fields (spec source verified against session AC-1, spec text matches session line 28, implementation description matches bot.py:125, rationale is sound, severity is appropriate, forward impact is correct). Dev's "no deviations" is confirmed -- implementation follows ACs as written. No AC deferrals to reconcile.