---
story_id: "9-2"
jira_key: "MSSCI-9-2"
epic: "MSSCI-9"
workflow: "tdd"
---
# Story 9-2: Discord CLI entry point — sidequest --discord with token from env

## Story Details
- **ID:** 9-2
- **Jira Key:** MSSCI-9-2
- **Epic:** MSSCI-9 (Discord Bot Foundation)
- **Workflow:** tdd
- **Points:** 2
- **Priority:** p0
- **Stack Parent:** 9-1 (feat/9-1-nextcord-dependency)

## Story Context
Add a Discord CLI entry point to sidequest that accepts a `--discord` flag and reads the bot token from the `DISCORD_TOKEN` environment variable. This enables users to launch the Discord bot mode from the command line.

**Acceptance Criteria:**
1. `sidequest --discord` reads bot token from `DISCORD_TOKEN` environment variable
2. CLI parses `--discord` flag in main.py and routes to Discord mode
3. Token validation: fails gracefully if token is missing or invalid
4. Integration point with discord/bot.py SidequestBot class (9-1 output)

**Dependencies:**
- Depends on: 9-1 (Discord package skeleton and SidequestBot class)

## Workflow Tracking
**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-17T00:00:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-17T00:00:00Z | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

No upstream findings

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

No design deviations

## TEA Assessment

**Test file:** `tests/test_discord_cli.py`
**Test count:** 14 (all RED)
**Commit:** c732d01

### Coverage by AC

| AC | Tests | Description |
|----|-------|-------------|
| AC1 | 4 | `get_discord_token()` reads DISCORD_TOKEN, handles missing/empty/whitespace |
| AC2 | 5 | `--discord` flag parsing, default false, coexistence with `--genre`, routing in `_async_main` |
| AC3 | 2 | Graceful exit with error message when token missing or empty |
| AC4 | 3 | `run_discord()` creates SidequestBot with token, calls `run()`, SidequestBot imported in main |

### Functions expected by tests
- `parse_args()` — add `--discord` flag (store_true)
- `get_discord_token()` — read/validate DISCORD_TOKEN env var
- `run_discord()` — instantiate SidequestBot, pass token, call run()
- `_async_main()` — route to `run_discord()` when `--discord` is set
- `SidequestBot` imported in `main.py` from `sidequest.discord`

### Notes
- Tests use mocking to avoid actual Discord connections
- `run_discord()` is synchronous — bot.run() handles its own event loop
- Token validation tests check both missing and empty string cases

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | simplify-quality | Yes | findings | 5 findings (2 high, 2 medium, 1 low) | Applied 2 high-confidence fixes |
| 2 | simplify-efficiency | Yes | findings | 3 findings (1 high, 2 medium) | Corroborated quality findings |
| All received: Yes | | | | | |

## Simplify Report

**Phase:** verify
**Commit:** 43f8b56

### Fixes Applied
1. **Simplified `get_discord_token()`** (high confidence) — eliminated redundant null check; combined to `token = os.environ.get("DISCORD_TOKEN", "").strip(); return token or None`
2. **Consistent console output** (high confidence) — changed `print()` to `console.print()` in `run_discord()` error path to match all other CLI output in main.py

### Findings Reviewed, Not Applied
1. **`run_discord()` as separate function** (medium) — kept; tests mock it for isolation and it provides clean separation of concerns
2. **String-based assertion in test** (medium) — kept; intentionally flexible to allow token passing via constructor or run()
3. **Sync `run_discord()` in async `_async_main()`** (medium) — acceptable; `run_discord()` returns early on error or blocks on `bot.run()` which manages its own event loop

### Quality Gate
- Tests: 14/14 passing
- Lint: clean (ruff check passes)
- No regressions detected
