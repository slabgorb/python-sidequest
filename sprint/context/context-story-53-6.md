---
parent: context-epic-53.md
workflow: tdd
---
# Story 53-6: LoreIndexWorker — async background queue for embedding and indexing during play

## Business Context

As players explore the world and the narrator establishes new lore facts (written to `GameState.lore_established`), those facts need to become searchable so future turns can retrieve relevant context. The problem: embedding is slow (~50-200ms per fragment), and doing it synchronously during the game loop would add perceptible latency to every turn where lore is established.

`LoreIndexWorker` solves this with an asyncio queue. Lore fragments are enqueued instantly and processed in the background — the game loop never waits. Players continue interacting while the worker quietly embeds and indexes each new fragment. By the time a fragment is likely to be queried (after the player revisits a topic), it will already be indexed.

This story is a prerequisite for 53-8 (which wires `apply_patch` → worker) and contributes to the overall RAG pipeline defined in `docs/adr-rag-lore-retrieval.md`. Without a non-blocking indexing path, every `lore_established` update would stall the game.

## Technical Guardrails

- **New file:** `sidequest/lore/worker.py` — the entire implementation lives here. Do not scatter logic across existing files.
- **No lore/ package yet:** Create `sidequest/lore/__init__.py` alongside `worker.py`. The package will later contain the retriever, store, and fragment model.
- **asyncio.Queue:** Use `asyncio.Queue` (unbounded, or with a large maxsize). The queue holds `LoreFragment` objects. Do not use threads or concurrent.futures — this is pure asyncio.
- **LoreFragment model:** Define in `sidequest/lore/worker.py` or a shared `sidequest/lore/models.py`. At minimum: `id: str`, `content: str`, `source: str`. This model will be imported by 53-8 (apply_patch) and 53-7 (retriever).
- **enqueue(fragment) is synchronous:** It must be callable from synchronous code (e.g., `state.apply_patch`). Use `queue.put_nowait()`. Never `await queue.put()` — that would block the caller.
- **Worker loop:** `async def _run_loop()` — dequeue with `await queue.get()`, embed, insert into store, call `queue.task_done()`. Loop forever until cancelled.
- **Embedding:** For V1, use a stub/placeholder embedding function in `worker.py` that can be swapped for a real implementation later. The worker must be designed so the embedding function is injectable (constructor arg or subclass hook).
- **Store:** For V1, the store can be a simple in-memory dict or a stub `lore_db` path holder. The interface must be compatible with the SQLite store planned in 53-10.
- **Error handling:** Wrap the embed+insert step in `try/except Exception`. On failure, log the error with `logging.getLogger(__name__).warning(...)` and call `queue.task_done()` — do NOT re-raise. The game must never crash because a background lore index failed.
- **asyncio.create_task:** `LoreIndexWorker.start()` calls `asyncio.create_task(self._run_loop())`. It must be called from within a running event loop (i.e., from async game init, not module import).
- **stop():** Provide an `async def stop()` method that cancels the background task and awaits it with `asyncio.CancelledError` suppressed. Called during game shutdown.
- **No direct import from orchestrator or game init yet:** That wiring is 53-8. The worker must be usable standalone in tests without any game infrastructure.
- **ADR reference:** `docs/adr-rag-lore-retrieval.md` — Phase 2/3 describes embedding retrieval. The worker is the indexing side of that pipeline.

## Scope Boundaries

**In scope:**
- `sidequest/lore/__init__.py` (empty or minimal)
- `sidequest/lore/worker.py` — `LoreIndexWorker` class with `enqueue()`, `start()`, `stop()`, `_run_loop()`
- `LoreFragment` dataclass or Pydantic model (id, content, source fields minimum)
- Stub embedding function (no real model required)
- TDD test suite: `tests/lore/test_worker.py`

**Out of scope:**
- Real embedding model integration (V2 — `docs/adr-rag-lore-retrieval.md` Phase 3)
- SQLite or ChromaDB store (53-10)
- Wiring into apply_patch (53-8)
- Wiring into GamePromptComposer (53-7)
- Retrieval logic (separate retriever class)
- Any UI or CLI surface

## AC Context

**AC1: enqueue() is non-blocking**
- Call `worker.enqueue(fragment)` from synchronous code without `await`. Must complete in < 1ms.
- Test: call `enqueue()` 1000 times in a loop, assert total time < 100ms without starting the worker loop.

**AC2: Worker loop processes enqueued fragments**
- After `worker.start()`, enqueue N fragments. Assert all N are processed (embedded + stored) within a reasonable timeout.
- Test: use `asyncio.Queue.join()` or a counter callback to verify all fragments processed. Use an async test (pytest-asyncio).

**AC3: Error in embed does not crash the worker**
- Configure the worker with an embedding function that raises `ValueError` on the second call.
- Enqueue 3 fragments. Assert: the first and third are processed successfully; the second's error is logged; the worker continues running after the failure.
- Test: mock `logging.warning` and assert it was called once.

**AC4: stop() shuts down cleanly**
- Call `worker.start()`, enqueue 1 fragment, await processing, call `await worker.stop()`. Assert the background task is done (not pending). Assert no asyncio warnings about pending tasks.

**AC5: LoreFragment has required fields**
- `LoreFragment(id="test-1", content="...", source="lore_established")` constructs without error.
- Accessing `.id`, `.content`, `.source` returns expected values.
- Fragment is importable from `sidequest.lore.worker` (or `sidequest.lore.models`).

**AC6: create_task is used (not asyncio.run or threading)**
- Inspect test coverage: confirm `asyncio.create_task` is called in `start()`. Ensure no `threading.Thread` or `concurrent.futures` usage in `worker.py`.

## Assumptions

- A running asyncio event loop is available when `start()` is called (guaranteed by game init and test fixtures using pytest-asyncio).
- The embedding function for V1 is a no-op stub; real embedding is deferred to a future story.
- `LoreFragment.id` uniqueness is the caller's responsibility — the worker does not deduplicate.
- The queue is unbounded for V1; back-pressure is not a concern at current lore volume (~200 entries).
- `sidequest/lore/` package does not conflict with any existing module named `lore` (currently `sidequest/genre/lore.py` is a module file, not a package — no conflict).
