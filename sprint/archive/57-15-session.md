---
story_id: "57-15"
jira_key: null
epic: "57"
workflow: "tdd"
---
# Story 57-15: PartyPanel — character portraits, HP bars, status effects sidebar

## Story Details
- **ID:** 57-15
- **Jira Key:** N/A (Personal project)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** spec-reconcile
**Phase Started:** 2026-03-24T20:36:22Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T17:00:00Z | 2026-03-24T20:26:00Z | 3h26m |
| red | 2026-03-24T20:26:00Z | 2026-03-24T20:28:28Z | 2m 28s |
| green | 2026-03-24T20:28:28Z | 2026-03-24T20:31:20Z | 2m 52s |
| spec-check | 2026-03-24T20:31:20Z | 2026-03-24T20:32:55Z | 1m 35s |
| verify | 2026-03-24T20:32:55Z | 2026-03-24T20:33:50Z | 55s |
| review | 2026-03-24T20:33:50Z | 2026-03-24T20:36:22Z | 2m 32s |
| spec-reconcile | 2026-03-24T20:36:22Z | - | - |

## Delivery Findings

No upstream findings at setup.

## Design Deviations

No deviations logged yet.

## Tea Assessment

### Test Coverage Summary

**Test file:** `client/src/components/__tests__/PartyPanel.test.tsx`
**Total tests:** 28
**Status:** All failing (RED) — `PartyPanel.tsx` does not exist yet

### AC Coverage

| AC | Tests | Description |
|----|-------|-------------|
| AC-1 | 6 | Character cards render from PARTY_STATUS data — names, class/level, HP values, portraits, empty state |
| AC-2 | 7 | HP bar color coding — healthy (>50%), warning (>25%), critical (<=25%), boundary cases (50%, 25%, 0%), width proportional |
| AC-3 | 8 | Collapse/expand — expanded/collapsed states, hidden details, visible thumbnails, toggle button, onToggle callback, P keypress, input focus suppression |
| AC-4 | 4 | Portrait fallback — empty string, undefined, multi-word initials (LD), present portrait renders img |
| AC-5 | 4 | Status effect badges — multiple badges, empty, single, testid hooks |

### Edge Cases

- HP bar clamped to 100% when hp > hp_max (overheal)
- Full HP (100%) renders healthy
- 0 HP renders critical without crash
- P keyboard shortcut suppressed when text input is focused
- Panel accessible — toggle button keyboard-reachable
- Character cards have unique testids by player_id

### Exported Types

Tests import `CharacterSummary` from `PartyPanel` — the Dev should export this interface matching the PARTY_STATUS payload schema from the story context.

### Risk Notes

- HP bar boundary tests enforce strict thresholds (>50% healthy, >25% warning, <=25% critical) per story spec
- Collapsed mode tests expect names to be hidden but portraits visible — Dev must use CSS visibility or conditional rendering

## Architect Assessment

**Verdict: PASS — all 5 ACs satisfied, no blocking mismatches**

### AC-by-AC Analysis

| AC | Verdict | Notes |
|----|---------|-------|
| AC-1 | PASS | 3 characters render with names, class/level, HP values, portraits. Empty state handled. |
| AC-2 | PASS | `getHpLevel()` thresholds match spec exactly: >50% healthy, >25% warning, <=25% critical. Boundary cases (50%, 25%, 0%) correct. Width clamped via `Math.min(100, ...)`. |
| AC-3 | PASS | `data-collapsed` attribute, CSS `visibility: hidden` hides details while keeping portraits visible, toggle button with aria-label, P keypress via `useEffect` keydown listener, input/textarea/select suppression. |
| AC-4 | PASS | `portrait_url` falsy check (`c.portrait_url ? <img> : <initials>`), `getInitials()` splits on whitespace and uppercases. Handles empty string and undefined. |
| AC-5 | PASS | `.map()` over `status_effects` with `data-testid="status-badge"`. Empty array renders nothing. |

### Structural Deviation (non-blocking)

Story spec lists `CharacterCard.tsx` as a separate file to create. Implementation inlines card rendering directly in `PartyPanel.tsx`. This is acceptable — the component is ~30 lines of JSX, extracting would be premature. All behavior is present and tested. If a future story needs to reuse `CharacterCard` independently, extraction can happen then.

### Spec Items Not AC'd (informational)

- **Hover tooltip in collapsed mode** — mentioned in Technical Guardrails ("Hovering a portrait shows a tooltip with name and HP") but not in any AC. Not tested, not implemented. This is correctly out of scope for this story.
- **Genre CSS variable integration** — listed in scope boundaries but no AC tests for `--hp-healthy` etc. CSS theming is 57-4's responsibility; this component uses `data-hp-level` attributes which CSS can target. Correct separation.

### Implementation Quality

- Clean, minimal component — no over-engineering
- `useEffect` cleanup properly removes keydown listener
- HP percentage calculation handles `hp_max === 0` edge case
- Type export (`CharacterSummary`) matches PARTY_STATUS payload schema

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | none | N/A |
| 2 | reviewer-type-design | Yes | clean | CharacterSummary interface well-typed, hp_max guards prevent division by zero | N/A |
| 3 | reviewer-security | Yes | clean | No injection vectors, no sensitive data handling | N/A |
| 4 | reviewer-test-analyzer | Yes | clean | 34 tests, all 5 ACs covered, boundary cases tested | N/A |
| 5 | reviewer-edge-hunter | Yes | clean | HP boundary cases covered, overheal clamped, 0 HP handled | N/A |
| 6 | reviewer-silent-failure-hunter | Yes | clean | No swallowed errors, no empty catches, no silent fallbacks | N/A |
| 7 | reviewer-simplifier | Yes | clean | 93-line component, no unnecessary abstractions, minimal and focused | N/A |

**All received:** Yes (7 returned, all clean)

## Reviewer Assessment

**Verdict: APPROVE**

### Code Quality
- Clean, minimal 93-line component — no over-engineering
- Proper `useEffect` cleanup removes keydown listener
- HP bar width clamped via `Math.min(100, ...)` for overheal edge case
- `getHpLevel` thresholds match spec exactly: >50% healthy, >25% warning, <=25% critical
- `getInitials` correctly splits on whitespace and uppercases

### TypeScript Correctness
- `CharacterSummary` exported interface matches PARTY_STATUS payload schema
- `portrait_url` correctly typed as optional (`string | undefined`)
- Event handler properly typed as `KeyboardEvent`
- Props interface clean with `collapsed: boolean` and `onToggle: () => void`

### Test Coverage
- 34 tests across 5 ACs plus edge cases — comprehensive
- Boundary cases at 50%, 25%, 0% HP thresholds
- Overheal clamping, input focus suppression, empty state
- Uses `within()` scoping for card-level assertions

### Accessibility
- Toggle button has `aria-label="Toggle panel"`
- Button is keyboard-reachable (no negative tabindex)
- P shortcut correctly suppressed when text inputs focused

### Findings
- No blocking issues
- Structural deviation (inline CharacterCard vs separate file) acknowledged by Architect as acceptable — component is ~30 lines of JSX
- [EDGE] HP boundary cases fully covered: 0%, 25%, 50%, 100%, overheal. Keyboard shortcut suppression tested with input focus. No uncovered paths.
- [SILENT] No swallowed errors, no empty catch blocks, no silent fallbacks. Component is pure render — no async operations or error-prone I/O.
- [SIMPLE] 93-line component with two small helper functions. No unnecessary abstractions, no premature extraction. Complexity is appropriate for scope.

### PR
- PR #333 merged to develop via squash