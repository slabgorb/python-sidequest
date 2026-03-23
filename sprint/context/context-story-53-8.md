---
parent: context-epic-53.md
workflow: tdd
---
# Story 53-8: Wire apply_patch lore_established additions to LoreIndexWorker queue

## Business Context

`GameState.lore_established` is the authoritative list of facts the narrator has established during play. It grows as the world_state agent appends new entries via `apply_patch`. These entries are the richest source of session-specific lore — they capture what actually happened in *this* campaign, not just what the genre pack says.

For RAG to work on player-generated lore, those entries must be indexed as they arrive. This story connects the two halves: when `apply_patch` extends `lore_established`, new entries are immediately pushed to `LoreIndexWorker`'s queue, where they are embedded and indexed in the background.

The result: a player asks about "the jade soldiers at the Ping Bridge" twenty turns after the narrator established that fact, and the retriever finds it because it was indexed within seconds of establishment.

## Technical Guardrails

- **Modify:** `sidequest/game/state.py` — the `apply_patch` method, specifically around line 445-448 where `lore_established` is extended.
- **Current lore_established patch logic (lines 445-448):**
  ```python
  if "lore_established" in patch:
      for entry in patch["lore_established"]:
          if entry not in self.lore_established:
              self.lore_established.append(entry)
  ```
  This is the exact insertion point. New entries are those that pass the `not in` deduplication check — only those should be enqueued.
- **Worker reference on GameState:** Add `lore_worker: LoreIndexWorker | None = None` to `GameState`. Use `ConfigDict(arbitrary_types_allowed=True)` (already present at line 68). Mark the field with `model_config` exclusion from serialization — the worker must NOT be serialized to state.json. Use `Field(default=None, exclude=True)`.
- **Pydantic exclusion:** `lore_worker: LoreIndexWorker | None = Field(default=None, exclude=True)`. This prevents `model_dump()` and JSON serialization from including the worker reference. Verify with a test that `state.model_dump()` does not contain a `lore_worker` key.
- **Fragment construction:** Convert each new `lore_established` string to a `LoreFragment`:
  ```python
  from sidequest.lore.worker import LoreFragment
  import hashlib
  fragment_id = "lore_established:" + hashlib.md5(entry.encode()).hexdigest()[:8]
  fragment = LoreFragment(id=fragment_id, content=entry, source="lore_established")
  ```
  Use a short hash suffix to ensure stable, reproducible IDs. Alternatively use sequential IDs (`lore_established:{len(self.lore_established)}`), but hash-based is more robust to reordering.
- **Enqueue call:** `self.lore_worker.enqueue(fragment)` — synchronous, non-blocking (as guaranteed by 53-6). Guarded by `if self.lore_worker is not None:`.
- **Import guard:** The `LoreFragment` import from `sidequest.lore.worker` must be inside the `if self.lore_worker is not None:` block or at the top of the file with a `TYPE_CHECKING` guard to avoid circular imports at module load time.
- **No changes to GameState serialization:** `lore_established` continues to serialize as `list[str]`. Only the worker field is excluded.
- **Worker is set externally:** Game init code (orchestrator or session startup) sets `game_state.lore_worker = worker` after constructing both. `GameState` does not construct the worker itself.
- **Do not modify:** `GameState.save()`, `GameState.load()`, or any other method. Only `apply_patch` and the field declaration change.
- **Also check line 676-679:** A second `lore_established` sync path exists:
  ```python
  # Sync lore to lore_established
  if lore_entry not in self.lore_established:
      self.lore_established.append(lore_entry)
  ```
  This path must also enqueue to the worker if one is set. Identify the method containing this code and add the same enqueue guard there.

## Scope Boundaries

**In scope:**
- `sidequest/game/state.py` — `lore_worker` field on `GameState`, `apply_patch` lore_established block, second lore sync path (~line 676)
- `LoreFragment` construction with hash-based IDs
- Serialization exclusion (`Field(default=None, exclude=True)`)
- TDD test suite: `tests/game/test_state_lore_worker.py`

**Out of scope:**
- Wiring the worker into orchestrator or game session startup (that's a separate integration step)
- Any changes to the lore_established serialization format
- Deduplication beyond what already exists in apply_patch
- Batch enqueuing for historical lore_established entries on load (53-10 handles seeding)
- Any retrieval logic

## AC Context

**AC1: New lore_established entries are enqueued**
- Set up a `GameState` with a mock `LoreIndexWorker`. Call `apply_patch({"lore_established": ["Ping Bridge predates the empire"]})`.
- Assert `mock_worker.enqueue` was called once with a `LoreFragment` whose `.content == "Ping Bridge predates the empire"` and `.source == "lore_established"`.

**AC2: Duplicate entries are NOT enqueued**
- Pre-populate `state.lore_established = ["Ping Bridge predates the empire"]`.
- Call `apply_patch({"lore_established": ["Ping Bridge predates the empire"]})`.
- Assert `mock_worker.enqueue` was NOT called (deduplication happens before enqueue).

**AC3: Worker is optional — no worker means no crash**
- Construct `GameState()` with no `lore_worker` (defaults to `None`).
- Call `apply_patch({"lore_established": ["new fact"]})`.
- Assert no exception raised. The entry is still added to `lore_established`.

**AC4: lore_worker is excluded from serialization**
- Construct `GameState(lore_worker=mock_worker)`.
- Call `state.model_dump()`. Assert `"lore_worker"` is NOT a key in the result.
- Call `state.model_dump_json()`. Assert the string does not contain `"lore_worker"`.

**AC5: Fragment IDs are stable and unique**
- Call `apply_patch` twice with different lore entries. Assert the two enqueued fragments have different IDs.
- Call `apply_patch` twice with the same lore entry. Assert `enqueue` is only called once (dedup guard prevents second call).

**AC6: Second sync path (line ~676) also enqueues**
- Identify the method containing the `lore_established` sync at line ~676. Trigger that path. Assert the worker is also called there.
- If the path is unreachable in tests, note it in the implementation comment.

**AC7: Existing apply_patch tests still pass**
- All existing `tests/game/test_state*.py` tests pass without modification.

## Assumptions

- `LoreIndexWorker` and `LoreFragment` from 53-6 are merged and importable.
- `GameState` already has `ConfigDict(arbitrary_types_allowed=True)` at line 68 — no additional config needed for the worker field.
- The `lore_worker` field does not interfere with `GameState.copy()`, `model_validate()`, or `model_validate_json()` — Pydantic excluded fields are omitted from these operations as well.
- Game init code (not in scope here) will set `game_state.lore_worker = worker` after construction; the pattern is the same as `game_state.on_event` callbacks.
