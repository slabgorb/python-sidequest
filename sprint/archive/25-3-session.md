---
story_id: "25-3"
jira_key: null
epic: "25"
workflow: "tdd"
---
# Story 25-3: Wire combat narrative formatters into narrative panel

## Story Details
- **ID:** 25-3
- **Jira Key:** null
- **Epic:** 25 (TUI as Primary Local Play Experience)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-20T09:50:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-20 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

No upstream findings yet.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

No deviations yet.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/ui/narrative.py` - Added `CombatMessage` widget (Static subclass with combat-message CSS class)
- `sidequest/ui/app.py` - Imported combat_narrative formatters, added `append_combat_event` method
- `sidequest/ui/styles.css` - Added `.combat-message` CSS styles

**Tests:** 23/23 passing (GREEN)
**Branch:** feat/25-3-combat-narrative-formatters-tui (pushed)

**Handoff:** To review phase

## TEA Assessment

**Tests Required:** Yes
**Reason:** Wiring story — must verify formatters are imported, used, and render correctly in TUI

**Test Files:**
- `tests/test_combat_narrative_wiring.py` - 23 tests verifying combat formatter wiring into narrative panel

**Tests Written:** 23 tests covering 7 ACs
**Status:** RED (failing - ready for Dev)

| AC | Tests | What's Tested |
|----|-------|---------------|
| AC1 | 2 | `combat_narrative` imported in `app.py`, formatters reachable |
| AC2 | 3 | `append_combat_event` method exists, mounts widget, uses formatter |
| AC3 | 4 | `CombatMessage` widget importable, Static subclass, CSS class, mounted by method |
| AC4 | 4 | Rich markup preserved: red (hit), yellow (crit), dim (miss), cyan (dodge) |
| AC5 | 3 | Healing green markup, multiple events accumulate, auto-scroll |
| AC6 | 2 | Interleaving with regular narrative, not rendered as NarratorMessage |
| AC7 | 4 | Edge cases: empty dict, unknown type, missing damage, missing attacker |
| CSS | 1 | `.combat-message` style defined in styles.css |

**Handoff:** To Dev for implementation

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** `event dict` → `append_combat_event()` → `format_combat_event()`/`format_healing()` → `CombatMessage(text)` → mounted in `#narrative` VerticalScroll → `scroll_end()`. Safe — no injection risk (local CLI, Rich markup not HTML).

**Pattern observed:** CombatMessage follows established widget pattern (NarratorMessage, PlayerMessage, SystemMessage) at `sidequest/ui/narrative.py:38`. Consistent with codebase conventions.

**Error handling:** `try/except Exception` around formatting with `str(event)` fallback at `sidequest/ui/app.py:379`. `query_one`/`mount`/`scroll_end` outside try — matches existing `append_narrative` pattern at line 387.

**Tests:** 23/23 passing. 6036/6037 total suite passing (1 pre-existing failure unrelated to this branch).

**Observations:**

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [LOW] | Lint: unused import F401 | `tests/test_combat_narrative_wiring.py:122` | `format_combat_event` imported but not used in assertion |
| [LOW] | Lint: unused variable F841 | `tests/test_combat_narrative_wiring.py:171` | `expected` computed but never asserted against |
| [LOW] | Stale test docstring | `tests/test_combat_narrative_wiring.py:4` | Says "TDD RED — all tests should fail" but implementation is complete |
| [LOW] | `CombatMessage` near-duplicate of `SystemMessage` | `sidequest/ui/narrative.py:38` | Acceptable — distinct types enable CSS targeting and isinstance checks |
| [MEDIUM] | `event: dict` is stringly-typed | `sidequest/ui/app.py:370` | No schema — consider CombatEvent dataclass in future story |

**No Critical or High issues. All 7 ACs verified.**

**Handoff:** To SM for finish-story
