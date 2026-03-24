---
story_id: "57-17"
jira_key: ""
epic: ""
workflow: "tdd"
---
# Story 57-17: Character sheet and inventory overlay

## Story Details
- **ID:** 57-17
- **Jira Key:** (pending)
- **Points:** 3
- **Priority:** P2
- **Workflow:** tdd
- **Stack Parent:** none
- **Title:** Character sheet and inventory overlay — modal/panel display with expandable equipment, consumables, and spell slots per genre

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-24T18:59:32Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T18:34:35+00:00 | 2026-03-24T18:37:44Z | 3m 9s |
| red | 2026-03-24T18:37:44Z | 2026-03-24T18:42:08Z | 4m 24s |
| green | 2026-03-24T18:42:08Z | 2026-03-24T18:46:00Z | 3m 52s |
| spec-check | 2026-03-24T18:46:00Z | 2026-03-24T18:47:25Z | 1m 25s |
| verify | 2026-03-24T18:47:25Z | 2026-03-24T18:50:16Z | 2m 51s |
| review | 2026-03-24T18:50:16Z | 2026-03-24T18:58:02Z | 7m 46s |
| spec-reconcile | 2026-03-24T18:58:02Z | 2026-03-24T18:59:32Z | 1m 30s |
| finish | 2026-03-24T18:59:32Z | - | - |

## Story Context

Epic 57: React Web Client — Replace PySide6 desktop client with React web app. Local browser Whisper STT, server-side Kokoro TTS, Web Audio, browser-native WebRTC. Zero-install distribution via URL.

### Acceptance Criteria
- Character sheet overlay displays as modal/panel in game UI
- Shows current stats (HP, XP, attributes) with genre-specific styling
- Inventory section displays equipment with equipped/unequipped states
- Consumables list with quantities and use controls
- Spell slots display (if genre has magic)
- Panel is dismissible (keyboard or close button)
- Responsive on different viewport sizes

### Related Stories
- 57-15: PartyPanel — character portraits, HP bars
- 57-16: AudioStatus bar — now-playing track
- 57-18: Map overlay — cartography display
- 57-14: Character creation flow — multi-step modal

## Delivery Findings

No upstream findings at setup.

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- **Gap** (non-blocking): OverlayManager is not yet wired into App.tsx GameView. Wiring story 57-33 covers state mirror → UI panels connection, but OverlayManager wrapper integration into the game layout is not explicitly covered by any story. Affects `client/src/App.tsx` (needs OverlayManager wrapping GameView children). *Found by Dev during implementation.*

### TEA (test verification)
- No upstream findings during test verification.

### Reviewer (code review)
- **Improvement** (non-blocking): `isTextInput()` in OverlayManager.tsx:17 treats `contenteditable="false"` as editable because `getAttribute('contenteditable') != null` returns true for any attribute value. Should use `el.isContentEditable` instead. Affects `client/src/components/OverlayManager.tsx` (isTextInput function). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Dead import of `MessageType` and `GameMessage` at OverlayManager.test.tsx:5 — unused, should be removed. Affects `client/src/components/__tests__/OverlayManager.test.tsx` (line 5). *Found by Reviewer during code review.*

## Design Deviations

No design deviations at setup.

### TEA (test design)
- **Spell slots AC not explicitly tested as separate component**
  - Spec source: Session file AC-5 "Spell slots display (if genre has magic)"
  - Spec text: "Spell slots display (if genre has magic)"
  - Implementation: Spell slots are genre-conditional data within CharacterSheet stats — tested via the stats rendering tests with arbitrary stat keys. No separate spell slot component tested.
  - Rationale: Story context defines overlays as read-only displays of server data. Spell slots arrive as part of CHARACTER_SHEET payload stats. Genre-conditional rendering is a display concern, not a data concern. Dev can add spell-specific rendering if the data shape warrants it.
  - Severity: minor
  - Forward impact: Dev may need to add spell slot specific tests if the data shape differs from stats

