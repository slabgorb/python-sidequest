---
story_id: "53-7"
jira_key: "none"
epic: "MSSCI-53"
workflow: "tdd"
---
# Story 53-7: Wire retriever into GamePromptComposer lore section — replace static _get_lore()

## Story Details
- **ID:** 53-7
- **Title:** Wire retriever into GamePromptComposer lore section — replace static _get_lore()
- **Jira Key:** none (Jira integration not available for this project)
- **Workflow:** tdd
- **Type:** refactor
- **Points:** 3
- **Stack Parent:** none (standalone story)

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-23T13:32:52Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23 | 2026-03-23T12:48:55Z | 12h 48m |
| red | 2026-03-23T12:48:55Z | 2026-03-23T12:51:15Z | 2m 20s |
| green | 2026-03-23T12:51:15Z | 2026-03-23T13:06:02Z | 14m 47s |
| review | 2026-03-23T13:06:02Z | 2026-03-23T13:32:52Z | 26m 50s |
| finish | 2026-03-23T13:32:52Z | - | - |

## Story Context

This story wires the LoreRetriever interface into GamePromptComposer, replacing the static _get_lore() method with retriever-based lore injection. The composer will accept a LoreRetriever at construction and call retrieve() to get relevant lore fragments instead of dumping all lore into every prompt.

**Predecessors completed:**
- 53-1: LoreFragment + LoreRetriever ABC
- 53-2: StaticLoreRetriever (drop-in default)
- 53-3: SQLite-vec lore store
- 53-4: EmbeddingLoreRetriever (sentence-transformers + search)
- 53-5: Auto-chunk genre pack lore at load time
- 53-6: LoreIndexWorker (async background indexing)

**Key Integration Points:**
- GamePromptComposer._get_lore() — currently returns all lore verbatim
- Constructor signature — add LoreRetriever parameter (default to StaticLoreRetriever for backward compat)
- retrieve() call — pass context (narrator state, world facts, player actions) as query
- Fragment formatting — integrate LoreFragment objects into prompt injection
- Tests — verify that retriever is called and fragments are included in output

## Sm Assessment

Story 53-7 is the integration story that makes the RAG lore pipeline live. It wires the LoreRetriever into GamePromptComposer, replacing static _get_lore() with retriever-based injection. All 6 predecessors are done — this is pure wiring. 3 points, refactor type, backward-compatible via StaticLoreRetriever default. Ready for RED phase.

## Delivery Findings

No upstream findings at this time.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

## Design Deviations

### Dev (implementation)
- **world_name prepended by composer, not retriever**
  - Spec source: context implied by existing test_game_prompt_composer test_lore_from_genre_pack
  - Spec text: "lore section must include world_name from genre pack"
  - Implementation: Composer prepends `World: {world_name}` to retriever fragments rather than adding world_name as a LoreFragment in StaticLoreRetriever
  - Rationale: Adding world_name to StaticLoreRetriever would break 9 existing static retriever tests (fragment count assertions). Composer-level handling keeps retriever contract clean.
  - Severity: minor
  - Forward impact: minor — if a future retriever needs to control world_name inclusion, composer logic may need adjustment

