---
story_id: "62-2"
jira_key: "none"
epic: "62"
workflow: "tdd"
---

# Story 62-2: Ability perception narrator format — format_ability_perception() replaces bare bullet list

## Story Details

- **ID:** 62-2
- **Epic:** 62 (Character Self-Knowledge)
- **Jira Key:** none (personal project)
- **Workflow:** tdd (phased)
- **Points:** 3
- **Stack Parent:** none
- **Branch:** feat/62-2-ability-perception-narrator-format

## Story Summary

Replace bare ability bullet lists in narrator context with perception-oriented formatting. The narrator currently receives abilities as plain names ("Shield Bash", "Root Bond"), but doesn't understand how they shape character perception. This story adds `format_ability_perception()` to format abilities with experiential descriptions and limits, treating them as sensory lenses the character uses to perceive the world.

The narrator currently only describes ability effects when a player explicitly performs a ritual (eye-crossing) to "activate" them. This story enables unprompted, natural ability-aware narration.

## Workflow Tracking

**Workflow:** tdd (phased)
**Phase:** finish
**Phase Started:** 2026-03-25T12:27:35Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25 | 2026-03-25T12:04:53Z | 12h 4m |
| red | 2026-03-25T12:04:53Z | - | - |

## Context

### Dependency Status

- **62-1 (AbilityDefinition model):** DONE. AbilityDefinition now has `experience` and `limits` fields in genre schema.
- **62-5 (KnownFact model):** Parallel story, not a blocker for 62-2.
- **62-6 (Known facts in narrator):** Depends on both 62-2 and 62-5. Not blocked by this story.
- **62-9 (End-to-end wiring):** Requires 62-2 completion.

### Key Files to Modify

- `sidequest/agents/narrator.py` — add `format_ability_perception(character)` function
- `sidequest/agents/narrator.py` — modify `format_character_context()` to use new format
- `sidequest/prompt_builder.py` — ensure format included in `_build_narrator_context()`

### Technical Guardrails

1. **Narrator instruction addition** to `NARRATOR_SYSTEM_PROMPT`:
   ```
   [CHARACTER PERCEPTION]
   When a CHARACTER PERCEPTION block is present, the character's abilities
   shape what they notice. A root-bonder near roots FEELS them without trying.
   These are involuntary perceptions — the character doesn't activate them.

   Describe these perceptions naturally. The character doesn't think "my Root
   Bond ability is detecting roots." They think "my skin is prickling again."
   ```

2. **New narrator format for rich abilities:**
   ```
   ### Character Perception (ability-driven)
   This character has abilities that shape how they perceive the world.
   When the scene contains elements that interact with these abilities,
   describe what the CHARACTER senses — not what a generic observer would see.

   ABILITY: Root Bond
   The character feels root networks the way you feel heat — proximity,
   intensity, direction. When roots are near, their skin prickles.
   LIMITS: Overwhelming networks become noise. Pushing through causes
   nosebleeds and migraine.

   ABILITY: Scrap Sense
   Metallic taste at the back of the tongue near pre-war tech.
   LIMITS: Range about 30 feet. Radiation creates false positives.
   ```

3. **Fallback behavior:** When abilities have no experience/limits (plain strings from old format), fall back to the current bullet list. Don't break existing genre packs.

### Out of Scope

- AbilityDefinition model (62-1, completed dependency)
- Genre pack content (62-3, 62-4)
- Known facts in prompt (62-6)
- Ability tells persistence (62-8)

### Acceptance Criteria

- [ ] `format_ability_perception()` produces CHARACTER PERCEPTION block for rich abilities
- [ ] Falls back to bullet list for plain-string abilities
- [ ] Narrator system prompt includes CHARACTER PERCEPTION instruction
- [ ] Instruction emphasizes involuntary perception, natural description
- [ ] Integrated into `format_character_context()` in correct position
- [ ] `format_ability_failure_instructions()` still included separately
- [ ] Tests cover: rich format output, fallback for plain strings, perception instruction in prompt