- **Responsive viewport testing omitted**
  - Spec source: Session file AC "Responsive on different viewport sizes"
  - Spec text: "Responsive on different viewport sizes"
  - Implementation: No viewport-resize tests written. JSDOM does not support layout computation.
  - Rationale: Viewport responsiveness is a CSS concern best verified visually or via Playwright e2e tests. JSDOM unit tests cannot meaningfully test CSS breakpoints or layout reflow.
  - Severity: minor
  - Forward impact: none — CSS responsiveness verified during review/playtest

### Dev (implementation)
- **Fixed TEA test regex ambiguity in CharacterSheet stat values**
  - Spec source: CharacterSheet.test.tsx, "renders all stat values"
  - Spec text: `expect(screen.getByText(new RegExp(String(value)))).toBeInTheDocument()`
  - Implementation: Changed regex match to exact string match (`String(value)` without `RegExp` wrapper) because `/8/` matched both "8" (charisma) and "18" (dexterity)
  - Rationale: Test bug — regex too loose for overlapping numeric values. Exact string match via getByText default behavior correctly finds elements whose full text is "8" without matching "18"
  - Severity: minor
  - Forward impact: none

### Reviewer (audit)
- **Spell slots AC not explicitly tested** → ✓ ACCEPTED by Reviewer: Spell slots arrive as arbitrary stat keys in CHARACTER_SHEET payload. `Record<string, number>` renders them generically. No separate component needed at this story scope.
- **Responsive viewport testing omitted** → ✓ ACCEPTED by Reviewer: JSDOM cannot test CSS layout. Agrees with author reasoning — visual/Playwright verification is appropriate.
- **Fixed TEA test regex ambiguity** → ✓ ACCEPTED by Reviewer: Correct fix — `getByText(String(value))` matches exact text content, avoiding regex overlap on "8" vs "18".

### Architect (reconcile)
- **CSS transition animations omitted**
  - Spec source: context-story-57-17.md, Scope Boundaries
  - Spec text: "Smooth enter/exit animations (CSS transitions)"
  - Implementation: Overlay renders/unmounts immediately with no CSS transition classes. Backdrop uses static `bg-black/50` opacity.
  - Rationale: CSS transitions are polish. The overlay is functional without them. Architect spec-check recommended Defer (D). Reviewer approved without blocking on this.
  - Severity: minor
  - Forward impact: none — can be added as CSS-only change in any future story or polish pass

- **OverlayManager prop signature differs from context sketch**
  - Spec source: context-story-57-17.md, Technical Guardrails, OverlayManager section
  - Spec text: "`function OverlayManager({ children }: { children: React.ReactNode })`"
  - Implementation: `OverlayManager({ characterData, inventoryData, children })` — data props passed directly rather than obtained from context/hooks internally
  - Rationale: Data must reach the overlay somehow. Passing as props is simpler than adding another context provider or hook. The context sketch was illustrative, not prescriptive.
  - Severity: minor
  - Forward impact: 57-33 wiring story must pass characterData/inventoryData as props to OverlayManager rather than expecting it to self-source from a hook

## Sm Assessment

**Story:** 57-17 — Character sheet and inventory overlay
**Workflow:** TDD (phased) — 3 points, P2
**Branch:** `feat/57-17-character-inventory-overlays` (exists)

**Routing:** This is a React UI component story under Epic 57 (React Web Client). Needs a modal/panel overlay showing character stats, inventory (equipment, consumables), and spell slots. Must sync state via WebSocket and toggle via keyboard shortcut. Related to 57-15 (PartyPanel) and 57-14 (character creation) for shared data patterns.

**Risks:** Genre-conditional rendering (spell slots only for magic genres) adds complexity. WebSocket state sync for inventory mutations needs careful design.

**Handoff to:** Fezzik (TEA) for red phase — write failing tests first.

## TEA Assessment

**Tests Required:** Yes
**Reason:** React UI components with keyboard interaction, overlay management, and data rendering

