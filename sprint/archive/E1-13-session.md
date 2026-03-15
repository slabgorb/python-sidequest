---
story_id: "E1-13"
jira_key: ""
epic: "E1"
workflow: "tdd"
---

# Story E1-13: Enhance NPC agent with personality + mechanical awareness

## Story Details

- **ID:** E1-13
- **Jira Key:** (pending)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-15T08:01:39Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T07:47:41Z | 2026-03-15T07:48:36Z | 55s |
| red | 2026-03-15T07:48:36Z | 2026-03-15T07:50:49Z | 2m 13s |
| green | 2026-03-15T07:50:49Z | 2026-03-15T07:52:56Z | 2m 7s |
| spec-check | 2026-03-15T07:52:56Z | 2026-03-15T07:53:53Z | 57s |
| verify | 2026-03-15T07:53:53Z | 2026-03-15T07:56:16Z | 2m 23s |
| review | 2026-03-15T07:56:16Z | 2026-03-15T08:00:54Z | 4m 38s |
| spec-reconcile | 2026-03-15T08:00:54Z | 2026-03-15T08:01:39Z | 45s |
| finish | 2026-03-15T08:01:39Z | - | - |

## SM Assessment

**Story:** E1-13 — Enhance NPC agent with personality + mechanical awareness
**Points:** 3 | **Priority:** p0 | **Workflow:** tdd

**Technical approach:** Add `format_npc_context()` helper to the NPC agent module. Update `NPC_SYSTEM_PROMPT` to reference character personality, backstory, relationships, and emotional state. Low fantasy tone consistent with narrator and combat agents (E1-11, E1-12). The unified character model from E1-10 provides the narrative fields.

**Acceptance criteria:**
- AC1: NPC prompt references character personality and relationships
- AC2: `format_npc_context` produces personality-rich context for NPCs to react to
- AC3: Prompt instructs NPCs to adapt dialogue based on character backstory/emotional state
- AC4: Low fantasy tone

**Dependencies:** E1-10 (unified character model) — already merged to develop.

**Routing:** TEA (Fezzik) for RED phase — write failing tests for the NPC agent enhancements.

## TEA Assessment

**Tests Required:** Yes
**Reason:** NPC agent needs new function and prompt enhancements — testable behavior.

**Test Files:**
- `tests/test_npc_agent.py` - 17 tests across 5 test classes

**Tests Written:** 17 tests covering 4 ACs
- AC1 (prompt content): 6 tests — personality, relationships, backstory, emotional, low fantasy, goals
- AC2 (format_npc_context core): 8 tests — name, race/class, personality, backstory, description, emotional state, goals, situation
- AC2 (relationships): 3 tests — single, multiple, empty
- AC2 (defaults): 3 tests — minimal character, empty personality omitted, empty backstory omitted
- AC2 (integration): 2 tests — full character with all fields, return type

**Status:** RED (failing — import error on `format_npc_context`)

