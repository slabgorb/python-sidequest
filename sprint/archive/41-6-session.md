---
story_id: "41-6"
jira_key: ""
epic: "41"
workflow: "trivial"
---
# Story 41-6: Wire backup_dir into _auto_save for automatic game state backups

## Story Details
- **ID:** 41-6
- **Jira Key:** (not yet created)
- **Workflow:** trivial
- **Epic:** 41 (Game State Reliability & Persistence)
- **Type:** chore
- **Points:** 1
- **Priority:** P1
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** trivial
**Phase:** setup
**Phase Started:** 2026-03-23T05:54:56Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T05:54:56Z | - | - |

## Context

Story scope: One-line change in `sidequest/orchestrator.py` _auto_save() method.
- Current: `self.state.save(self.save_dir / "state.json")`
- Target: Pass `backup_dir=self.save_dir` parameter to enable automatic backups
- File: `/Users/keithavery/Projects/sq-2/sidequest/orchestrator.py` line 1559
- GameState.save() signature: `def save(self, path: Path, backup_dir: Path | None = None) -> None:`

## Delivery Findings

No upstream findings.

## Design Deviations

None.

## Dev Assessment

**Status:** Complete
**Commit:** `9de4701` on `feat/41-6-wire-backup-auto-save`
**Pushed:** Yes

### Changes
- `sidequest/orchestrator.py:1559` — Added `backup_dir=self.save_dir` parameter to `self.state.save()` call in `_auto_save()`
- `tests/test_auto_save_backup.py` — Two tests: one verifying the correct arguments are passed, one verifying backup directory is actually created on disk

### Notes
- Straightforward 1-line production change, no design deviations
- Both tests pass, 0.07s runtime
