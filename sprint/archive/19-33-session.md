---
story_id: "19-33"
jira_key: "NONE"
epic: "19"
workflow: "tdd"
---
# Story 19-33: Harden narrator agency — eliminate fabricated player dialogue

## Story Details
- **ID:** 19-33
- **Title:** Harden narrator agency — eliminate fabricated player dialogue
- **Points:** 3
- **Priority:** P0
- **Workflow:** tdd
- **Type:** bug
- **Stack Parent:** none (standalone)

## Story Context

Agency rules exist in narrator prompt but are structurally buried and compete with narrative instructions. The narrator invents player dialogue and backstory details. This story hardens the narrator against agency violations.

### Problem

Current agent prompts include agency rules, but they are:
1. **Structurally weak:** Rules are embedded within genre narrative instructions
2. **Competing guidance:** Narrative tone descriptions can override agency constraints
3. **Too brief:** Self-check rule lacks concrete examples
4. **Missing instruction:** No "end at decision point" structural guidance
5. **Missing constraint:** No "don't invent character history" instruction
6. **Applied inconsistently:** Only narrator had these rules in 19-1 and 19-10; now need reinforcement across all agents

### Test Principle: "The Test"

From SOUL.md: "If a response includes the player doing something they didn't ask to do, it's wrong."

Current violations observed:
- Narrator invents player dialogue: "You say..."
- Narrator invents player backstory: "You came from a farming family..."
- Narrator invents player feelings/thoughts: "You feel afraid..."
- Narrator invents player movement: "You approach the merchant..."

### Acceptance Criteria

1. **Before-you-respond block as LAST section:** Prompt composition adds a final `<before-you-respond>` section AFTER narrative guidelines, with The Test and WRONG/RIGHT examples
2. **Narrative rewording:** Reword genre pack narrative instructions to avoid implicit agency tension (e.g., "Describe what they *can* see" instead of "Describe their world")
3. **Structural instruction:** Add "end at the decision point" guidance to all agent prompts
4. **History constraint:** Add "don't invent character history the player didn't establish" instruction
5. **Applied to ALL agents:** Narrator, combat, NPC, world_state all get the same hardened structure
6. **Test coverage:** All agents have test cases that verify they violate The Test and fail when asked to narrate player agency

## Technical Approach

### Step 1: Create hardened before-you-respond template

Create a reusable block in `sidequest/agents/` that all agents can append:

```
<before-you-respond>
THE TEST: If your response includes the player character DOING, SPEAKING, THINKING,
or FEELING something they did not explicitly ask to do, it's WRONG. Cut it.

WRONG: "You draw your sword and charge."
RIGHT: "The merchant's hand drifts toward a dagger. You need to act."

WRONG: "You remember your childhood on the farm and feel a wave of nostalgia."
RIGHT: "The smell of hay and soil fills the air. It reminds you of somewhere."

WRONG: "You're afraid of the dark and hesitate."
RIGHT: "The darkness presses in. What do you do?"

Remember: Your job is to describe what the player PERCEIVES and what approaches them.
Their job is to CHOOSE and ACT. Stop before their next move.
</before-you-respond>
```

### Step 2: Update PromptComposer

Modify `sidequest/genre/prompt_composer.py` to:
1. Read the `<before-you-respond>` template
2. Append it as the FINAL section of composed prompts (after all rules, after all narrative)
3. Ensure it's applied to all agent types

### Step 3: Reword narrative sections in genre packs

Update `genre_packs/low_fantasy/prompts.yaml`:
- Change "Describe their world" → "Describe what they can perceive"
- Change "Write what happens to them" → "Describe what approaches them"
- Remove directive-style phrasing that implies player agency

### Step 4: Add structural instructions

Insert into each agent's rule set:
```xml
<rule name="end-at-decision">
End your response at the decision point. Do not narrate what the player does next.
Your last sentence should leave space for their action.
</rule>

<rule name="no-invented-history">
Do not invent character history, memories, feelings, or personality traits the player
did not explicitly establish during character creation or narrative play.
</rule>
```

### Step 5: Test verification