**Handoff:** To Inigo Montoya (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/npc.py` - Enhanced NPC_SYSTEM_PROMPT with low fantasy tone, character-aware dialogue instructions (backstory, personality, relationships, emotional state, goals). Added format_npc_context() helper.

**Tests:** 106/106 passing (GREEN) — 22 NPC tests + 84 existing, no regressions
**Branch:** feat/E1-13-enhance-npc-agent (pushed)

**Handoff:** To next phase (verify)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 4 ACs are addressed by the implementation:
- AC1: `NPC_SYSTEM_PROMPT` contains personality, relationship, backstory keywords. Verified.
- AC2: `format_npc_context()` renders all narrative fields (description, personality, backstory, relationships, situation, emotional state, goals) with empty-field omission. Verified.
- AC3: Prompt includes "Character-aware dialogue" section with explicit instructions to adapt based on backstory, emotional state, and goals. Verified.
- AC4: Low fantasy setting description present. Verified.

**Pattern consistency:** Implementation follows the same structure as narrator (E1-11) and combat (E1-12) agents — `TYPE_CHECKING` import guard, conditional field rendering, no empty labels. Architecturally sound.

**Decision:** Proceed to verify phase.

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 3 findings | Duplicated format logic across narrator/combat/npc agents; shared relationship formatting |
| simplify-quality | clean | No issues found |
| simplify-efficiency | 3 findings | Redundant prompt test methods; overcomplicated empty field assertions; NarrativeState default |

**Applied:** 0 high-confidence fixes (cross-file refactors deferred as out-of-scope for E1-13)
**Flagged for Review:** 3 medium-confidence findings (test parametrize, empty field assertion simplification, NarrativeState default)
**Noted:** 0 low-confidence observations
**Reverted:** 0

**Lint fixes applied:** Removed unused `pytest` import, renamed ambiguous `l` variable to `entry` (ruff E741). Committed.

**Overall:** simplify: deferred cross-agent extraction to future refactor story

**Quality Checks:** 106/106 tests passing, ruff clean on changed files
**Handoff:** To Westley (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 7 | dismissed 7 |
| 3 | reviewer-silent-failure-hunter | Yes | error | none | covered manually |
| 4 | reviewer-test-analyzer | Yes | findings | 11 | confirmed 1, dismissed 8, deferred 2 |
| 5 | reviewer-comment-analyzer | Yes | clean | none | N/A |
| 6 | reviewer-type-design | Yes | findings | 5 | dismissed 2, deferred 3 |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 4 | dismissed 4 |

All received: Yes

**Total findings:** 1 confirmed (LOW), 21 dismissed (with rationale), 5 deferred (out of scope)

## Reviewer Assessment

**Verdict:** APPROVED

**Observations:**

1. [VERIFIED] Data flow traced: `Character` (Pydantic model with validated fields) → `format_npc_context()` → string context → appended to LLM prompt in orchestrator. No injection risk — output is LLM context, not user-facing HTML/SQL.

2. [VERIFIED] Pattern consistency: `format_npc_context()` at `npc.py:48` follows identical structure to `format_character_context()` in `narrator.py:50` and `format_combat_context()` in `combat.py:48`. TYPE_CHECKING guard, conditional field rendering, no empty labels — consistent architecture across all three agent modules.

3. [VERIFIED] Error handling: Function is pure — no I/O, no exceptions, no side effects. All field access is on Pydantic model attributes with guaranteed defaults. Empty fields guarded by truthiness checks at `npc.py:52-71`.

4. [LOW] [TEST] `test_no_relationships_no_clutter` at `test_npc_agent.py:145` — weak assertion (only checks name present, doesn't assert `'Relationships:' not in ctx`). Implementation is correct (guarded at `npc.py:61`), but test doesn't fully verify the stated behavior. Non-blocking.

5. [SEC] No secrets, no user input handling, no file I/O, no network calls. System prompt is static. Character data flowing to LLM context is by design. Clean.

6. [EDGE] Edge-hunter found 7 boundary conditions (whitespace-only fields, embedded newlines). All dismissed — output consumed by LLM which handles noise gracefully. Not a parser boundary.

7. [SILENT] No error swallowing paths. Function is pure string formatting with no try/except, no fallback logic, no error suppression.

8. [DOC] All docstrings and comments accurate. Module docstring, function docstring, test file header, and test class docstrings match implementation.

9. [TYPE] TYPE_CHECKING pattern correct at `npc.py:5-8`. Type-design found char_class/race unconstrained — deferred as E1-10 scope, not E1-13.

10. [SIMPLE] Implementation is appropriately simple — 25 lines of conditional string building. Test parametrize suggestions are style preference, not complexity.

11. [VERIFIED] AC coverage: AC1 (prompt keywords) — 6 tests. AC2 (format function) — 14 tests. AC3 (emotional state/backstory) — prompt "Character-aware dialogue" section. AC4 (low fantasy) — prompt setting description.

12. [VERIFIED] Wiring: `format_npc_context` defined and tested but not yet called from orchestrator — consistent with E1-13 scope (enhance agent, not wire up orchestration which is E1-7).

**Handoff:** To Vizzini (SM) for finish-story

## Delivery Findings

No upstream findings at setup time.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### TEA (test verification)
- **Improvement** (non-blocking): Three agent format functions (narrator, combat, NPC) share identical logic for rendering character fields. Affects `sidequest/agents/` (extract shared base helper). *Found by TEA during test verification.*

### Dev (implementation)
- No upstream findings during implementation.

### Reviewer (code review)
- **Improvement** (non-blocking): `Character.char_class` and `Character.race` are unconstrained strings; `model_post_init` silently defaults unknown classes to HP=8*level. Affects `sidequest/game/character.py` (add Literal type or enum constraint). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `test_no_relationships_no_clutter` should assert `'Relationships:' not in ctx` to match its docstring claim. Affects `tests/test_npc_agent.py:145` (strengthen assertion). *Found by Reviewer during code review.*

## Design Deviations

No deviations at setup time.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- TEA and Dev both reported no deviations. Confirmed — implementation matches all 4 ACs without drift. No undocumented deviations found.

### Architect (reconcile)
- No additional deviations found. TEA, Dev, and Reviewer entries are consistent. All 4 ACs fully addressed with no drift, no deferrals, and no undocumented deviations.