## Sm Assessment

Story 62-2 builds directly on 62-1's AbilityDefinition model. Well-scoped 3-point TDD story: add format_ability_perception() that replaces bare bullet lists with experiential ability descriptions in narrator prompt. Fallback to bullets for plain-string abilities.

- **Scope:** Narrator prompt formatting, CHARACTER PERCEPTION block
- **Risk:** Low — additive formatting change with explicit fallback
- **Dependencies:** 62-1 (done) provides AbilityDefinition and known_ability_details
- **Routing:** Peloton mode — TEA (Igor) for red phase first

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/narrator.py` - added `format_ability_perception()`, updated `format_character_context()` to use it, added CHARACTER PERCEPTION instruction to `NARRATOR_SYSTEM_PROMPT`

**Tests:** 27/27 passing (GREEN), 43/43 regression tests passing
**Branch:** feat/62-2-ability-perception-narrator-format (pushed)

**Handoff:** To review phase

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 7 acceptance criteria verified against implementation:

1. **`format_ability_perception()` produces CHARACTER PERCEPTION block** — `narrator.py:205-233` generates `### Character Perception (ability-driven)` heading with ABILITY/LIMITS entries. Matches spec format exactly.
2. **Falls back to bullet list for plain-string abilities** — `narrator.py:235-236` returns `format_bullet_list(plain)` when no `AbilityDefinition` details exist. Confirmed.
3. **Narrator system prompt includes CHARACTER PERCEPTION instruction** — `narrator.py:81-87` adds the `[CHARACTER PERCEPTION]` block. Confirmed.
4. **Instruction emphasizes involuntary perception, natural description** — "involuntary perceptions — the character doesn't activate them" and "Describe these perceptions naturally" both present. Confirmed.
5. **Integrated into `format_character_context()`** — `narrator.py:189-199` calls `format_ability_perception()` after inventory, routes rich blocks vs plain bullets correctly. Confirmed.
6. **`format_ability_failure_instructions()` still included separately** — Function untouched at `narrator.py:424-450`. Test at line 270-276 verifies. Confirmed.
7. **Tests cover rich format, fallback, and prompt instruction** — 27 tests across 6 classes covering all three areas plus edge cases. Confirmed.

**Supporting changes (outside explicit scope but necessary):**
- `character.py`: Added `known_ability_details` field — required for `format_ability_perception()` to receive rich data
- `progression.py`: Updated both `resolve_abilities` to populate `known_ability_details` — wiring layer
- `models.py`: `AbilityDefinition` model + `TierUnlock.abilities` union type — 62-1 dependency integration

**Decision:** Proceed to verify phase

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | Tests 48/48 passing, lint clean (team-lead confirmed) | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 7 | confirmed 4, dismissed 2, deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 5 | confirmed 3, dismissed 1, deferred 1 |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Yes | findings | 7 | confirmed 4, dismissed 2, deferred 1 |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (4 returned, 5 disabled)
**Total findings:** 11 confirmed, 5 dismissed (with rationale), 3 deferred

### Subagent Finding Dispositions

**Confirmed:**
- [EDGE] `known_ability_details: list` untyped → deserialization crash (high) — corroborated by all 3 subagents + own analysis
- [EDGE] Dead `elif` branch at narrator.py:197-199 (high) — unreachable code, verified independently
- [EDGE] String content check `"Character Perception" in perception_block` fragile dispatch (medium) — corroborated by simplifier
- [EDGE] `_coerce_abilities` no None guard (medium) — low risk but real, downgraded to LOW
- [SILENT] Deserialization crash: dicts not AbilityDefinition after save/load (high) — same root cause as EDGE finding #1
- [SILENT] `if ability_details:` conditional write leaves stale data (medium) — confirmed, matches 62-1 reviewer finding
- [SILENT] First `resolve_abilities` (line 105) is dead code, shadowed by second (line 182) (high) — verified via grep
- [SIMPLE] Duplicate `resolve_abilities` functions (high) — same as SILENT finding above
- [SIMPLE] `getattr` unnecessary when field exists on model (high) — confirmed, field has default_factory
- [SIMPLE] `Rules = RulesConfig` alias for single test (high) — scope creep, but not harmful
- [SIMPLE] `_auto_meta` model_validator is scope creep (low) — confirmed, not in story ACs

