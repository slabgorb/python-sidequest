---
story_id: "2-2"
jira_key: ""
epic: "2"
workflow: "tdd"
---
# Story 2-2: Low Fantasy Genre Pack — Lore and Rules

## Story Details
- **ID:** 2-2
- **Title:** Low Fantasy Genre Pack — Lore and Rules
- **Points:** 3
- **Priority:** p1
- **Jira Key:** (N/A — no Jira for this project)
- **Workflow:** tdd
- **Stack Parent:** 2-1 (DONE — Genre Pack Schema and Loader)
- **Repos:** sidequest

## Acceptance Criteria

- `genre_packs/low_fantasy/` directory exists with all required YAML files.
- `pack.yaml`: name "Low Fantasy", version "1.0.0".
- `lore.yaml`: world name, 2-3 paragraph history, at least 3 factions with descriptions and default dispositions, cosmology paragraph, geography overview.
- `rules.yaml`: `stat_generation: point_buy`, `point_buy_budget: 27`, `magic_level: low`, `allowed_classes` includes Fighter/Ranger/Rogue/Cleric/Druid/Bard/Barbarian/Monk (no Wizard/Sorcerer/Warlock), `allowed_races` includes Human/Dwarf/Elf/Halfling (no exotic races), `banned_spells` lists flashy high-magic spells (Fireball, Wish, etc.).
- `prompts.yaml`: non-empty prompt extensions for all four agents (narrator, combat, npc, world_state) that reinforce the low fantasy tone.
- `archetypes.yaml`: at least 6 NPC archetypes (e.g., "grizzled veteran", "nervous fence", "hedge witch", "traveling merchant", "zealous inquisitor", "weary innkeeper").
- `char_creation.yaml`: stub with at least scene IDs and titles (full content in E2-5).
- `visual_style.yaml` and `voice_presets.yaml`: valid stubs with placeholder structure documented in comments.
- The pack loads and validates via `GenrePackLoader.load("low_fantasy")`.

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-reconcile
**Phase Started:** 2026-03-15T15:11:31Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15 | - | - |

## Implementation Notes

### Genre Pack Structure
The pack will be created at `genre_packs/low_fantasy/` with the following files:
- `pack.yaml` — Package metadata
- `lore.yaml` — World lore, history, factions, cosmology, geography
- `rules.yaml` — Game rules (stat generation, classes, races, spells, magic level)
- `prompts.yaml` — Agent prompt extensions (narrator, combat, npc, world_state)
- `archetypes.yaml` — NPC archetypes (≥6 entries)
- `char_creation.yaml` — Character creation scenes (stub with structure)
- `visual_style.yaml` — Visual style stub
- `voice_presets.yaml` — Voice presets stub

### Design Direction
- **Tone:** Grittier, low-magic world inspired by The Witcher and Game of Thrones, not high-fantasy Tolkien
- **Magic:** Low, feared, not celebrated
- **Factions:** Create tension (e.g., merchant guild vs. religious order vs. crown militia)
- **Prompts:** 3-8 sentences each, supplement base prompts
- **NPCs:** Rich personality traits (3+) and dialogue quirks (2+) for distinct voices

### Dependencies
- Depends on story 2-1 (Genre Pack Schema and Loader) — ✓ DONE
- The `GenrePackLoader` class from 2-1 must be available to test loading

## Test Strategy
- `test_low_fantasy_pack_loads` — `GenrePackLoader.load("low_fantasy")` succeeds
- `test_low_fantasy_rules_constraints` — Verify `magic_level == "low"`, Wizard not in allowed_classes, Human in allowed_races
- `test_low_fantasy_has_archetypes` — Assert `len(pack.archetypes) >= 6`
- `test_prompt_extensions_non_empty` — All four prompt extension strings are non-empty

## TEA Assessment

### Red Phase (test writing)

**Tests Required:** Yes
**Reason:** Content pack needs validation against all ACs

**Test Files:**
- `tests/test_low_fantasy_pack.py` - 62 tests covering all 9 ACs

**Tests Written:** 62 tests covering 9 ACs

**AC Coverage:**
| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 9 | Directory + all 8 required YAML files exist |
| AC2 | 4 | pack.yaml name, version, description, min_version |
| AC3 | 7 | lore world_name, multi-paragraph history, ≥3 factions w/ descriptions+dispositions, cosmology, geography |
| AC4 | 19 | stat gen point_buy, budget 27, magic low, 8 allowed classes, 3 banned classes, 4 allowed races, 3 banned exotic races, banned spells |
| AC5 | 5 | Non-empty prompts for all 4 agents + low-fantasy tone check |
| AC6 | 5 | ≥6 archetypes with names, descriptions, ≥3 personality traits, ≥2 dialogue quirks |
| AC7 | 4 | ≥1 char creation scene with IDs, titles, uniqueness |
| AC8 | 2 | visual_style and voice_presets load as valid stubs |
| AC9 | 2 | GenrePackLoader.load("low_fantasy") returns GenrePack + listed in packs |

