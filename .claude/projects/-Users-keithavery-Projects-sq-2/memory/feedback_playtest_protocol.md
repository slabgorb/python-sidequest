---
name: feedback_playtest_protocol
description: Playtest protocol — blockers get immediate fix, non-blockers get async team and playtest continues
type: feedback
---

During playtesting: blockers stop everything, get fixed immediately (spawn dev, rebuild, move on). Non-blocking bugs get noted and an async team spawned to fix them while playtest continues.

**Why:** Playtest time is precious — can't waste it waiting on non-critical fixes, but also can't build lore if blocked.

**How to apply:** On any bug during playtest, immediately classify as blocking or non-blocking. Blocking = stop + fix + restart. Non-blocking = log it + spawn background agent + keep playing.