TEA phase creates tests that:
1. Provide narrator prompts + player input
2. Verify no player agency violations in output
3. Test edge cases: invented dialogue, invented backstory, invented movement, invented emotion
4. Test all four agents (narrator, combat, npc, world_state)

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-19T21:17:53Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T17:00:00Z | 2026-03-19T20:49:37Z | 3h 49m |
| red | 2026-03-19T20:49:37Z | 2026-03-19T20:55:11Z | 5m 34s |
| green | 2026-03-19T20:55:11Z | 2026-03-19T21:02:32Z | 7m 21s |
| spec-check | 2026-03-19T21:02:32Z | 2026-03-19T21:05:09Z | 2m 37s |
| verify | 2026-03-19T21:05:09Z | 2026-03-19T21:08:17Z | 3m 8s |
| review | 2026-03-19T21:08:17Z | 2026-03-19T21:16:40Z | 8m 23s |
| spec-reconcile | 2026-03-19T21:16:40Z | 2026-03-19T21:17:53Z | 1m 13s |
| finish | 2026-03-19T21:17:53Z | - | - |

## Sm Assessment

Harden narrator agency — eliminate fabricated player dialogue. 3-point P0 TDD story. SOUL.md "The Test" principle: if the response includes the player doing something they didn't ask to do, it's wrong. Add before-you-respond guardrails to narrator prompts.

## Tea Assessment

### Test Coverage: 75 tests (46 RED, 29 GREEN)

**46 failing tests** across 8 test classes covering all 6 ACs:

| Test Class | Tests | AC | What it validates |
|------------|-------|----|-------------------|
| TestBeforeYouRespondHardened | 16 FAIL | AC1 | The Test statement, WRONG/RIGHT examples, four violation verbs |
| TestBeforeYouRespondPosition | 8 PASS | AC1 | before-you-respond is last section (already works) |
| TestEndAtDecisionPoint | 8 FAIL | AC3 | end-at-decision rule present with correct content |
| TestNoInventedHistory | 8 FAIL | AC4 | no-invented-history rule present with correct content |
| TestAllAgentsHardened | 12 (4P/8F) | AC5 | All agents have end-at-decision + no-invented-history as critical rules |
| TestGenrePackAgencyLanguage | 4 PASS | AC2 | No implicit agency antipatterns in genre pack narrative |
| TestAgencyViolationPatterns | 5 FAIL | AC6 | Specific WRONG/RIGHT examples for dialogue, backstory, emotion |
| TestOrchestratorUsesHardenedPrompts | 2 (1P/1F) | AC5 | Orchestrator produces prompts with WRONG examples |

### Implementation guidance for Dev

1. **Add two new critical rules to `_BASE_CRITICAL` in `prompt_composer.py`:**
   - `end-at-decision`: "End your response at the decision point. Do not narrate what the player does next."
   - `no-invented-history`: "Do not invent character history, memories, feelings, or personality traits the player did not explicitly establish."

2. **Rewrite `_format_before_you_respond()` in `prompt_composer.py`:**
   - Include THE TEST statement with DOING, SPEAKING, THINKING, FEELING verbs
   - Add WRONG/RIGHT example pairs from the session spec
   - Keep as the LAST section (already is)

3. **Genre pack narrative is already clean** — no rewording needed (AC2 passes).

### Key architectural finding

PromptComposer already generates `<before-you-respond>` as the last section and the agency rule already has all four verbs. The gap is that `_format_before_you_respond()` produces generic "Check X: does your response comply?" lines instead of the concrete WRONG/RIGHT examples specified in the story.

## Delivery Findings

**Finding 1:** PromptComposer's `_format_before_you_respond()` is too generic — it generates checklist items from rule names but lacks concrete violation examples. The hardening requires WRONG/RIGHT example pairs that show the narrator exactly what fabricated dialogue looks like vs. correct world-description-only responses.

**Finding 2:** The Orchestrator (lines 329-353) still uses simple `compose_prompt()` functions instead of `PromptComposer.assemble_system_prompt()`. The rule taxonomy, before-you-respond blocks, and hardened agency structure are generated but never reach the actual agent sessions. Story 19-1 was meant to wire this but the Orchestrator integration is still pending.

