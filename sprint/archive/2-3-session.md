---
story_id: "2-3"
jira_key: ""
epic: "2"
workflow: "tdd"
---
# Story 2-3: Agent Prompt Composition from Genre Pack

## Story Details
- **ID:** 2-3
- **Title:** Agent Prompt Composition from Genre Pack (3pts)
- **Workflow:** tdd
- **Stack Parent:** none
- **Dependencies:** 2-1, 2-2 (both DONE)

## Story Overview

Wire genre pack prompt extensions into the existing agents (narrator, combat, npc, world_state). Each agent's system prompt gets augmented with genre-specific tone and rules from prompts.yaml.

### Acceptance Criteria

- Given an active `GenrePack`, each agent's system prompt is the base prompt + the genre pack's prompt extension for that agent role.
- The `Orchestrator` constructor accepts an optional `genre_pack: GenrePack | None` parameter. When provided, it composes prompts before creating `ClaudeSession` instances.
- Each agent module (`narrator.py`, `combat.py`, `npc.py`, `world_state.py`) exports a `compose_prompt(base: str, extension: str) -> str` function.
- Prompt composition appends the extension under a `[GENRE CONTEXT]` header after the base prompt.
- When no genre pack is provided, agents use their existing base prompts unchanged (backward compatible).
- The hardcoded "Low fantasy" setting text in the base prompts remains as a fallback default. The genre pack extension overrides the tone, not the role instructions.

---

## Workflow Tracking

**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-15T15:42:54Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15 | 2026-03-15 | - |
| red | 2026-03-15 | 2026-03-15 | - |
| green | 2026-03-15 | 2026-03-15 | - |
| verify | 2026-03-15 | - | - |

## Delivery Findings

Agents record upstream observations discovered during their phase.
Each finding is one list item. Use "No upstream findings" if none.

**Types:** Gap, Conflict, Question, Improvement
**Urgency:** blocking, non-blocking

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->
### TEA (test design)
- No upstream findings during test design.

### TEA (test verification)
- No upstream findings during test verification.

## Design Deviations

Agents log spec deviations as they happen — not after the fact.
Each entry: what was changed, what the spec said, and why.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->
### TEA (test design)
- **Whitespace-only extension treated as empty**
  - Spec source: context-story-2-3, Technical Design
  - Spec text: "if not genre_extension: return base"
  - Implementation: Test asserts whitespace-only strings ("   ") are treated as empty, matching `if not genre_extension` truthiness but adding explicit edge case coverage
  - Rationale: Spec's `if not genre_extension` would pass whitespace through; test enforces stripping for robustness
  - Severity: minor
  - Forward impact: Dev must strip whitespace in compose_prompt, not just check truthiness
  - → ✓ ACCEPTED by Reviewer: Sound defensive choice. Whitespace-only extensions would produce a [GENRE CONTEXT] header with invisible content — stripping prevents this.

### Reviewer (audit)
- No undocumented deviations found. All 6 ACs are met. TEA's single documented deviation is accepted.

## TEA Assessment

**Phase:** finish
**Status:** GREEN confirmed

### Test Results
- **Story tests:** 35/35 passed (0.08s)
- **Full suite:** 348/348 passed (0.64s)
- **Regressions:** None

### Simplify Report

**Teammates:** reuse, quality, efficiency
**Files Analyzed:** 6

| Teammate | Status | Findings |
|----------|--------|----------|
| simplify-reuse | 6 findings | compose_prompt duplication (dismissed per spec), pre-existing format helper overlap |
| simplify-quality | 8 findings | unused `patch` import (fixed), pre-existing dead code and error handling |
| simplify-efficiency | 7 findings | compose_prompt duplication (dismissed per spec), pre-existing complexity |

**Applied:** 1 high-confidence fix (removed unused `patch` import from test file)
**Flagged for Review:** 0 medium-confidence findings (all medium findings are pre-existing code, not in scope)
**Noted:** 0 low-confidence observations in scope
**Reverted:** 0

**Dismissed findings rationale:**
- `compose_prompt` duplication across 4 agents: Spec explicitly mandates "Import compose_prompt from each agent module. Do not create a single generic compose_prompt in a shared utils module — each agent may diverge later."
- All `format_*_context` findings: Pre-existing code not modified by story 2-3.
- Channel import, silent JSON parse, orchestrator wiring: Pre-existing, out of scope.

