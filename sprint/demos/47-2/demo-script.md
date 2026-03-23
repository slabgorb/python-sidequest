# Demo Script — 47-2

**Setup:** Have the game client running with a character at the exploration phase. Main input bar is visible at the bottom.

---

**Scene 1 — Slide 2: The Problem (30 sec)**

Point at the single input bar. Say: *"Before today, everything you type here goes to the whole table. There was no whispering."* Type `I examine the locked chest` and hit Enter. Watch it broadcast. *"The rogue can't palm the ruby. The spy can't signal the Narrator privately. That's the problem."*

---

**Scene 2 — Slide 3: What We Built (60 sec)**

Type `I examine the locked chest` again in the action field but **don't submit yet**.

Say: *"Now, press Shift+Enter."* Press it. The italic field appears: *Note to Narrator...*

Type into the note field: `I'm palming the ruby when no one's looking`

Say: *"This note is private. The table sees my action. The Narrator sees both."* Hit Enter.

Show the Narrator console (or server log) to confirm the WebSocket payload includes both fields:
```json
{"type": "PLAYER_ACTION", "payload": {"action": "I examine the locked chest", "aside": "I'm palming the ruby when no one's looking"}}
```

*Fallback if server not running: show the slide screenshot of the payload JSON.*

---

**Scene 3 — Slide 3 continued: Escape to dismiss (30 sec)**

Press Shift+Enter again to reopen the note field. Type something. Say: *"Changed your mind? Escape."* Press Escape. Field collapses, text clears, cursor returns to the main input. *"No accidental sends. No ghost messages."*

---

**Scene 4 — Slide 4: Why This Approach (30 sec)**

Point at the demo. *"Hidden by default — zero noise for the 90% of turns that are public. One shortcut to open, Escape to close. The secret travels with the action in the same packet — the Narrator always gets the full picture."*

---
