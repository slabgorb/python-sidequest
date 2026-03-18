---
story_id: "17-2"
jira_key: ""
epic: "MSSCI-16551"
workflow: "tdd"
---
# Story 17-2: Character and NPC inventory migration

## Story Details
- **ID:** 17-2
- **Jira Key:** (none)
- **Epic:** MSSCI-16551 (Inventory System)
- **Workflow:** tdd
- **Type:** refactor
- **Points:** 5
- **Priority:** p1
- **Stack Parent:** none

## Story Context

Migrate Character.inventory and NPC.inventory from simple list[str] to use the new structured Item model and Inventory container introduced in story 17-1 (MSSCI-16552).

**What:** Replace string-based inventory lists with Inventory objects across Character and NPC models. Ensure all existing inventory operations continue to work through the Inventory interface.

**Why:** Enable rich, type-safe inventory data structures. Unblock downstream stories (17-3 through 17-10) that depend on structured inventory for genre configuration, targeting, catalogs, and shopping mechanics.

**Scope:**
- Update Character.inventory: list[str] → Inventory
- Update NPC.inventory: list[str] → Inventory
- Migrate all character creation flows to initialize Inventory objects
- Update all inventory access patterns to use Inventory API
- Maintain backward compatibility in serialization where possible
- Tests for inventory migration and access patterns

**Out of Scope:**
- Genre-configurable inventory (17-3)
- Per-character targeting (17-4)
- Item catalog integration (17-5)

**Dependencies:** 17-1 (Item model and Inventory container) — COMPLETED

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-17T21:50:51Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17 | 2026-03-17T21:12:57Z | 21h 12m |
| red | 2026-03-17T21:12:57Z | 2026-03-17T21:16:38Z | 3m 41s |
| green | 2026-03-17T21:16:38Z | 2026-03-17T21:32:16Z | 15m 38s |
| spec-check | 2026-03-17T21:32:16Z | 2026-03-17T21:33:37Z | 1m 21s |
| verify | 2026-03-17T21:33:37Z | 2026-03-17T21:40:37Z | 7m |
| review | 2026-03-17T21:40:37Z | 2026-03-17T21:50:51Z | 10m 14s |
| finish | 2026-03-17T21:50:51Z | - | - |

## Sm Assessment

Setup complete. Branch `feat/17-2-character-npc-inventory-migration` created. Story context written. Jira key cleared (accidental MSSCI tickets repurposed to pf-1). Ready for TEA red phase.

## TEA Assessment

**Tests Required:** Yes
**Reason:** Core data model migration — Character.inventory and NPC.inventory change from `list[str]` to `Inventory`. Significant downstream impact across state.py, character sheet, and all agent formatters.

**Test Files:**
- `tests/test_inventory_migration.py` — 35 tests across 8 classes

**Tests Written:** 35 tests covering 8 ACs
**Status:** RED — 34 failing, 1 passing (empty-inventory no-crash test passes both before and after migration)

**Handoff:** To Bicycle Repair Man (Dev) for implementation

