# Demo Script — 38-10

**Setup:** Have a terminal open in the sidequest project directory. Have the test suite and a running game session ready.

**Slide 2: Problem** *(~1 min)*
Walk through what the player experience was: "You type 'look around.' Nothing happens. The spinner spins. The narrator never speaks." Optional: show the old code path — grep for `content_block_delta` in git history to show what the parser was looking for.

**Slide 3: What We Built** *(~2 min)*
Show the fix live:
```bash
python -m pytest tests/test_send_streaming_cli.py -v
```
All 12 tests should pass. Point out the test names — they read like a spec: `test_first_message_includes_verbose_flag`, `test_assistant_event_yields_text`, `test_stale_session_resets_and_retries`.

**Slide 4: Why This Approach** *(~1 min)*
Point to the orchestrator at `sidequest/orchestrator.py` around line 344–360. Show the `--verbose` flag next to `--output-format stream-json`. Then show the event parser at line 382 — the `event.get("type") == "assistant"` check.

**Before/After Slide** *(~1.5 min)*
"Before this fix, if you ran the game, the narrator would receive your action and generate a response — but zero words would reach the screen. After the fix, narration streams in chunk by chunk, the way it was designed to."

**Fallback:** If the live test run fails, go to Slide 3 and show the test file `tests/test_send_streaming_cli.py` — specifically `TestAssistantEventParsing` — to demonstrate the expected behavior as documented in code.

---