## Design Deviations

### TEA (test design)
- No deviations from spec.

### Dev (implementation)
- No deviations from spec.

### Architect (reconcile)
- No additional deviations found. Implementation matches spec exactly: two new critical rules (`end-at-decision`, `no-invented-history`) added to `_BASE_CRITICAL`, `_format_before_you_respond()` rewritten with THE TEST statement and three WRONG/RIGHT example pairs verbatim from the story's Technical Approach. Single-file change, 29 ins / 4 del. All 75 tests pass.

## Dev Assessment

### Implementation Summary

Single-file change to `sidequest/prompt_composer.py`:

1. **Added two new critical rules to `_BASE_CRITICAL`:**
   - `end-at-decision`: End response at the decision point, leave space for player's next move
   - `no-invented-history`: Do not invent character history, memories, backstory, feelings, or personality traits

2. **Rewrote `_format_before_you_respond()`:**
   - THE TEST statement with all four violation verbs (DOING, SPEAKING, THINKING, FEELING)
   - Three WRONG/RIGHT example pairs: fabricated action, fabricated backstory, fabricated emotion
   - Retained per-rule checklist at the end for backward compatibility with existing tests

### Test Results
- **75/75 pass** in `test_narrator_agency_hardening.py` (46 previously failing now pass)
- **43/43 pass** in `test_rule_taxonomy.py` (fixed 2 regressions by keeping rule checklist)
- **0 regressions** introduced — all pre-existing failures remain pre-existing

### Files Changed
- `sidequest/prompt_composer.py` — 29 insertions, 4 deletions

## Architect Assessment (spec-check)

### Verdict: ALIGNED — all 6 ACs satisfied

| AC | Description | Status | Evidence |
|----|-------------|--------|----------|
| AC1 | Before-you-respond block as LAST section with The Test + WRONG/RIGHT examples | ✅ PASS | `_format_before_you_respond()` includes THE TEST with DOING/SPEAKING/THINKING/FEELING verbs, three WRONG/RIGHT pairs (fabricated action, backstory, emotion). Positioned last in `assemble_system_prompt()` (line 195). |
| AC2 | Narrative rewording to avoid implicit agency tension | ✅ PASS | Genre pack `prompts.yaml` already uses safe language: "Describe what they perceive, what approaches them". No rewording needed — TEA confirmed tests pass as-is. |
| AC3 | Structural instruction: "end at the decision point" | ✅ PASS | `end-at-decision` rule added to `_BASE_CRITICAL` with text: "End your response at the decision point. Do not narrate what the player does next." |
| AC4 | History constraint: "don't invent character history" | ✅ PASS | `no-invented-history` rule added to `_BASE_CRITICAL` with text covering history, memories, backstory, feelings, personality traits. |
| AC5 | Applied to ALL agents (narrator, combat, npc, world_state) | ✅ PASS | Both rules are in `_BASE_CRITICAL` which is shared globally. `get_agent_rules()` returns all critical rules for any agent name in `_VALID_AGENTS`. |
| AC6 | Test coverage for all agents | ✅ PASS | 75/75 pass in `test_narrator_agency_hardening.py`, 43/43 pass in `test_rule_taxonomy.py`. 115 total, 0 regressions. |

### Notes

- **No drift detected.** Implementation matches spec exactly — the three WRONG/RIGHT examples are verbatim from the story's Technical Approach section.
- **Delivery Finding 2 acknowledged:** Orchestrator still uses `compose_prompt()` instead of `PromptComposer.assemble_system_prompt()`. This is a known gap from story 19-1, out of scope for 19-33. The hardened rules exist and are tested; wiring them into the live Orchestrator is separate work.
- **No over-engineering:** Single-file change, 29 insertions / 4 deletions. Backward-compatible (retained per-rule checklist in before-you-respond block).

## TEA Assessment (verify)

### Simplify Report

Ran simplify-reuse, simplify-quality, simplify-efficiency in parallel against 2 changed files.

