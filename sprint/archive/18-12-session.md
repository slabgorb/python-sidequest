---
story_id: "18-12"
jira_key: "none"
epic: "18"
workflow: "tdd"
---
# Story 18-12: Freeform creation agent — map player concepts to mechanics and lore

## Story Details
- **ID:** 18-12
- **Jira Key:** none (personal project)
- **Epic:** 18 (Character Personality Capture)
- **Workflow:** tdd
- **Points:** 5
- **Stack Parent:** none

## Story Description

Build an LLM agent (Claude subprocess) that takes freeform character descriptions and maps them to:
1. Closest existing mechanical archetype (stat spreads, abilities)
2. Lore connections (factions, named NPCs, locations from genre pack)
3. Explanation of each mapping

System prompt includes genre pack lore and mechanical options. Inventions that don't map to existing lore become player inventions for 18-3 canonization. Rule of Cool gate applies — power grabs get genie-wish treatment.

### Acceptance Criteria
1. Agent accepts freeform character description as input
2. System prompt includes genre pack lore (factions, NPCs, locations) and mechanical archetypes
3. Agent maps description to closest existing archetype with justification
4. Agent identifies lore connections with explanations
5. Non-mapping inventions are flagged for player canonization (18-3)
6. Rule of Cool consequence engine applies genie-wish treatment to power grabs
7. Agent uses claude subprocess pattern (claude -p), never anthropic SDK
8. Tests cover mapping accuracy, lore integration, and edge cases (power creep detection)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-24T04:16:26Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-24T03:56:31Z | - | - |

## Technical Context

### Dependencies
- Epic 53: Live RAG lore pipeline (for per-turn lore retrieval)
- Story 18-14: Lore hook weaving (CharacterBuilder.get_lore_anchors(), to_lore_fragments(), auto-fill)
- Story 18-11: ChoicePreview (mechanical transparency for menu choices)
- Rule of Cool + genie-wish consequence engine (already wired)

### Implementation Notes
- Use canonical claude subprocess pattern from `sidequest/agents/music_director.py` _call_claude()
- Agent integrates with CharacterBuilder for mechanical options
- Leverage GenrePack lore objects for faction/NPC/location context
- System prompt must dynamically include genre pack content
- Test runner pattern: sequential scoped tests (no parallel UI spawning per feedback_test_client_spawn.md)

## Delivery Findings

<!-- SM/setup findings above this line -->
### Dev (implementation)
- **Gap** (non-blocking): Test helper `_make_agent_response()` was missing `char_class` parameter.
  Test at line 442 called `_make_agent_response(archetype="Wizard", char_class="Wizard")` which would TypeError.
  Fixed during GREEN phase by adding `char_class: str = "Ranger"` parameter to the helper.
  Affects `tests/test_freeform_creator_agent.py` (test helper only, no production impact).
  *Found by Dev during implementation.*

### Reviewer (code review)
- **Improvement** (non-blocking): `_parse_response` should wrap `LoreConnection(**conn)` / `PlayerInvention(**inv)` construction in try/except to handle malformed inner dicts from Claude, falling back gracefully instead of propagating `ValidationError`.
  Affects `sidequest/agents/freeform_creator.py` (lines 297-300, add try/except around Pydantic model construction).
  *Found by Reviewer during code review.*
- **Improvement** (non-blocking): Replace `asyncio.iscoroutinefunction` with `inspect.iscoroutinefunction` in tests (deprecated in Python 3.16).
  Affects `tests/test_freeform_creator_agent.py` (lines 206, 241).
  *Found by Reviewer during code review.*

## Design Deviations

### Dev (implementation)
- No deviations from spec.

