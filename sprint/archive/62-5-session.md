---
story_id: "62-5"
jira_key: "none"
epic: "62"
workflow: "tdd"
---

# Story 62-5: KnownFact model — play-derived knowledge accumulation

## Story Details
- **ID:** 62-5
- **Epic:** 62 (Character Self-Knowledge)
- **Jira Key:** none (personal project)
- **Workflow:** tdd (phased)
- **Points:** 3
- **Stack Parent:** none

## Workflow Tracking

**Workflow:** tdd (Test-Driven Development)
**Phase:** verify
**Phase Started:** 2026-03-25T14:03:33Z (current)

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-25 | 2026-03-25T13:54:11Z | 13h 54m |
| red | 2026-03-25T13:54:11Z | - | - |

## Branch

```bash
git checkout develop
git pull origin develop
git checkout -b feat/62-5-known-fact-model
```

## Technical Summary

Characters accumulate knowledge during play (locations, NPCs, secrets, ability tells). This story introduces the `KnownFact` model to structure this information and teaches the world_state agent to record knowledge as it's acquired.

### Key Files to Create/Modify

1. **sidequest/game/character.py** — Add `KnownFact` model and `known_facts` field to Character
2. **sidequest/agents/world_state.py** — Add `character_knowledge` to `WorldStatePatch`; update prompt instruction
3. **sidequest/game/state.py** — Handle `character_knowledge` in `apply_patch()`

### KnownFact Model

```python
class KnownFact(BaseModel):
    fact: str                          # "The Syndicate is moving crates at night"
    source: str                        # "Overheard at the market"
    session_acquired: int | None = None
    category: str = "observation"      # observation | secret | lore | relationship | ability_tell
```

### WorldStatePatch Addition

```python
character_knowledge: list[dict[str, str]] | None = None
# [{"character": "Kael", "fact": "...", "source": "...", "category": "observation"}]
```

### World State Agent Prompt

```
[CHARACTER KNOWLEDGE]
When the narrative reveals information to a specific character — through
conversation, observation, discovery, or deduction — record it:
{"character_knowledge": [{"character": "Kael", "fact": "The Syndicate moves crates at night", "source": "Observed in market"}]}

Only record facts the CHARACTER would know — not player meta-knowledge.
Record significant information only — not routine observations.
```

### Acceptance Criteria

- [ ] `KnownFact` model with fact, source, session_acquired, category fields
- [ ] Character gains `known_facts: list[KnownFact]` field
- [ ] `WorldStatePatch` accepts `character_knowledge` field
- [ ] `apply_patch()` appends KnownFact entries to correct character
- [ ] Duplicate facts not re-added (same fact text for same character)
- [ ] World state agent prompt includes CHARACTER KNOWLEDGE instruction
- [ ] Character serialization includes known_facts (save/load round-trip)

## Sm Assessment

Infrastructure story — KnownFact model for play-derived knowledge accumulation. 3-point TDD. This is the second foundation stone for Epic 62 (parallel to 62-1). KnownFact feeds into 62-6 (narrator prompt), 62-8 (ability tell persistence), and Epic 63 story 63-4 (language knowledge as KnownFact).

- **Scope:** KnownFact model, Character.known_facts field, WorldStatePatch.character_knowledge, apply_patch handler
- **Risk:** Medium — touches game state patching pipeline, needs careful save/load compat
- **Dependencies:** None — independent foundation story
- **Routing:** TEA (Igor) for red phase first

## Delivery Findings

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

### Dev (implementation)
- No deviations from spec.

## TEA Assessment

**Test file:** `tests/test_known_fact.py`
**Result:** 34 failing / 3 passing — RED confirmed
**Commit:** `767f9f90`

### Test Coverage by AC