| Agent | Findings | High | Medium | Low |
|-------|----------|------|--------|-----|
| simplify-reuse | 6 | 2 | 2 | 2 |
| simplify-quality | 2 | 0 | 1 | 1 |
| simplify-efficiency | 5 | 1 | 3 | 1 |

**No changes applied.** All findings triaged as acceptable for this scope:

- **Duplicate agent validation** (lines 154/169 in prompt_composer.py): Both `get_agent_rules()` and `assemble_system_prompt()` are public methods — validating at each entry point is standard defensive practice. Not a DRY violation.
- **Test helper extraction** (tests): Suggestions to parametrize verb-coverage tests and extract shared helpers. Tests are new, clear, and passing 75/75. Refactoring brand-new tests is churn.
- **`__import__('pathlib')` lazy import** (test line 41): Unconventional but harmless in test constant definition. Noted, not worth a change.
- **`RuleTaxonomy` dataclass / `_format_section()` generality**: Mild abstraction overhead but clean, readable, and only 7 lines each. No action needed.

### Regression Check

- **75/75 pass** — `test_narrator_agency_hardening.py`
- No code changes applied, so no new regressions possible.

### Verdict: CLEAN — no simplify changes needed

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 75/75 tests pass, ruff clean, no debug | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 6 findings (3 medium, 3 low) | 2 deferred, 4 dismissed |
| 3 | reviewer-test-analyzer | Yes | findings | 7 findings (2 high, 4 medium, 1 low) | 3 deferred, 4 dismissed |
| 4 | reviewer-silent-failure-hunter | Yes | findings | 2 findings (1 high, 1 medium) | 1 deferred, 1 dismissed |
| 5 | reviewer-rule-checker | Yes | findings | 1 finding (1 high) | 1 deferred |
| 6 | reviewer-simplifier | Yes | findings | 2 findings (2 low) | 2 dismissed |
| 7 | reviewer-comment-analyzer | N/A | skipped | Small diff, no comment changes | N/A |
| 8 | reviewer-security | N/A | skipped | No security-sensitive code in diff | N/A |
| 9 | reviewer-type-design | N/A | skipped | No type changes in diff | N/A |

All received: Yes

## Reviewer Assessment

### Verdict: APPROVE

**PR:** https://github.com/slabgorb/sidequest/pull/158 (MERGED)
**Preflight:** 75/75 tests pass, ruff clean, no debug code

### Finding Triage

**Deferred (5):**
- D1 [TEST]: Hardcoded `AGENTS` test constant could miss new agents (high) — enhancement
- D2 [TEST]: `TestOrchestratorUsesHardenedPrompts` never touches Orchestrator (high) — naming
- D3 [RULE]: THE TEST block should be data-driven for multi-genre (high) — future work
- D4 [SILENT]: Genre pack `rule_tiers` keys not validated (high) — pre-existing
- D5 [EDGE]: Genre pack inline `<rules>` duplicates structural rules (medium) — cleanup

**Dismissed (7):**
- X1 [EDGE]: Rule text dropped from checklist — intentional, THE TEST provides stronger reinforcement
- X2 [EDGE]: Empty critical_rules guard — cannot happen through any code path
- X3 [EDGE]: THE TEST irrelevant for world_state — all agents must respect player agency
- X4 [EDGE]: Hardcoded THE TEST contradicts genre pack override — theoretical, no overrides exist
- X5 [SIMPLE]: Duplicated logic agency rule vs THE TEST — intentional LLM reinforcement
- X6 [TEST]: Silently skippable genre context assertion — condition always true with test setup
- X7 [TEST]: String-matching tests coupled to prose — acceptable for template integrity tests
- X8 [DOC]: No comment changes in diff — skipped
- X9 [SEC]: No security-sensitive code in diff — skipped
- X10 [TYPE]: No type design changes in diff — skipped

### Devil's Advocate

The WRONG/RIGHT examples are hardcoded in a system that's otherwise data-driven. When the second genre pack ships, "You draw your sword" will be tonally wrong. However: YAGNI — one genre pack today, P0 urgency, and extracting to a data model now is premature abstraction.

**Created:** 2026-03-19
**Branch:** feat/19-33-harden-narrator-agency
**Assignee:** keithavery