---
story_id: "42-2"
jira_key: null
epic: "42"
epic_title: "Custom Client: Client Shell & Narrative"
workflow: "tdd"
---

# Story 42-2: QWebEngineView narrative panel with base HTML document

## Reviewer Assessment (Round 1)

**Verdict:** REJECTED — see Round 2 below for re-review.

<details>
<summary>Round 1 findings (all resolved)</summary>

| Severity | Issue | Location | Fix Required |
|----------|-------|----------|--------------|
| [HIGH] | JavaScript injection in `append_image` — uses `html.escape` (HTML context) instead of `json.dumps` (JS context) for string interpolation. JS escape sequences (`\x27`, `\u0027`) pass through `html.escape` and terminate JS string literals. | `narrative_view.py:79-86` | Use `json.dumps(src)` and `json.dumps(alt)` like `append_narration` does. Drop single-quote wrapping (json.dumps includes quotes). |
| [HIGH] | 42-1 test `test_window_has_placeholder_label` fails (1/50 tests red). Dev acknowledged but did not fix. Shipping with a known test failure is not acceptable. | `tests/test_client_app.py:178-187` | Update test to verify NarrativeView is the central widget, or remove it (42-2 tests cover this). |
| [MEDIUM] | XSS test coverage gap — `TestHTMLEscaping` only tests HTML tag escaping (`<script>`, `<img>`), not JS escape sequence injection. Existing tests would NOT catch the `append_image` vulnerability. | `tests/test_client_narrative_panel.py:239-278` | Add test: `append_image("\\x27);alert(1);//", "test")` and verify no JS execution. |
| [LOW] | Dev handoff claims "Used `json.dumps` for safe JS string interpolation in append methods" but `append_image` uses `html.escape` — documentation/intent mismatch. | `.session/42-2-handoff-implement.md:13` | Fix code to match documented intent. |

</details>

## Reviewer Assessment (Round 2 — Re-review)

**Verdict:** APPROVED

All three blocking issues from Round 1 are resolved:

| Finding | Fix Verified |
|---------|-------------|
| [HIGH] JS injection in `append_image` | `narrative_view.py:79-80` now uses `json.dumps(src)` and `json.dumps(alt)` — matches safe pattern in `append_narration` and `set_genre_theme`. Single-quote wrapping removed. |
| [HIGH] 42-1 test failure | `test_client_app.py:178-185` replaced `test_window_has_placeholder_label` with `test_window_has_narrative_view` — checks for exactly one NarrativeView. |
| [MEDIUM] XSS test gap | `test_client_narrative_panel.py:501-520` adds `test_append_image_js_escape_sequences` — verifies `\x27` and `\u0027` payloads are stored literally, not interpreted as JS escapes. |

**Data flow re-traced:** `append_image(src, alt)` → `json.dumps(src)` → f-string interpolation (json.dumps includes double-quote delimiters) → `setAttribute('src', ...)` → `runJavaScript()`. Backslashes are now escaped to `\\` by json.dumps, preventing JS escape sequence interpretation. **SAFE.**

**Tests:** 51/51 passing (28 narrative panel + 23 client app), 4.21s.

**AC Verification (updated):**
- AC1 (NarrativeView renders): PASS
- AC2 (append_narration adds blocks): PASS
- AC3 (HTML escaped): PASS — all three methods now use `json.dumps` for JS context
- AC4 (genre theme applies CSS): PASS
- AC5 (multiple appends accumulate): PASS
- AC6 (append_image creates img): PASS — secure and functional

**Handoff:** To SM for finish-story

## Delivery Findings

### Reviewer (code review)
- **Gap** (blocking): `append_image` uses `html.escape` for JavaScript string context instead of `json.dumps`. This allows JS escape sequence injection (`\x27`, `\u0027`). Fix: use `json.dumps(src)` and `json.dumps(alt)`, matching the safe pattern in `append_narration`. Affects `sidequest/client/narrative_view.py:79-86`. *Found by Reviewer during adversarial security analysis.*
- **Gap** (blocking): 42-1 test `test_window_has_placeholder_label` left failing. Must be updated or removed. Affects `tests/test_client_app.py:178-187`. *Found by Reviewer during test execution.*
- **Gap** (non-blocking): XSS tests only cover HTML tag injection, not JS escape sequence injection. Add test for `\x27` in `append_image`. Affects `tests/test_client_narrative_panel.py`. *Found by Reviewer during security analysis.*
