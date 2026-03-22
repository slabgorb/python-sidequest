# Story 40-4: Remove TUI — strip Rich console game client

---
story_id: "40-4"
jira_key: ""
epic: "40"
workflow: "trivial"
---

## Story Details
- **ID:** 40-4
- **Title:** Remove TUI — strip Rich console game client
- **Points:** 3
- **Priority:** p2
- **Type:** refactor
- **Repos:** sidequest
- **Workflow:** trivial
- **Stack Parent:** none

## Context

Epic 40 is about TUI Discord Parity. The TUI (Rich-based console game client) is being removed entirely in favor of a custom game console (related story 40-3 is a spike for the architecture).

This story focuses on removing the TUI code:
- Strip out the Rich console client implementation
- Remove TUI-related imports and dependencies
- Verify Discord-only mode works cleanly after removal
- Related to story 40-3 (custom game client architecture spike)

## Workflow Tracking

**Workflow:** trivial
**Phase:** finish
**Phase Started:** 2026-03-22T20:51:33Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T20:05:52Z | 2026-03-22T20:07:01Z | 1m 9s |
| implement | 2026-03-22T20:07:01Z | 2026-03-22T20:43:36Z | 36m 35s |
| review | 2026-03-22T20:43:36Z | 2026-03-22T20:51:33Z | 7m 57s |
| finish | 2026-03-22T20:51:33Z | - | - |

## Sm Assessment

**Story 40-4** is a straightforward TUI removal refactor. The Rich console game client is being replaced by a custom game console (40-3 spike). Scope is deletion-focused: strip TUI code, remove related imports, ensure Discord mode continues to work.

- **Workflow:** trivial (setup → implement → review → finish)
- **Risk:** Low — primarily code deletion
- **Next agent:** Dev (implement phase)
- **Note:** Next playtest is ~1 week out, no time pressure on this story

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

### Dev (implementation)
- **Gap** (non-blocking): 30 pre-existing test failures across audio_queue, background_pipeline, beatfilter_wiring, cache_metrics, and others. These exist on develop and are unrelated to this story. Affects `tests/test_audio_queue.py` and 11 other test files (pre-existing flaky/broken tests). *Found by Dev during implementation.*
- **Improvement** (non-blocking): `sidequest` entry point now prints a placeholder — custom game console story (40-3) should wire the new client here. Affects `sidequest/main.py` (needs new client launch path). *Found by Dev during implementation.*

### Reviewer (code review)
- **Improvement** (non-blocking): `_emit` callback and parameter types should be tightened — `on_message: Callable[[str], None] | None` and `_emit(msg: str)`. Affects `sidequest/game/state.py` (type annotations at lines 91, 253). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Dead code cleanup — `parse_args()` in main.py, `consume_ability_announcements()` in orchestrator.py, and dead test classes in test_exception_logging.py. Affects multiple files (follow-up cleanup). *Found by Reviewer during code review.*

## Impact Summary

**Upstream Effects:** 2 findings (0 Gap, 0 Conflict, 0 Question, 2 Improvement)
**Blocking:** None

- **Improvement:** `sidequest` entry point now prints a placeholder — custom game console story (40-3) should wire the new client here. Affects `sidequest/main.py`.
- **Improvement:** `_emit` callback and parameter types should be tightened — `on_message: Callable[[str], None] | None` and `_emit(msg: str)`. Affects `sidequest/game/state.py`.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

