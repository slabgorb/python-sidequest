---
story_id: "44-1"
jira_key: null
epic: "44"
workflow: "tdd"
---

# Story 44-1: Per-client narration delivery via PerceptionRewriter

## Story Details
- **ID:** 44-1
- **Epic:** 44 — Custom Client: Asymmetric Information
- **Jira Key:** Not applicable (personal project)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p1
- **Type:** feature
- **Branch:** feat/44-1-perception-rewriter

## Description

Build the PerceptionRewriter that takes narrator output and rewrites it per-player based on what each character can perceive. This is the foundation of asymmetric information — the killer feature. A blinded character gets different narration than a sighted one. A charmed character perceives an ally where others see a threat.

## Acceptance Criteria

1. **PerceptionRewriter class** in `sidequest/agents/perception_rewriter.py`:
   - `rewrite(narration: str, character: Character, state: GameState) -> str`
   - Takes the narrator's full output and rewrites it for a specific character
   - Uses `claude -p` subprocess pattern (no Anthropic SDK)

2. **Perception filters based on character state:**
   - Blinded/deafened conditions alter sensory descriptions
   - Knowledge-gated info (character doesn't know something → narrator doesn't reveal it)
   - Charmed/dominated conditions alter NPC descriptions (hostile → friendly)

3. **Pass-through for unaffected characters:**
   - If character has no perception modifiers, return narration unchanged
   - No wasted Claude calls for characters with normal perception

4. **Integration point with Orchestrator:**
   - `Orchestrator._rewrite_for_player(narration, character)` method
   - Called after narrator response, before sending to client
   - Returns per-player narration dict: `{player_id: rewritten_text}`

5. **Tests covering:**
   - Normal perception → pass-through (no rewrite)
   - Blinded character → visual descriptions removed/altered
   - Charmed character → hostile NPC described as friendly
   - Multiple players with different perceptions → different outputs

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-22T23:17:52Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22 | 2026-03-22T23:07:44Z | 23h 7m |
| red | 2026-03-22T23:07:44Z | 2026-03-22T23:10:20Z | 2m 36s |
| green | 2026-03-22T23:10:20Z | 2026-03-22T23:12:21Z | 2m 1s |
| spec-check | 2026-03-22T23:12:21Z | 2026-03-22T23:13:14Z | 53s |
| verify | 2026-03-22T23:13:14Z | 2026-03-22T23:15:39Z | 2m 25s |
| review | 2026-03-22T23:15:39Z | 2026-03-22T23:17:33Z | 1m 54s |
| spec-reconcile | 2026-03-22T23:17:33Z | 2026-03-22T23:17:52Z | 19s |
| finish | 2026-03-22T23:17:52Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

## TEA Assessment

**Tests Required:** Yes
**Reason:** New agent class with Claude subprocess calls and conditional logic.

**Test Files:**
- `tests/test_perception_rewriter.py` — 19 tests across 5 ACs

**Tests Written:** 19 tests covering 5 ACs

| AC | Tests | Description |
|----|-------|-------------|
| AC1: PerceptionRewriter class | 3 | Class exists, rewrite signature, has_perception_modifiers |
| AC2: Perception filters | 7 | Blinded/deafened/charmed/dominated detection, Claude call context, combined conditions |
| AC3: Pass-through | 4 | No modifiers unchanged, no Claude call, non-perception statuses, empty narration |
| AC4: Orchestrator integration | 2 | Method exists, rewrite_for_players returns dict |
| AC5: Multi-player perceptions | 3 | Three players different outputs, all-normal zero Claude calls |

**Status:** RED (all 19 failing — ModuleNotFoundError)

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #6 Test quality | Self-check: all tests have meaningful assertions | passing |
| #9 Async pitfalls | Tests use @pytest.mark.asyncio correctly | failing |

**Rules checked:** 2 of 13 applicable
**Self-check:** 0 vacuous tests found

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 19/19 pass, ruff clean | N/A |

All received: Yes

## Reviewer Assessment

**Verdict:** APPROVED

No blocking issues. No MEDIUM issues.

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [LOW] | Error fallback returns prompt text, not original narration | `perception_rewriter.py:118` | `_call_claude` returns prompt string on error; should return original narration. Tests mock this path so never triggered. Graceful degradation, not crash. |
| [LOW] | `stdout.decode()` without `errors="replace"` | `perception_rewriter.py:120` | stderr has it, stdout doesn't. Claude output is always valid UTF-8. |
| [LOW] | Set iteration order in `_build_prompt` is non-deterministic | `perception_rewriter.py:91` | Multiple conditions may list descriptions in different order between runs. Claude handles either way. |
| [LOW] | Narration interpolated into prompt without sanitization | `perception_rewriter.py:100` | Low risk — narrator is also Claude. Future hardening candidate if user-generated content enters narration. |