### Verify Phase (simplify + quality-pass)

**Phase:** spec-reconcile
**Status:** GREEN confirmed — 62/62 low fantasy tests pass, 313/313 full suite pass

### Simplify Report

**Teammates:** N/A — skipped
**Files Analyzed:** 0 code files (all changes are YAML data + test file)

No source code was modified in this story. All changed files are YAML content packs
(`genre_packs/low_fantasy/*.yaml`), sprint config, and the test file. Simplify analysis
is not applicable to data-only changes.

**Overall:** simplify: skipped (no code changes to review)

### Content Quality Review

| File | AC | Verdict | Notes |
|------|----|---------|-------|
| pack.yaml | AC2 | Pass | name="Low Fantasy", version="1.0.0", good description |
| lore.yaml | AC3 | Pass | World "The Shattered Reach", 2 rich paragraphs, 4 factions (exceeds ≥3), cosmology + geography present |
| rules.yaml | AC4 | Pass | point_buy/27/low, 8 allowed classes, no Wizard/Sorcerer/Warlock, 4 races, 9 banned spells |
| prompts.yaml | AC5 | Pass | All 4 agents have 3-8 sentence extensions reinforcing gritty low-magic tone |
| archetypes.yaml | AC6 | Pass | 6 archetypes, all with ≥3 traits and ≥2 dialogue quirks, distinct voices |
| char_creation.yaml | AC7 | Pass | 3 scenes (origin/occupation/motivation) with IDs, titles, narration stubs |
| visual_style.yaml | AC8 | Pass | Valid stub with comment documenting future purpose |
| voice_presets.yaml | AC8 | Pass | Valid stub with comment documenting future purpose |

**Tone consistency:** Excellent. Witcher/GoT gritty realism throughout — magic feared, factions create
political tension, NPCs shaped by hardship. The Ashen Veil inquisitors tie into the hedge witch archetype
for natural narrative conflict.

