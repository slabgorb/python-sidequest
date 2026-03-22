---
parent: context-epic-35.md
workflow: tdd
---

# Story 35-5: Wire custom_rules into prompt composer

## Business Context

Genre packs define `custom_rules: dict[str, str]` — freeform key-value pairs of genre-specific mechanical rules (e.g., `"magic_cost": "All spells require a material component"`, `"death_saves": "Characters get one death save, not three"`). Currently this field is loaded but never injected into agent prompts, so genre-specific rules have no effect on narrator behavior.

Wiring this into the prompt composer makes genre packs truly customizable — pack authors can define mechanical rules that agents actually follow.

## Technical Guardrails

- **Modify:** `sidequest/genre/config_resolver.py` — `ConfigResolver` should include `custom_rules` in the resolved config
- **Modify:** `sidequest/orchestrator.py` or the prompt composer — inject resolved custom rules into agent system prompts
- **Read from:** `sidequest/genre/models.py` — `RulesConfig.custom_rules: dict[str, str]`
- **Pattern:** Follow the existing prompt composition pipeline. See `docs/prd-game-prompt-composer.md` for how sections are assembled. Custom rules should become a `PromptSection` with appropriate attention zone placement.
- **Attention zones:** Custom rules are "Firm" tier (see `adr-three-tier-prompt-taxonomy.md`). They should go in the EARLY zone for high attention priority — these are rules the narrator must follow.

## Scope Boundaries

**In scope:**
- Add `custom_rules` to `ResolvedConfig` output
- Create a `PromptSection` for custom rules
- Inject into narrator/combat/NPC agent system prompts
- Tests proving custom rules appear in assembled prompts

**Out of scope:**
- Adding custom rules to existing genre packs (content, not code)
- Validating rule content (they're freeform strings — genre pack author's responsibility)
- UI for editing custom rules

## AC Context

1. **Rules appear in prompts:** When a genre pack defines `custom_rules: {"magic_cost": "All spells require a material component"}`, the assembled narrator system prompt contains this rule text.

2. **Multiple rules supported:** A genre pack with 5 custom rules should have all 5 injected.

3. **Empty/missing graceful:** When `custom_rules` is empty or not defined, no custom rules section appears in the prompt. No errors, no empty sections.

4. **Correct attention zone:** Custom rules are placed in the EARLY zone (high attention) as Firm-tier rules.

## Assumptions

- `PromptSection` model and section registry from Epic 27 are available and working
- `ConfigResolver` from story 27-8 provides the injection point
- Custom rules are plain text, not structured data — they're injected verbatim