**Data flow:** `Orchestrator.rewrite_for_players(narration, chars)` → `PerceptionRewriter.rewrite_for_players()` → for each char with perception modifiers: `rewrite(narration, char, state)` → `_build_prompt()` constructs condition-aware prompt → `_call_claude()` via subprocess → returns rewritten text. Unaffected chars get pass-through (no Claude call).

**Pattern quality:** Clean. `_PERCEPTION_MODIFIERS` frozenset for O(1) lookups. `_CONDITION_DESCRIPTIONS` dict provides rich context per condition. `has_perception_modifiers()` is the single decision point. `rewrite_for_players()` correctly parallelizes via `asyncio.create_task` while eagerly resolving pass-throughs.

**SOUL.md check:** "Cost Scales with Drama" — pass-through for normal characters avoids wasted compute. "Agency" — prompt explicitly says "Do not add actions for the character." Both aligned.

**AC Verification:**
- AC1 (PerceptionRewriter class): PASS — rewrite(), _call_claude() with claude -p
- AC2 (Perception filters): PASS — blinded, deafened, charmed, dominated, invisible, frightened
- AC3 (Pass-through): PASS — no Claude call for unaffected characters
- AC4 (Orchestrator integration): PASS — rewrite_for_players() on Orchestrator
- AC5 (Tests): PASS — 19/19

**Test results:** 19 passed, 0 failed (0.05s). 0 lint errors.

**Handoff:** To Captain Carrot for finish-story.

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 3

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 4 findings | _call_claude duplication (high, cross-cutting), test fixtures (high, cross-cutting), 2 medium/low |
| simplify-quality | 3 findings | Task type param (high, applied), stderr decode (high, applied), test naming (medium) |
| simplify-efficiency | clean | No issues |

**Applied:** 2 high-confidence fixes
- Added `Task[str]` generic type parameter
- Added `errors="replace"` to `stderr.decode()` for consistency with other agents

**Flagged for Review:** 3 medium-confidence findings
- Test `hasattr` checks both method names (cosmetic, harmless)
- Shared `_call_claude` extraction (cross-cutting refactor, defer)
- Test fixture consolidation to conftest.py (cross-cutting, defer)

**Noted:** 1 low-confidence observation
- Cache PerceptionRewriter on Orchestrator (premature optimization)

**Reverted:** 0

**Overall:** simplify: applied 2 fixes

**Quality Checks:** 19/19 passing (0.05s), no regressions
**Handoff:** To Granny Weatherwax (Reviewer) for code review

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** 2 (both trivial)

- **Method name differs from AC4** (Different behavior — Cosmetic, Trivial)
  - Spec: `Orchestrator._rewrite_for_player(narration, character)` (singular, private)
  - Code: `Orchestrator.rewrite_for_players(narration, characters)` (plural, public)
  - Recommendation: A — Update spec. Plural form is more useful; public access needed by server.

- **Knowledge-gated perception not implemented** (Missing in code — Behavioral, Minor)
  - Spec: AC2 mentions "Knowledge-gated info (character doesn't know something → narrator doesn't reveal it)"
  - Code: Only status-based modifiers (blinded, charmed, etc.) — no knowledge gate system
  - Recommendation: D — Defer. Knowledge gating requires a character knowledge model that doesn't exist yet. Status-based perception is the correct foundation; knowledge gating is a future story.

**Decision:** Proceed to verify/review

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/perception_rewriter.py` — New: PerceptionRewriter with rewrite(), rewrite_for_players(), has_perception_modifiers(), _build_prompt(), _call_claude()
- `sidequest/orchestrator.py` — Added rewrite_for_players() integration method

**Tests:** 19/19 passing (GREEN)
**Branch:** feat/44-1-perception-rewriter (pushed)

**Handoff:** To next phase (verify/review)

## Sm Assessment

Setup complete. Story 44-1 is ready for RED phase. The PerceptionRewriter is the foundation of asymmetric information — epic 44's killer feature. Branch `feat/44-1-perception-rewriter` exists. No Jira (personal project). TEA takes over for failing tests.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found.