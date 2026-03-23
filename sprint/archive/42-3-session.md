---
story_id: "42-3"
jira_key: null
epic: "42"
epic_title: "Custom Client: Client Shell & Narrative"
workflow: "tdd"
---

# Story 42-3: WebSocket client connection and message dispatch

## Reviewer Assessment (Round 2)

**Verdict:** APPROVED

**Round 1 HIGH fixes verified:**
1. **Session leak** — FIXED. `_cleanup_session()` extracted (line 40-47), called in retry except block (line 63). No more "Unclosed client session" warnings in test output.
2. **Handler exception kills receive loop** — FIXED. `handler(...)` wrapped in try/except at lines 101-104. Logs with msg_type context, loop continues.
3. **aiohttp not declared** — FIXED. `"aiohttp>=3.9"` added to pyproject.toml dependencies.
4. **Bonus: Zombie state** — FIXED. `finally` block at lines 82-84 transitions state to "disconnected" on receive loop exit.
5. **Bonus: DRY cleanup** — `close()` now reuses `_cleanup_session()` instead of duplicating inline cleanup.

**Remaining observations (non-blocking):**

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [MEDIUM] | `_cleanup_session` not individually guarded — if `ws.close()` raises, `session.close()` is skipped | `connection.py:42-43` | aiohttp close methods are safe in practice; `.closed` guards prevent common failures. Future hardening. |
| [MEDIUM] | `asyncio_mode = "auto"` is global | `pyproject.toml:41` | Carried from Round 1. No regressions observed. |
| [LOW] | `test_reconnect_notifies_ui` still vacuous — asserts `callable(handler)` | `tests/test_websocket_client.py:396` | Carried from Round 1. |
| [LOW] | `test_reconnect_max_retries` has dead `connect_count = []` | `tests/test_websocket_client.py:362` | Carried from Round 1. |
| [LOW] | Dead variable `close_after_send` in ws_server fixture | `tests/test_websocket_client.py:48` | Carried from Round 1. |
| [LOW] | Handler exception logged without `exc_info=True` — no traceback captured | `connection.py:104` | Found by silent-failure-hunter. Minor debugging gap. |

**Data flow traced (re-verified):** Server sends JSON → aiohttp WebSocket → `_receive_loop` → `_handle_message` → `json.loads` (try/except) → `dispatch.get(type)` → `handler(payload)` (try/except) → loop continues on handler failure. Send path: `send()` → guard check → `json.dumps` → `ws.send_str()`. All paths protected.

**Pattern observed:** Clean transport/dispatch separation. `_cleanup_session()` extracted as reusable cleanup — good DRY improvement over Round 1.

**Error handling:** JSON parse errors caught (log + return). Unknown types caught (log + discard). Handler exceptions now caught (log + continue). Receive loop exits update state via `finally`. All critical error paths covered.

**AC Verification:**
- AC1 (connects to WebSocket): PASS
- AC2 (NARRATION dispatch): PASS
- AC3 (send transmits JSON): PASS
- AC4 (state tracking): PASS — initial, connected, disconnected, error all work; zombie state fixed
- AC5 (auto-reconnect): PASS — retry on initial connect with cleanup between attempts
- AC6 (unknown types): PASS — logged and discarded, loop survives

**Test results:** 25 passed, 0 failed, 0 warnings (32.88s)

**Handoff:** To SM for finish-story.

## Delivery Findings

### Reviewer (code review)
- **Gap** (blocking): `_do_connect()` leaks aiohttp ClientSessions on retry. Each failed attempt creates a new session without closing the previous one. Causes 6 "Unclosed client session" warnings. Affects `sidequest/client/connection.py:35-38`. *Found by Reviewer during resource leak analysis.*
- **Gap** (blocking): Handler exception in dispatch kills the receive loop silently. No try/except around `handler(...)` call. Affects `sidequest/client/connection.py:91`. *Found by Reviewer during error path analysis.*
- **Gap** (blocking): `aiohttp` is a direct import but not a declared dependency. Relies on transitive install from `discord.py`. Affects `pyproject.toml`. *Found by Reviewer during dependency analysis.*
- **Gap** (non-blocking): Receive loop exit (CLOSE/ERROR/exception) doesn't update client state. Client stays in zombie "connected" state. Affects `sidequest/client/connection.py:63-74`. *Found by Reviewer during state machine analysis.*
- **Gap** (non-blocking): `test_reconnect_notifies_ui` is vacuous — asserts `callable(handler)` (always true for MagicMock). Affects `tests/test_websocket_client.py:380-396`. *Found by Reviewer during test analysis.*
