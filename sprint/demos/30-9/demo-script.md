# Demo Script — 30-9

**Total runtime: ~5 minutes**

**Scene 1 — Title (Slide 1, 0:00–0:30)**
Open with the game running in a terminal. No live interaction yet. Say: "Everything you're about to see is running locally — no cloud, no API calls."

**Scene 2 — Problem (Slide 2, 0:30–1:30)**
Switch to Slide 2. Walk through the problem: the pre-generation engine was doing work invisibly. Show the *before* state: audio status bar with no cache information. Say: "You could hear the results — fast audio — but you couldn't see the engine."

**Scene 3 — What We Built (Slide 3, 1:30–3:00)**
Live demo. In the running game terminal, type a player command:
```
go north
```
After narration completes, point to the bottom status bar. The cache line should read something like:
```
Cache: 83% (10/12)
```
Say: "That number updates after every command. It tells us how often the pre-generation engine had audio ready before we needed it."

Type a second command:
```
examine the door
```
Point to the updated percentage. "It ticks up as the session warms up."

*Fallback if live demo fails:* Switch to Slide 3 and show the screenshot of the status bar with the Cache line highlighted.

**Scene 4 — Why This Approach (Slide 4, 3:00–4:00)**
Return to slides. "We didn't add a debug panel or a log file. We wired one new number into the status bar players already see. Eleven automated tests cover the display logic, including the edge case where you've played zero turns and the math would otherwise divide by zero."

**Scene 5 — Roadmap (Roadmap Slide, 4:00–4:45)**
"This completes Epic 30. Every piece of the speculative audio pipeline is now built and visible. Next we focus on gameplay experience improvements in Epic 31."

**Scene 6 — Questions (Questions Slide, 4:45–5:00)**

---