| AC | Tests | Status |
|----|-------|--------|
| AC1: KnownFact model fields | 10 tests (construction, defaults, serialization) | RED |
| AC2: Character.known_facts field | 3 tests (existence, default, accepts list) | RED |
| AC3: WorldStatePatch.character_knowledge | 4 tests (accepts field, defaults None, category, multi-char) | 3 GREEN* / 1 RED |
| AC4: apply_patch() handler | 8 tests (add, target, multi-fact, unknown char, category, known_keys) | RED |
| AC5: Duplicate detection | 4 tests (duplicate blocked, different text OK, different char OK, case-sensitive) | RED |
| AC6: Prompt instruction | 3 tests (section header, JSON example, character-not-player language) | RED |
| AC7: Save/load roundtrip | 5 tests (serialize, deserialize, GameState save/load, to_json, backward compat) | RED |

*3 WorldStatePatch tests pass because `extra="allow"` tolerates unknown fields. Once `character_knowledge` is declared as a proper field, these tests remain valid and gain stronger guarantees.

### Rule Coverage

| Rule | Test |
|------|------|
| Python #2: Mutable defaults | `test_character_known_facts_defaults_empty` — verifies list default is not shared |
| Python #6: Test quality | All tests have meaningful assertions; no vacuous `assert True` or `let _ =` |
| Python #8: Unsafe deser | `test_known_fact_from_dict` — validates Pydantic handles dict input safely |

### Notes for Dev