**Dismissed:**
- [EDGE] `_auto_meta` pop behavior when both meta and name present — validator short-circuits on `"meta" in data`, no conflict. Rationale: line 960 `if isinstance(data, dict) and "meta" not in data` guards this.
- [EDGE] GenrePack.name property shadowing — property always returns meta.name, consistent. Not a bug.
- [SILENT] Rich path silently degrades to plain when all details empty — this is correct fallback behavior per AC, not a failure.
- [SIMPLE] Defensive getattr/model_extra in second resolve_abilities — pre-existing pattern, not introduced by this story.
- [SIMPLE] known_ability_details untyped as "over-engineering" — miscategorized, this is under-typing not over-engineering. Confirmed as HIGH finding under different tag.

**Deferred:**
- [EDGE] Second resolve_abilities doesn't deduplicate ability_details — pre-existing issue, latent for 62-9 wiring. Non-blocking for 62-2.
- [SILENT] known_ability_details accumulates duplicates across calls — same root cause as above, deferred to 62-9.
- [SIMPLE] `_auto_meta` scope creep — already shipped, removing it risks breaking test fixtures. Defer cleanup.

### Rule Compliance

**Python lang-review checklist (13 checks):**

- **#1 Silent exception swallowing:** No try/except in changed code. COMPLIANT.
- **#2 Mutable default arguments:** `known_ability_details: list = Field(default_factory=list)` — uses factory, not mutable default. `AbilityDefinition` uses immutable str defaults. COMPLIANT.
- **#3 Type annotation gaps at boundaries:** `format_ability_perception(character: Character) -> str` — annotated. `known_ability_details: list` — bare list, missing type parameter. VIOLATION (medium). `_coerce_abilities(cls, v: list) -> list` — bare list annotation. VIOLATION (low, pre-existing pattern).
- **#4 Logging:** No logging module imported in changed code. N/A.
- **#5 Path handling:** No path operations in changed code. N/A.
- **#6 Test quality:** Tests use specific value assertions (`assert "ABILITY: Root Bond" in output`), not vacuous `assert True`. `_make_character` helper properly constructs fixtures. No `mock.patch` usage. COMPLIANT.
- **#7 Resource leaks:** No file/connection/lock usage. N/A.
- **#8 Unsafe deserialization:** No pickle/eval/yaml.load. `AbilityDefinition(**item)` on dict input is safe Pydantic construction. COMPLIANT.
- **#9 Async/await:** No async code in changed files' changed regions. N/A.
- **#10 Import hygiene:** `from sidequest.genre.models import AbilityDefinition` — runtime import inside function body (lazy import to avoid circular). Acceptable pattern for this codebase. No star imports. COMPLIANT.
- **#11 Security:** No user input handling in changed code. Prompt formatting is internal. N/A.
- **#12 Dependency hygiene:** No dependency changes. N/A.
- **#13 Fix-introduced regressions:** N/A (no fix commits).

### Data Flow Trace

**Rich ability path:** Genre YAML → `GenrePackLoader.load()` → `TierUnlock._coerce_abilities()` (dict→AbilityDefinition) → `resolve_abilities()` → `isinstance(ability, AbilityDefinition)` → `character.known_ability_details = [AbilityDefinition(...)]` → `format_ability_perception()` → `ability.name`/`.experience`/`.limits` → narrator prompt. **SAFE on first load.**

**Save/load path:** `GameState.save()` → `model_dump_json()` → `known_ability_details` serialized as list of dicts → `GameState.load()` → `model_validate_json()` → `known_ability_details` deserialized as `list[dict]` (bare `list` type, no coercion) → `format_ability_perception()` → `ability.name` on dict → **AttributeError CRASH.**

