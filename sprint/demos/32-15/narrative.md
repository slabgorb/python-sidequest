# 32-15

## Problem

**Problem:** A broken cleanup call existed deep in the game's shutdown sequence. When a session ended, the system tried to send a summary message to a "player" channel that doesn't exist — using the wrong calling convention. **Why it matters:** While this bug was harmless today (silent dead code), it represented a ticking maintenance hazard. As the codebase grows, dead code that calls nonexistent internal channels can mask real bugs and mislead developers debugging shutdown issues.

---

## What Changed

Imagine a stage manager at the end of a play who, after the curtain falls, tries to deliver the closing announcement to a microphone that was never plugged in. The announcement never plays, but nobody's sure if there's an audio problem or it just worked silently. We found that mic and removed the call entirely. The journey summary is still saved to disk — just not shouted into the void.

One line of code was deleted from the session shutdown sequence in `orchestrator.py`.

---

## Why This Approach

Simple is safer. The fix was a clean deletion rather than a rewrite because:

1. **No subscriber existed** — verified by searching the entire codebase. Nothing was listening on the "player" channel; fixing the signature would have been fixing a call that still went nowhere.
2. **The real delivery still worked** — the journey summary was already being written to a file on disk before the dead call. No functionality was lost.
3. **Dead code rots** — leaving it in place creates confusion for future agents and developers reading the shutdown flow.

---