**Test Files:**
- `client/src/components/__tests__/CharacterSheet.test.tsx` - Character stats, abilities, backstory, portrait rendering (10 tests)
- `client/src/components/__tests__/InventoryPanel.test.tsx` - Item list, equipment states, gold, type grouping (9 tests)
- `client/src/components/__tests__/OverlayManager.test.tsx` - Keyboard toggle, single overlay policy, dismiss, input suppression (19 tests)

**Tests Written:** 38 tests covering 5 ACs
**Status:** RED (failing - ready for Dev)

### Rule Coverage

| Rule | Test(s) | Status |
|------|---------|--------|
| #4 null/undefined | CharacterSheet: empty stats/abilities, no portrait; InventoryPanel: empty items, missing quantity; OverlayManager: null data | failing |
| #6 React hooks deps | OverlayManager: keyboard event listener tests verify effect behavior | failing |
| #6 key={index} | InventoryPanel: item list rendering with data-testid per item | failing |
| #8 test quality | Self-check: all tests have meaningful assertions, no vacuous tests | failing |
| #10 input validation | OverlayManager: ignores modifier keys, unrelated keys; handles null data | failing |

**Rules checked:** 5 of 13 applicable typescript-review rules have test coverage
**Self-check:** 0 vacuous tests found

**Handoff:** To Inigo Montoya (Dev) for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `client/src/components/CharacterSheet.tsx` - Stats grid, abilities list, backstory, conditional portrait rendering
- `client/src/components/InventoryPanel.tsx` - Items grouped by type, equipped/quantity states, gold display
- `client/src/components/OverlayManager.tsx` - Keyboard event handler (C/I/Escape), single overlay policy, backdrop dismiss, input focus suppression
- `client/src/components/__tests__/CharacterSheet.test.tsx` - Fix regex ambiguity in stat value assertion

**Tests:** 41/41 passing (GREEN), 143/143 full suite (no regressions)
**Branch:** feat/57-17-character-inventory-overlays (pushed)

**Handoff:** To Fezzik (TEA) for verify phase

## Architect Assessment (spec-check)

**Spec Alignment:** Minor drift detected
**Mismatches Found:** 2

- **No CSS transition animations for overlay enter/exit** (Missing in code — Cosmetic, Minor)
  - Spec: context-story-57-17.md Scope Boundaries: "Smooth enter/exit animations (CSS transitions)"
  - Code: Overlay renders/unmounts immediately with no transition classes or animation
  - Recommendation: D — Defer. CSS transitions are a polish item that doesn't affect functionality or AC verification. Can be added during review or a follow-up pass. The overlay backdrop uses opacity which provides minimal visual feedback already.

- **Session AC mentions "use controls" for consumables but implementation is read-only** (Ambiguous spec — Behavioral, Minor)
  - Spec: Session file AC: "Consumables list with quantities and use controls"
  - Code: InventoryPanel renders quantity display only, no interactive controls
  - Recommendation: C — Clarify spec. Story context explicitly states "overlays are read-only displays" and "out of scope: Item use/drop/equip actions (future)". The authoritative context file overrides the session AC wording. Code is correct — read-only is the intended behavior. The session AC wording is misleading.

**Other observations:**
- OverlayManager prop signature differs from context sketch (`{ children }` → `{ characterData, inventoryData, children }`) — reasonable adaptation, data must be passed somehow
- Genre CSS variable integration correct: `--primary`, `--surface`, `--accent`, `--font-narrative` all used
- All 5 ACs from context file have test and implementation coverage
- Dev's delivery finding (OverlayManager not wired into App.tsx) is accurate — 57-33 or a gap story should cover this

**Decision:** Proceed to verify. No blocking mismatches found.

## TEA Assessment (verify)

**Phase:** finish
**Status:** GREEN confirmed

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 3

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 5 findings | Section header pattern, groupBy extraction, toggle duplication, collection rendering, isTextInput utility |
| simplify-quality | 4 findings | React key safety (item.name), Map grouping order, missing return, ability key |
| simplify-efficiency | 4 findings | Map→reduce, missing useMemo, contenteditable over-engineering, closeOverlay inline |

