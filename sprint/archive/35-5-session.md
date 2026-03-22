---
story_id: "35-5"
jira_key: "no-jira"
epic: "35"
workflow: "tdd"
---
# Story 35-5: Wire custom_rules into prompt composer

## Story Details
- **ID:** 35-5
- **Jira Key:** no-jira (personal project)
- **Epic:** 35 (Genre Pack Config Wiring)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** P2
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-check
**Phase Started:** 2026-03-22T04:23:38Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-22T04:19:04Z | - | - |

## Story Context

### Business Context
Genre packs define `custom_rules: dict[str, str]` — freeform key-value pairs of genre-specific mechanical rules (e.g., `"magic_cost": "All spells require a material component"`, `"death_saves": "Characters get one death save, not three"`). Currently this field is loaded but never injected into agent prompts, so genre-specific rules have no effect on narrator behavior.

Wiring this into the prompt composer makes genre packs truly customizable — pack authors can define mechanical rules that agents actually follow.

### Technical Guardrails
- **Modify:** `sidequest/genre/config_resolver.py` — `ConfigResolver` should include `custom_rules` in the resolved config
- **Modify:** `sidequest/orchestrator.py` or the prompt composer — inject resolved custom rules into agent system prompts
- **Read from:** `sidequest/genre/models.py` — `RulesConfig.custom_rules: dict[str, str]`
- **Pattern:** Follow the existing prompt composition pipeline. See `docs/prd-game-prompt-composer.md` for how sections are assembled. Custom rules should become a `PromptSection` with appropriate attention zone placement.
- **Attention zones:** Custom rules are "Firm" tier (see `adr-three-tier-prompt-taxonomy.md`). They should go in the EARLY zone for high attention priority — these are rules the narrator must follow.

### Acceptance Criteria
1. **Rules appear in prompts:** When a genre pack defines `custom_rules: {"magic_cost": "All spells require a material component"}`, the assembled narrator system prompt contains this rule text.
2. **Multiple rules supported:** A genre pack with 5 custom rules should have all 5 injected.
3. **Empty/missing graceful:** When `custom_rules` is empty or not defined, no custom rules section appears in the prompt. No errors, no empty sections.
4. **Correct attention zone:** Custom rules are placed in the EARLY zone (high attention) as Firm-tier rules.

### Dependencies
- Epic 27 (Game Prompt Composer) — completed. Provides the `GamePromptComposer` and `ConfigResolver` that this story extends.
- Story 35-4 completed. Earlier stories in epic wired other config fields.

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->
### Dev (implementation)
- No upstream findings during implementation.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/prompt_composer.py` - Added `_fmt_custom_rules()` method and custom_rules PromptSection in EARLY zone with GENRE category

**Tests:** 14/14 passing (GREEN), 43 prompt composer tests total with zero regressions
**Branch:** feat/35-5-wire-custom-rules (pushed)

**Handoff:** To next phase (review)

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
### Dev (implementation)
- No deviations from spec.