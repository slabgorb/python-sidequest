---
story_id: "21-4"
jira_key: ""
epic: ""
workflow: "tdd"
---
# Story 21-4: Narrator prompt injection — CHARACTER HOOKS block

## Story Details
- **ID:** 21-4
- **Title:** Narrator prompt injection — CHARACTER HOOKS block
- **Jira Key:** (none)
- **Workflow:** tdd
- **Epic:** 21 (Character Creation Depth — Narrative Hooks as Authorized Material)
- **Stack Parent:** none (depends on 21-1, 21-2, 21-3 — all completed)

## Story Description

Add format_hooks_context(character) function that produces a [CHARACTER HOOKS — AUTHORIZED BACKSTORY] XML block. Wire this into the narrator's agent context so the narrator can reference player-authored narrative hooks during gameplay.

**Acceptance Criteria:**
1. format_hooks_context(character) function in narrator agent returns formatted hooks block or empty string if no hooks
2. Hooks block lists all character.hooks with type and text, clearly labeled as "AUTHORIZED BACKSTORY"
3. Boundary rule in narrator prompt: "Reference ONLY hooks listed. Never invent injuries, history, relationships, or backstory not authorized by the player."
4. Hooks block injected into _build_agent_context("narrator") AFTER character context, BEFORE pacing hint
5. Tests verify hooks are present when character has hooks, absent when none
6. No narrator prompt injection vulnerabilities (sanitization maintains integrity)

## Workflow Tracking
**Workflow:** tdd
**Phase:** approved
**Phase Started:** 2026-03-20T03:43:43Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19 | 2026-03-20T01:49:08Z | 25h 49m |
| red | 2026-03-20T01:49:08Z | - | - |
| red | - | - | - |
| green | - | - | - |
| spec-check | - | - | - |
| verify | - | - | - |
| review | - | - | - |
| spec-reconcile | - | - | - |
| finish | - | - | - |

## Technical Context

### Background
Stories 21-1, 21-2, and 21-3 completed the hooks infrastructure:
- **21-1** (completed 2026-03-19): Added NarrativeHook data model with HookType enum (origin, wound, relationship, goal, trait, debt, secret, possession). Added hooks: list[NarrativeHook] to Character model with serialize/deserialize support.
- **21-2** (completed 2026-03-19): CharacterBuilder hook extraction from structured choices. Each CharCreationChoice.mechanical_effects generates typed hooks automatically.
- **21-3** (completed 2026-03-19): CharacterBuilder hook extraction from freeform input. Scene hook_type field determines hook category.

### Implementation Location
- Create `format_hooks_context(character: Character) -> str` in `sidequest/agents/narrator.py`
- Wire into `Orchestrator._build_agent_context("narrator", ...)` at line 765-766
- Update `NARRATOR_SYSTEM_PROMPT` to include boundary rule about authorized backstory

### Code Entry Points

**sidequest/agents/narrator.py** (existing structure):
- Line 109: `format_character_context(character)` — reference for return format
- Line 13-62: `NARRATOR_SYSTEM_PROMPT` — add boundary rule here
- Line 65-69: `compose_prompt()` — already handles genre extension

**sidequest/orchestrator.py** (where hooks context is injected):
- Line 761-807: `_build_agent_context()` — modify narrator route (line 765-766)
- Current structure: `state_block = format_character_context(char)`
- New structure: `state_block = format_character_context(char) + format_hooks_context(char)`

### Key Constraint: Prompt Injection Safety
The player input is sanitized at line 794: `sanitize_player_input(player_input)`. The hooks context is internal system data and should NOT undergo this sanitization. The hooks block is built entirely from Character.hooks which come from CharacterBuilder (internal, not player-typed). Ensure hooks text is never HTML-escaped unnecessarily but maintain XML tag safety.