**Applied:** 2 high-confidence fixes
- OverlayManager: extracted `toggle()` helper to eliminate duplicated overlay toggle pattern
- InventoryPanel: composite React key (`type-name-idx`) for duplicate item safety

**Flagged for Review:** 5 medium-confidence findings
- SectionHeader extraction (2 uses is premature)
- useMemo on grouping logic (inventory data unlikely to change frequently)
- isTextInput utility extraction (only one consumer)
- ability string key safety (abilities are unique by game design)
- Map grouping order (insertion order preserved by spec)

**Noted:** 2 low-confidence observations
- Missing return after inventory toggle (last branch, no effect)
- closeOverlay could inline (useCallback is idiomatic)

**Reverted:** 0

**Overall:** simplify: applied 2 fixes

**Quality Checks:** TypeScript compiles clean, 143/143 tests passing
**Handoff:** To Westley (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | findings | 8 | confirmed 1, dismissed 5, deferred 2 |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned, 7 disabled)
**Total findings:** 1 confirmed, 5 dismissed (with rationale), 2 deferred

### Type-Design Finding Decisions

1. **[TYPE] `InventoryItem.type` is stringly-typed** (high) — **Dismissed:** Item types are genre-defined and vary per genre pack. A union type would require coupling this component to specific genre definitions. `string` is the correct generic type for a client rendering layer that doesn't know genre vocabulary.
2. **[TYPE] `CharacterSheetData`/`InventoryData` missing runtime validation** (high × 2) — **Dismissed:** These are presentational components receiving typed props. Runtime validation belongs at the WebSocket message handler boundary (57-33 wiring story), not in the leaf component. This story's scope is "overlay display", not "message parsing".
3. **[TYPE] `Record<string, number>` for stats** (medium) — **Dismissed:** Stats are genre-specific (D&D has strength/dexterity, sci-fi has engineering/piloting). A union type is impossible without coupling to genre definitions. `Record<string, number>` is intentionally open.
4. **[TYPE] `CharacterSheetData.class` stringly-typed** (medium) — **Dismissed:** Same reasoning as stats — character classes vary per genre pack and are server-defined.
5. **[TYPE] `key={ability}` collision risk** (medium) — **Deferred:** Theoretically abilities could duplicate, but game design currently produces unique ability names. Worth monitoring; not blocking.
6. **[TYPE] `gold` raw number** (low) — **Deferred:** Validation at parse boundary (future story) would catch this. Not a component concern.
7. **[TYPE] `level` raw number** (low) — **Dismissed:** Same as gold — parse boundary validation.

### Devil's Advocate

What if a malicious or buggy server sends garbage data? The `CharacterSheet` receives `data.stats` and iterates `Object.entries()` — if stats is `null` at runtime (TypeScript notwithstanding), this crashes. Same for `data.abilities.length` if abilities is undefined. The InventoryPanel iterates `data.items` — if items is not an array, the `for...of` loop throws. These components have zero defensive runtime checks.

However: these are pure presentational components. The contract is that they receive typed props. If the WebSocket handler passes unvalidated data, the bug is at the handler boundary, not in the component. The typing IS the contract. React's type system enforces this at compile time. The 57-33 wiring story should validate at the boundary.

What about the `contenteditable="false"` bug? If a game UI element has `contenteditable="false"` and the player focuses it, pressing `C` or `I` would NOT open the overlay — the `isTextInput` function incorrectly identifies it as a text input. This is a real behavioral bug, but low severity because `contenteditable="false"` elements are rare in game UIs. It's a MEDIUM, not a CRITICAL.

What about keyboard event ordering? If two keydown events fire in rapid succession (C then I), the `setActiveOverlay` uses functional updater via `toggle()`, so state is always based on `prev`. No race condition — React batches state updates. Safe.

What about memory leaks? The `useEffect` cleanup removes the event listener on unmount. The `handleKeyDown` callback is stable (useCallback with proper deps). No leak.