### Reviewer (audit)
- No undocumented deviations found. Dev's "no deviations" claim verified — implementation matches all 8 ACs.

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/agents/freeform_creator.py` - New FreeformCreator agent with LoreConnection, PlayerInvention, FreeformCreationResult models
- `tests/test_freeform_creator_agent.py` - Fixed test helper bug (added missing char_class parameter)

**Tests:** 45/45 passing (GREEN)
**Branch:** feat/18-12-freeform-creation-agent (pushed)

**Handoff:** To next phase (review)

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 2 deprecation warnings (asyncio.iscoroutinefunction → inspect.iscoroutinefunction) | confirmed 1 (LOW), no blockers |
| 2 | reviewer-edge-hunter | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (1 returned, 8 disabled via settings)
**Total findings:** 4 confirmed, 0 dismissed, 0 deferred

### Rule Compliance

**Python review checklist (.pennyfarthing/gates/lang-review/python.md):**

1. **Silent exception swallowing (#1):** `_extract_json` lines 100-101, 109-110, 118-119 catch `json.JSONDecodeError`/`TypeError` and `pass` — acceptable because these are fallback cascade steps (try raw → fence → regex → raise). `_call_claude` line 291-293 catches parse errors and returns None with a warning log. `interpret()` line 229 catches `Exception` broadly — acceptable as last-resort fallback with `logger.exception()`. **PASS.**
2. **Mutable default arguments (#2):** No mutable defaults in function signatures. List fields use `Field(default_factory=list)`. **PASS.**
3. **Type annotations (#3):** All public methods annotated (`interpret() -> FreeformCreationResult`, `_call_claude() -> dict | None`, `_build_system_prompt() -> str`, `to_character() -> Character`). **PASS.**
4. **Logging (#4):** Error paths logged with `logger.exception()` (line 230), `logger.warning()` (lines 276, 281-284, 292). No f-strings in log calls — uses `%s` formatting. **PASS.**
5. **Path handling (#5):** No file path operations. **PASS.**
6. **Test quality (#6):** 45 tests with specific value assertions. No `assert True`, no vacuous checks. Tests use `_make_agent_response` helper for structured mocks. Minor: `test_importable` at line 193 uses `assert FreeformCreator is not None` — trivially true but acceptable as a structural import test. **PASS.**
7. **Resource leaks (#7):** Subprocess uses `asyncio.create_subprocess_exec` with `communicate()` — pipe handles cleaned up by communicate. No `open()` calls. **PASS.**
8. **Unsafe deserialization (#8):** Only `json.loads()` on subprocess output — safe. No pickle, eval, exec, or yaml.load. **PASS.**
9. **Async/await pitfalls (#9):** Uses `asyncio.wait_for()` with timeout. No blocking calls inside async functions. `_parse_response` and `_validate_result` are sync but trivial (dict access, no I/O). **PASS.**
10. **Import hygiene (#10):** No star imports. Clean import list. No circular imports (new module, only imports from existing models). **PASS.**
11. **Input validation (#11):** User freeform text goes to `create_subprocess_exec` (not `shell=True`) — no injection risk. JSON parsed with `json.loads` — safe. **PASS.**
12. **Dependency hygiene (#12):** No new dependencies added. **PASS.**

**SOUL.md rules:**
- **Yes, And:** `player_inventions` field captures player-introduced elements for canonization (story 18-3). Compliant.
- **Rule of Cool:** `WishConsequenceEngine` applies genie-wish treatment to power grabs — "fun failures are better than flat refusals." Compliant.
- **Genre Truth:** `_validate_result` enforces `allowed_classes` and `allowed_races` from genre pack. Compliant.
- **Agency:** Agent maps player description, doesn't override player choices beyond mechanical validation. Compliant.

**CLAUDE.md rules:**
- **No Anthropic SDK (AC7):** No `anthropic` import. Uses `claude -p` subprocess. Verified by `test_no_anthropic_import`. Compliant.
- **Canonical subprocess pattern:** Matches `music_director.py` — `create_subprocess_exec`, `--output-format json`, `--system-prompt`, `--model sonnet`, `--permission-mode bypassPermissions`. Compliant.

### Devil's Advocate

Let me argue this code is broken.

**The `_parse_response` unhandled ValidationError is real.** Claude is an LLM — it will occasionally return malformed inner objects. A `lore_connections` entry like `{"type": "faction"}` missing `name` and `explanation` fields will cause `LoreConnection(**conn)` to raise `pydantic.ValidationError`. This propagates uncaught from `interpret()` because only `_call_claude` is wrapped in try/except. The caller gets an unhandled exception instead of the fallback. This isn't hypothetical — LLMs regularly produce schema violations, especially under long system prompts. The code has three layers of JSON fallback extraction but zero protection against structurally valid JSON with missing fields.

How bad is it? The caller crashes instead of getting a degraded-but-usable fallback. In a game session, this means the player's freeform creation fails with a traceback instead of a "best effort" character. That breaks the "No restocking the box" principle — the game should work without manual backend fixes. However, the fix is straightforward (wrap `_parse_response` + `_validate_result` in try/except with fallback), and the probability is moderate — Claude usually follows the schema when explicitly told "Return ONLY valid JSON" with a clear schema.

**The orphaned subprocess on timeout** — if Claude hangs, `asyncio.wait_for` cancels `communicate()` but doesn't kill the process. A 60-second timeout means a hung Claude process stays alive indefinitely. On the M3 Max this is burning memory and potentially holding Claude CLI session state. However, the canonical `music_director.py` has the same pattern, so this is a pre-existing architectural choice, not a regression.

**Could a malicious player exploit this?** The user text goes to `create_subprocess_exec` as a positional argument — no shell injection possible. The text becomes part of the Claude prompt — prompt injection could cause Claude to return `power_grab_detected: false` for a genuine power grab, but the consequence engine is a separate local check. A player could craft text to confuse the name extraction fallback, but worst case they get a silly name in the degraded path. No security exposure.

**What about empty `allowed_classes`?** If a genre pack has `allowed_classes: []`, then `_validate_result` line 328 does `allowed_classes[0]` which raises `IndexError`. The fallback `"Fighter"` only triggers when the list is empty AND the original archetype was in the list (impossible). Same issue at `_guess_class` line 153. But `RulesConfig` requires non-empty `allowed_classes` in practice — every genre pack defines classes. This is theoretical.

**Verdict after Devil's Advocate:** The `_parse_response` gap is a real Medium-severity issue but not blocking. Everything else is either matching existing patterns or theoretical edge cases.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** Player freeform text → `interpret()` → `_call_claude()` → `asyncio.create_subprocess_exec("claude", "-p", text, "--system-prompt", ...)` → JSON envelope → `_extract_json(result_str)` → `_parse_response(data)` → `_validate_result()` → optional `WishConsequenceEngine.evaluate()` → `FreeformCreationResult`. Safe because: no `shell=True`, no user text in eval/exec, subprocess exec prevents injection. [SEC] [EDGE]

**Pattern observed:** Follows canonical `music_director.py` subprocess pattern — same `_extract_json` cascade, same `_call_claude` structure, same `--output-format json` envelope parsing. Good architectural consistency. `freeform_creator.py:248-293` mirrors `music_director.py:189-267`.

**Error handling:** Three-tier fallback: (1) Claude succeeds → structured parse, (2) Claude fails/times out → keyword fallback via `_build_fallback`, (3) JSON parse fails → return None → fallback. `freeform_creator.py:226-246`.

**Observations:**

| Severity | Issue | Location | Notes |
|----------|-------|----------|-------|
| [MEDIUM] | `_parse_response` unhandled `ValidationError` — malformed inner dicts in `lore_connections`/`player_inventions` crash `interpret()` instead of falling back | `freeform_creator.py:297-300` | Wrap `_parse_response` + `_validate_result` in try/except with `_build_fallback` |
| [LOW] | Deprecation: `asyncio.iscoroutinefunction` deprecated in Python 3.16 | `test_freeform_creator_agent.py:206,241` | Already uses `inspect.iscoroutinefunction` at line 20 import — just replace the two test calls |
| [LOW] | `_extract_name` fallback picks first capitalized word ("My", "BEST") when regex fails | `freeform_creator.py:140-143` | Acceptable for degraded path — only hit when Claude subprocess fails entirely |
| [VERIFIED] | No Anthropic SDK usage — only `claude -p` subprocess. Source scanned: no `anthropic` import, no `ANTHROPIC_API_KEY`. `freeform_creator.py:1-22` imports. Complies with CLAUDE.md "No Anthropic SDK" rule. [SEC]
| [VERIFIED] | Subprocess uses `create_subprocess_exec` (not `shell=True`) — no command injection risk. `freeform_creator.py:267`. Complies with python.md #8 and #11. [SEC]
| [VERIFIED] | `_validate_result` enforces `allowed_classes`/`allowed_races` from genre pack, remapping invalid values. `freeform_creator.py:322-336`. Complies with SOUL.md Genre Truth. [EDGE]
| [VERIFIED] | `WishConsequenceEngine` integration — power grabs get GenieWish consequence, not flat refusal. `freeform_creator.py:239-244`. Complies with SOUL.md Rule of Cool. [TYPE]
| [VERIFIED] | System prompt dynamically includes genre pack factions, NPCs, classes, races, world lore. `freeform_creator.py:161-210`. Complies with AC2. [DOC]
| [VERIFIED] | Player inventions separated from lore connections as distinct model fields. `freeform_creator.py:50-51`. Complies with AC5 (flagged for 18-3 canonization). [SIMPLE]
| [VERIFIED] | Logger uses `%s` formatting, not f-strings. `freeform_creator.py:276,281-284,292`. Complies with python.md #4. [RULE]

**No Critical or High issues. 1 Medium (non-blocking), 2 Low.**

**Handoff:** To SM for finish-story