### Dev (implementation)
- **Scope expanded to include Discord removal**
  - Spec source: Story 40-4 title "Remove TUI — strip Rich console game client"
  - Spec text: Remove TUI only
  - Implementation: Also removed Discord bot, discord package, and related tests per user request
  - Rationale: Both TUI and Discord are being replaced by a custom game console
  - Severity: major (scope expansion)
  - Forward impact: No client configured — `sidequest` command prints a placeholder message

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/` — DELETED (20 files, ~3,260 lines — entire Textual TUI)
- `sidequest/discord/` — DELETED (32 files, ~5,270 lines — entire Discord bot)
- `sidequest/testing/harness.py` — DELETED (TUI test harness)
- `sidequest/renderer/display.py` — DELETED (TUI image display)
- `sidequest/main.py` — Gutted: removed TUI launch, Discord launch, CLI game loop
- `sidequest/__main__.py` — Simplified to just call main()
- `sidequest/game/state.py` — Decoupled from Textual Messages, emits simple strings
- `sidequest/game/multiplayer_session.py` — Decoupled from Discord PerceptionRewriter
- `sidequest/audio/mixer.py` — Relocated MixerSnapshot from UI module
- `sidequest/orchestrator.py` — Inlined AbilityAnnouncement dataclass
- `sidequest/testing/__init__.py` — Removed harness export
- `pyproject.toml` — Removed textual, textual-image, discord.py, PyNaCl deps
- `tests/` — DELETED ~97 TUI/Discord test files
- `tests/test_exception_logging.py` — Removed references to deleted UI files
- `tests/test_npc_instantiation_wiring.py` — Replaced main.py source inspection with direct tests

**Tests:** 5,583/5,613 passing (30 pre-existing failures, 0 new failures)
**Branch:** feat/40-4-remove-tui-strip-rich-console

**Handoff:** To review phase

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 1 advisory | confirmed 1 (dead test classes) |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | findings | 5 | confirmed 3, dismissed 2 |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned, 7 disabled)
**Total findings:** 4 confirmed, 2 dismissed (pre-existing, not introduced by diff)

### Type Design Findings Disposition

1. **`on_message: Callable | None` should be `Callable[[str], None] | None`** at `state.py:91` — Confirmed as [MEDIUM]. Valid type tightening. The field is currently never set (sole consumer was TUI), so this is dead code with imprecise types. Non-blocking.
2. **`_emit(msg: Any)` should be `_emit(msg: str)`** at `state.py:253` — Confirmed as [MEDIUM]. All call sites pass string literals. Tightening to `str` is correct. Non-blocking.
3. **`perception: object | None` with hasattr duck-typing** at `multiplayer_session.py:45` — Confirmed as [MEDIUM]. Protocol would be cleaner, but this is transitional code being replaced by custom client. Non-blocking.
4. **`CombatState.enemies` is `list[dict]`** at `state.py:51` — Dismissed: pre-existing before this diff, not introduced by these changes.
5. **`genre_slug`/`world_slug` empty string defaults** at `state.py:67` — Dismissed: pre-existing before this diff, not introduced by these changes.

### Preflight Findings Disposition

1. **Dead test classes for deleted UI modules** in `test_exception_logging.py:200-273` — Confirmed as [LOW]. `TestAudioStatusLogging` and `TestImagePanelLogging` test logger names for modules that no longer exist. They pass vacuously. Follow-up cleanup candidate.

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] All imports of deleted modules severed cleanly — preflight grep confirmed zero references to `sidequest.ui`, `sidequest.discord`, `import textual`, `import discord` in source or tests. Evidence: preflight dangling_imports check, all zero counts.

2. [VERIFIED] `MixerSnapshot` dataclass relocated correctly to `sidequest/audio/mixer.py:18-29` — identical fields, `MoodCategory` properly behind `TYPE_CHECKING` guard, no mutable defaults. Complies with lang-review #2 (mutable defaults) and #10 (import hygiene).

3. [VERIFIED] `AbilityAnnouncement` dataclass inlined in `sidequest/orchestrator.py:97-106` — uses `field(default_factory=list)` for `new_abilities`, `dataclass` and `field` properly imported at line 41. Complies with lang-review #2.

4. [VERIFIED] `GameState._emit()` decoupled from Textual — `state.py:253-256` sends strings, `on_message` callback is `Callable | None`. No Textual imports remain. The callback is currently never set (dead path), but the contract change is safe since no consumers exist.

5. [VERIFIED] `MultiplayerSession._resolve_turn()` fallback at `multiplayer_session.py:128-130` — when no perception rewriter, builds `{pid: str(narration)}` dict. `str(narration)` handles the orchestrator response correctly. The `hasattr` duck-typing at line 125 is defensive against typos (silent fallback to no-perception), but acceptable for transitional code.

6. [TYPE] `on_message: Callable | None` at `state.py:91` — should be `Callable[[str], None] | None` now that only strings are emitted. Non-blocking type improvement.

7. [TYPE] `_emit(msg: Any)` at `state.py:253` — parameter should be `str` to match actual usage. Non-blocking.

8. [TYPE] `perception: object | None` at `multiplayer_session.py:45` — Protocol would prevent silent fallback on typos. Non-blocking for transitional code.

9. [LOW] Dead code: `parse_args()` in `main.py:12-30` defines `--genre`, `--world`, `--preset` flags that are parsed into `args` at line 34 but `args` is never used. The entire `parse_args` function and arg-parsing is dead.

10. [LOW] Dead code: `consume_ability_announcements()` at `orchestrator.py:747` — only consumer was the deleted Discord bot. No callers remain.

11. [LOW] Stale comment: `tests/test_npc_instantiation_wiring.py:99` says "AC-2: Fresh Discord session" but the test class was renamed to `TestFreshSessionPopulatesNPCs` (no longer Discord-specific).

12. [LOW] Dead test classes: `tests/test_exception_logging.py:200-273` — `TestAudioStatusLogging` and `TestImagePanelLogging` test logger names for deleted modules.

### Rule Compliance

**Lang-review python checklist:**
- #1 Silent exceptions: No new bare except or swallowed exceptions introduced. `multiplayer_session.py:118` re-raises after reset — correct pattern.
- #2 Mutable defaults: `AbilityAnnouncement.new_abilities` uses `field(default_factory=list)` — compliant. `MixerSnapshot` has no mutable defaults — compliant.
- #3 Type annotations: `main.py:main()` has return annotation. `MixerSnapshot` fields annotated. `_emit` parameter type is `Any` (imprecise but not missing). Compliant with notes.
- #10 Import hygiene: `TYPE_CHECKING` guards used correctly in `mixer.py:14`, `multiplayer_session.py:18`, `orchestrator.py:92`. No star imports, no circular imports introduced.
- #12 Dependency hygiene: `textual`, `textual-image`, `discord.py`, `PyNaCl` removed from pyproject.toml. Remaining deps unchanged. `sidequest-discord` entry point removed.

**SOUL.md:** No gameplay logic changed — this is pure infrastructure removal. No agency, living world, or genre truth implications.

### Devil's Advocate

Is this code actually safe? The biggest risk in a massive deletion refactor is *severing something that's still needed*. Let me argue this code is broken:

**The multiplayer session is silently degraded.** Before this change, `MultiplayerSession.__init__` auto-created a `PerceptionRewriter()` when none was provided. Now it defaults to `None`, meaning every multiplayer session silently loses perception rewriting (charmed players seeing false reality, blind characters, etc.). If someone instantiates `MultiplayerSession()` without passing a perception object, the game silently drops a major feature. The `hasattr` duck-typing at line 125 means this failure is *invisible* — no error, no warning, just flat narration for everyone.

**Counter-argument:** The sole caller was the Discord bot, which is also deleted. `MultiplayerSession` is currently dead code with no active callers. When the custom client wires it up, they'll need to provide their own perception implementation. The fallback is correct transitional behavior.

**The `_emit` callback is stringly-typed now.** Before, the callback received structured `CharacterStatsChanged(self)` objects that carried the game state. Now it receives bare strings like `"character_stats_changed"` with no payload. A future consumer wiring `on_message` would get event names but no data — they'd have to poll `GameState` separately. This is a regression in the event API contract.

**Counter-argument:** The callback is never set. It's dead code. The custom client will design its own event system. The string events are a reasonable placeholder that preserves the emit call sites without introducing Textual dependencies.

**Dead `parse_args` in main.py** — if someone runs `sidequest --genre cyberpunk`, the args are parsed and silently discarded. Not dangerous, but misleading.

**Conclusion from devil's advocate:** No new issues uncovered. The risks are all in dead code paths that have no active callers. The transitional state is acceptable.

**Data flow traced:** User runs `sidequest` CLI → `main.py:main()` → `parse_args()` → prints placeholder message. No game logic executes. Safe dead-end.
**Pattern observed:** Clean severing of UI coupling via string event replacement at `state.py:253-256`. Same pattern applied consistently across 7 emit call sites.
**Error handling:** `multiplayer_session.py:118-122` — orchestrator failure resets TurnManager before re-raising. Correct pattern preserved from before.

**Handoff:** To SM for finish-story

### Reviewer (audit)
- **Scope expanded to include Discord removal** → ✓ ACCEPTED by Reviewer: User explicitly requested Discord removal during implementation. Both TUI and Discord are being replaced by custom game console. Scope expansion is justified and cleanly executed.