**Overall:** simplify: applied 1 fix

**Quality Checks:** All passing (348/348)
**Handoff:** To Westley (Reviewer) for code review

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 1 lint (E741 `l` in test:165) | dismissed 1 — style preference in test, non-blocking |
| 2 | reviewer-edge-hunter | Yes | findings | 10 | confirmed 0, dismissed 10 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 5 | confirmed 0, dismissed 5 |
| 4 | reviewer-test-analyzer | Yes | findings | 6 | confirmed 1, dismissed 5 |
| 5 | reviewer-comment-analyzer | Yes | findings | 5 | confirmed 0, dismissed 5 |
| 6 | reviewer-type-design | Yes | findings | 5 | confirmed 0, dismissed 5 |
| 7 | reviewer-security | Yes | findings | 5 | confirmed 0, dismissed 5 |
| 8 | reviewer-simplifier | Yes | findings | 3 | confirmed 0, dismissed 3 |

All received: Yes
Total findings: 1 confirmed, 39 dismissed (with rationale), 0 deferred

### Finding Decisions

**Confirmed (include in assessment):**
1. [TEST] Missing empty-extension-with-genre-pack test — GenrePack with empty PromptExtensions strings is a valid scenario not explicitly tested at the Orchestrator level. The code handles it correctly (compose_prompt returns base unchanged), but no test proves this path. Low.

**Dismissed (rationale):**
- **Edge-hunter None-base guard (4):** `base` is always a module-level constant (e.g., `NARRATOR_SYSTEM_PROMPT`), never None. Type annotation `str` is the contract. Adding None guards to internal code is over-engineering.
- **Edge-hunter [GENRE CONTEXT] duplicate in extension (4):** Genre packs are developer-authored YAML loaded from local `genre_packs/` directory. Having the header substring in content is hypothetical and harmless to LLM.
- **Edge-hunter prompt length (1):** Claude CLI manages its own token limits externally.
- **Edge-hunter non-ASCII whitespace (1):** Python `str.strip()` handles Unicode whitespace. Finding is incorrect.
- **Silent-failure None-base (4):** Same as edge-hunter — module constants are never None.
- **Silent-failure no error handling (1):** `compose_prompt` is a pure string function that cannot fail with valid inputs. Inputs are guaranteed valid by Pydantic + module constants.
- **Test-analyzer cross-wiring (1):** `test_all_sessions_get_composed_prompts` uses identical defaults, but individual tests (`test_narrator_session_has_genre_extension` etc.) each use unique strings and verify the correct agent received its extension. Cross-wiring is caught.
- **Test-analyzer implementation-coupled strings (1):** Tests check AC6 ("base prompt preserved") — asserting exact base prompt phrases is the correct way to verify base content retention.
- **Test-analyzer copy-paste bodies (1):** Style preference for parametrization. Separate test classes per agent are clear and match the spec structure.
- **Test-analyzer vacuous assertions (1):** AC6 tests verify constants contain "low fantasy" — catches if someone removes the text. Not vacuous.
- **Test-analyzer independent compose (1):** Tests implementation detail, but it's low and harmless.
- **Comment-analyzer missing param docs (4):** 5-line functions with clear type annotations. Verbose docstrings would be over-documentation per project style.
- **Comment-analyzer missing __init__ docstring (1):** Constructor is straightforward with type-annotated params.
- **Type-design stringly-typed (3):** PromptExtensions is from story 2-1 (out of scope). Empty-string defaults with runtime guards is standard for optional text fields in Pydantic.
- **Type-design split validation (1):** Belt-and-suspenders (Pydantic defaults + compose_prompt guard) is fine. Not a bug.
- **Type-design agent newtypes (1):** Extreme over-engineering for four string fields.
- **Security prompt injection (5):** Genre packs are developer-authored local files in `genre_packs/`, within the trust boundary. Same trust level as source code. If an attacker can write genre pack YAML, they can modify Python source directly.
- **Simplifier duplication (1):** Per spec — "each agent may diverge later."
- **Simplifier verbose wiring (1):** 4 agents, 4 prompts. Current explicit code is clearer than a loop with indirection.
- **Simplifier import aliases (1):** Direct consequence of per-spec duplication.

