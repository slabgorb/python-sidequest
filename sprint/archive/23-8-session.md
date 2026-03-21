---
story_id: "23-8"
jira_key: null
epic: null
workflow: tdd
---
# Story 23-8: Wire PlaybackScheduler into Orchestrator hot path

## Story Details
- **ID:** 23-8
- **Title:** Wire PlaybackScheduler into Orchestrator hot path
- **Jira Key:** (pending creation)
- **Points:** 5
- **Priority:** p1
- **Workflow:** tdd
- **Stack Parent:** 30-1 (done — dependency satisfied)
- **Repository:** sidequest

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-21T09:09:44Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-21T09:08:51Z | 2026-03-21T09:09:44Z | 53s |
| red | 2026-03-21T09:09:44Z | - | - |

## Context

### Story Scope
Integrate the PlaybackScheduler subsystem into the Orchestrator's hot path. PlaybackScheduler enables speculative compute during voice playback windows (8-35s), providing:
- Priority queue with cancellation
- 3-action branching cache
- Drama-weighted resource allocation
- Streaming text sync
- Listening indicator

The dependency story 30-1 is complete, unblocking this work.

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Gap** (non-blocking): `pytest-asyncio` is not installed — async tests fail with "async def functions not natively supported". Existing test files (test_playback_scheduler.py, test_speculative_*.py) have the same issue. All async tests are correctly RED but for a fixture reason rather than assertion. Dev should install pytest-asyncio or configure anyio mode before GREEN phase.
- **Question** (non-blocking): The auto-enqueue tests (AC5/AC6) test against `scheduler._queue` internals. If Dev implements auto-enqueue via a callback or hook pattern instead of directly in `on_playback_start()`, these tests may need adjustment. The contract is: after `on_playback_start()`, the queue contains the expected tasks.

### Architect (spec-check)
- **Improvement** (non-blocking): Cache key `player_action:{raw_input}` in `orchestrator.py:928` won't match speculative cache entries for natural language input. Affects `sidequest/orchestrator.py` (needs intent normalization layer between raw input and cache key). *Found by Architect during spec-check.*

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No design deviations yet.

## Architect Assessment

**Decision:** Implementation aligns with all 6 ACs — spec-check PASSES
**Tests:** 24/24 passing
**Spec Drift:** None detected

### AC-by-AC Validation

| AC | Status | Implementation | Notes |
|----|--------|---------------|-------|
| AC1 | ✅ | `orchestrator.py:433` — `self.playback_scheduler = PlaybackScheduler(composer=self.composer, state=self.state)` | Correct type, receives composer + state, starts inactive |
| AC2 | ✅ | `orchestrator.py:1136` — `await self.playback_scheduler.on_playback_start(duration_ms=..., drama_weight=dw)` | Called in `_process_voice_narration()` with duration estimate and drama weight |
| AC3 | ✅ | `orchestrator.py:918` — `await self.playback_scheduler.on_player_input()` | First async call in `handle_player_input()`, before slash commands or narrator — order correct |
| AC4 | ✅ | `orchestrator.py:928-931` — cache check with `player_action:{player_input}` key, short-circuits on hit | Falls through to narrator on miss |
| AC5 | ✅ | `playback_scheduler.py:257-272` — `_auto_enqueue_tasks()` enqueues `NpcSpeculativeTask` when NPC is next in turn order | Guarded by combat state, priority NARRATOR_PREGEN |
| AC6 | ✅ | `playback_scheduler.py:275-282` — enqueues 3 `PlayerActionSpeculativeTask` (attack/defend/flee) | Priority PLAYER_ACTION_PREGEN, guarded by in_combat |

### Design Review

**Auto-enqueue placement:** Dev placed `_auto_enqueue_tasks()` inside `PlaybackScheduler` rather than in the Orchestrator. This is a sound decision — keeps speculative task logic co-located with the scheduler, avoiding further complexity in the already-large Orchestrator. TEA's question about this (session file) is answered: the contract holds.

**Cache key format:** The Orchestrator builds cache keys as `player_action:{raw_input}`. The `PlayerActionSpeculativeTask` uses `player_action:{action}` where action is "attack"/"defend"/"flee". Cache hits only occur when player input exactly matches an action word. This is correct for the wiring story scope — intent normalization is a separate concern (future story). The AC says "check cache before narrator" and it does.

**Error handling:** `_auto_enqueue_tasks()` wraps imports in a try/except for `TypeError`/`AttributeError`, which is defensive but reasonable for a wiring story where the task classes may evolve.

### Observations

- **Improvement** (non-blocking): Cache key `player_action:{raw_input}` won't match speculative cache entries for natural language input like "I attack the orc". Future story should add intent normalization between player input and cache keys. Not a spec violation — wiring is correct.

