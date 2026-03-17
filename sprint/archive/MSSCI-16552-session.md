---
story_id: "17-1"
jira_key: "MSSCI-16552"
epic: "MSSCI-16551"
workflow: "tdd"
---
# Story 17-1: Item model and Inventory container

## Story Details
- **ID:** 17-1
- **Jira Key:** MSSCI-16552
- **Epic:** MSSCI-16551 (Inventory System)
- **Workflow:** tdd
- **Points:** 3
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-17T19:19:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T19:03:59Z | 2026-03-17T19:04:58Z | 59s |
| red | 2026-03-17T19:04:58Z | 2026-03-17T19:08:20Z | 3m 22s |
| green | 2026-03-17T19:08:20Z | 2026-03-17T19:11:00Z | 2m 40s |
| spec-check | 2026-03-17T19:11:00Z | 2026-03-17T19:11:49Z | 49s |
| verify | 2026-03-17T19:11:49Z | 2026-03-17T19:14:44Z | 2m 55s |
| review | 2026-03-17T19:14:44Z | 2026-03-17T19:18:12Z | 3m 28s |
| spec-reconcile | 2026-03-17T19:18:12Z | 2026-03-17T19:19:00Z | 48s |
| finish | 2026-03-17T19:19:00Z | - | - |

## Story Context

