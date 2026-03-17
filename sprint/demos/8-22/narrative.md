# 8-22

## Problem

**Problem:** The game's AI engine was starting a new "engine room" every single time a player typed a command, then immediately throwing it away. **Why it matters:** This pattern is like hiring a new crew, spinning up the ship's engine, running one nautical mile, then firing everyone and shutting down — for every command. It created hidden crash risks (two engines fighting for the same controls), wasted overhead, and made the code fragile and hard to test.

---

## What Changed

Imagine you have a conveyor belt (the game's event loop) moving items through a factory. The old code would stop the belt, hire a temp worker to start a *second* belt, run one item through that, then shut it down — every single time. The new code just puts the item directly on the existing belt and lets it ride.

Concretely: three places in the codebase were using a pattern called `asyncio.to_thread(lambda: asyncio.run(...))` — spawning a throwaway worker thread just to launch a throwaway async engine inside it. All three were replaced with a single `await` call that uses the engine that's already running.

---

## Why This Approach

The old workaround existed because the AI orchestrator's method wasn't marked as `async` yet — so callers had to awkwardly spin up a new event loop to call it. Once the orchestrator was properly declared async, the workaround became not just unnecessary but actively harmful (Python raises a hard crash if you try to start a second event loop inside a running one). The fix is the simplest possible: mark the method correctly, then call it the simple way. No threads, no lambdas, no throwaway engines. Simpler code is safer code.

---
