# Demo Script — 8-22

**Total runtime: ~8 minutes**

---

**Scene 1 — Title (Slide 1) | 30 seconds**
Open the deck. Say: "This is a small story with a big safety payoff. We removed a ticking time bomb from the game loop."

---

**Scene 2 — Problem (Slide 2) | 90 seconds**
Reference Slide 2. Walk through the before-state verbally:

> "Every time a player typed a command — 'go north', 'attack the goblin' — the game was secretly spinning up a brand-new async engine, running one call, and destroying it. Python explicitly forbids doing this from inside a running engine. We were getting away with it because we routed through a worker thread first. That's the `asyncio.to_thread(lambda: asyncio.run(...))` pattern you see here."

Point to the red-highlighted before code on slide 2.

**Fallback:** If slides aren't loading, open the terminal and run:
```bash
git show b67fa8b -- sidequest/ui/app.py | grep -A5 "asyncio.to_thread"
```
This will show the exact three-line anti-pattern in the git history.

---

**Scene 3 — What We Built (Slide 3) | 60 seconds**
Reference Slide 3. Show the after state:

> "The new code is one line. `await self.orchestrator.handle_player_input(command)`. That's it. Same result, no throwaway engine, no thread, no lambda."

Live terminal command:
```bash
git show 74fde8f -- sidequest/ui/app.py | grep -A2 "_handle_command"
```

---

**Scene 4 — Why This Approach (Slide 4) | 60 seconds**
Reference Slide 4. Say:

> "We didn't add anything. We removed the workaround that was papering over a missing `async` declaration. Once the orchestrator was declared properly async, the workaround became wrong."

---

**Scene 5 — Before/After (Slide 5) | 90 seconds**
Reference the Before/After slide. Live terminal:
```bash
python -m pytest tests/test_async_refactor_8_22.py -v --tb=short 2>&1 | tail -20
```

Expected output: 9 tests pass, 0 failures. Highlight these specific test names:
- `test_no_nested_asyncio_run_in_app` — proves the anti-pattern is gone from `ui/app.py`
- `test_handle_turn_does_not_nest_event_loops` — proves the GameLoop won't crash at runtime
- `test_lambda_asyncio_run_absent` — proves the exact dangerous pattern is removed

**Fallback:** If pytest fails to import, show the diff screenshot on Slide 5 instead and say "the test suite validates this statically by reading the source code — no runtime required."

---

**Scene 6 — Roadmap (Slide 6) | 60 seconds**
Reference Slide 6. Say: "This unblocks the next two stories — adding a real async streaming response from the AI agents, and wiring up multiplayer state sync. Neither of those is safe to build on top of the old pattern."

---

**Scene 7 — Questions (Slide 7) | Open**

---
