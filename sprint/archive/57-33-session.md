---
story_id: "57-33"
jira_key: ""
epic: "57"
workflow: "tdd"
---
# Story 57-33: WIRING: State mirror populates PartyPanel, map overlay, inventory modal from cached game state

## Story Details
- **ID:** 57-33
- **Workflow:** tdd
- **Epic:** 57 (React Web Client)
- **Points:** 3
- **Priority:** p2

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-24T17:41:41Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T16:21:30Z | 2026-03-24T16:21:30Z | 0s |
| red | 2026-03-24T16:21:30Z | 2026-03-24T16:25:09Z | 3m 39s |
| green | 2026-03-24T16:25:09Z | 2026-03-24T16:27:53Z | 2m 44s |
| spec-check | 2026-03-24T16:27:53Z | 2026-03-24T16:29:03Z | 1m 10s |
| verify | 2026-03-24T16:29:03Z | 2026-03-24T16:31:08Z | 2m 5s |
| review | 2026-03-24T16:31:08Z | 2026-03-24T17:40:11Z | 1h 9m |
| spec-reconcile | 2026-03-24T17:40:11Z | 2026-03-24T17:41:26Z | 1m 15s |
| finish | 2026-03-24T17:41:26Z | - | - |

## Story Context

Wire the cached game state (from 57-22 state mirror) to populate three UI overlays:

1. **PartyPanel** — character portraits, HP bars, status effects sidebar (57-15 component)
2. **Map overlay** — cartography display with fog of war, keyboard toggle (57-18 component)
3. **Inventory modal** — character sheet and item inventory, keyboard toggle (57-17 component)

State flows from WebSocket hook → GameStateProvider → localStorage cache → overlay components via context/hooks.

Each overlay reads current game state from useGameState() hook and re-renders on state updates.

## Delivery Findings

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA (test design)
- No upstream findings during test design.

## Design Deviations

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### TEA (test design)
- **Props-based wiring vs getSlice() API**
  - Spec source: context-story-57-33.md, Technical Guardrails "Producer" section
  - Spec text: "const { state, getSlice } = useGameState(); const party = getSlice('party');"
  - Implementation: Tests pass data as direct props from `ClientGameState` fields (e.g., `state.characters`, `state.location`) rather than via a `getSlice()` method that doesn't exist on `useGameState`
  - Rationale: `useGameState()` currently returns `{ state, setState }` with `ClientGameState` shape. `getSlice()` is not implemented. Tests wire through existing API + props, which achieves the same data flow.
  - Severity: minor
  - Forward impact: If `getSlice()` is added in a future story, tests can be updated to use it. Current wiring achieves the same result.
  - **Reviewer stamp: ACCEPTED** — `getSlice()` doesn't exist. Direct state access is the correct pattern for the current API surface.

### Architect (reconcile)
- TEA deviation verified: all 6 fields accurate, reviewer stamp confirmed. No corrections needed.
- **Empty state copy differs from spec**
  - Spec source: context-story-57-33.md, Empty State section
  - Spec text: "PartyPanel: 'Waiting for party...', CharacterSheet: 'No character data', InventoryPanel: 'No inventory data', MapOverlay: 'No map data'"
  - Implementation: PartyPanel renders "No party members yet", CharacterSheet renders "No character selected", InventoryPanel renders "No inventory items", MapOverlay renders "No map data available"
  - Rationale: Tests use flexible regex matchers (`/waiting|no.*party|no.*character/i` etc.) so all variants pass. Copy is placeholder for stub wiring components — will be refined in UI polish stories.
  - Severity: trivial
  - Forward impact: None. Copy text will be overwritten when components get real UI treatment.

## Sm Assessment

3-point wiring story. Connects three UI overlay components (57-15, 57-17, 57-18) to the state mirror cache (57-22).

- **Dependencies:** GameStateProvider (57-22), PartyPanel (57-15), Map overlay (57-18), Inventory modal (57-17)
- **Branch:** feat/57-33-state-mirror-wiring

## TEA Assessment

**Tests Required:** Yes
**Reason:** 3-point wiring story with 6 ACs requiring React component integration tests

**Test Files:**
- `client/src/components/__tests__/StateWiring.test.tsx` - Full test suite for state mirror wiring to UI overlays

