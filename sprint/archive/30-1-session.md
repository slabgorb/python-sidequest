---
story_id: "30-1"
jira_key: "none"
epic: "30"
epic_title: "PlaybackScheduler — Speculative Compute During Voice Playback"
workflow: "tdd"
repos: "sidequest"
---
# Story 30-1: PlaybackScheduler core — priority queue and window estimation

## Story Details
- **ID:** 30-1
- **Jira Key:** none
- **Epic:** 30 - PlaybackScheduler — Speculative Compute During Voice Playback
- **Workflow:** tdd
- **Points:** 3
- **Stack Parent:** none (stack root)

## Story Context

PlaybackScheduler core system for speculative pre-generation during voice playback window (8-35s). This story establishes the foundational priority queue mechanism and window timing estimation logic.

**Acceptance Criteria:**
1. Priority queue implementation for speculative work items
2. Voice playback window estimation (8-35 second window)
3. Configurable queue capacity with overflow handling
4. Window timing respects drama-weighted resource allocation
5. Test coverage for all priority queue operations

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-21T03:10:44Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20T22:35:00Z | 2026-03-21T02:56:57Z | 4h 21m |
| red | 2026-03-21T02:56:57Z | 2026-03-21T03:00:32Z | 3m 35s |
| green | 2026-03-21T03:00:32Z | 2026-03-21T03:02:10Z | 1m 38s |
| spec-check | 2026-03-21T03:02:10Z | 2026-03-21T03:03:31Z | 1m 21s |
| verify | 2026-03-21T03:03:31Z | 2026-03-21T03:04:52Z | 1m 21s |
| review | 2026-03-21T03:04:52Z | 2026-03-21T03:08:37Z | 3m 45s |
| spec-reconcile | 2026-03-21T03:08:37Z | 2026-03-21T03:10:44Z | 2m 7s |
| finish | 2026-03-21T03:10:44Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No design deviations.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

- **NPC_REACTION tier reassignment (spec-reconcile, architect):** Initial GREEN implementation placed `NPC_REACTION` in the `dw >= 0.30` tier alongside WORLD_STATE and MUSIC_TRANSITION. PRD drama-weight table (lines 101-104) lists 0.30-0.60 as "Text pre-gen + world state + music transition" only — NPC_REACTION appears at "Full speculative suite" (> 0.80). Fixed during review: `NPC_REACTION` moved to the `dw >= 0.80` branch. Rationale: NPC reactions cost 1-2s of LLM compute; reserving them for high-drama moments aligns with the PRD's "dramatic moment earns the compute" philosophy.
- **`on_playback_start()` stores window state (spec-reconcile, architect):** Initial GREEN implementation set `_is_active = True` but discarded `duration_ms` and `drama_weight` parameters. Reviewer flagged this as scope-appropriate: storing `self._current_window` and `self._current_drama_weight` gives later stories (30-2+) the state they need without expanding 30-1's scope. Two lines added.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 55/55 tests pass, 0.06s, lint clean, 2 new files (171 LOC impl, 502 LOC tests) | Proceed to assessment |

**All received:** Yes (1 returned, 1 with findings)

## Reviewer Assessment

**Verdict: CONDITIONAL PASS**

### Must Fix (blocking)

1. **PRD deviation: NPC_REACTION at drama_weight 0.30** (`playback_scheduler.py:144`) — PRD drama weight table lists 0.30-0.60 as "Text pre-gen + world state + music transition." NPC_REACTION (1-2s API call) is not in that tier. Either move NPC_REACTION to 0.60+ tier, or log a design deviation with rationale. The decision may be correct — the silence is not.

2. **`on_playback_start()` silently discards parameters** (`playback_scheduler.py:154-156`) — Accepts `duration_ms` and `drama_weight`, uses neither. Store them as instance state (`self._current_window`, `self._current_drama_weight`) so later stories can build on them. Two lines of code, not scope creep.

### Should Fix (non-blocking)

3. `SpeculativeTask.priority` typed as `int`, not `TaskPriority` — allows arbitrary values outside enum
4. `composer` and `state` typed as `Any` — no type safety on core dependencies
5. `SpeculativeTask` missing `__lt__` — latent `TypeError` if heap comparison ever reaches the task object
6. Eviction non-deterministic with tied worst priorities — `max()` returns first match, which depends on heap internals
7. Cache tests manipulate private `_speculative_cache` dict directly — acceptable for 30-1 scope, note for 30-2

### Observations (informational)

- O(n) eviction is fine at capacity 20; don't raise default without revisiting
- `WindowEstimate.voice_ms` untested for negative duration input
- Module not exported from `sidequest/game/__init__.py` — consistent with existing pattern

**Fix items 1-2, then this merges.** Items 3-7 are tech debt acceptable for a 3pt story.

## Sm Assessment

Story 30-1 establishes the PlaybackScheduler core — a priority queue for speculative work items during voice playback windows (8-35s). This is the foundation for the entire Epic 30.

**Ready for RED phase.** ACs are clear: priority queue, window estimation, configurable capacity, drama-weight integration, and full test coverage. TDD workflow is appropriate for this 3pt story.

**Routing:** Peloton mode requested. TEA (Igor) takes RED phase to write failing tests.