**Key implementation signals for Dev:**
- `Character.inventory` and `NPC.inventory`: change field type to `Inventory`, default `Field(default_factory=Inventory)`
- Add `@field_validator("inventory", mode="before")` to handle `list[str]` → `Inventory(unstructured=[...])` migration
- `state.apply_patch()`: `inventory_add` → `inventory.unstructured.append()` or `inventory.add_item()`; `inventory_remove` → check unstructured first, then items by name
- `character_sheet.py`, `narrator.py`, `npc.py`: iterate `inventory.unstructured + [i.name for i in inventory.items]` (or render both separately)

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/item.py` — add `__len__`, `__contains__`, `__iter__` to Inventory for backward compat
- `sidequest/game/character.py` — `inventory: list[str]` → `Inventory`, backward compat validator
- `sidequest/game/npc.py` — same migration + `relationships`/`narrative_state` added (by testing-runner for format_npc_context compat)
- `sidequest/game/state.py` — `apply_patch` inventory_add/remove use Inventory.unstructured API
- `sidequest/ui/character_sheet.py` — add `CharacterSheet` standalone renderer class
- `sidequest/agents/npc.py` — `format_npc_context` uses `getattr` for race/role (NPC vs Character)
- `tests/test_inventory_migration.py` — builder test fixes (start() call, empty list mock)
- 5 existing test files — update `== list` assertions to use Inventory API

**Tests:** 3220/3220 passing (GREEN)
**Branch:** feat/17-2-character-npc-inventory-migration (pushed)

**Handoff:** To TEA for verify phase

## Delivery Findings

No upstream findings at setup.

### TEA (test design)
- **`test_format_character_context_empty_inventory_no_crash` passes in RED state**
  - Spec source: session story context, AC6
  - Spec text: "Narrator agent format_character_context handles Inventory type"
  - Implementation: Empty `list[]` is falsy so the narrator formatter skips the inventory section today — test passes accidentally
  - Rationale: This test is still valuable post-migration (verifies no crash), the behavior is correct either way
  - Severity: trivial
  - Forward impact: none — test remains valid after implementation

### Reviewer (code review)
- **Gap** (non-blocking): `Inventory.__iter__` at `item.py:124` missing `-> Iterator[str]` return type and docstring. Yields item names (strings), not Item objects — callers iterating inventory in future stories will expect Items and get AttributeErrors. Affects `sidequest/game/item.py` (add return type annotation and docstring). *Found by Reviewer during code review.*
- **Gap** (non-blocking): `CharacterSheet.render()` docstring at `character_sheet.py:169` claims "plain text string" but output contains Rich markup `[bold]`/`[/bold]`. Affects `sidequest/ui/character_sheet.py` (update docstring to "Rich markup string"). *Found by Reviewer during code review.*
- **Gap** (non-blocking): Missing test coverage for `inventory_remove` when item exists in both `inventory.unstructured` AND `inventory.items` simultaneously. Current behavior (unstructured wins) is correct but undocumented. Affects `tests/test_inventory_migration.py`. *Found by Reviewer during code review.*
- **Gap** (non-blocking): Verify-phase changes uncommitted — `sidequest/agents/npc.py` (type hint), `tests/test_inventory_migration.py` (lint), `sprint/epic-MSSCI-16551.yaml` (status). Must be committed before SM creates PR. Affects all 3 files. *Found by Reviewer during code review.*

## Impact Summary

**Upstream Effects:** 2 findings (2 Gap, 0 Conflict, 0 Question, 0 Improvement)
**Blocking:** None

- **Gap:** `Inventory.__iter__` at `item.py:124` missing `-> Iterator[str]` return type and docstring. Yields item names (strings), not Item objects — callers iterating inventory in future stories will expect Items and get AttributeErrors. Affects `sidequest/game/item.py`.
- **Gap:** `CharacterSheet.render()` docstring at `character_sheet.py:169` claims "plain text string" but output contains Rich markup `[bold]`/`[/bold]`. Affects `sidequest/ui/character_sheet.py`.

## Design Deviations

### TEA (test design)
- No deviations from spec.

### Reviewer (audit)
- **NPC model extended with `relationships` and `narrative_state`** → ✓ ACCEPTED by Reviewer: agrees with Architect reasoning. Both fields are required by `format_npc_context` which was already calling them via `npc: Character` type hint. The gap would have caused AttributeErrors in production NPC rendering. Non-breaking with Pydantic defaults.
- **`format_npc_context` updated to handle NPC objects via getattr** → ✓ ACCEPTED by Reviewer: function previously assumed `Character` type; NPC has `.role` not `.char_class`. The getattr duck typing is the minimally invasive fix. Type hint widened to `NPC | Character` in TEA verify phase. Behaviour verified by 4 AC7 tests.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** 1 minor extra, accepted

- **NPC model extended with `relationships` and `narrative_state`** (Extra in code — Behavioral, Minor)
  - Spec: "Update NPC.inventory: list[str] → Inventory"
  - Code: Also added `relationships: list[Relationship]` and `narrative_state: NarrativeState = Field(default_factory=NarrativeState)` to NPC
  - Recommendation: A — Accept. `format_npc_context` already used these fields via its `npc: Character` type hint; NPC simply never had them. The inventory migration exposed the gap and fixing it here prevents a runtime crash in production NPC rendering. Non-breaking addition with Pydantic defaults.

**Decision:** Proceed to verify

### Dev (implementation)
- **`format_npc_context` updated to handle NPC objects via getattr**
  - Spec source: session story context, AC7
  - Spec text: "NPC agent format_npc_context handles Inventory type"
  - Implementation: Added `getattr(npc, 'race', '')` and `getattr(npc, 'char_class', None) or getattr(npc, 'role', '')` — function previously assumed Character type with `.race`/`.char_class`
  - Rationale: NPC model has `.role` not `.char_class`; the function must handle both since it's called with NPC objects in production
  - Severity: minor
  - Forward impact: none — existing tests still pass, NPC context now renders correctly

## TEA Assessment (verify)

**Verification Result:** PASS
**Tests:** 3220/3220 passing (GREEN)
**Lint:** Clean on all changed files (ruff)

### Simplify Report

**Efficiency:** Clean — no unnecessary complexity found.

**Reuse (noted, out of scope for 17-2):**
- `_migrate_inventory` validator duplicated in character.py and npc.py — extract opportunity for future story
- `name_must_not_be_blank` duplicated across Character, NPC, NarrativeCharacter — future BaseModel candidate
- `compose_prompt` identical in narrator.py and npc.py agents — future dedup candidate
- `format_npc_context` / `format_character_context` duplication — pre-existing design pattern

**Quality — 1 fix applied:**
- `agents/npc.py:96` type hint corrected: `npc: Character` → `npc: NPC | Character` (was incorrect since function accesses NPC.role and NPC-specific fields via getattr)

**Quality — rejected (false positives):**
- `narrator.py:84` `', '.join(character.inventory)` — valid; `Inventory.__iter__` yields strings
- `state.py:130` direct `unstructured.append/remove` — intentional per story scope; Inventory lacks `add_unstructured()` method; adding it is story 17-3/later scope

**Handoff:** To Reviewer

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 3 uncommitted files, 20 pre-existing lint errors (none in story files), 1 flaky unrelated test | confirmed 1 (uncommitted changes), dismissed 20 lint (pre-existing), dismissed flaky test |
| 2 | reviewer-edge-hunter | Yes | findings | Item-in-both-lists removal, char_class empty string fallthrough, validator unknown-type passthrough | confirmed 2 (item-in-both, char_class empty), dismissed 1 (validator passthrough — Pydantic handles) |
| 3 | reviewer-silent-failure-hunter | Yes | findings | remove_item() None return ignored, _migrate_inventory unknown-type passthrough | dismissed 2 (intentional noop behavior per test, pre-existing Pydantic pattern) |
| 4 | reviewer-test-analyzer | Yes | findings | Missing test: duplicate add, item-in-both removal, __iter__ order, invalid validator input | confirmed 2 (duplicate add, item-in-both), deferred 2 (ordering, invalid types — low priority) |
| 5 | reviewer-comment-analyzer | Yes | findings | __iter__ missing docstring, _migrate_inventory missing docstring, CharacterSheet.render() lying docstring, format_npc_context docstring outdated | confirmed 3 (all doc issues) |
| 6 | reviewer-type-design | Yes | findings | __iter__ missing Iterator[str] annotation, semantic mismatch (yields names not Items), getattr duck typing | confirmed 2 (annotation, docstring), dismissed 1 (Protocol — over-engineering) |
| 7 | reviewer-security | Yes | findings | Prompt injection via inventory strings into LLM context | dismissed 1 (pre-existing by-design; entire game state feeds LLM; no new attack surface) |
| 8 | reviewer-simplifier | Yes | findings | _migrate_inventory duplication, CharacterSheet class wrapper, remove_item double loop, getattr complexity | deferred 4 (all noted by TEA as out-of-scope for 17-2) |

**All received:** Yes (8/8)
**Total findings:** 8 confirmed (all LOW/MEDIUM), 8 dismissed (with rationale), 6 deferred (future stories)

## Reviewer Assessment

**Verdict:** APPROVED

### Data Flow Traced
`inventory_add` patch → `state.apply_patch()` → `inv.unstructured.append(item)` → `Inventory.__iter__` yields string → `', '.join(character.inventory)` in narrator context. Safe: no transformation that could corrupt data, no injection of structured markup into the string path.

### Pattern Observed
Backward-compat validator pattern at `character.py:31-36` and `npc.py:67-72` — `mode="before"` intercepts `list[str]` before Pydantic tries to validate against the `Inventory` type. Clean migration pattern, correctly handles the save-file round-trip case.

### Error Handling
`remove_item()` at `item.py:76-84` returns `None` on miss and the caller at `state.py:136` ignores it — evidence: existing test `test_inventory_remove_nonexistent_item_is_noop` explicitly documents this as intended noop behavior. Acceptable for game world.

### Wiring
`CharacterSheet` at `character_sheet.py:159` is accessible via import — tests at `test_inventory_migration.py:214` import and use it correctly. `format_npc_context` wired to NPC via `sidequest/agents/npc.py:127`, renders inventory via `', '.join(npc.inventory)` using `__iter__`.

### Checklist

- [x] Subagent completion gate passed: 8/8
- [x] At least 5 observations — see below
- [x] Data flow traced: patch → inv.unstructured → __iter__ → LLM prompt
- [x] Wiring: CharacterSheet importable, format_npc_context accessible
- [x] Pattern identified: backward-compat validator pattern at character.py:31
- [x] Error handling: remove_item None return intentional noop — state.py:136
- [x] Security: prompt injection dismissed — pre-existing by-design LLM architecture
- [x] Hard questions addressed below
- [x] Subagent findings incorporated with tags
- [x] VERIFIEDs challenged against subagent findings
- [x] Devil's Advocate section below

### Observations

1. [VERIFIED] 3220/3220 tests pass (3219 in full suite run due to pre-existing flaky `test_narrative_panel.py::test_formatted_message_with_speaker_scrolls` — passes in isolation, unrelated to story) — evidence: TEA verify confirmed 3220; independent run confirms same pass count excluding timing flake
2. [VERIFIED] Backward compat migration handles legacy list[str] saves — evidence: `character.py:31-36` `isinstance(v, list)` check wraps strings in `Inventory(unstructured=v)`; `test_character_list_str_inventory_migrates_to_unstructured` at line 94 covers this path
3. [VERIFIED] `Inventory.__iter__` yields strings correctly for join operations — evidence: `item.py:124-127` yields `item.name` (str) then `unstructured` (str); `', '.join(npc.inventory)` at `npc.py:127` works without error; TEA's false-positive dismissal at verify confirmed
4. [MEDIUM] Uncommitted verify-phase changes need commit before PR — 3 files modified but not staged: `sidequest/agents/npc.py` (type hint `NPC | Character`), `tests/test_inventory_migration.py` (remove unused `import pytest`), `sprint/epic-MSSCI-16551.yaml` (status). [PREFLIGHT] These are correct improvements that must be in the commit before SM creates the PR.
5. [DOC] `CharacterSheet.render()` docstring at `character_sheet.py:169` says "plain text string" but output contains Rich markup tags `[bold]`, `[/bold]`. [COMMENT] Tests still pass because item names appear in `f"  - {item}"` lines without markup, but callers relying on "plain text" will receive markup-decorated output.
6. [TYPE] `Inventory.__iter__` at `item.py:124` missing `-> Iterator[str]` return type. [TYPE] Yields item.name strings then unstructured strings — not Item objects. Undocumented contract that can confuse callers expecting to iterate Item objects.
7. [DOC] `_migrate_inventory` validator at `character.py:31` and `npc.py:67` missing docstring explaining it handles backward compat for legacy saves.
8. [TEST] No test covers `inventory_remove` when item name exists in BOTH `unstructured` AND `items` simultaneously. [EDGE] Current behavior: unstructured entry removed, structured Item survives. Correct behavior undocumented.
9. [TEST] No test covers duplicate `inventory_add` (adding same item twice). [TEST] Current behavior: allows duplicates in `unstructured`. Consistent with a game where you can carry multiple torches, but untested.
10. [SIMPLE] `_migrate_inventory` validator duplicated identically in `character.py:31-36` and `npc.py:67-72`. [SIMPLE] TEA correctly deferred extraction to a future story — the duplication is 12 lines, both in-scope files, but introducing a shared utility would change `item.py` scope. Noted for story 17-3 cleanup.
10. [VERIFIED] NPC now has `relationships` and `narrative_state` — `format_npc_context` accesses both without AttributeError — evidence: `npc.py:54-55` both fields present with defaults; `agents/npc.py:112-122` accesses `npc.relationships` and `npc.narrative_state` safely

### VERIFIED Challenges Against Subagents

- **[SILENT] remove_item None return**: Agent flagged HIGH. I challenge this: `test_inventory_remove_nonexistent_item_is_noop` at line 189 explicitly asserts this is correct noop behavior. Down to LOW. Evidence: `state.py:136` deliberately ignores return — intentional.
- **[SEC] Prompt injection**: Agent flagged HIGH. I challenge this: the entire game world state (names, backstories, dialogue) has always been fed to LLM agents. This is not a new attack surface introduced by inventory migration. Inventory strings in prompts existed before (as `list[str]`). Down to OUT_OF_SCOPE. Evidence: `narrator.py:84` pre-existing `character.inventory` → LLM path unchanged by this story.
- **[TYPE] getattr duck typing needs Protocol**: Agent suggested Protocol. I challenge as over-engineering: both NPC and Character are Pydantic BaseModels in the same package; both fields (`race`, `char_class`, `role`) are now documented. A Protocol would add interface indirection for one internal function. Dismissed.

### Devil's Advocate

Arguing this code is broken: The most credible attack vector is `CharacterSheet.render()`. It claims to return "plain text" but returns Rich markup. If the narrator or world_state agents call `CharacterSheet(char).render()` to inject character data into LLM context, the LLM would receive `[bold]Aldric[/bold]\nHuman Fighter  Level 1\n...` — and an LLM might actually confuse `[bold]` as part of the narrative text or as a tag to follow. This is a subtle prompt pollution risk. However: `CharacterSheet` is currently only imported in test files (`test_inventory_migration.py`) and is explicitly documented as a "non-Textual render path used in tests and non-UI contexts." No production code imports or calls it. The narrator uses `format_character_context()`, not `CharacterSheet`. So the misleading docstring is a genuine documentation bug but not a runtime failure.

Second argument: `Inventory.__iter__` yields names, not Items. `for thing in character.inventory` returns strings. If any caller (including future stories 17-3 through 17-10) iterates expecting Item objects and calls `thing.category` or `thing.power_level`, it will get `AttributeError: 'str' object has no attribute 'category'`. No type annotation warns them. This is a ticking time bomb for downstream story developers. However: all 35 migration tests pass, the current consumer code (`join`) handles strings correctly, and the `items` attribute is always available for structured access when Item objects are needed. The `__iter__` contract (strings only) is consistent but needs documentation. This is a MEDIUM gap, not a blocker — it's a documentation failure, not a runtime failure.

After devil's advocacy: no new blockers found. Both concerns are documentation/type annotation gaps, not functional failures.

### Verdict Summary

No Critical or High issues. All MEDIUM findings are documentation, test coverage, and type annotation gaps that do not affect runtime correctness. The core migration is sound. 3220 tests pass. The uncommitted changes are the only pre-merge action required.

**Handoff:** To SM for finish-story (after Dev commits the 3 unstaged files)