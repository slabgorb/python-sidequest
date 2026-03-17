---
story_id: "9-1"
jira_key: "MSSCI-9-1"
epic: "MSSCI-9"
workflow: "tdd"
---
# Story 9-1: Add nextcord dependency and sidequest/discord/ package skeleton

## Story Details
- **ID:** 9-1
- **Jira Key:** MSSCI-9-1
- **Workflow:** tdd
- **Stack Parent:** none (stack root)
- **Points:** 1
- **Priority:** p0

## Story Description

Add the nextcord dependency to the project and create the initial sidequest/discord/ package skeleton with module files and basic imports.

### Acceptance Criteria

1. `nextcord` dependency is added to pyproject.toml with appropriate version constraint
2. `sidequest/discord/` package directory exists with:
   - `__init__.py` (imports public API)
   - `bot.py` (SidequestBot class definition stub)
   - `commands/` subpackage with `__init__.py`
3. No import errors when running `python -c "from sidequest.discord import SidequestBot"`
4. `ruff check .` passes with no new warnings
5. Tests exist for package imports and bot module availability

## Workflow Tracking
**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-17T09:46:54Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T00:00:00Z | - | - |

## TEA Assessment

**Test file:** `tests/test_discord_package.py`
**Tests written:** 13
**RED confirmed:** All 13 tests fail as expected

### Coverage by AC

| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 2 | nextcord in pyproject.toml with version constraint |
| AC2 | 3 | Package structure: __init__.py, bot.py, commands/ |
| AC3 | 5 | Import validation: package, SidequestBot, bot module, commands |
| AC4 | 0 | ruff check — verified separately, not unit-testable |
| AC5 | 3 | SidequestBot stub class, docstring, entry point |

### Notes
- Added `sidequest-discord` entry point test based on task description mentioning entry point
- AC4 (ruff check) is a CI/lint concern, not covered by unit tests
- All import tests will transition from ModuleNotFoundError to passing once skeleton is created

## Dev Assessment

**Implementation:** Minimal skeleton — 4 files changed, 17 insertions
- Added `nextcord>=2.0` to pyproject.toml dependencies
- Created `sidequest/discord/__init__.py` (re-exports SidequestBot)
- Created `sidequest/discord/bot.py` (SidequestBot stub class + main entry point)
- Created `sidequest/discord/commands/__init__.py` (empty subpackage)
- Added `sidequest-discord` console script entry point in pyproject.toml

**Tests:** 13/13 passing
**Lint:** ruff check clean

## Simplify Report (Verify Phase)

**Changed files analyzed:** `pyproject.toml`, `sidequest/discord/__init__.py`, `sidequest/discord/bot.py`, `sidequest/discord/commands/__init__.py`, `tests/test_discord_package.py`

| Check | Result |
|-------|--------|
| Reuse | No duplication detected |
| Quality | Clean — proper `__all__`, docstrings, minimal stubs |
| Efficiency | Already minimal — no unnecessary abstractions |
| Lint (ruff) | Pass, no warnings |
| Tests | 13/13 passing |

**Fixes applied:** None needed. Implementation is appropriately minimal for a 1-point skeleton story.

## Delivery Findings

No upstream findings.

## Design Deviations

### TEA (test design)
- Added entry point test for `sidequest-discord` console script (mentioned in task description but not explicitly in session ACs). Low risk — if not needed, test can be removed.