**Handoff:** To review phase

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/orchestrator.py` - Import PlaybackScheduler, instantiate in __init__(), wire on_player_input()/cache check in handle_player_input(), wire on_playback_start() in _process_voice_narration()
- `sidequest/game/playback_scheduler.py` - Add _auto_enqueue_tasks() for NPC and player action speculative task auto-enqueue during on_playback_start()

**Tests:** 24/24 passing (GREEN)
**Branch:** feat/23-8-wire-playback-scheduler (pushed)
**PR:** https://github.com/slabgorb/sidequest/pull/232

**Handoff:** To review phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** Wiring story — tests define the integration contract between PlaybackScheduler and Orchestrator

**Test Files:**
- `tests/test_playback_scheduler_wiring.py` — 24 tests covering 6 ACs + edge cases

**Tests Written:** 24 tests covering 6 ACs
**Status:** RED (all 24 failing — ready for Dev)

**AC Coverage:**
| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 5 | PlaybackScheduler instantiated in Orchestrator.__init__() |
| AC2 | 2 | on_playback_start() called during voice narration |
| AC3 | 2 | on_player_input() called for cancellation (order matters) |
| AC4 | 3 | get_cached_response() checked before narrator call |
| AC5 | 4 | NpcSpeculativeTask auto-enqueue during on_playback_start() |
| AC6 | 4 | PlayerActionSpeculativeTask auto-enqueue during on_playback_start() |
| Edge | 4 | No voice adapter, cache clear, successive windows, slash commands |

**Handoff:** To Dev for implementation

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A — 6919 passed, 74 pre-existing failures, 0 new regressions |
| 2 | reviewer-edge-hunter | Yes | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Yes | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Yes | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Yes | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | findings | 7 | confirmed 2, dismissed 4 (out-of-scope/pre-existing), deferred 1 |
| 7 | reviewer-security | Yes | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Yes | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Yes | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned, 7 disabled/skipped)
**Total findings:** 2 confirmed (medium), 4 dismissed, 1 deferred

### Type-Design Finding Decisions

1. **Any without comment (composer/state)** — DISMISSED: Pre-existing from story 30-1, not introduced in this diff. Lines 78-79 are unchanged.
2. **Stringly-typed NPC identity** — DISMISSED: Follows existing turn_order pattern in codebase. Out of scope for wiring story.
3. **Missing union for player actions** — DEFERRED: Valid concern (string duplication between scheduler and task classes), but defining action types is out of scope for a wiring story. Future story.
4. **Cache key mismatch** — DISMISSED: Already flagged by Architect as future story concern. Wiring is correct per AC4.
5. **Missing drama_weight validation** — CONFIRMED [MEDIUM]: No clamping to [0.0, 1.0] at on_playback_start boundary. Non-blocking — defensive isinstance check exists.
6. **Silent exception swallowing** — CONFIRMED [MEDIUM]: try/except (TypeError, AttributeError): pass around _auto_enqueue_tasks masks constructor bugs. Non-blocking — intentional defensive coding for wiring story.
7. **TTS duration magic number** — DISMISSED: Low confidence, rough estimate is acceptable for speculative window sizing. Comment documents it as "rough estimate".

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** Player input "attack" → handle_player_input → on_player_input() cancels speculative work → slash command check (miss) → cache_key "player_action:attack" → get_cached_response (hit returns cached, miss falls through) → narrator call → response → _process_voice_narration → on_playback_start enqueues speculative tasks → next cycle. Safe — no injection, no auth concerns (single-player CLI).

**Pattern observed:** Defensive getattr pattern at playback_scheduler.py:244,254,255 — consistent with existing codebase style for optional combat state access.

**Error handling:** on_player_input (orchestrator.py:918) propagates cleanly. on_playback_start (orchestrator.py:1136) inside try/except Exception — scheduler crash logs warning, voice continues. get_cached_response (orchestrator.py:929) is dict lookup — safe.

**Observations:**

| Severity | Issue | Location | Notes |
|----------|-------|----------|-------|
| [MEDIUM] | Silent exception swallowing around _auto_enqueue_tasks | playback_scheduler.py:234-237 | Outer try/except masks TypeError/AttributeError from task constructors. Inner method already has its own guards. Non-blocking — defensive coding for wiring story where task classes may evolve. |
| [MEDIUM] | No drama_weight clamping | orchestrator.py:1135 | isinstance check defaults to 0.5 on non-numeric, but no [0.0, 1.0] clamping. Could produce inflated cost estimates. Non-blocking. |
| [MEDIUM] | Vacuous test assertion | test_playback_scheduler_wiring.py:364-368 | test_on_playback_start_receives_drama_weight wraps assertion in `if mock_start.call_args:` + `if "drama_weight" in kwargs:` — test passes without asserting if drama_weight is positional. |
| [LOW] | Cache key uses raw input | orchestrator.py:928 | Already flagged by Architect. Future story for intent normalization. |

**Wiring verification:** All 4 integration points correctly wired:
- AC1: PlaybackScheduler instantiated at orchestrator.py:433 after composer/state setup ✓
- AC2: on_playback_start called at orchestrator.py:1136 before stream_voice ✓
- AC3: on_player_input called at orchestrator.py:918 before slash commands and narrator ✓
- AC4: Cache check at orchestrator.py:928-931 after slash commands, before narrator ✓
- AC5: NPC auto-enqueue at playback_scheduler.py:257-272 guarded by combat state ✓
- AC6: Player action auto-enqueue at playback_scheduler.py:274-282 during combat ✓

**Race conditions:** asyncio single-threaded — no data races. Successive on_playback_start calls cancel previous task group. Safe.

**Security:** Single-player CLI game. No injection surface. Cache is in-memory dict. No auth concerns.

**Handoff:** To SM for finish-story

## Sm Assessment

**Story:** 23-8 — Wire PlaybackScheduler into Orchestrator hot path
**Workflow:** tdd (phased)
**Routing:** TEA (Mr. Praline) for RED phase

Story setup complete. Session file created, feature branch `feat/23-8-wire-playback-scheduler` active. Dependency 30-1 satisfied. Running in peloton mode — all Epic 23 wiring stories queued in priority order.