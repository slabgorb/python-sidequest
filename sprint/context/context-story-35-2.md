---
parent: context-epic-35.md
workflow: tdd
---

# Story 35-2: Wire hp_formula into character stat generation

## Business Context

Genre packs define `hp_formula` — a string formula like `"class_base * level"` or `"class_base + (level * 2)"` that controls how character HP scales. A gritty survival genre should produce fragile characters; a heroic fantasy genre should produce resilient ones. Currently stat generation uses hardcoded math, so every genre produces identically-scaled characters.

## Technical Guardrails

- **Modify:** `sidequest/game/character.py` — stat generation logic. Find where HP is calculated and replace hardcoded formula with the genre pack's `hp_formula`.
- **Read from:** `sidequest/genre/models.py` — `RulesConfig.hp_formula: str`
- **Formula evaluation:** Use a safe evaluator (not `eval()`). Consider `ast.literal_eval` or a simple expression parser with whitelisted variables (`class_base`, `level`, `constitution`, etc.).
- **Security:** This is player-facing config from YAML files. While genre packs are trusted, avoid arbitrary code execution. A restricted expression evaluator is sufficient.
- **Pattern:** Follow config resolution — formula string should be pre-validated at load time if possible.

## Scope Boundaries

**In scope:**
- Wire `hp_formula` from genre pack into character HP calculation
- Safe formula evaluation (no `eval()`)
- Tests proving different genre formulas produce different HP values
- Fallback to current hardcoded formula when `hp_formula` is not set

**Out of scope:**
- Adding `hp_formula` to genre packs that don't have it (content change)
- Other stat formulas (attack, defense, etc.) — future work
- Formula builder UI or validation tooling

## AC Context

1. **Genre-specific HP:** A character created with a genre pack defining `hp_formula: "class_base * level * 2"` gets double the HP of one created with `hp_formula: "class_base * level"`. Verify with two different formula strings.

2. **Safe evaluation:** The formula evaluator does NOT use `eval()` or `exec()`. It handles only arithmetic operations and whitelisted variable names. Passing `"__import__('os').system('rm -rf /')"` as a formula should raise an error, not execute.

3. **Graceful fallback:** When `hp_formula` is None or empty, the current hardcoded calculation is used. No genre pack breaks.

## Assumptions

- `hp_formula` is already defined in `RulesConfig` and loaded from YAML
- Variable names in formulas (`class_base`, `level`) correspond to existing character model fields
- Genre packs in the repo may or may not define this field — both cases must work
