---
story_id: "20-8"
jira_key: "none"
epic: "20"
workflow: "tdd"
---
# Story 20-8: MusicDirector — migrate from Anthropic SDK to claude -p

## Story Details
- **ID:** 20-8
- **Epic:** 20 — Thematic Audio Variations
- **Workflow:** tdd (Test-Driven Development)
- **Type:** refactor (migration)
- **Points:** 3
- **Priority:** p1
- **Stack Parent:** none (independent story)

## Acceptance Criteria
- [ ] MusicDirector._call_claude() uses `claude -p` subprocess pattern instead of `anthropic.Anthropic()` SDK
- [ ] Behavior is identical to current implementation — response format, error handling, and integration with interpret() remain unchanged
- [ ] No new dependencies added to pyproject.toml (anthropic SDK removed)
- [ ] All tests pass (test_music_director.py)
- [ ] Manual test: MusicDirector interprets narrative correctly via subprocess
- [ ] Error handling gracefully falls back to empty cues on subprocess failure

## Workflow Tracking
**Workflow:** tdd
**Phase:** red
**Phase Started:** 2026-03-19T21:23:28Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| red | 2026-03-19 | - | - |

## Technical Context

### Current Implementation
MusicDirector at `/Users/keithavery/Projects/sq-1/sidequest/agents/music_director.py`:
- Line 92: Imports `anthropic` directly
- Lines 112-118: Uses `anthropic.Anthropic()` SDK to call Claude Haiku with system context
- Returns raw JSON string from Claude
- Currently works but requires API key from environment (ANTHROPIC_API_KEY)

### Migration Pattern
Per memory: Project uses `claude -p` subprocess pattern (from orchestrator.py).

Pattern observed in orchestrator.py:
```python
# First message (with system prompt)
cmd = [
    "claude",
    "-p",
    message,
    "--system-prompt",
    self.system_prompt,
    "--session-id",
    self.session_id,
    "--output-format",
    "json",
    "--permission-mode",
    "bypassPermissions",
]

# Subsequent messages (resume session)
cmd = [
    "claude",
    "-p",
    message,
    "--resume",
    self.session_id,
    "--output-format",
    "json",
    "--permission-mode",
    "bypassPermissions",
]

# Execute
proc = await asyncio.create_subprocess_exec(
    *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
)
stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=RESPONSE_TIMEOUT)
```

### Design Decisions

**Choice: MusicDirector as stateful subprocess**
- Each MusicDirector instance maintains a persistent session ID
- First call initializes session with system prompt (same JSON schema instructions)
- Subsequent calls resume session, reducing token overhead
- Uses --output-format json for structured response parsing
- Timeout: Use 30s (music decision is non-blocking, can be shorter than orchestrator's 120s)

**System Prompt Strategy**
- Condense current _call_claude() docstring into a system prompt
- Instructions for: mood selection, intensity weighting, SFX array, JSON schema
- Available moods and SFX injected into user message (not system prompt)

### File Changes

1. **sidequest/agents/music_director.py**
   - Remove: `import anthropic` (line 92)
   - Add: `import asyncio`, `import subprocess`, `import uuid`
   - Refactor: `_call_claude(narrative, game_state)` → `async _call_claude(...)`
   - Update: `interpret()` to `async interpret()`
   - Add: Session ID tracking to `__init__`
   - Add: System prompt as class constant (similar to narrator.py pattern)

2. **pyproject.toml**
   - Remove: No change needed (anthropic was never in dependencies)

3. **Tests: tests/test_music_director.py**
   - Update all tests to use `async` / `await`
   - Mock subprocess instead of anthropic SDK
   - Ensure JSON parsing, error handling same as before

### Edge Cases & Error Handling
- subprocess not found (claude CLI not installed) → log warning, return []
- subprocess timeout (30s) → log error, return []
- Malformed JSON from Claude → existing error handling applies
- Empty narrative → return [] (unchanged)

## Sm Assessment

Story 20-8 is a straightforward migration — replace Anthropic SDK usage in MusicDirector with the `claude -p` subprocess pattern already established in orchestrator.py. ACs are clear, technical context identifies the exact lines to change, and the pattern is well-documented. Ready for RED phase.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/music_director.py` - Migrated _call_claude() from anthropic SDK to claude -p subprocess; made interpret() and _call_claude() async; added session persistence (session_id, --session-id/--resume); added 30s timeout; added system prompt constant
- `tests/test_music_director.py` - Updated existing 28 tests to async/await for compatibility with async interpret()

**Tests:** 50/50 passing (GREEN) — 22 new subprocess tests + 28 existing tests
**Branch:** feat/20-8-migrate-music-director-claude-p (pushed)

**Handoff:** To review phase

## Delivery Findings

- No upstream findings during implementation.

## Design Deviations

### Dev (implementation)
- No deviations from spec.