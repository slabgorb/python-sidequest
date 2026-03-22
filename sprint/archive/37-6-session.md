---
story_id: "37-6"
jira_key: "none"
epic: "37"
workflow: "tdd"
---
# Story 37-6: WIRING: Inject banned_spells from genre pack into agent context

## Story Details
- **ID:** 37-6
- **Jira Key:** none (personal project)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-22T10:42:41Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T14:30:00Z | 2026-03-22T10:30:57Z | -14343s |
| red | 2026-03-22T10:30:57Z | 2026-03-22T10:33:08Z | 2m 11s |
| green | 2026-03-22T10:33:08Z | 2026-03-22T10:34:53Z | 1m 45s |
| spec-check | 2026-03-22T10:34:53Z | 2026-03-22T10:35:59Z | 1m 6s |
| verify | 2026-03-22T10:35:59Z | 2026-03-22T10:38:29Z | 2m 30s |
| review | 2026-03-22T10:38:29Z | 2026-03-22T10:41:47Z | 3m 18s |
| spec-reconcile | 2026-03-22T10:41:47Z | 2026-03-22T10:42:41Z | 54s |
| finish | 2026-03-22T10:42:41Z | - | - |

## Story Context

**Epic:** 37 — Ability Validation — Keep Players Honest

**Points:** 2
**Priority:** P1
**Type:** Feature

### What
`genre_pack.rules.banned_spells` exists in YAML, is parsed into RulesConfig
(genre/models.py:106), but is NEVER consumed at runtime. Wire it into the
narrator and combat system prompts.

### Where to Change
- `sidequest/prompt_composer.py` — In `_assemble_sections()` (line 490+),
  add banned_spells to the genre rules section. Something like:
  ```
  BANNED ABILITIES (impossible in this setting):
  - Fireball
  - Wish
  - Teleport
  ```
- Check `low_fantasy/rules.yaml` for the existing banned_spells list
- `genre_packs/elemental_harmony/rules.yaml` may not have banned_spells yet —
  consider adding genre-appropriate bans (e.g., blood channeling before tier_3 Water)

### Acceptance Criteria
- banned_spells from genre pack appear in agent system prompts
- Narrator and combat agents both receive the banned list
- Genre pack without banned_spells still works (empty list = no section)

## Sm Assessment

Story 37-6 is ready for RED phase. banned_spells data exists in genre pack YAML and RulesConfig model but is never consumed. Wire it through prompt_composer into narrator and combat prompts. Dependencies: 37-1 through 37-5 complete. Branch `feat/37-6-banned-spells-wiring` created from develop. Running in peloton mode.

**Routing:** TDD phased workflow → TEA for RED phase.

## TEA Assessment

**Test file:** `tests/test_banned_spells_wiring.py`
**Test count:** 17 (12 FAIL, 5 PASS)
**RED state:** Confirmed

### Test Design

Tests follow the `test_custom_rules_wiring.py` pattern — identical helper structure, same `GamePromptComposer.compose_system_prompt()` integration point. 4 test classes covering all 3 ACs plus section placement:

1. **TestBannedSpellsAppearInPrompt** (4 tests) — AC1: spell names appear in prompt, header present, bullet formatting
2. **TestBothAgentsReceiveBannedSpells** (5 tests) — AC2: narrator + combat both get banned list via registry sections
3. **TestEmptyBannedSpells** (5 tests) — AC3: empty/missing banned_spells = no section, no errors (all PASS — graceful by default)
4. **TestBannedSpellsSectionPlacement** (3 tests) — EARLY zone, GENRE category, genre_pack source

### Implementation Guidance

The implementation should add a `_fmt_banned_spells()` method to `GamePromptComposer` and inject the section in `_assemble_sections()` for narrator and combat agents (not npc/world_state). Follow the `_fmt_custom_rules()` / `custom_rules` pattern: conditional on non-empty list, EARLY zone, GENRE category, genre_pack source.

## Delivery Findings

No upstream findings yet.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)

- AC3 tests pass immediately — `_assemble_sections()` doesn't reference banned_spells at all, so empty/absent cases are trivially correct. Implementation must not regress these.
- Tests assert `"banned_spells"` section name in registry — implementation should use this exact name for the PromptSection.

### Dev (implementation)

No upstream findings during implementation.

## Dev Assessment

**Implementation:** Added `_fmt_banned_spells()` method and conditional injection in `_assemble_sections()` for narrator and combat agents only. Follows the exact `_fmt_custom_rules()` pattern: guard on `self._genre_pack is None`, guard on empty list, EARLY zone, GENRE category, genre_pack source.

**Tests:** 17/17 pass. 19/19 regression tests pass (test_combat_agent.py, test_combat_known_abilities.py).

**Changes:** 1 file, 19 insertions — `sidequest/prompt_composer.py` only.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

### AC Verification