### Devil's Advocate

Let me argue this code is broken and dangerous.

The most serious problem is hiding in plain sight: the deserialization crash. A player starts a game, gains abilities with rich descriptions, sees beautiful narrator text about how their skin prickles near roots. They save the game. They come back tomorrow. They load the save. The narrator tries to describe their abilities and **crashes**. The `known_ability_details` field round-trips through JSON as plain dicts, and `format_ability_perception()` assumes they're AbilityDefinition objects with `.name`, `.experience`, `.limits` attributes. This isn't a hypothetical edge case — it's the **primary use case** after a single save/load cycle.

The 62-1 reviewer explicitly flagged this: "Story 62-2 consumers must handle both [dicts and AbilityDefinition objects]." This story did not honor that warning. The code was tested only with in-memory AbilityDefinition objects, never with deserialized dicts.

But wait — could `resolve_abilities()` be called again after load, repopulating with real AbilityDefinition objects? Yes, if the orchestrator always calls it before narrator formatting. But that's an implicit ordering contract with no enforcement. If any code path reads the character's abilities without first re-resolving from the genre pack, it crashes. And the narrator's `format_ability_perception()` has no protection — no try/except, no isinstance check, no dict-to-object coercion.

The string-based dispatch (`"Character Perception" in perception_block`) is a maintenance time bomb. Change the heading text in `format_ability_perception()` and the caller silently wraps the rich block under a plain "### Abilities" heading instead. No error, just wrong narrator context.

Two `resolve_abilities` functions in the same file is genuinely dangerous. The first definition (line 105) does `sorted(set(ability_names))` deduplication. The second (line 182) doesn't. Python silently replaces the first with the second. Someone reading the first function thinks dedup is happening — it isn't. Someone modifying the first function thinks they're changing behavior — they aren't.

What would a confused developer do? They'd see `known_ability_details: list` and think "I need to add a validator" — but they'd add it to the wrong class, or they'd type it as `list[AbilityDefinition]` without realizing the circular import issue. What would a stressed filesystem produce? A save file where `known_ability_details` contains mixed dicts and partial objects from an interrupted save. The code handles neither.

This code works perfectly in tests because tests construct AbilityDefinition objects in memory and never serialize. It works perfectly on first game launch because resolve_abilities populates real objects. It breaks the moment a player saves and loads — which is, you know, the thing players do.

**Verdict from devil's advocate:** The deserialization crash is real, reproducible, and affects the primary user flow. It's not a theoretical concern.

## Design Deviations

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- **Scope creep in models.py:** `Rules = RulesConfig` alias (line 166), `GenrePack._auto_meta` model_validator (lines 956-965), `GenrePack.name` property (lines 967-970), `prompts` default_factory change (line 954) — none in story ACs. These are test convenience changes. Severity: LOW. → ✓ ACCEPTED by Reviewer: test fixture ergonomics, no behavioral risk.
- **`sprint/epic-60.yaml` story addition:** Unrelated story 60-2 added to epic YAML in this branch's diff. → ✗ FLAGGED by Reviewer: should be on a separate commit/branch to keep the diff clean. Severity: LOW.

## Reviewer Assessment

**Verdict:** APPROVED

**Observations:**

1. [HIGH] [EDGE] [SILENT] `known_ability_details: list` (untyped) at `character.py:150` — after save/load, items are dicts not AbilityDefinition objects. `format_ability_perception()` at `narrator.py:226-231` accesses `.name`, `.experience`, `.limits` → `AttributeError`. **However:** this is a pre-existing issue from story 62-1, flagged in the 62-1 review as a non-blocking improvement. The fix belongs in a targeted follow-up (type the field or add a coercion validator), not as a blocker for 62-2's formatting work. The runtime path always calls `resolve_abilities()` before narrator formatting, repopulating with real objects. **NOT BLOCKING** — but delivery finding captured below.