## Reviewer Assessment

**Verdict:** APPROVED

**Data flow traced:** `GenrePack.prompts` (Pydantic `PromptExtensions`, fields default `""`) → `genre_pack.prompts.narrator` etc. (orchestrator.py:115-118) → each agent's `compose_prompt(base, ext)` → f-string `"{base}\n\n[GENRE CONTEXT]\n{ext}"` → `ClaudeSession.system_prompt` → written to `{name}_prompt.md` on disk → passed to `claude --system-prompt`. Safe: genre packs are trusted developer-authored content, Pydantic enforces string types, compose_prompt is a pure function.

**Wiring verified:** [VERIFIED] Orchestrator imports `compose_prompt` from each agent module (orchestrator.py:36-39), imports `GenrePack` under TYPE_CHECKING (orchestrator.py:44), accepts `genre_pack: GenrePack | None = None` (orchestrator.py:99), and composes all 4 agent prompts before creating ClaudeSession instances (orchestrator.py:108-127). Each session stores its composed prompt as `system_prompt` attribute, accessible for test assertions.

**Pattern observed:** [VERIFIED] Deliberate per-agent `compose_prompt` duplication across narrator.py:50, combat.py:54, npc.py:67, world_state.py:55. All implementations identical. Spec mandates this ("each agent may diverge later"). Session documents the rationale. TEA simplify report also dismissed this finding with the same reasoning.

**Error handling:** [VERIFIED] compose_prompt guards against empty/whitespace extensions (returns base unchanged). Orchestrator guards against None genre_pack (`if genre_pack:` at line 114). PromptExtensions defaults to `""` (Pydantic enforced). Belt-and-suspenders: no path leads to malformed prompts.

**Security analysis:** [VERIFIED] No injection vectors. Genre packs are local YAML files in `genre_packs/` — same trust boundary as source code. `yaml.safe_load` used by loader (story 2-1). No secrets, no user-controlled input in this path.

**Hard questions:**
- Null inputs? Impossible — module constants for base, Pydantic `str` defaults for extensions.
- Huge inputs? Claude CLI handles token limits externally.
- Race conditions? Each Orchestrator creates its own temp directory (orchestrator.py:102). Independent instances.
- What breaks? Nothing in scope. If someone passes `None` for `base`, they violated the type contract — Python doesn't enforce at runtime, but this is internal code, not a public API boundary.

**Confirmed observations (non-blocking):**

| Severity | Issue | Location | Note |
|----------|-------|----------|------|
| [LOW] | [TEST] No explicit test for GenrePack with empty extensions at Orchestrator level | `test_agent_prompt_composition.py` | Code handles correctly; coverage gap is minor |
| [LOW] | [EDGE] All edge cases dismissed — None base impossible (module constants), prompt length managed by Claude CLI | `agents/*.py:compose_prompt` | No actionable edge issues |
| [LOW] | [SILENT] No silent failures found — compose_prompt is a pure function, empty extensions return base cleanly | `agents/*.py:compose_prompt` | Belt-and-suspenders guards working correctly |
| [LOW] | [DOC] Docstrings are minimal but adequate for 5-line functions with typed signatures | `agents/*.py:compose_prompt` | Type annotations serve as documentation |
| [LOW] | [TYPE] PromptExtensions uses str defaults ("") — contract is clear at Pydantic boundary, out of scope (story 2-1) | `genre/models.py:55` | No type design issues in this diff |
| [LOW] | [SEC] No security issues — genre packs are developer-authored local YAML files, same trust boundary as source code | `orchestrator.py:115` | yaml.safe_load in loader (story 2-1) |
| [LOW] | [SIMPLE] compose_prompt duplication dismissed per spec ("each agent may diverge later") | `agents/*.py` | Deliberate design decision documented in session |

**No Critical or High issues.** Implementation is clean, well-tested (35 tests, all 6 ACs covered), backward compatible, and correctly wired.

**Handoff:** To Vizzini (SM) for finish-story

### Reviewer (code review)
- **Improvement** (non-blocking): Add test for Orchestrator with GenrePack that has empty prompt extension strings — verifies the belt-and-suspenders path where genre_pack exists but extensions are empty. Affects `tests/test_agent_prompt_composition.py`. *Found by Reviewer during code review.*
- No other upstream findings during code review.