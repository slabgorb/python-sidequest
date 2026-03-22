# 32-15

## Problem

**Problem:** When a game session ended, the system tried to deliver the player's journey summary through an internal communication channel that had no listener — the message was silently dropped, and no one noticed because the summary was also being saved to a file separately.

**Why it matters:** Silent failures are invisible bugs. The code looked like it was doing something meaningful (notifying the player), but the notification went nowhere. This creates confusion for anyone reading the code, and the wrong-signature call had the potential to throw an error in a future refactor.

---

## What Changed

Think of it like a walkie-talkie system inside the game. When a session ended, the game tried to radio a summary to "the player" — but there was no one tuned to that frequency. The radio call was going into empty air.

The fix simply removed the dead radio call. The summary still gets written to a file (the part that actually works), and nothing else changes. We also removed the test that was checking whether the dead call happened — there's no point testing code that should never run.

---

## Why This Approach

Removing dead code is always the right call:
- It reduces confusion for future developers ("why is this here?")
- It eliminates a future crash risk if the channel signature ever changes
- The file-based save already captures the journey summary correctly — there was no gap in functionality

No replacement was needed. The working path (file write) was already there.

---
