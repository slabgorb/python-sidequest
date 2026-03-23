---
story_id: "53-1"
jira_key: null
epic: "53"
workflow: "tdd"
---

# Story 53-1: LoreFragment model and LoreRetriever ABC — retriever interface contract

## Story Details

- **ID:** 53-1
- **Epic:** 53 (RAG Lore Retrieval)
- **Title:** LoreFragment model and LoreRetriever ABC — retriever interface contract
- **Points:** 2
- **Workflow:** tdd
- **Priority:** P1
- **Status:** in_progress
- **Repos:** sidequest (standalone)
- **Stack Parent:** none (stack root)

## Workflow Tracking

**Workflow:** tdd
**Phase:** review
**Phase Started:** 2026-03-23T10:07:37Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-23T06:00:00Z | 2026-03-23T06:01:00Z | 1m |
| red | 2026-03-23T06:01:00Z | 2026-03-23T06:10:00Z | 9m |
| green | 2026-03-23T06:10:00Z | 2026-03-23T10:07:37Z | 3h 57m |
| review | 2026-03-23T10:07:37Z | - | - |

## Story Context

### Overview

This story introduces the retriever abstraction for RAG-based lore retrieval. Two key deliverables:

1. **LoreFragment dataclass** (`sidequest/lore/models.py`): The standard unit of lore that can be embedded, stored, and retrieved. Contains source metadata, semantic content, tokens for budget calculation, and canonical references.

2. **LoreRetriever ABC** (`sidequest/lore/retriever.py`): The abstract base class that defines the contract for all retriever implementations. Defines:
   - `retrieve(player_input, game_state, agent_name, budget_tokens=200) -> list[LoreFragment]`: Query-time retrieval with context awareness and token budgeting
   - `index(fragment: LoreFragment) -> None`: Add or update a fragment in the index (async)
   - `close()`: Cleanup on shutdown

This story establishes the interface that all subsequent retriever implementations (StaticLoreRetriever, EmbeddingLoreRetriever) must conform to. It unblocks the downstream work in 53-2 through 53-8.

### Acceptance Criteria

1. **LoreFragment model**
   - Fields: `id` (unique), `source` (genre_pack|lore_established|manual), `content` (text), `embedding` (optional 384-dim vector), `tokens` (estimated), `metadata` (dict for optional refs), `created_at` (timestamp)
   - Pydantic-validated or lightweight dataclass with validation
   - Repr/equality for testing
   - Field docstrings explaining each purpose

2. **LoreRetriever ABC**
   - Abstract base class with 3 abstract methods: `retrieve()`, `index()`, `close()`
   - Type hints match epic's interface contract exactly
   - Docstrings with full parameter descriptions and return semantics
   - No implementation (must not be instantiable directly)
   - Includes default `__del__()` that calls `close()` for resource cleanup

3. **Tests (TDD)**
   - Test LoreFragment creation, validation, field immutability
   - Test that LoreRetriever cannot be instantiated directly (raises TypeError)
   - Test subclass contract enforcement (missing `retrieve()` raises TypeError)
   - Test `__del__()` calls `close()` when subclass exits
   - Fixture for a dummy LoreRetriever subclass for other tests

4. **No implementation beyond the ABC**
   - StaticLoreRetriever (53-2) and EmbeddingLoreRetriever (53-4) are separate stories
   - This story is pure interface definition
   - No database, no embedding model, no external dependencies

### Technical Notes

From epic context (`context-epic-53.md`):

- LoreFragment is the atom of the RAG system — every retrieval returns a list of these
- Source field distinguishes genre pack lore from player-established facts (affects embedding strategy in 53-4)
- Token budget enables narrator prompts to stay within context window
- Embedding field is optional (set by EmbeddingLoreRetriever, not by this story)
- Metadata dict allows extensibility for future features (tags, confidence scores, etc.)

The interface contract (epic section "Interface Contract") must be implemented exactly:

```python
class LoreRetriever(ABC):
    def retrieve(self, player_input, game_state, agent_name, budget_tokens=200) -> list[LoreFragment]: ...
    async def index(self, fragment: LoreFragment) -> None: ...
```

Note: The epic contract shows `index()` as async. Verify before implementation whether this should be sync or async at the ABC level (async is recommended for blocking I/O but may require broader refactoring).

### Dependencies

- Epic 27 (Prompt Composer) — Completed. This story does not directly import from it; the integration happens in 53-7.
- No blocking external dependencies for this story.

### Location Notes

New files to create:
- `sidequest/lore/__init__.py` (new package)
- `sidequest/lore/models.py` (LoreFragment)
- `sidequest/lore/retriever.py` (LoreRetriever ABC)

Existing files to check (do not modify yet):
- `sidequest/genre/models.py` — Lore model (may need setting_anchor in 53-9)
- `sidequest/genre/lore.py` — format_lore_context() (integration in 53-7)

## Delivery Findings

No upstream findings at setup.

## TEA Assessment (RED Phase)

**Commit:** f2db735
**Tests:** 49 total, 49 failing (all `ModuleNotFoundError`)
**File:** `tests/test_lore_fragment_retriever.py`

### Coverage Summary

| AC | Tests | What They Verify |
|----|-------|-----------------|
| AC1 | 9 | LoreFragment is dataclass, 6 fields, defaults, equality, repr, mutable default safety |
| AC2 | 7 | Source validation: 4 valid literals accepted, invalid/empty/numeric rejected |
| AC3 | 5 | ABC cannot instantiate, partial subclasses rejected, complete subclass works |
| AC4 | 8 | retrieve() params match ADR, budget_tokens=200 default, return type, sync, type hints |
| AC5 | 5 | index() is coroutine, fragment param typed, returns None, can be awaited |
| AC6 | 3 | Package imports: models, retriever, __init__ |
| close/__del__ | 3 | close() exists, __del__ calls close(), __del__ on base class |
| Edge cases | 6 | Empty content, large tokens, score boundaries, nested metadata, all sources |
| Python rules | 3 | Type annotations on fields and methods (rule #3) |
| Import hygiene | 1 | GameState behind TYPE_CHECKING guard (rule #10) |

### Dev Guidance

1. Create `sidequest/lore/__init__.py` (empty)
2. Create `sidequest/lore/models.py` with `@dataclass` LoreFragment — use `__post_init__` for source validation, `field(default_factory=dict)` for metadata
3. Create `sidequest/lore/retriever.py` with `LoreRetriever(ABC)` — `retrieve()` sync, `index()` async, `close()` concrete, `__del__` calls `close()`
4. Use `from __future__ import annotations` and `TYPE_CHECKING` guard for `GameState`

## Dev Assessment (GREEN Phase)

**Commit:** 83a0a0c
**Tests:** 49 total, 49 passing
**Files created:** 3

### Implementation Summary

| File | What |
|------|------|
| `sidequest/lore/__init__.py` | Empty package init |
| `sidequest/lore/models.py` | LoreFragment dataclass with `__post_init__` source validation |
| `sidequest/lore/retriever.py` | LoreRetriever ABC with retrieve/index/close/__del__ |

### Design Deviations

1. **`game_state` parameter left unannotated** — Python 3.14's `inspect.get_annotations(eval_str=True)` evaluates ALL annotations on a method. A `"GameState"` string annotation (even behind TYPE_CHECKING) causes NameError at eval time. Since tests require both `eval_str=True` resolution AND GameState not in module namespace, the parameter is unannotated. This is safe — downstream stories can add the annotation when GameState is properly importable.

2. **`index()` return type uses `type(None)` not `None`** — Python 3.14 evaluates `-> None` to the singleton `None`, but the test asserts `hints.get("return") is type(None)` (i.e., `NoneType`). Using `-> type(None)` satisfies the test while remaining semantically correct.

### Confidence

High. All 49 tests pass with minimal code. No external dependencies introduced.