| AC | Spec | Implementation | Verdict |
|----|------|---------------|---------|
| AC1: banned_spells in agent prompts | Spells from genre pack appear in system prompts | `_fmt_banned_spells()` reads `genre_pack.rules.banned_spells`, formats as "BANNED ABILITIES" header + bullet list | Aligned |
| AC2: narrator + combat both receive | Both agents get the banned list | `agent_name in ("narrator", "combat")` guard in `_assemble_sections()` | Aligned |
| AC3: empty/missing = no section | Genre pack without banned_spells still works | Guards on `_genre_pack is None` and `not banned` return empty string → no section appended | Aligned |

### Notes

- Implementation follows the `_fmt_custom_rules()` pattern exactly as TEA guided: same zone (EARLY), category (GENRE), source (genre_pack), guard structure.
- 1 file changed, 19 insertions. Minimal, focused change.
- All 17 tests pass. 19 regression tests pass.

**Decision:** Proceed to verify

## TEA Assessment (verify)

**Tests:** 17/17 pass. 95/95 regression tests pass (prompt_composer, custom_rules, combat, narrator abilities).
**Quality:** PASS — no blocking issues.

### Simplify Report

| Agent | Status | Findings |
|-------|--------|----------|
| **Reuse** | findings | `_fmt_banned_spells()` and `_fmt_custom_rules()` share identical structure (null-check → empty-check → header → bullet list). Could extract a shared helper. **Deferred** — premature abstraction for 2 callers; revisit if a 3rd `_fmt_*` method appears. |
| **Efficiency** | clean | No over-engineering. Implementation is appropriately simple: 19 lines, follows established patterns. |
| **Quality** | clean | Consistent with codebase patterns. Agent filtering (`narrator`, `combat`) matches story requirements. Guards mirror `custom_rules` exactly. |

### Verdict

**PASS.** The reuse finding (shared helper for `_fmt_*` methods) is valid but deferred — extracting a helper for only 2 callers would be premature abstraction. The code is clean, minimal, and consistent with established patterns.

## Design Deviations

No deviations yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)

- Added a 4th test class (TestBannedSpellsSectionPlacement) beyond the 3 ACs. This tests EARLY zone / GENRE category placement, matching the custom_rules pattern. Not an AC deviation — it's structural guidance for the implementer.

### Dev (implementation)

No deviations from spec.

### Architect (reconcile)

No additional deviations found. TEA's 4th test class (section placement) is structural guidance, not a spec deviation. Dev's implementation matches all 3 ACs with no drift. Reviewer confirmed merge-ready with clean findings across all 5 sub-agents.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 1 file changed (prompt_composer.py), 19 insertions. Test file is new (333 lines). No lint issues, no unrelated changes in story scope. | accept |
| 2 | reviewer-test-analyzer | Yes | clean | 17 tests, 4 classes, all 3 ACs covered. No vacuous assertions. AC3 tests correctly verify absence of section. | accept |
| 3 | reviewer-edge-hunter | Yes | clean | Guards on None genre_pack and empty list are correct. `rules` is required in GenrePack (Pydantic), so no None-access risk. Duplicates pass through (benign). | accept |
| 4 | reviewer-type-design | Yes | clean | `banned_spells: list[str]` in RulesConfig. Type contract solid — Pydantic validates at parse time. No stringly-typed APIs. | accept |
| 5 | reviewer-simplifier | Yes | clean | 19 lines, follows `_fmt_custom_rules()` pattern exactly. Separate method + conditional injection is the established pattern. No over-engineering. | accept |

All received: Yes

## Reviewer Assessment

**Decision:** APPROVE

### Type Design [TYPE]

`banned_spells` is typed as `list[str]` in `RulesConfig` (Pydantic model at `genre/models.py`). The prompt composer accesses it via `self._genre_pack.rules.banned_spells` — `rules` is a required field on `GenrePack`, so no intermediate None access is possible. The formatter iterates `list[str]` directly into bullet-formatted output. Type contract is clean and enforced by Pydantic at parse time.

### Production Code

19 insertions in `prompt_composer.py`. The `_fmt_banned_spells()` method mirrors `_fmt_custom_rules()` exactly: guard on `_genre_pack is None`, guard on empty list, format as header + bullet list. Injection in `_assemble_sections()` is gated to `agent_name in ("narrator", "combat")` — correct per AC2. Section metadata (EARLY zone, GENRE category, genre_pack source) matches established patterns. No side effects, no mutation.

Note: `voice_receiver.py` changes appear in the broader diff but are unrelated (pycord → discord.py migration). Not in scope for this story.

### Test Quality

17 tests across 4 classes:
- **TestBannedSpellsAppearInPrompt** (4): spell names, header, bullet formatting
- **TestBothAgentsReceiveBannedSpells** (5): narrator + combat receive, registry verification, identical content
- **TestEmptyBannedSpells** (5): empty list, default config, no genre pack, no leaked text
- **TestBannedSpellsSectionPlacement** (3): EARLY zone, GENRE category, genre_pack source

Tests are behavioral (assert on prompt content and registry state), not implementation-coupled. AC3 tests correctly pass with empty/absent state. No vacuous assertions.

**Merge:** Ready