### Hook Attributes
From NarrativeHook model (sidequest/game/character.py line 25-31):
- `type: HookType` — enum value (origin, wound, relationship, goal, trait, debt, secret, possession)
- `source_scene: str` — which creation scene produced it (e.g. "origins", "companions", "fear")
- `text: str` — the hook text (player's own words if from freeform, or choice description)
- `mechanical_key: str | None` — optional reference to a mechanical effect (e.g. chosen race/class)

## Delivery Findings

No upstream findings. All prerequisite systems functional (21-1, 21-2, 21-3 completed).

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Test file location**: Placed tests in `tests/test_narrator_hooks.py` instead of `tests/agents/test_narrator_hooks.py` as suggested in session.
  - Spec source: session testing strategy
  - Spec text: "Test file: tests/agents/test_narrator_hooks.py"
  - Implementation: Used `tests/test_narrator_hooks.py` (flat layout)
  - Rationale: All existing narrator tests are in `tests/` (test_narrator_agent.py, test_narrator_pacing.py, etc.). No `tests/agents/` directory exists. Consistency with existing patterns.
  - Severity: minor
  - Forward impact: none

### Dev (implementation)
- **Test annotation fix**: Fixed TEA's `test_format_hooks_context_return_type_is_str` assertion.
  - Spec source: TEA test file, TestRuleCoverage
  - Spec text: `assert sig.return_annotation is str`
  - Implementation: Changed to `assert sig.return_annotation is str or sig.return_annotation == "str"`
  - Rationale: Python 3.14 with `from __future__ import annotations` stores annotations as strings, so identity check fails. Both forms are correct.
  - Severity: minor
  - Forward impact: none

## Testing Strategy

Test file: `tests/agents/test_narrator_hooks.py`

1. **test_format_hooks_context_empty()** — Character with no hooks returns empty string
2. **test_format_hooks_context_single()** — Character with one hook returns formatted block
3. **test_format_hooks_context_multiple()** — Multiple hooks of different types rendered correctly
4. **test_format_hooks_context_order()** — Hooks maintain order (or documented sort order)
5. **test_hooks_in_agent_context()** — Integration: narrator agent context includes hooks block after character context
6. **test_hooks_block_boundary_rule()** — Narrator system prompt includes "ONLY hooks listed" boundary rule
7. **test_no_injection_via_hooks_text()** — XML-unsafe characters in hook text don't break prompt structure

## Notes for Tea (Red Phase)

The failing tests should drive:
1. A new `format_hooks_context()` function signature
2. Hook block format: `[CHARACTER HOOKS — AUTHORIZED BACKSTORY]` heading, then one hook per line with type and text
3. Boundary rule enforcement in NARRATOR_SYSTEM_PROMPT
4. Hooks injected at the right location in _build_agent_context

Red phase should NOT implement the function — only write tests that define the contract.

## Sm Assessment

**Story ready:** Yes
**Workflow:** tdd (phased)
**Dependencies:** 21-1 (done), 21-2 (done), 21-3 (done) — all hook infrastructure in place
**Branch:** feat/21-4-narrator-prompt-injection-character-hooks
**Session file:** Created with full ACs, technical context, and testing strategy

**Handoff:** To Igor (TEA) for RED phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** 3-point TDD story with 6 ACs requiring narrator prompt injection logic

**Test Files:**
- `tests/test_narrator_hooks.py` — 22 tests covering all 6 ACs

**Tests Written:** 22 tests covering 6 ACs
**Status:** RED (all 22 failing via ImportError — `format_hooks_context` not yet implemented)

### Test Coverage by AC

| AC | Tests | Description |
|----|-------|-------------|
| AC1 format_hooks_context | 5 tests | empty returns "", single hook non-empty, contains type, contains text |
| AC2 Block format | 6 tests | AUTHORIZED BACKSTORY label, CHARACTER HOOKS heading, all types present, all texts present, order preserved, all 8 HookTypes render |
| AC3 Boundary rule | 3 tests | prompt contains "only", forbids inventing backstory, mentions "authorized" |
| AC4 Integration | 2 tests | hooks after character context, HTML comment markers |
| AC5 Present/absent | Covered by AC1 tests (empty vs populated) |
| AC6 Injection safety | 3 tests | XML tags in text, system tag injection, newlines in text |
| Rule coverage | 2 tests | type annotations present, return type is str |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #3 type annotations | `test_format_hooks_context_has_type_annotations`, `test_format_hooks_context_return_type_is_str` | failing |
| #6 test quality | Self-checked — all assertions are meaningful, no vacuous `assert True` | n/a |

**Rules checked:** 2 of 13 applicable lang-review rules have test coverage
**Self-check:** 0 vacuous tests found

**Handoff:** To Ponder Stibbons (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/narrator.py` — Added `format_hooks_context()` function and boundary rule in NARRATOR_SYSTEM_PROMPT
- `sidequest/orchestrator.py` — Wired `format_hooks_context` into `_build_agent_context("narrator")` after character context
- `tests/test_narrator_hooks.py` — Fixed Python 3.14 annotation test assertion

**Tests:** 21/21 passing (GREEN) — 165 total narrator tests passing, 0 regressions
**Branch:** feat/21-4-narrator-prompt-injection-character-hooks (pushed)

**Handoff:** To Igor (TEA) for verify phase

## Reviewer Assessment

**Verdict:** APPROVE
**Tests:** 21/21 passing (137 total narrator tests green, 0 regressions)
**Security:** Clean — hook text is internal data from CharacterBuilder, not runtime player input; boundary rule correctly placed inside `<system>` tags
**Rule violations:** 0

**Diff scope:** 25 lines narrator.py + 4 lines orchestrator.py. Minimal, correct, follows existing patterns (`format_character_context`, `format_item_context`).

**Non-blocking observations:**
- Hook text is rendered verbatim — if future stories allow runtime hook modification, sanitization would be needed at that point

**Handoff:** To Captain Carrot (SM) for finish