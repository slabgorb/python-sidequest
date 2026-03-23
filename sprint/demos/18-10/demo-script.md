# Demo Script — 18-10

**Setup before the demo:**
```bash
cd ~/Projects/sq-1
source .venv/bin/activate
python -m pytest tests/test_creation_mode_selection.py -v --tb=short
```

---

**Scene 1 — Title (Slide 1) [0:00–0:30]**

Open with: "Tonight I'm showing you something small but important — the front door to character creation."

---

**Scene 2 — Problem (Slide 2) [0:30–1:30]**

"Here's what it looked like before." Show the slide with a simple diagram: player launches game → first scene narration starts immediately. No choice.

"Every player got Quick Start whether they wanted it or not. We couldn't support new players differently from veterans."

---

**Scene 3 — What We Built (Slide 3) [1:30–3:00]**

Show the test output from the terminal command above. Point to the 21 green tests:

- "These 21 tests prove the three modes exist and behave correctly."
- "This one —" (point to `test_default_mode_is_quick_start`) "— confirms Quick Start is the default."
- "This one —" (point to `test_guided_fallback_message`) "— confirms Guided mode doesn't crash; it says 'coming soon.'"

*Fallback: if terminal unavailable, switch to Slide 3 and read the three mode names from the bullet list.*

---

**Scene 4 — Why This Approach (Slide 4) [3:00–4:30]**

"The mode lives with the character, not the screen. Here's why that matters." Walk through the bullet on the slide about serialization: "We can save the game and come back — the player's mode is remembered."

---

**Scene 5 — Before/After [4:30–5:30]**

*Before slide:* "Game starts → narration begins."
*After slide:* "Game starts → **mode prompt** → narration begins."

"It's one small gate. But it's the gate that makes the whole three-mode system possible."

---

**Scene 6 — Roadmap [5:30–6:30]**

"Quick Start is live. Guided and Freeform are next — that's where the story gets interesting."

---

**Scene 7 — Questions [6:30+]**

Open floor.

---
