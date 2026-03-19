---
parent: context-epic-19.md
workflow: tdd
---

# Story 19-14: LLM-based subject extraction for render pipeline

## Business Context

The render pipeline currently extracts visual subjects from narrative text using regex pattern matching (`_extract_combat_subject`, `_extract_portrait_subject`, `_extract_scene_subject`, `_extract_location_subject` in `scene_interpreter.py`). These functions produce passable but brittle subjects — they miss nuance, fail on novel sentence structures, and produce generic fallbacks like "character names + in combat" when patterns don't match. The subject string flows directly into CLIP tokenization (77-token limit) for image generation, so quality here directly affects image relevance.

Replacing regex extraction with an LLM call produces richer, more visually descriptive subjects that capture the narrative intent — a dwarf clashing swords with a shadow wraith in a crumbling bridge becomes a specific visual prompt instead of "Thorgrim attacks shadow wraith." This is a straight quality upgrade for every rendered image in the game.

This story is independent of all other Epic 19 stories (no blockers, no dependents).

## Technical Guardrails

- **Latency budget:** Subject extraction runs inside the render pipeline, which is on the critical path today (moves to background in 19-18). Even so, the LLM call must be fast — use a small/fast model or structured output to keep extraction under ~2s.
- **Fallback required:** If the LLM call fails (timeout, rate limit, network), fall back to the existing regex extraction. The render pipeline must never block or crash due to subject extraction failure.
- **Subject length:** Existing `_MAX_SUBJECT_LEN = 200` (~40 tokens) constraint must be preserved. LLM output must be truncated to fit CLIP's 77-token window after template framing is applied.
- **StageCue contract unchanged:** The `StageCue.subject` field is a plain `str`. No model changes needed — this story only changes how the subject string is produced.
- **Tier awareness:** Different `RenderTier` values need different subject styles (TACTICAL_SKETCH wants spatial/positional descriptions, PORTRAIT wants physical appearance, LANDSCAPE wants environmental detail). The LLM prompt should be tier-aware.
- **No new dependencies on running game state beyond what regex extractors already receive:** narrative text, character names, location, time of day.

## Scope Boundaries

### In Scope

- New LLM-based extraction function(s) that replace the four `_extract_*_subject()` helpers
- Tier-aware prompt that instructs the LLM to produce visually descriptive subjects appropriate to each `RenderTier`
- Graceful fallback to existing regex extraction on LLM failure
- Tests (TDD) covering: happy path per tier, fallback on LLM error, subject length enforcement, mechanics stripping

### Out of Scope

- Changing `SceneInterpreter.interpret()` rule evaluation logic (which tier fires when) — only the subject text changes
- Modifying `StageCue`, `RenderTier`, or `RenderResult` models
- Mood detection (`_detect_mood`) — remains regex-based
- Dialogue filtering (`_is_dialogue_only`) — remains regex-based
- Background-first pipeline changes (that is 19-18)
- Genre-pack-specific prompt overrides for subject style (future enhancement)

## AC Context

**AC 1 — LLM extraction produces tier-appropriate subjects:**
Each `RenderTier` needs a distinct subject style. TACTICAL_SKETCH subjects should describe spatial layout and combatant positions. PORTRAIT subjects should focus on physical appearance, clothing, and distinguishing features. LANDSCAPE subjects should describe environment, lighting, and atmosphere. SCENE_ILLUSTRATION subjects should capture the key visual moment or effect.

**AC 2 — Fallback to regex on LLM failure:**
Wrap the LLM call in try/except with a timeout. On any failure, log a warning and return the result of the existing `_extract_*_subject()` function for that tier. The caller (`interpret()`) should not need to know whether LLM or regex produced the subject.

**AC 3 — Subject respects length constraint:**
Apply `_truncate()` (already exists, 200-char max) to LLM output. The LLM prompt should also request concise output to minimize truncation.

**AC 4 — Mechanics are stripped from LLM input:**
Pass `_strip_mechanics(narrative)` to the LLM rather than raw narrative, so dice rolls, HP changes, and turn markers don't pollute the visual description.

## Assumptions

- The project already has a pattern for making LLM calls (e.g., `ClaudeAgent.send()` using `claude -p` subprocess, or direct Anthropic SDK). The same mechanism or a lightweight variant should be used here.
- The LLM call can be synchronous in the current inline pipeline; when 19-18 moves rendering to background tasks, this call will naturally become non-blocking.
- A small/fast model (e.g., Haiku) is acceptable for subject extraction — it does not need the full reasoning capability of the primary narrative agent.
- The existing regex extractors (`_extract_combat_subject`, `_extract_portrait_subject`, `_extract_scene_subject`, `_extract_location_subject`) remain in the codebase as fallback implementations and are not deleted.

## Key Files

| File | Role |
|------|------|
| `sidequest/scene_interpreter.py` | Primary modification target — add LLM extraction, wire into `interpret()` |
| `sidequest/renderer/models.py` | Reference only — `StageCue`, `RenderTier` definitions (no changes) |
| `sidequest/agents/claude_agent.py` | Reference — existing LLM call pattern |
| `tests/test_scene_interpreter.py` | Test target — TDD tests for LLM extraction + fallback |