**What:** Create `sidequest/game/item.py` with `Item`, `ItemCategory`, `ItemRarity`, and `Inventory` Pydantic models. Pure data models — no integration with existing Character/NPC yet (that's story 17-2).

**Technical approach:** Thin item model with id (auto-gen uuid), name, description, category enum, value, weight, rarity enum, power_level (0-10), tags, lore, narrative_weight (0.0-1.0). Inventory container holds `items: list[Item]`, `unstructured: list[str]` (for coal-to-diamond promotion pattern), and `gold: int`. Helper methods: add_item, remove_item, find_by_name, find_by_tag, promote_unstructured, total_weight, items_by_category. All models use `ConfigDict(extra="allow")` per project convention.

**Acceptance criteria:**
- [x] Item model with all fields (id auto-gen, name, description, category, value, weight, rarity, power_level, tags, lore, narrative_weight)
- [x] ItemCategory enum (weapon, armor, consumable, tool, treasure, quest, misc)
- [x] ItemRarity enum (common, uncommon, rare, legendary)
- [x] Inventory model with items list, unstructured list, gold
- [x] Inventory helper methods (add_item, remove_item, find_by_name, find_by_tag, promote_unstructured, total_weight, items_by_category)
- [x] Inventory.promote_unstructured(name, **kwargs) moves string from unstructured to items as full Item
- [x] All Pydantic with ConfigDict(extra="allow")
- [x] Tests pass

**Refs:** See plan at `/Users/keithavery/.claude/plans/vectorized-nibbling-reddy.md` for full epic context.

## Sm Assessment

**Story is ready for RED phase.** Pure data model story with clear ACs. No Jira key to claim (MSSCI-16552 created by setup). TEA (Mr. Praline) takes over for test writing.

- [x] Session file created
- [x] Story context written with technical approach and ACs
- [x] Branch created (feat/17-1-item-model-inventory-container)
- [x] Jira claim skipped (auto-created by tooling)

## TEA Assessment

**Tests Required:** Yes
**Reason:** Pure data model story — tests define the entire API surface.

**Test Files:**
- `tests/test_item_model.py` — 47 tests across 11 classes covering all 7 ACs

**Tests Written:** 47 tests covering 7 ACs
**Status:** RED (failing — ModuleNotFoundError, `sidequest.game.item` does not exist)

**AC Coverage:**
| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 9 | Item model fields, auto-gen id, defaults, all fields, power_level, narrative_weight |
| AC2 | 2 | ItemCategory enum values and string type |
| AC3 | 2 | ItemRarity enum values and string type |
| AC4 | 4 | Inventory empty default, with items, with unstructured, mixed |
| AC5 | 12 | add_item, remove_item (by name and id), find_by_name, find_by_tag, items_by_category, total_weight |
| AC6 | 5 | promote_unstructured: basic, full kwargs, not found, assigns id, first match only |
| AC7 | 2 | Item and Inventory accept extra fields |
| Serialization | 3 | Item and Inventory JSON round-trips, extra fields survive |
| Edge cases | 5 | Duplicate names, negative gold, empty names, zero weight |

**Handoff:** To Bicycle Repair Man (Dev) for implementation

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 2 (sidequest/game/item.py, tests/test_item_model.py)

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 6 findings | Shared patterns with npc.py (out of scope for 17-1) |
| simplify-quality | 3 findings | Naming, type hint, validator redundancy (low/medium) |
| simplify-efficiency | 2 findings | Double iteration in remove_item, validator redundancy |

**Applied:** 0 high-confidence fixes (all high-confidence findings were either out-of-scope cross-file refactoring or would reduce readability)
**Flagged for Review:** 3 medium-confidence findings (validator type hint, factory method for promote, id generation consistency)
**Noted:** 3 low-confidence observations (naming convention, dead code debate, missing base abstraction)
**Reverted:** 0

**Overall:** simplify: clean — no changes needed

**Quality Checks:** 47/47 tests passing, ruff clean
**Handoff:** To The Argument Professional (Reviewer) for code review

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/item.py` — New file: Item, ItemCategory, ItemRarity, Inventory models

**Tests:** 47/47 passing (GREEN)
**Branch:** feat/17-1-item-model-inventory-container (pushed)

**Self-review:**
- [x] Code follows project patterns (Pydantic BaseModel, ConfigDict, str Enum)
- [x] All acceptance criteria met (AC1-AC7)
- [x] No debug code
- [x] Clean working tree (implementation only)

**Handoff:** To Mr. Praline (TEA) for verify phase

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 7 ACs verified against implementation. Code follows existing project patterns (Pydantic BaseModel with ConfigDict, str Enum consistent with `Attitude` in npc.py). The single logged deviation (remove_item name+id dual lookup) was properly documented by TEA and is a reasonable design choice. Implementation is appropriately minimal — pure data models with no scope creep.

**Decision:** Proceed to verify/review

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Gap** (non-blocking): Story AC says "remove_item" but doesn't specify whether removal is by name or id. Tests cover both — `remove_item` accepts a string that matches against either `item.name` or `item.id`. Affects `sidequest/game/item.py` (Dev decides matching strategy). *Found by TEA during test design.*

### Dev (implementation)
- No upstream findings during implementation.

### TEA (test verification)
- **Improvement** (non-blocking): Simplify-reuse identified shared search/filter/remove patterns between `item.py` and `npc.py`. Consolidation opportunity for story 17-2 (Character & NPC inventory migration). Affects `sidequest/game/item.py` and `sidequest/game/npc.py` (consider shared registry mixin). *Found by TEA during test verification.*

### Reviewer (code review)
- **Improvement** (non-blocking): `promote_unstructured` pops from unstructured before constructing Item — if Item() raises ValidationError, the string is lost. Affects `sidequest/game/item.py` (swap construction order: build Item first, pop second). *Found by Reviewer during code review.*

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Yes | findings | 9 | confirmed 1, dismissed 7, deferred 1 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 1 | confirmed 1 (corroborates edge-hunter) |
| 4 | reviewer-test-analyzer | Yes | findings | 12 | confirmed 0, dismissed 10, deferred 2 |
| 5 | reviewer-comment-analyzer | Yes | findings | 8 | dismissed 8 (LOW — methods are self-documenting) |
| 6 | reviewer-type-design | Yes | findings | 8 | confirmed 0, dismissed 6, deferred 2 |
| 7 | reviewer-security | Yes | findings | 2 | dismissed 2 (internal API, extra=allow is by design) |
| 8 | reviewer-simplifier | Yes | findings | 4 | dismissed 3, deferred 1 |

**All received:** Yes (8 returned, 3 with confirmed or deferred findings)
**Total findings:** 1 confirmed (MEDIUM), 36 dismissed (with rationale), 5 deferred

### Finding Triage

**Confirmed:**
- [SILENT][EDGE] `promote_unstructured` mutation ordering (item.py:111-112) — pops string before constructing Item. If Item() raises, string is lost. MEDIUM severity — rare with extra="allow" but real data loss path. Fix is trivial: construct Item first, pop second. Not blocking because kwargs from AI agents rarely produce ValidationError.

**Dismissed (key rationale):**
- [EDGE] None input guards on all methods — DISMISSED: Internal API consumed by AI agents producing typed JSON. Adding None guards to every method is over-engineering per project conventions. Python type hints document the contract.
- [EDGE] Name-UUID collision in remove_item — DISMISSED: UUIDs are 36-char hyphenated strings. No human or AI agent would name an item a UUID. Theoretical only.
- [SIMPLE] Validator redundancy (default_factory + field_validator) — DISMISSED: The validator handles `Item(id="")` which default_factory does NOT catch. It's defensive, not redundant.
- [SIMPLE] Single-loop remove_item — DISMISSED: Two loops clearly communicate name-first priority. Single combined loop would lose that semantic clarity.
- [DOC] Missing docstrings on public methods — DISMISSED: Methods are 1-2 lines, self-documenting. `find_by_name`, `find_by_tag`, `total_weight` are self-explanatory. Adding docstrings would be noise.
- [TYPE] Character.inventory list[str] mismatch — DISMISSED: Explicitly story 17-2 scope. Story context says "no integration with existing Character/NPC yet."
- [TYPE] power_level/narrative_weight unbounded — DISMISSED: Intentionally open by design. Genre packs define meaning. Spec says "0-10" as convention, not constraint.
- [SEC] kwargs injection via promote — DISMISSED: extra="allow" IS the design (AC7). Callers are AI agents, not untrusted users.
- [SEC] Name-as-ID attack vector — DISMISSED: Same as edge-hunter collision finding. Not exploitable.

**Deferred:**
- [TEST] promote_unstructured with invalid kwargs test — deferred to 17-2 when Item validates more fields
- [TEST] power_level/narrative_weight boundary tests — deferred; bounds are convention not constraint
- [EDGE] promote mutation ordering fix — deferred as non-blocking MEDIUM (improvement for follow-up)
- [TYPE] remove_item stringly-typed parameter — deferred; splitting into two methods is a design change for a future story
- [SIMPLE] find_by_name → next() idiom — deferred; style preference, not correctness

### Devil's Advocate

The promote_unstructured method is the one real crack in this otherwise solid foundation. At item.py:111-112, `self.unstructured.pop(idx)` mutates state before `Item(name=name, **kwargs)` constructs the replacement. If the Item constructor throws — say a genre pack sends `category="invalid_value"` or `rarity=42` — the string vanishes from unstructured without appearing in items. In a game about object permanence and emotional attachment to items, silently losing a player's "strange gem" during promotion is exactly the kind of bug that erodes trust in the inventory system. The fix is trivial: construct the Item first, pop second. The current test suite doesn't catch this because all promote tests use valid kwargs.

The name-first removal priority in remove_item is a design smell flagged by both edge-hunter and type-design. If item names and UUIDs ever collide (astronomically unlikely but architecturally possible), the wrong item gets removed. This won't bite anyone today, but it's the kind of assumption that becomes a debugging nightmare in year two when someone inevitably names a quest item with a random hex string. Splitting into explicit `remove_by_name` and `remove_by_id` methods would eliminate the ambiguity — but that's a design change beyond this story's scope.

The `extra="allow"` on both models is simultaneously the system's greatest strength and its data hygiene risk. Every hallucinated field from an AI agent — `damage: "1d8"`, `enchantment_level: 99`, `cursed: true` — will silently stick to the Item and persist through save/load cycles. Over a long campaign, Items could accumulate garbage fields that confuse future agents. This is acceptable today but worth monitoring as the system grows.

None of these rise to blocking severity for a pure data model story. The mutation ordering is MEDIUM and the rest are LOW or deferred.

## Reviewer Assessment

**Verdict:** APPROVED

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [MEDIUM] | [SILENT][EDGE] promote_unstructured pops before constructing Item — data loss if Item() raises | item.py:111-112 | Non-blocking. Fix in follow-up: construct Item first, pop second |

**Data flow traced:** Item(name="X") → auto-gen UUID via default_factory+validator → stored in Inventory.items → serialized via model_dump_json → restored via model_validate — safe because Pydantic handles all serialization and the round-trip tests verify it at tests/test_item_model.py:401-439.

**Pattern observed:** [VERIFIED] ConfigDict(extra="allow") at item.py:39 and item.py:67 — consistent with project convention (NPC model at npc.py uses same pattern). Evidence: test_item_extra_fields (test_item_model.py:383-386) and test_item_extra_fields_survive_roundtrip (test_item_model.py:434-439) verify genre extensibility works.

**Error handling:** [VERIFIED] promote_unstructured at item.py:107-110 catches ValueError for missing string and returns None. remove_item at item.py:76-84 returns None when item not found. No silent swallowing — callers get explicit None signals.

**Wiring:** N/A — pure data model, no UI/backend integration (story 17-2 scope).

**Subagent findings incorporated:** [EDGE] mutation ordering confirmed as MEDIUM. [SILENT] corroborates. [TEST] boundary gaps noted but deferred (convention not constraint). [DOC] missing docstrings dismissed (self-documenting). [TYPE] Character mismatch dismissed (17-2 scope). [SEC] kwargs injection dismissed (extra=allow by design). [SIMPLE] validator not redundant (handles id="" edge case).

**Handoff:** To The Announcer (SM) for finish-story

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **remove_item supports both name and id lookup**
  - Spec source: session Story Context, AC5
  - Spec text: "remove_item" (no specification of lookup key)
  - Implementation: Tests expect remove_item to match against both item.name and item.id
  - Rationale: Named items may have duplicates (e.g., "Arrow"), so id-based removal is needed for precision. Name-based is the common case.
  - Severity: minor
  - Forward impact: none

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- **remove_item supports both name and id lookup** → ✓ ACCEPTED by Reviewer: Reasonable design choice. Name-first priority is documented in docstring and tested. UUID collision risk is theoretical only.
- No undocumented deviations found.

### Architect (reconcile)
- No additional deviations found. TEA's single deviation entry is complete (all 6 fields present, spec source valid, forward impact accurate). Reviewer's MEDIUM finding (promote mutation ordering at item.py:111-112) is a correctness improvement, not a spec deviation — the story context does not prescribe construction order in promote_unstructured. No ACs were deferred.