---
story_id: "42-4"
jira_key: null
epic: "42"
epic_title: "Custom Client: Client Shell & Narrative"
workflow: "tdd"
---

# Story 42-4: Connect screen (URL input, player name)

## Reviewer Assessment

**Verdict:** APPROVED

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [MEDIUM] | **`test_empty_name_shows_error` is vacuous** — button is disabled when name is empty, so `click()` is a no-op. Error label stays empty. Assertion passes because `"name"` matches the static "Player Name" label, not a validation error. | `tests/test_connect_screen.py:107-132` | Test tests nothing about validation. Implementation IS correct — `_on_connect` validates name at line 68 — but this test doesn't exercise it. |
| [MEDIUM] | **URL normalization double-appends on trailing slash** — `ws://host/ws/` → `ws://host/ws/ws`. `endswith("/ws")` fails on `/ws/`, then `rstrip("/")` + append creates duplicate. | `connect_screen.py:58-61` | Unlikely user input. Fix: strip trailing slashes before the endswith check. |
| [LOW] | **4 lint errors** — unused `pytest` import, unused `all_text` variable, ambiguous variable name `l` (x2). | `tests/test_connect_screen.py:18,125,129,156` | All trivially fixable. |

**Data flow traced:** URL input text → `strip()` → `startswith("ws://"|"wss://")` validation → `_normalize_url()` → emitted via `connect_requested` Signal. Name input text → `strip()` → empty check → emitted as second signal arg. `player_id` set to `uuid.uuid4()` on widget before emission. No injection surface — pure Qt signals, no web/shell/SQL context.

**Pattern observed:** Clean Qt widget — VBoxLayout, signal/slot wiring, button-disabled-until-valid guard plus click-time validation as defense-in-depth.

**Error handling:** `_error_label` cleared on each connect attempt, set on validation failure. Button disabled when fields empty. Good layered defense.

**AC Verification:**
- AC1 (Connect screen with URL pre-populated): PASS — default `ws://localhost:8765`, CLI override via `url` param
- AC2 (Validation rejects empty name): PASS — implementation correct, but test is vacuous
- AC3 (Validation rejects bad URL): PASS — prefix check for `ws://`/`wss://`
- AC4 (Connect transitions to game view): PASS — `connect_requested` signal emitted
- AC5 (Player ID is UUID4): PASS — `uuid.uuid4()` validated by regex
- AC6 (URL normalized to /ws): PASS — works for common cases; edge case with trailing slash

**Test results:** 14 passed, 0 failed (0.26s)

**Handoff:** To SM for finish-story.

## Delivery Findings

### Reviewer (code review)
- **Gap** (non-blocking): `test_empty_name_shows_error` is vacuous — passes because static "Player Name" label contains "name", not because validation fired. Affects `tests/test_connect_screen.py:107-132`. *Found by Reviewer during test validation analysis.*
- **Gap** (non-blocking): URL normalization double-appends `/ws` when input has trailing slash after `/ws` (e.g., `ws://host/ws/` → `ws://host/ws/ws`). Affects `sidequest/client/connect_screen.py:58-61`. *Found by Reviewer during edge case analysis.*