### Reviewer (audit)
- **world_name prepended by composer, not retriever** → ✓ ACCEPTED by Reviewer: Sound choice. Keeping world_name out of the retriever contract avoids coupling the retriever to genre pack structure. Composer-level prepend is the right layer for presentation-level concerns. Forward impact is minimal.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/prompt_composer.py` — Added `lore_retriever` kwarg to `GamePromptComposer.__init__`, defaults to `StaticLoreRetriever`. Added `player_input` kwarg to `compose_system_prompt`. Replaced `_get_lore()` call in VALLEY section with `retriever.retrieve()` call. Prepends `world_name` to fragment content for backward compat.

**Tests:** 113/113 passing (GREEN) — 21 new + 31 static retriever + 61 game prompt composer
**Branch:** feat/53-7-wire-retriever-into-composer (pushed)

**Handoff:** To review phase

## Delivery Findings

### Dev (implementation)
- **Improvement** (non-blocking): test_lore_injection.py has 37 pre-existing failures unrelated to this story — MagicMock game_state triggers `TypeError: '>' not supported between instances of 'MagicMock' and 'int'` in narrator.py:123 (inventory.gold comparison). Affects `tests/test_lore_injection.py` (needs proper game_state fixtures instead of bare MagicMock). *Found by Dev during implementation.*

### Reviewer (code review)
- **Improvement** (non-blocking): `_get_lore()` method at `sidequest/prompt_composer.py:801` is now dead code — no callers remain after retriever wiring. Affects `sidequest/prompt_composer.py` (remove dead method). *Found by Reviewer during code review.*
- **Improvement** (non-blocking): 3 unused imports in `tests/test_composer_lore_retriever.py:19` — `MagicMock`, `call`, `patch` from `unittest.mock`. Affects `tests/test_composer_lore_retriever.py` (remove unused imports, `ruff --fix` resolves). *Found by Reviewer during code review.*

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | findings | 3 unused imports | confirmed 1 (unused imports), deferred 0, dismissed 0 |
| 2 | reviewer-edge-hunter | N/A | Skipped | disabled | N/A | Disabled via settings |
| 3 | reviewer-silent-failure-hunter | N/A | Skipped | disabled | N/A | Disabled via settings |
| 4 | reviewer-test-analyzer | N/A | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | N/A | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Yes | findings | 5 | confirmed 1 (deferred import), dismissed 4 (pre-existing code outside diff scope) |
| 7 | reviewer-security | N/A | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | N/A | Skipped | disabled | N/A | Disabled via settings |
| 9 | reviewer-rule-checker | N/A | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (2 returned with findings, 7 disabled/skipped)
**Total findings:** 2 confirmed (both LOW), 4 dismissed (pre-existing outside diff), 0 deferred

### Rule Compliance

**Python review checklist (13 rules):**

| Rule | Applicable | Instances | Verdict |
|------|-----------|-----------|---------|
| #1 Silent exception swallowing | No | No try/except in diff | N/A |
| #2 Mutable default arguments | Yes | `player_input: str = ""`, `lore_retriever: LoreRetriever \| None = None` | COMPLIANT — all immutable defaults |
| #3 Type annotations at boundaries | Yes | `compose_system_prompt(player_input: str)`, `_assemble_sections(player_input: str)`, `__init__(lore_retriever: LoreRetriever \| None)` | COMPLIANT — all parameters annotated |
| #4 Logging | No | No logging in diff | N/A |
| #5 Path handling | No | No path ops in diff | N/A |
| #6 Test quality | Yes | 21 tests, all with specific assertions | COMPLIANT — no vacuous assertions, no wrong mock targets |
| #7 Resource leaks | No | No resource opening | N/A |
| #8 Unsafe deserialization | No | None in diff | N/A |
| #9 Async/await pitfalls | No | No async code in production diff | N/A |
| #10 Import hygiene | Yes | `LoreRetriever` runtime import (top-level), `StaticLoreRetriever` deferred import (in __init__) | COMPLIANT — runtime import justified (used for instantiation), deferred import avoids cycle |
| #11 Input validation | No | Internal boundary, no user input | N/A |
| #12 Dependency hygiene | No | No new deps | N/A |
| #13 Fix-introduced regressions | No | No fix commits | N/A |

### Devil's Advocate

What would break this code? Let me argue it's flawed.

**The retriever is synchronous but the future is async.** `retrieve()` is called synchronously in `_assemble_sections`. When `EmbeddingLoreRetriever` (story 53-4) is wired in — doing sentence-transformer inference and SQLite-vec search — this could block the event loop for 50-200ms per agent per turn. With 4 agents, that's 200-800ms of synchronous blocking in what should be an async pipeline. But: `compose_system_prompt` itself is synchronous, so making `retrieve()` async requires a signature change to the composer. This is an architectural concern for a future story, not a bug in this one.

**The `player_input` parameter is dead on arrival.** The orchestrator (line 444) composes system prompts at startup with no player_input. Per-turn context goes through `_build_agent_context`, not `compose_system_prompt`. So the retriever's contextual query capability — the whole point of RAG — is inert until the orchestrator is updated to recompose prompts per turn. However, the story's AC is about wiring the interface, not orchestrator integration. The parameter exists and works when called correctly (tested in AC5). This is documented scope, not a bug.

**No budget_tokens passthrough.** The composer calls `retrieve()` without `budget_tokens`, relying on the default (200). If a retriever returns fragments exceeding the attention budget, the composer blindly injects them. A future retriever could return 5000 tokens of lore and bloat the prompt. But: the retriever is responsible for respecting its own budget. The composer trusts the contract. This is defense-in-depth, not a correctness issue.

**`_get_lore()` is dead code but tests don't verify its removal.** No test asserts that `_get_lore()` is NOT called. A future refactor could accidentally wire it back. But: the method is private and unreferenced. Static analysis (grep) confirms no callers exist. The risk is theoretical.

**Retriever exception propagation.** If `retrieve()` raises, `compose_system_prompt` crashes. No graceful degradation. But: silent failure would be worse — an empty lore section would subtly degrade narrative quality without any signal. Failing loudly is the right choice for an internal component. The caller (orchestrator) can add try/except if needed.

**None of these arguments reveal a blocking issue.** The devil's advocate confirms: the code is correct within its stated scope.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** `player_input` → `compose_system_prompt` → `_assemble_sections` → `self._lore_retriever.retrieve(player_input, game_state, agent_name)` → fragments → `f.content` joined with `\n` → `lore_content` → `PromptSection(content=lore_content)` in VALLEY zone. Safe: no user input reaches eval/exec, content is embedded in XML section tags.

**Pattern observed:** [VERIFIED] Strategy pattern for retriever injection — `GamePromptComposer.__init__` accepts `LoreRetriever` ABC at `prompt_composer.py:383`, defaults to `StaticLoreRetriever` at line 395. Complies with dependency injection pattern. Evidence: `self._lore_retriever = lore_retriever` (line 392) for explicit, `StaticLoreRetriever(genre_pack.lore)` (line 395) for default.

**Error handling:** [VERIFIED] No exception swallowing. `retrieve()` call at line 593 propagates exceptions naturally. `_lore_enabled` guard at line 590 prevents calls when disabled. `self._lore_retriever is not None` guard at line 592 prevents NoneType errors. Evidence: `prompt_composer.py:590-603`.

**Wiring:** [VERIFIED] `compose_system_prompt` → `_assemble_sections` parameter threading at `prompt_composer.py:450→464→516→594`. `player_input` flows through all three method layers correctly. Evidence: parameter added at lines 450, 516; passed through at line 464; consumed at line 594.

**Backward compatibility:** [VERIFIED] All existing callers use keyword args (`genre_pack=...`). New `lore_retriever` param defaults to `None` (prompt_composer.py:383). When None and genre_pack exists, `StaticLoreRetriever` auto-created (line 393-395). Existing test `test_lore_from_genre_pack` (test_game_prompt_composer.py:330) still passes — "Testworld" appears via `World: {world_name}` prepend. 82/82 composer tests green.

**Null/empty inputs:** [VERIFIED] `genre_pack=None` → `_lore_retriever=None` → lore_content stays `""` (line 591-592 guard). Empty fragments → `if fragments:` False → empty lore (line 598). Empty `player_input` defaults to `""` (line 450).

**Security:** No user-controlled input reaches dangerous sinks. `player_input` is passed to retriever's query but never used in SQL, eval, or subprocess. Content is embedded in structured prompt sections. No injection vectors.

**[EDGE] boundary conditions:** Subagent disabled — assessed manually. `world_name` empty/None guarded at line 600. Fragment with empty content produces extra newline but no crash. N/A for this simple wiring.

**[SILENT] silent failures:** Subagent disabled — assessed manually. No try/except in diff. No suppression. `retrieve()` failures propagate. Clean.

**[TEST] test quality:** Subagent disabled — assessed manually. 21 tests across 7 ACs. `FakeRetriever` records all calls with full context dict. Specific value assertions throughout. No vacuous assertions. 3 unused imports (MagicMock, call, patch) — LOW.

**[DOC] documentation:** Subagent disabled — assessed manually. Docstrings intact. No stale comments. Test file docstring accurately describes purpose. Clean.

**[TYPE] type design:** Deferred import of `StaticLoreRetriever` in `__init__` (line 394) is a standard circular-import avoidance pattern. Other findings (unannotated `game_state`, `type(None)`) are pre-existing code outside this diff. 4 pre-existing findings dismissed — they belong to stories 53-1/53-2, not this PR.

**[SEC] security:** Subagent disabled — assessed manually. No injection vectors. No secrets handling. No tenant isolation concerns (single-player CLI). Clean.

**[SIMPLE] simplicity:** Subagent disabled — assessed manually. Implementation is 27 lines. Clean conditional flow. No over-engineering. Dead `_get_lore()` method is the only simplification opportunity (LOW).

**[RULE] rule compliance:** Subagent disabled — assessed manually. Full 13-rule Python checklist checked above. All applicable rules pass. No violations.

| Severity | Issue | Location | Action |
|----------|-------|----------|--------|
| [LOW] | Dead `_get_lore()` method | prompt_composer.py:801 | Cleanup in future story |
| [LOW] | 3 unused imports | test_composer_lore_retriever.py:19 | `ruff --fix` |

**No Critical or High findings. APPROVED.**

**Handoff:** To SM for finish-story