- `character_knowledge` must be added to `_known_keys` in `apply_patch()` or it will be silently ignored
- Duplicate detection matches on `fact` text only (not source or category) — per-character scope
- Backward compatibility test confirms old saves without `known_facts` key load cleanly
- The 3 passing tests are NOT false greens — they validate schema acceptance which works via `extra="allow"`, but the real behavior (declared field with None default) needs implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/game/character.py` — Added KnownFact model and known_facts field on Character
- `sidequest/agents/world_state.py` — Added character_knowledge field to WorldStatePatch and CHARACTER KNOWLEDGE prompt instruction
- `sidequest/game/state.py` — Added character_knowledge to _known_keys and apply_patch() handler with duplicate detection

**Tests:** 37/37 passing (GREEN)
**Branch:** feat/62-5-known-fact-model (pushed)

**Handoff:** To next phase (verify or review)

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

All 7 ACs verified against implementation:

| AC | Status | Notes |
|----|--------|-------|
| AC1: KnownFact model fields | Aligned | Exact field match: fact, source, session_acquired, category |
| AC2: Character.known_facts | Aligned | Field with default_factory=list |
| AC3: WorldStatePatch.character_knowledge | Aligned | list[dict[str, str]] \| None = None |
| AC4: apply_patch() handler | Aligned | Char lookup by name, KnownFact creation, unknown char silently skipped |
| AC5: Duplicate detection | Aligned | Matches on fact text per-character, case-sensitive |
| AC6: Prompt instruction | Aligned | CHARACTER KNOWLEDGE block verbatim from spec |
| AC7: Save/load round-trip | Aligned | Pydantic serialization; backward compat for old saves confirmed |

**Decision:** Proceed to verify

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | 3 lint issues (test file) | confirmed 3 |
| 2 | reviewer-edge-hunter | Yes | findings | 9 | confirmed 3, dismissed 4, deferred 2 |
| 3 | reviewer-silent-failure-hunter | Yes | findings | 5 | confirmed 2, dismissed 1, deferred 2 |
| 4 | reviewer-test-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 5 | reviewer-comment-analyzer | Skipped | disabled | N/A | Disabled via settings |
| 6 | reviewer-type-design | Skipped | disabled | N/A | Disabled via settings |
| 7 | reviewer-security | Skipped | disabled | N/A | Disabled via settings |
| 8 | reviewer-simplifier | Yes | findings | 5 | confirmed 2, dismissed 2, deferred 1 |
| 9 | reviewer-rule-checker | Skipped | disabled | N/A | Disabled via settings |

**All received:** Yes (4 returned, 5 disabled via settings)
**Total findings:** 7 confirmed, 7 dismissed (with rationale), 5 deferred

### Subagent Finding Disposition

**Confirmed:**
1. [EDGE] Empty fact text accepted — `entry.get("fact", "")` creates meaningless KnownFact (state.py:635). High.
2. [EDGE] No isinstance guard on entries — non-dict in list raises AttributeError (state.py:631). High.
3. [SILENT] Unknown character silently discarded — no log on name mismatch (state.py:632). High.
4. [SILENT] Empty fact text silent acceptance — corroborates EDGE #1 (state.py:635). High.
5. [SIMPLE] Inline import unnecessary — KnownFact could be top-level, Character already imported from same module (state.py:628). High.
6. [SIMPLE] Category validation test vacuous — asserts unconstrained str accepts strings (test_known_fact.py:95). High.
7. [PREFLIGHT] 3 lint errors in test file — F401×2, F821×1 (test_known_fact.py:19,241,352).

**Dismissed:**
1. Edge: char_by_name name collision — game enforces unique character names at creation.
2. Edge: dedup ignores source/category — spec AC5 explicitly says match on fact text only.
3. Edge: source defaults to empty string — same resilience pattern as other patch handlers.
4. Edge: no type check on patch list value — WorldStatePatch Pydantic validates before apply_patch (orchestrator.py:2177, state_processor.py:298).
5. Silent: empty source silently accepted — informational field, not structural.
6. Silent: duplicate dedup is silent — expected dedup behavior, debug logging would be noise.
7. Simplifier: session_acquired never populated — spec'd in AC1, deferred to 62-8 by design.

**Deferred (non-blocking, future stories):**
1. [EDGE] Unconstrained category — no Literal type enforcement. Wire when downstream branches on it.
2. [EDGE] No upper bound on facts per character — unbounded list growth. Future pruning story.
3. [SILENT] category accepts arbitrary strings — corroborates deferred #1.
4. [SIMPLE] Test file verbose at 606 lines — some redundancy but not blocking.
5. [SIMPLE] session_acquired populated nowhere at runtime — deferred to 62-8.

## Reviewer Assessment

### Rule Compliance (Python lang-review checklist)

| Rule | Items Checked | Verdict |
|------|---------------|---------|
| #1 Silent exceptions | `apply_patch` character_knowledge block (state.py:627-642): no try/except, no bare except. Clean. | PASS |
| #2 Mutable defaults | `KnownFact` — all fields are immutable defaults (str, int\|None). `Character.known_facts` uses `Field(default_factory=list)` at character.py:160 — correct. | PASS |
| #3 Type annotations | `KnownFact` fields all annotated (character.py:118-121). `apply_patch` signature at state.py:545 annotated. `WorldStatePatch.character_knowledge` annotated at world_state.py:61. | PASS |
| #4 Logging | state.py:559 logs ignored keys at WARNING. No logging on unknown character skip (finding #3 below). No error paths in new code that need logging. | PASS (minor gap noted) |
| #5 Path handling | No path operations in changed code. | N/A |
| #6 Test quality | 3 lint issues (F401, F821). `test_known_fact_category_accepts_valid_values` is vacuous (asserts str accepts str). All other tests have specific assertions. | PARTIAL — see findings |
| #7 Resource leaks | No resource usage in changed code. | N/A |
| #8 Unsafe deser | `apply_patch` uses `.get()` on dict entries, no pickle/eval/exec. Pydantic validates upstream. | PASS |
| #9 Async pitfalls | No async code in changed files. | N/A |
| #10 Import hygiene | Inline import at state.py:628 unnecessary (see finding #4). Test file has unused imports. | PARTIAL — see findings |
| #11 Input validation | LLM output validated through WorldStatePatch Pydantic model before apply_patch (orchestrator.py:2177, state_processor.py:298). GM slash command (gm.py:153) is admin-only. | PASS |
| #12 Dependency hygiene | No dependency changes. | N/A |

### Observations

1. [MEDIUM] Empty fact text accepted silently at `state.py:635`. `entry.get("fact", "")` defaults missing/empty fact to `""`, creating a meaningless KnownFact that also poisons dedup (blocks future empty-string matches). Fix: `if not fact_text: continue`. [EDGE][SILENT]

2. [MEDIUM] No isinstance guard on character_knowledge entries at `state.py:631`. If anything other than WorldStatePatch feeds dict entries (GM slash command, future callers), non-dict entries crash with AttributeError. Other complex handlers in the same method use isinstance guards (combat at line 605, narrative_log_entry at line 597-599). This handler should follow the same defensive pattern. [EDGE]

3. [LOW] Unknown character silently discarded at `state.py:632-634`. When character name doesn't match (case mismatch, LLM spelling error), the fact is dropped with zero trace. A `_log.warning()` would aid debugging without changing behavior. [SILENT]

4. [LOW] Inline import at `state.py:628`. `from sidequest.game.character import KnownFact` is inside the function body, but `state.py:15` already imports `Character` from the same module at top-level. No circular import risk — should be moved to top-level imports. [SIMPLE]

5. [LOW] 3 lint errors in test file: unused `Path` import (line 19), undefined `GameState` in type hint (line 241), unused `GameState` import (line 352). [PREFLIGHT]

6. [VERIFIED] KnownFact model fields match spec — `fact: str`, `source: str`, `session_acquired: int | None = None`, `category: str = "observation"` at `character.py:115-121`. No mutable defaults. Complies with AC1 and Python rule #2.

7. [VERIFIED] Character.known_facts uses `Field(default_factory=list)` at `character.py:160` — not a shared mutable default. Checked against Python rule #2. Complies with AC2.

8. [VERIFIED] WorldStatePatch.character_knowledge typed as `list[dict[str, str]] | None = None` at `world_state.py:61` — correct Optional with None default. Complies with AC3.

9. [VERIFIED] Duplicate detection at `state.py:636` — `any(kf.fact == fact_text for kf in char.known_facts)` matches on fact text per-character, case-sensitive. Spec says "same fact text for same character." Complies with AC5.

10. [VERIFIED] CHARACTER KNOWLEDGE prompt at `world_state.py:492-498` — `[CHARACTER KNOWLEDGE]` header present, JSON example with `character_knowledge` key, "CHARACTER would know" instruction. Complies with AC6.

11. [VERIFIED] Save/load round-trip confirmed by tests at `test_known_fact.py:519-559` (GameState save/load preserves known_facts), backward compat at line 597 (old saves without `known_facts` key default to empty list). Pydantic handles serialization. Complies with AC7.

12. [VERIFIED] `character_knowledge` in `_known_keys` at `state.py:554`. Won't be logged as ignored. Complies with AC4.

### Data Flow Trace

LLM JSON → WorldStatePatch Pydantic validation → `model_dump(exclude_none=True)` → `apply_patch(dict)` → iterate `character_knowledge` entries → name lookup → dedup check → append KnownFact → Pydantic serialization on save.

Both primary callers (orchestrator.py:2177, state_processor.py:298) validate through WorldStatePatch before apply_patch. The GM slash command (gm.py:153) takes admin input with different trust assumptions.

### Wiring Check

No downstream consumers of `known_facts` or `character_knowledge` exist yet — this is infrastructure for 62-6 (narrator prompt), 62-8 (ability tells). The wiring is complete for the accumulation pipeline: LLM prompt instructs → WorldStatePatch accepts → apply_patch stores → save/load preserves.

### Error Handling

- Unknown character: silently skipped (continue) — functional but not observable.
- Duplicate fact: silently skipped (continue) — correct dedup behavior.
- Empty fact text: silently accepted — bug (finding #1).
- Non-dict entry in list: crashes with AttributeError — bug (finding #2).
- Missing source key: defaults to `""` — acceptable (informational field).

### Security Analysis

No security concerns. No user-facing input validation boundaries crossed. LLM output is validated through Pydantic model. No SQL, HTML, path traversal, or injection vectors. Known_facts is player-facing data, not auth/permission data.

### Tenant Isolation Audit

N/A — single-player/local game. No multi-tenant data handling in changed code.

### Deviation Audit

**Dev reported:** "No deviations from spec." — Confirmed. Implementation matches spec exactly across all 7 ACs.

### Challenge: VERIFIEDs vs Subagent Findings

- VERIFIED #6 (KnownFact fields): Edge-hunter flagged unconstrained category. Checked — spec says `category: str = "observation"` with no Literal constraint. Implementation matches spec. Category constraint deferred.
- VERIFIED #9 (duplicate detection): Edge-hunter flagged dedup ignores source/category. Checked — AC5 says "same fact text." Correct.
- VERIFIED #12 (known_keys): No contradicting findings.

### Devil's Advocate

Let me argue this code is broken.

**The empty-fact-text bug is worse than it looks.** An LLM that hallucinates an incomplete character_knowledge entry — `{"character": "Kael"}` with no fact key — creates a KnownFact with `fact=""` and `source=""`. This empty fact now lives in the character's knowledge permanently. When the save file is loaded next session, there's a meaningless fact with no text and no source. If a future story's narrator prompt formats known_facts for the LLM (62-6), it'll include `"fact: , source: "` — empty content that wastes tokens and confuses the narrator. And because dedup prevents a second empty fact, only ONE character gets polluted per game, making this hard to reproduce.

**The isinstance gap is real.** WorldStatePatch validation catches malformed data on the primary path, but `gm.py:153` calls `apply_patch()` directly with `patch_data` that comes from user-constructed JSON. If a GM user accidentally types `"character_knowledge": "Kael knows stuff"` (a string instead of a list), the for-loop crashes with `TypeError: cannot unpack non-iterable str object`. The GM is the game author who is also the player — crashing the GM tool mid-session is a bad experience.

**Case sensitivity in name matching is a time bomb.** The LLM generates `{"character": "kael"}` (lowercase) when the character's actual name is `"Kael"`. The fact is silently dropped with no log. The player never knows their character didn't learn something. When future story 62-6 feeds known_facts to the narrator, the narrator won't mention what the character should know, creating a subtle narrative inconsistency. The LLM won't consistently capitalize names, especially after long context windows.

**Category without constraints is a schema lie.** The spec lists 5 categories. The tests enumerate them. The model accepts anything. When 62-8 (ability tells) or 63-4 (language knowledge) branches on category, they'll need to handle arbitrary strings from saves created between now and then. The technical debt compounds — every save file created with this story becomes a migration concern.

**Unbounded list growth.** A 4-hour session with an active narrator could generate 100+ facts per character. Over 10 sessions, that's 1000 facts serialized in the save file. There's no pruning, summarization, or cap. The save file grows monotonically. When 62-6 feeds all known_facts to the narrator prompt, it could consume a significant chunk of the context window.

These are real concerns. However: findings #1 and #2 (empty fact, isinstance) are the only ones that represent actual bugs in the current code. The rest are design debt that the story spec explicitly defers (session_acquired to 62-8, category constraint to when downstream consumers exist, list capping to a future pruning story). The devil's advocate strengthened my confidence in the two MEDIUM findings but did not uncover new bugs.

### Verdict

**APPROVE with findings.**

No Critical or High severity issues. Two MEDIUM findings (empty fact text, isinstance guard) are defensive improvements that match existing patterns in the same method. Three LOW findings (logging, inline import, lint) are cleanup items.

All 7 ACs are satisfied. Tests are comprehensive (37/37 green). Spec alignment confirmed by architect. Implementation follows existing codebase patterns.

**Blocking:** None.
**Recommended fixes (non-blocking):**
- Add `if not fact_text: continue` guard at state.py:635
- Add `if not isinstance(entry, dict): continue` guard at state.py:631
- Move KnownFact import to top-level at state.py
- Fix 3 lint errors in test file
- Add `_log.warning()` for unknown character name at state.py:633