# Wiring Gaps — Audit 2026-03-21

Features that are built but not connected to the game loop. Candidates for wiring stories.

## Bug

| Issue | Location | Severity | Notes |
|-------|----------|----------|-------|
| `Channel.send()` wrong signature | `orchestrator.py:732` | Low (dead code) | Called with `await` on non-async method, wrong arg count. In `stop()` — only fires on session teardown |

## Genre Pack Config — Loaded But Never Consulted

These fields are defined in `genre/models.py`, loaded from YAML, and sit in memory doing nothing.

| Field | Model | Impact | Wiring Target |
|-------|-------|--------|---------------|
| `encounter_base_tension` | `RulesConfig` | **High** — tension system ignores genre-specific base weights | Feed into `TensionTracker` spike table |
| `hp_formula` | `RulesConfig` | **High** — stat gen uses hardcoded math instead | Wire into character stat generation |
| `voice_presets` | `GenrePack` (top-level) | **Medium** — redundant with `AudioConfig.creature_voice_presets` which IS wired | Consolidate: pick one, delete the other |
| `required_voice_models` | `GenrePack` | **Medium** — could prevent startup crashes | Validate at game startup, warn/fail gracefully |
| `banned_spells` | `RulesConfig` | **Low** — defensive config, no spell system yet | Wire when spell system exists |
| `custom_rules` | `RulesConfig` | **Low** — extensibility point, nothing reads it | Wire into prompt composer as custom rules section |
| `get_voice_preset()` | `AudioConfig` method | **Low** — helper method, zero call sites | Wire or delete |

## Feature-Flagged Off

| Feature | Location | Flag | Notes |
|---------|----------|------|-------|
| `HookRefiner` agent | `agents/hook_refiner.py` | `genre_pack.refine_hooks` (default: false) | Polishes player-authored narrative hooks via LLM. Functional, tested, just not enabled in any genre pack |

## Implemented Without Stories

| Feature | Location | LOC | Tests | Notes |
|---------|----------|-----|-------|-------|
| Document Renderer | `tools/document_renderer.py` | 474 | **None** | Perspective-warped in-game documents (scrolls, letters, terminals) |
| Elemental Harmony genre pack | `genre_packs/elemental_harmony/` | Content | N/A | Complete pack with 12+ music tracks, no story |
| Mutant Wasteland genre pack | `genre_packs/mutant_wasteland/` | Content | N/A | Complete pack with 12+ music tracks, no story |
| Genre-Setup workflow | Integrated in main.py | Significant | Unknown | 16-step interactive genre pack creation |
| World Forge LLM layer | `forge.py` / `forge_gen.py` | 813 | Partial | Scaffold works, references non-existent "Story 8 LLM" |
| 6+ custom campaign worlds | `genre_packs/*/worlds/` | Content | N/A | The Disc, Pinwheel Coast, Shattered Accord, etc. |

## Recommended Story Groupings

**Epic: Genre Pack Config Wiring** (high-value, moderate effort)
- Wire `encounter_base_tension` into TensionTracker
- Wire `hp_formula` into stat generation
- Consolidate voice preset systems
- Validate `required_voice_models` at startup
- Wire `custom_rules` into prompt composer

**Epic: Document Renderer** (needs tests + integration)
- Add test coverage for document renderer (474 LOC, 0 tests)
- Wire into game loop (when should documents render?)

**Cleanup stories:**
- Fix `Channel.send()` bug or remove dead code in `stop()`
- Enable `refine_hooks` in default genre pack (or document why off)