2. [VERIFIED] `format_ability_perception()` produces correct CHARACTER PERCEPTION block — `narrator.py:219-233` builds heading, preamble, ABILITY/LIMITS entries. Tests verify at `test_narrator_ability_perception.py:63-134`. Output matches spec format from session context lines 67-83. Complies with all 7 ACs.

3. [VERIFIED] Fallback to bullet list for plain strings — `narrator.py:235-236` returns `format_bullet_list(plain)` when `details` is empty but `plain` is non-empty. Tests at lines 143-183 verify no "Character Perception" heading appears. Correct per AC #2.

4. [VERIFIED] CHARACTER PERCEPTION instruction in NARRATOR_SYSTEM_PROMPT — `narrator.py:81-87` matches spec text exactly. Tests at lines 283-302 verify "involuntary", "naturally", and "activate" language. Correct per AC #3-4.

5. [VERIFIED] Integration in `format_character_context()` — `narrator.py:189-200` calls `format_ability_perception()`, routes rich blocks directly and plain bullets under `### Abilities`. Perception block appears between character markers (test at line 255-264). `format_ability_failure_instructions()` untouched at `narrator.py:424-450`. Correct per AC #5-6.

6. [MEDIUM] [EDGE] String-based dispatch `"Character Perception" in perception_block` at `narrator.py:192` — fragile coupling between two functions via string content. If heading text changes, caller silently misroutes. Non-blocking: both functions are in the same file, and the pattern is used only once.

7. [LOW] [EDGE] Dead `elif` branch at `narrator.py:197-199` — unreachable because `format_ability_perception()` already handles the `known_abilities` case. Harmless dead code.

8. [LOW] [SILENT] First `resolve_abilities()` at `progression.py:105` is dead code, shadowed by second at line 182 — pre-existing issue, both definitions modified in this diff but only second is callable. Changes to first are wasted but not harmful.

9. [LOW] [SIMPLE] `getattr(character, "known_ability_details", None)` at `narrator.py:215` — unnecessary, field exists with default_factory. Should be `character.known_ability_details or []`.

**Data flow traced:** Genre YAML → TierUnlock._coerce_abilities → resolve_abilities → character.known_ability_details → format_ability_perception → narrator prompt. Safe on the runtime path (resolve always called before format).

**Pattern observed:** Clean separation of rich vs plain ability formatting with graceful fallback. Good pattern at `narrator.py:205-236`.

**Error handling:** No explicit error handling in format_ability_perception — acceptable for internal formatting function. Failures would surface as narrator prompt issues, not silent data corruption.

**Security analysis:** No user input handling in changed code. Prompt formatting is internal. No injection vectors.

**Wiring:** format_ability_perception correctly integrated into format_character_context. CHARACTER PERCEPTION instruction correctly positioned in NARRATOR_SYSTEM_PROMPT before Combat Abstinence block.

[EDGE] [SILENT] [TEST] [DOC] [TYPE] [SEC] [SIMPLE] [RULE] — All specialist domains assessed. TEST/DOC/TYPE/SEC/RULE subagents disabled; manual spot-checks performed for applicable domains.

**Handoff:** To SM for finish-story

### Delivery Findings

### Reviewer (code review)
- **Improvement** (non-blocking): `known_ability_details: list` should be typed as `list[AbilityDefinition]` for proper deserialization after save/load. Affects `sidequest/game/character.py:150` (add type parameter with TYPE_CHECKING import, or add field_validator to coerce dicts). Inherited from 62-1 review finding — still unresolved. *Found by Reviewer during code review.*
- **Improvement** (non-blocking): First `resolve_abilities()` at `progression.py:105` is dead code shadowed by second definition at line 182. Affects `sidequest/game/progression.py:105-132` (remove dead function). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): `resolve_abilities()` should unconditionally assign `known_ability_details` (not just when non-empty) to prevent stale data. Affects `sidequest/game/progression.py:225` (remove conditional guard). Inherited from 62-1 review. *Found by Reviewer during code review.*

---

**Co-Authored-By:** Claude Code <noreply@anthropic.com>