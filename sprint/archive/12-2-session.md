---
story_id: "12-2"
jira_key: null
epic: "12"
workflow: "tdd"
branch: "feat/12-2-scene-illustrations-dm"
---
# Story 12-2: Scene illustrations embedded inline with narration in DMs

## Story Details
- **ID:** 12-2
- **Jira Key:** (Not yet created — pending Jira project setup)
- **Epic:** 12 (Discord Media Delivery)
- **Workflow:** tdd
- **Stack Parent:** 12-1 (done)
- **Points:** 2
- **Priority:** p1

## Story Context

**Title:** Scene illustrations embedded inline with narration in DMs

**Description:** Ensure scene illustrations (SCENE_ILLUSTRATION, LANDSCAPE, TACTICAL_SKETCH) arrive in the correct DM context — associated with the turn's narration, not as disconnected messages. Images should include context (embed title or caption) indicating what they depict.

**Acceptance Criteria:**
1. Scene illustration arrives in DM after (not before) the narration it illustrates
2. Image includes context (embed title or filename) indicating what it depicts
3. Multiple images from one turn (SceneInterpreter can produce up to 2 cues) both arrive

**Related PRD Sections:** FR19 (scene illustrations in DMs)

**Dependencies:**
- 12-1 DiscordImageCallback (done — provides on_complete → DM upload foundation)
- Existing SceneInterpreter + RenderQueue pipeline

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-18T17:30:54Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-18T13:40:50Z | 2026-03-18T13:42:12Z | 1m 22s |
| red | 2026-03-18T13:42:12Z | 2026-03-18T14:21:32Z | 39m 20s |
| green | 2026-03-18T14:21:32Z | 2026-03-18T14:29:46Z | 8m 14s |
| spec-check | 2026-03-18T14:29:46Z | 2026-03-18T14:53:11Z | 23m 25s |
| verify | 2026-03-18T14:53:11Z | 2026-03-18T14:58:50Z | 5m 39s |
| review | 2026-03-18T14:58:50Z | 2026-03-18T17:17:40Z | 2h 18m |
| spec-reconcile | 2026-03-18T17:17:40Z | 2026-03-18T17:30:54Z | 13m 14s |
| finish | 2026-03-18T17:30:54Z | - | - |

## Sm Assessment

**Story readiness:** Ready for RED phase.

**Context available:**
- Epic context: `sprint/context/context-epic-12.md` and `sprint/context/12-context.md` (comprehensive)
- 12-1 complete — `DiscordImageCallback` exists at `sidequest/discord/image_delivery.py`

**Technical scope:** Ensure scene illustrations arrive in the correct DM context tied to narration. The `on_complete` callback from 12-1 sends images to all players independently. This story needs to coordinate image delivery with narration delivery so images follow their narration, include descriptive context (embed/caption), and handle the 2-cue-per-turn max from SceneInterpreter.

**Key files:**
- `sidequest/discord/image_delivery.py` — DiscordImageCallback (from 12-1)
- `sidequest/discord/bot.py` — `_deliver_narration` (narration delivery)
- `sidequest/scene_interpreter.py` — SceneInterpreter (produces StageCues)
- `sidequest/renderer/queue.py` — RenderQueue (processes cues)
- `sidequest/renderer/models.py` — RenderResult, StageCue, RenderTier

**Design decision:** Option A from epic context — narration sends first, image follows when rendering completes. Scene illustrations arrive after narration as a follow-up DM with contextual embed.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core story — adds contextual embeds to image delivery

**Test Files:**
- `tests/test_scene_illustration_delivery.py` — 13 tests across 3 test classes

**Tests Written:** 13 tests covering 3 ACs
**Status:** RED (9 failing — embed= keyword missing in send calls, 4 passing from 12-1 base)

### AC Coverage

| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 2 | Image callback doesn't send narration, works standalone |
| AC2 | 7 | Embed with subject, location, file+embed together, all tiers, empty location |
| AC3 | 4 | Two cues via queue, multi-player, distinct contexts, single cue fallback |