**Quality Checks:** All passing (313/313 tests, no regressions)
**Handoff:** To Westley (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 7 unused imports (fixable lint) | dismissed 1 — cosmetic lint, not blocking |
| 2 | reviewer-edge-hunter | Yes | findings | 6 | confirmed 2, dismissed 3, deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 4 | confirmed 1, dismissed 2, deferred 1 |
| 4 | reviewer-test-analyzer | Yes | findings | 12 | confirmed 3, dismissed 5, deferred 4 |
| 5 | reviewer-comment-analyzer | Yes | findings | 3 | confirmed 1, dismissed 2 |
| 6 | reviewer-type-design | Yes | findings | 4 | dismissed 4 — all in models.py (story 2-1), out of scope |
| 7 | reviewer-security | Yes | clean | none | N/A |
| 8 | reviewer-simplifier | Yes | findings | 8 | dismissed 8 — style preferences, not blocking |

All received: Yes
Total findings: 7 confirmed, 25 dismissed (with rationale below), 6 deferred

### Finding Decisions

**Confirmed (include in assessment):**
1. [EDGE] Stat ranges missing min≤max validation — no test ensures `stat_ranges` tuples are ordered correctly. Medium.
2. [SILENT] Exclusion tests vacuously true on empty lists — `test_high_magic_class_excluded` and `test_exotic_race_excluded` pass if `allowed_classes`/`allowed_races` are empty. Mitigated by companion inclusion tests, but fragile. Medium.
3. [TEST] Missing upper bound on history paragraphs — AC3 says "2-3 paragraph history" but test only checks `>= 2`. Medium.
4. [TEST] Tone check uses naive substring matching — `'low' in all_text` matches 'allow', 'below', etc. Medium.
5. [TEST] Tautological `min_sidequest_version` test — field has Pydantic default `"0.1.0"`, so `is not None` check can never fail. Low.
6. [DOC] char_creation.yaml comment says "stub for E2-5" but contains actual narration text — misleading. Low.
7. [EDGE] Partial stat_ranges coverage — archetypes define only 2 of 6 ability scores. Downstream code accessing missing stats will KeyError. Medium — but intentional design (archetypes specify primary stats only).

**Dismissed (rationale):**
- Preflight unused imports: cosmetic lint, `ruff check --fix` can clean up, not a correctness issue
- Type-design findings (4): all concern `models.py` from story 2-1, not modified in this diff — out of scope
- Simplifier findings (8): test style suggestions (repeated fixtures, verbose patterns) — valid refactoring ideas but not quality gates
- Test-analyzer vacuous `len > 0` assertions (5): for a content pack, checking non-empty is appropriate — we're validating YAML content exists, not prose quality
- Edge-hunter inventory_hints minimum: optional field by design, no downstream code depends on it yet
- Edge-hunter hp_formula validation: stored string not evaluated anywhere yet, future concern
- Comment-analyzer E3/E6 references: epic-level references are clear enough in context
- Silent-failure-hunter None→empty default: this is correct loader behavior per story 2-1 design

**Deferred (to future stories):**
- Faction disposition enum constraint → future story when NPC relation system consumes dispositions
- char_creation choices guard (allows_freeform + empty choices) → E2-5 when full char creation implemented
- Loader error path tests (missing pack, corrupted YAML) → already covered in story 2-1 test suite
- Test robustness improvements (parametrize consolidation, session-scoped fixtures) → tech debt, not this story

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** YAML files → `yaml.safe_load()` (loader.py:81) → Pydantic `model_validate()` (loader.py:93-100) → `GenrePack` composite model (loader.py:106). Safe: `safe_load` blocks code execution, regex validates pack names, Pydantic enforces type contracts.

**Pattern observed:** [VERIFIED] All 8 YAML files follow the schema contract defined in `sidequest/genre/models.py`. Field names match exactly. Types coerce correctly (list→tuple for stat_ranges, str enums for StatGenMethod). `extra="allow"` on all models means stubs with `placeholder: true` pass cleanly.

**Error handling:** [VERIFIED] Loader raises `FileNotFoundError` for missing required files (loader.py:69-71), `ValueError` for invalid YAML (loader.py:83-85) and validation failures (loader.py:101-104). Path traversal guarded by regex (loader.py:55-58).

**Content quality:** [VERIFIED] Excellent low-fantasy tone throughout. "The Shattered Reach" world is internally consistent — factions create natural tension (Merchant Consortium vs Ashen Veil vs Crown Remnant vs Freeholders). Archetypes have distinct voices with rich personality traits and dialogue quirks. Prompts reinforce gritty, magic-is-feared tone across all 4 agent types. The Zealous Inquisitor ↔ Hedge Witch archetype pairing creates immediate narrative conflict potential.

**Security:** [VERIFIED] No injection vectors, no secrets, no unsafe deserialization. `yaml.safe_load` used throughout.

**Test coverage:** 62 tests across 9 ACs. All pass. Test quality is adequate for a content validation suite — assertions verify structure and content presence. Some tests could be more robust (see confirmed findings) but none indicate broken functionality.

**Confirmed observations (non-blocking):**

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [MEDIUM] | [EDGE] No min≤max validation on stat_ranges tuples | `archetypes.yaml` | Current data is correct; guard test would prevent future errors |
| [MEDIUM] | [SILENT] Exclusion tests vacuously true on empty lists | `test_low_fantasy_pack.py:204,216` | Mitigated by companion inclusion tests |
| [MEDIUM] | [TEST] History paragraph test missing upper bound (AC says 2-3) | `test_low_fantasy_pack.py:137` | Content has exactly 2 — passes correctly |
| [MEDIUM] | [TEST] Tone substring matching too loose ('low' in 'allow') | `test_low_fantasy_pack.py:261` | Currently passes for right reasons but fragile |
| [LOW] | [TEST] Tautological min_sidequest_version check | `test_low_fantasy_pack.py:115` | Pydantic default means test can never fail |
| [LOW] | [DOC] char_creation "stub" comment vs actual narration content | `char_creation.yaml:1` | Minor misleading comment |
| [LOW] | [EDGE] Partial stat_ranges (2 of 6 stats per archetype) | `archetypes.yaml` | Intentional — primary stats only |

| [LOW] | [TYPE] Disposition type inconsistency (str vs int) in models.py | `sidequest/genre/models.py:14,75` | Out of scope (story 2-1) — deferred to future story |
| [LOW] | [SEC] No security issues found | N/A | Clean — yaml.safe_load, regex path validation, no secrets |
| [LOW] | [SIMPLE] Test fixtures could be session-scoped | `test_low_fantasy_pack.py` | Style preference, not blocking |

**No Critical or High issues found.** All confirmed findings are Medium or Low — quality improvements, not correctness bugs.

**Handoff:** To Vizzini (SM) for finish-story

## Delivery Findings

### TEA (test design)
- No upstream findings during test design.

### TEA (test verification)
- No upstream findings during test verification.

### Reviewer (code review)
- **Improvement** (non-blocking): Test robustness — exclusion tests (`test_high_magic_class_excluded`, `test_exotic_race_excluded`) are vacuously true if the inclusion list is empty. Consider adding a guard assertion or combining with inclusion tests. Affects `tests/test_low_fantasy_pack.py` (lines 204, 216). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Tone validation test uses naive substring matching (`'low' in all_text` matches 'allow'). Consider word-boundary regex. Affects `tests/test_low_fantasy_pack.py` (line 261). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Faction disposition and NpcArchetype disposition_default use incompatible types (str vs int) for the same game concept. Consider unifying in a future story. Affects `sidequest/genre/models.py` (lines 14, 75). *Found by Reviewer during code review.*

## Design Deviations

### TEA (test design)
- No deviations from spec.

### Reviewer (audit)
- No undocumented deviations found. Content matches all 9 ACs. TEA's "no deviations" assessment is confirmed.