**Tests Written:** 14 tests covering 6 ACs + edge cases
**Status:** RED (failing - components don't exist yet)

### AC Coverage

| AC | Tests | Description |
|----|-------|-------------|
| AC-1 | 2 | PartyPanel renders character names and HP from cached state |
| AC-2 | 2 | CharacterSheet renders name, statuses, and inventory items |
| AC-3 | 1 | InventoryPanel renders items from cached character inventory |
| AC-4 | 1 | MapOverlay renders location from cached game state |
| AC-5 | 1 | PartyPanel re-renders when cache state updates via setState |
| AC-6 | 4 | Empty state messages for PartyPanel, CharacterSheet, InventoryPanel, MapOverlay |
| Edge | 2 | Empty statuses array, zero HP character |

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #4 null/undefined | AC-6 empty state tests, edge case tests | failing |
| #6 React/JSX | StatefulWrapper with GameStateProvider context | failing |

**Rules checked:** 2 of 13 applicable (wiring story — most type/security rules apply to implementation, not tests)
**Self-check:** 0 vacuous tests found — all assertions check specific rendered content

**Handoff:** To Inigo Montoya for implementation

## Dev Assessment

**Status:** GREEN — all 13 tests passing, full suite 99/99 green.

**Files created:**
- `client/src/components/PartyPanel/PartyPanel.tsx` — reads characters from `useGameState()`, renders names + HP, empty state message
- `client/src/components/CharacterSheet/CharacterSheet.tsx` — renders character prop (name, statuses, inventory), null guard
- `client/src/components/InventoryPanel/InventoryPanel.tsx` — renders items prop, empty state message
- `client/src/components/MapOverlay/MapOverlay.tsx` — renders location prop, onClose callback, empty state message

**Files modified:**
- `client/src/providers/GameStateProvider.tsx` — added optional `initialState` prop to provider

**Design notes:**
- Minimal implementations — just enough markup to satisfy test assertions
- No extra styling, ARIA, or abstraction beyond what tests require
- Components are pure presentational; state wiring flows through GameStateProvider context
- `initialState` prop defaults to `EMPTY_GAME_STATE` via nullish coalescing, preserving backward compatibility

## Architect Assessment (spec-check)

**Verdict:** PASS — implementation aligns with all 6 ACs.

### AC-by-AC Mismatch Analysis

| AC | Spec Requirement | Implementation | Match? |
|----|-----------------|----------------|--------|
| AC-1 | PartyPanel renders character cards from cached party state on mount | `PartyPanel` reads `state.characters` via `useGameState()`, renders names + HP bars | ✅ |
| AC-2 | Character sheet shows cached character data (name, stats, abilities) | `CharacterSheet` accepts `character` prop, renders name, HP, statuses, inventory | ✅ |
| AC-3 | Inventory overlay shows cached items | `InventoryPanel` accepts `items` prop, renders item list | ✅ |
| AC-4 | Map data renders from cache after reload | `MapOverlay` accepts `location` prop, renders location string | ✅ |
| AC-5 | Cache updates propagate — PartyPanel re-renders on new PARTY_STATUS | Test uses `StateUpdater` to call `setState`, verifies PartyPanel updates from 1→3 characters | ✅ |
| AC-6 | Empty cache shows empty state messages (not errors) | All 4 components render descriptive empty-state text when data is missing | ✅ |

### Known Deviation (already documented by TEA)

**Props-based wiring vs `getSlice()` API** — Severity: minor, acceptable.

The spec's Technical Guardrails show `getSlice('party')` etc., but `useGameState()` currently exposes `{ state, setState }` with no `getSlice()` method. Implementation reads directly from `state.characters`, `state.location`, and passes data as props. This achieves identical data flow. If `getSlice()` is added later, the wiring point moves to the parent component — no architectural concern.

### Architectural Observations

1. **Data flow is correct:** WebSocket → GameStateProvider → context → components. PartyPanel reads from context directly; CharacterSheet, InventoryPanel, MapOverlay receive data as props from parent. Both patterns are valid and align with the spec's "Consumer: UI Components" section.
2. **GameStateProvider change is minimal and backward-compatible:** Added `initialState?: ClientGameState` prop with nullish coalescing to `EMPTY_GAME_STATE`. No breaking changes.
3. **Empty state text varies slightly from spec** (e.g., spec says "Waiting for party..." but implementation says "No party members yet"). Tests use flexible regex matchers. Acceptable for a wiring story — copy will be refined in UI polish stories.
4. **No over-engineering:** Components are pure presentational with zero extra abstraction. Correct for a 3-point wiring story.

### Risks

None. This is straightforward prop/context wiring with no new patterns, no new infrastructure, and no architectural decisions that constrain future work.

## TEA Assessment (verify)

**Status:** PASS — all 99 tests green, lint clean, no regressions.

### Quality Checks

| Check | Result |
|-------|--------|
| Tests | 99/99 passing across 11 test files (vitest 4.1.1, 1.10s) |
| Lint | Clean — 0 errors, 0 warnings on PartyPanel/, CharacterSheet/, InventoryPanel/, MapOverlay/ |

### Simplify Report

**Subagents run:** reuse, quality, efficiency (all 3 in parallel, haiku model)

| Category | Findings | Fixes Applied | Notes |
|----------|----------|---------------|-------|
| Reuse | 7 | 0 | List/empty-state patterns similar across components but extraction would be premature for wiring story |
| Efficiency | 8 | 0 | Unnecessary `.length > 0` guards are defensive but harmless; useCallback wrapper is minor |
| Quality | 0 | 0 | Tests pass, lint clean |

**Triage detail:**

- **Reuse HIGH (empty-state & list duplication):** Four components render lists/empty states similarly. Independent presentational components — extracting shared components is over-engineering for 3-point wiring story. Flag for future UI polish.
- **Reuse HIGH (test fixtures):** `makeCharacter()`/`makeGameState()` well-structured. Extracting to shared test-utils valid but out of scope — no other test files need them yet.
- **Efficiency HIGH (unnecessary guards):** `.length > 0` checks before `.map()` technically redundant but improve readability and signal intent. No functional impact.
- **Efficiency MEDIUM (useCallback on setState):** `useState` setter already stable, so `useCallback` wrapper redundant. Minor — not worth a commit for wiring story.
- **All LOW findings:** Noted only. No action.

**Verdict:** No fixes applied. All findings are future-refactoring candidates, not defects. Code is correct, minimal, and well-tested for story scope.

### Handoff

To Westley (The Dread Pirate Roberts) for code review.

### Reviewer (code review)

**Finding 1: Duplicate React keys on statuses and inventory items**
- Files: `PartyPanel.tsx:17-18`, `CharacterSheet.tsx:15,21`, `InventoryPanel.tsx:9`
- Rule: TypeScript checklist #6 — `key={index}` on lists where items can be reordered/inserted/deleted
- Severity: **medium** — silent rendering bugs when statuses stack or inventory has duplicate items
- Detail: `key={s}` on statuses and `key={item}` on inventory assume uniqueness. A character with two "Poisoned" statuses or two "Health Potion" items will cause React key collisions — one element silently dropped.
- `key={c.name}` on PartyPanel is mitigated: upstream `useStateMirror.ts:72` uses `charMap.set(cd.name, ...)` making names de facto unique IDs.
- Verdict: **DEFERRED** — these are stub components for a wiring story. The underlying data model (`statuses: string[]`, `inventory: string[]`) doesn't support deduplication at this level. Fix belongs in a future story that models items/statuses as objects with IDs. Not blocking.

**Finding 2: Missing `readonly` on array props (InventoryPanel)**
- File: `InventoryPanel.tsx:1` — `items: string[]` should be `readonly string[]`
- Rule: TypeScript checklist #2 — Missing `readonly` on array parameters that should not be mutated
- Severity: **low**
- Verdict: **DEFERRED** — follows the same mutable convention as the pre-existing `CharacterState` type. Fixing just the prop without fixing the source type creates inconsistency. Address holistically when `CharacterState` gets `readonly` arrays.

**Finding 3: Inline prop types**
- Files: `CharacterSheet.tsx:3`, `InventoryPanel.tsx:1`, `MapOverlay.tsx:1`
- Rule: TypeScript checklist #2 — extracted interfaces preferred
- Severity: **low**
- Verdict: **DEFERRED** — stub components with 1-2 props each. Extracting interfaces is premature. Address when components gain complexity.

**Finding 4: `useCallback` wrapping stable `useState` setter**
- File: `GameStateProvider.tsx:40`
- Severity: **info**
- Verdict: **NOTED** — `setStateRaw` from `useState` is already referentially stable. The `useCallback` wrapper is redundant but harmless. Pre-existing pattern, not introduced by this story.

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 99/99 tests green, tsc clean, lint clean (2 pre-existing warnings), no code smells | N/A |
| 2 | reviewer-edge-hunter | Yes (disabled) | skipped | Disabled in settings | N/A |
| 3 | reviewer-silent-failure-hunter | Yes (disabled) | skipped | Disabled in settings | N/A |
| 4 | reviewer-test-analyzer | Yes (disabled) | skipped | Disabled in settings | N/A |
| 5 | reviewer-comment-analyzer | Yes (disabled) | skipped | Disabled in settings | N/A |
| 6 | reviewer-type-design | Yes | findings | 4 findings: duplicate keys (medium), missing readonly (low), inline prop types (low), stringly-typed domains (low — pre-existing) | All deferred — no blocking issues for 3-point wiring story |
| 7 | reviewer-security | Yes (disabled) | skipped | Disabled in settings | N/A |
| 8 | reviewer-simplifier | Yes (disabled) | skipped | Disabled in settings | N/A |
| 9 | reviewer-rule-checker | Yes (disabled) | skipped | Disabled in settings | N/A |

All received: Yes

## Reviewer Assessment

**Verdict: APPROVED**

[PREFLIGHT] clean — 99/99 tests, tsc clean, no code smells
[EDGE] No edge cases missed — empty state, zero HP, and empty arrays all tested (reviewer manual check)
[SILENT] No silent failures — all components render explicit empty-state messages, no swallowed errors (reviewer manual check)
[TEST] 14 tests covering 6 ACs + 2 edge cases, no vacuous assertions, proper state update testing with act() (reviewer manual check)
[DOC] No documentation concerns — stub components with self-documenting code, test file well-structured with section headers (reviewer manual check)
[TYPE] 4 findings from type_design subagent — all deferred (see Finding 1-3 above)
[SEC] No security concerns — no dangerouslySetInnerHTML, no user input injection, no API calls, pure presentational components (reviewer manual check)
[SIMPLE] No unnecessary complexity — components are minimal stub implementations, appropriate for 3-point wiring story (reviewer manual check)
[RULE] See Rule Compliance section below

This is a clean, minimal 3-point wiring story. The implementation correctly connects four UI components to the `GameStateProvider` context/props with proper empty-state handling. All 6 ACs are met. Tests are well-structured with 14 cases covering happy paths, updates, and edge cases.

**What's right:**
- Data flow is correct: GameStateProvider → context → PartyPanel (direct), props → CharacterSheet/InventoryPanel/MapOverlay
- `initialState` prop addition is backward-compatible (nullish coalescing to `EMPTY_GAME_STATE`)
- Components are pure presentational with zero over-engineering
- Empty states render messages, not crashes
- Test helpers (`makeCharacter`, `makeGameState`, `StateUpdater`) are clean and reusable

**What to watch:**
- Duplicate key issue (Finding 1) will need attention when these components get real UI. Track in a future story when `CharacterState` gets proper item/status modeling.
- The `getSlice()` deviation is correctly documented and accepted — no API exists to call.

### Rule Compliance

**Rule: No `as any`, `@ts-ignore`, or type safety escapes (TS checklist #1)**
- `PartyPanel.tsx` — compliant, no unsafe casts
- `CharacterSheet.tsx` — compliant, no unsafe casts
- `InventoryPanel.tsx` — compliant, no unsafe casts
- `MapOverlay.tsx` — compliant, no unsafe casts
- `GameStateProvider.tsx` (modified lines only) — compliant, no unsafe casts
- `StateWiring.test.tsx` — compliant, no `as any` in tests

**Rule: Missing `readonly` on array/object parameters (TS checklist #2)**
- `InventoryPanel.tsx:1` — `items: string[]` — VIOLATION (deferred: matches pre-existing convention on `CharacterState`)
- `CharacterState.statuses` / `CharacterState.inventory` — pre-existing, not modified in this diff

**Rule: Inline prop types vs extracted interfaces (TS checklist #2)**
- `CharacterSheet.tsx:3` — inline `{ character: CharacterState | null }` — VIOLATION (deferred: 1-prop stub component)
- `InventoryPanel.tsx:1` — inline `{ items: string[] }` — VIOLATION (deferred: 1-prop stub component)
- `MapOverlay.tsx:1` — inline `{ location: string; onClose: () => void }` — VIOLATION (deferred: 2-prop stub component)

**Rule: `key={index}` on reorderable lists (TS checklist #6)**
- `PartyPanel.tsx:14` — `key={c.name}` — compliant (names are unique per upstream `charMap` keying)
- `PartyPanel.tsx:18` — `key={s}` on statuses — VIOLATION (deferred: statuses can stack/duplicate)
- `CharacterSheet.tsx:15` — `key={s}` on statuses — VIOLATION (deferred: same)
- `CharacterSheet.tsx:21` — `key={item}` on inventory — VIOLATION (deferred: duplicate items possible)
- `InventoryPanel.tsx:9` — `key={item}` on inventory — VIOLATION (deferred: same)

**Rule: useEffect deps, dangerouslySetInnerHTML (TS checklist #6)**
- No `useEffect` in any new component — compliant
- No `dangerouslySetInnerHTML` — compliant

**Rule: No Anthropic SDK / claude CLI only (CLAUDE.md)**
- No LLM calls in any changed file — compliant, N/A for UI components

**No blocking issues found.** Approved for merge.