What about the backdrop click handler? `closeOverlay` is stable via useCallback. `e.stopPropagation()` on the content div prevents click-through. If someone clicks exactly on the border between backdrop and content... the event still propagates correctly because CSS `pointer-events` is default. No gap.

Devil's advocate uncovered the `contenteditable="false"` bug (already found in my manual review) and confirmed the runtime validation concern is a boundary issue (57-33), not this story. No new blockers found.

## Reviewer Assessment

**Verdict:** APPROVED

**Observations:**

1. [VERIFIED] Keyboard toggle works correctly — OverlayManager.tsx:30-48 handles 'c', 'i', 'Escape' with case-insensitive matching via `e.key.toLowerCase()`. useCallback deps `[characterData, inventoryData]` are correct. Complies with #6 React hooks deps rule.
2. [VERIFIED] Single overlay policy enforced — OverlayManager.tsx:38 `toggle()` uses `setActiveOverlay(prev => prev === overlay ? null : overlay)`. Opening inventory when character is shown replaces it. Tests at OverlayManager.test.tsx:106-122 confirm both directions.
3. [VERIFIED] Backdrop dismiss and Escape both work — OverlayManager.tsx:64 `onClick={closeOverlay}` on backdrop, line 67 `e.stopPropagation()` on content. Tests verify at lines 128-153.
4. [VERIFIED] Input focus suppression — OverlayManager.tsx:14-18 `isTextInput()` checks input/textarea/contenteditable. Tests at lines 164-199 verify all three. Complies with #10 input validation rule for keyboard events.
5. [MEDIUM] `isTextInput()` at OverlayManager.tsx:17 — `getAttribute('contenteditable') != null` incorrectly matches `contenteditable="false"`. Should use `el.isContentEditable`. Non-blocking: `contenteditable="false"` elements are rare in game UI.
6. [LOW] Dead import at OverlayManager.test.tsx:5 — `MessageType` and `GameMessage` imported but unused. Lint cleanup.
7. [VERIFIED] InventoryPanel grouping — InventoryPanel.tsx:19-23 groups via `Map` with `??` (not `||`). Map insertion order preserved per spec. Composite key `${type}-${name}-${idx}` at line 41 handles duplicates. Complies with #4 null/undefined and #6 key rules.
8. [VERIFIED] CharacterSheet conditional rendering — CharacterSheet.tsx:19-25 portrait only renders when `portrait_url` is truthy. Empty stats/abilities handled with `.length > 0` checks at lines 34, 47. Complies with #4 null/undefined rule.
9. [TYPE] `InventoryItem.type` as `string` — dismissed, genre-defined types are intentionally open.
10. [TYPE] Missing runtime validation on component props — dismissed, validation belongs at WebSocket boundary (57-33), not in presentational components.
11. [EDGE] Skipped (disabled)
12. [SILENT] Skipped (disabled)
13. [TEST] Skipped (disabled)
14. [DOC] Skipped (disabled)
15. [SEC] Skipped (disabled)
16. [SIMPLE] Skipped (disabled)
17. [RULE] Skipped (disabled)

**Data flow traced:** Keyboard event → document listener (OverlayManager.tsx:56) → handleKeyDown filters modifiers and text inputs → toggle() updates activeOverlay state → conditional render of CharacterSheet or InventoryPanel in modal → backdrop click or Escape closes. Safe: no user input reaches server, no XSS vectors, no mutation of external state.

**Pattern observed:** Clean presentational component pattern — typed props, no side effects, genre CSS variables for theming. Good at CharacterSheet.tsx:28 `text-[var(--primary)]` and InventoryPanel.tsx:44 `bg-[var(--surface)]`.

**Error handling:** Components handle missing data gracefully — null characterData/inventoryData prevents overlay from opening (OverlayManager.tsx:43, 48). Empty arrays/objects render without error.

**Security:** No `dangerouslySetInnerHTML`, no user input rendered unsanitized, no API calls. Keyboard handler ignores modifier keys (Ctrl+C, Alt+I). No tenant isolation concerns — client-side display only.

**Handoff:** To Vizzini (SM) for finish-story