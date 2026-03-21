# Demo Script — 30-9

**Pre-demo setup:** Have the game running in a terminal with a low-fantasy genre pack loaded. Have a second terminal showing the audio status panel. Ensure at least 2–3 player commands have been issued so the cache has data.

---

**Scene 1 — The Problem (Slide 2: Problem)**
*Timing: ~1 minute*

Say: "Before this change, the speculative pre-generation system was doing smart work in the background — predicting what music would be needed and loading it early. But from the player's perspective — and from ours — it was a black box."

Show the audio status panel from a **before** screenshot (no cache metrics visible). Point out that there's no indication of whether pre-loading succeeded or failed.

*Fallback: If live demo unavailable, show the before screenshot on Slide 2.*

---

**Scene 2 — What We Built (Slide 3: What We Built)**
*Timing: ~2 minutes*

Switch to the live game session. Type a player command:
```
> I search the abandoned mill for supplies
```

Point to the audio status panel in the UI. Show the updated mixer display, which now includes a line like:
```
Cache  87% hit  (14 / 16)
```

Say: "After every command, the panel updates. 14 out of 16 times, the pre-loader correctly predicted the next piece of music and had it ready to go. That's an 87% hit rate — no buffering, no delay."

Type a second command:
```
> I light a torch and examine the shelves
```

Watch the counter increment in real time.

*Fallback: Show the annotated screenshot on Slide 3 with the cache counter highlighted.*

---

**Scene 3 — Why It Matters (Slide 4: Why This Approach)**
*Timing: ~1 minute*

Say: "We put this number exactly where players and developers already look — the audio status widget. No extra screens, no log files. One number tells the whole story: is the prediction engine earning its keep?"

Point out that at 80%+ hit rate, players experience seamless audio transitions. Below 60% would flag a tuning problem worth investigating.

---