**Handoff:** To Dev (Bicycle Repair Man) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/discord/image_delivery.py` — Added `_build_embed` static method and embed= parameter to send()

**Tests:** 37/37 passing (GREEN) — 13 scene illustration + 24 image delivery (no regressions)
**Branch:** feat/12-2-scene-illustrations-dm (pushed)

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 3 ACs covered:
- AC1: Ordering guaranteed by architecture — narration sent synchronously on turn resolve, images sent asynchronously via RenderQueue `on_complete`. Callback is standalone.
- AC2: `_build_embed` creates `nextcord.Embed(description=cue.subject)` with optional location field. Sent alongside file via `send(file=file, embed=embed)`.
- AC3: RenderQueue fires `on_complete` per cue. Tests verify 2-cue delivery to single and multiple players.

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 2 findings | DM loop duplication (high — dismissed, known from 12-1), embed builder (low — dismissed) |
| simplify-quality | 5 findings | Unused import `call` (high — applied), redundant tier test (high — applied), test helper duplication (2x high — flagged, cross-file), tier overlap (medium — dismissed) |
| simplify-efficiency | 3 findings | Remove list() (high — dismissed, deliberately added for race safety), embed text helper (medium — flagged), test consolidation (medium — flagged) |

**Applied:** 2 high-confidence fixes (unused import, redundant test)
**Flagged for Review:** 3 medium-confidence findings (test helper duplication, embed extraction, test consolidation)
**Noted:** 0
**Reverted:** 0

**Overall:** simplify: applied 2 fixes

**Quality Checks:** All passing (36/36 tests, lint clean)
**Handoff:** To Reviewer (The Argument Professional) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | clean | none | N/A |
| 3 | reviewer-silent-failure-hunter | Yes | clean | none | N/A |
| 4 | reviewer-test-analyzer | Yes | findings | 1 | confirmed 1 (LOW) |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | clean | none | N/A |
| 7 | reviewer-security | Yes | findings | 1 | confirmed 1 (MEDIUM) |
| 8 | reviewer-simplifier | Yes | clean | none | N/A |
| 9 | reviewer-rule-checker | Yes | clean | none | N/A |

**All received:** Yes (9 returned, 2 with findings)
**Total findings:** 2 confirmed, 0 dismissed, 0 deferred

## Reviewer Assessment

**Verdict:** APPROVED

### Observations

1. [VERIFIED] [TYPE] `_build_embed` has correct annotations: `(result: RenderResult) -> nextcord.Embed`. `@staticmethod` appropriate — no instance access needed. `image_delivery.py:55-65`.

2. [VERIFIED] [SIMPLE] Embed built once before player loop (`image_delivery.py:35`), not per-player. Efficient and correct.

3. [VERIFIED] [EDGE] `if cue.location:` guard at `image_delivery.py:63` correctly handles empty string and missing location without adding blank embed field.

4. [VERIFIED] [SEC] No injection risk — Discord embeds are structured data, not raw HTML. `cue.subject` and `cue.location` come from the trusted render pipeline (SceneInterpreter output). No user input boundary.

5. [VERIFIED] [SILENT] `_build_embed` is pure — no try/except, no side effects. Errors propagate to the caller's existing `except Exception` with `exc_info=True`.

6. [VERIFIED] [RULE] No new rule violations. No new except blocks, type annotations present, no path manipulation.

7. [VERIFIED] [DOC] Module docstring accurate. Method docstring `"Build a contextual embed from the RenderResult's cue."` matches behavior.

8. [MEDIUM] [SEC] No truncation guard on embed `description` field. Discord limits embed description to 4096 chars. If `cue.subject` exceeds this (AI-generated content), the send fails for all players. Logged via `exc_info=True` but no delivery. **Not blocking** — Discord enforces server-side, failure is logged, and subjects from SceneInterpreter are typically short (pattern-extracted, not raw LLM output).

9. [LOW] [TEST] No test for `subject=""` edge case. Empty-string subject produces a blank embed body — cosmetic but not a crash.

### Rule Compliance

| Rule | Status | Notes |
|------|--------|-------|
| #1 Silent exceptions | Compliant | No new except blocks |
| #3 Type annotations | Compliant | `_build_embed` fully annotated |
| #4 Logging | N/A | Pure method, no error paths |
| #5 Path handling | N/A | No path manipulation in diff |

### Devil's Advocate

What if this embed breaks things? The `_build_embed` method is pure and simple — 7 lines of object construction. The only realistic failure mode is Discord API rejection from oversized content. SceneInterpreter uses `_truncate()` (seen in `scene_interpreter.py:50`) to limit subject length, so in practice subjects are short. The `cue.location` field comes from game state, which is also bounded. The risk of hitting Discord's 4096-char limit is low but nonzero with custom genre packs that might produce verbose descriptions. If it does happen, the existing `except Exception` handler logs with traceback — the operator sees exactly what failed and why. No silent failure, no crash, no data loss. Acceptable.

### Data Flow

**Input:** `RenderResult.cue` → `_build_embed` extracts `subject` and `location` → `nextcord.Embed(description=subject)` + optional location field → passed to `send(file=file, embed=embed)` for each player's DM. Trusted pipeline, no user input boundary.

**Handoff:** To SM (The Announcer) for finish-story

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- No upstream findings during test verification.

### Reviewer (code review)
- **Improvement** (non-blocking): Consider truncating `cue.subject` to 4096 chars before passing to `nextcord.Embed(description=...)` to prevent Discord API rejection on oversized AI-generated content. Affects `sidequest/discord/image_delivery.py` (`_build_embed` method). *Found by Reviewer during code review.*

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No undocumented deviations found. Implementation matches all 3 ACs.

### Architect (reconcile)
- No additional deviations found. TEA and Dev both logged "no deviations" — verified accurate. The `_build_embed` method correctly implements AC2 (contextual embed with subject and location). AC1 (ordering) is guaranteed by architecture. AC3 (multi-cue) works via existing RenderQueue serial processing. No sibling story assumptions affected.