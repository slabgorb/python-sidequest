# Demo Script — 8-11

**Before you present:**
- Have the app installed and ready to launch
- Have a screenshot or recording ready as fallback if live demo fails

**Slide 1 (Title) — 30 seconds**
Introduce the story: "Today we're looking at the character creation experience — the first thing every player sees."

**Slide 2 (Problem) — 60 seconds**
Describe the three pain points: no progress feedback, no ability to go back, game crash after creation. Ask the audience: "Have you ever filled out a long form, hit the wrong button, and had to start over?"

**Slide 3 (What We Built) — 90 seconds, live demo**
Run: `sidequest`

- Type a character name (e.g., "Aldric"), hit Enter
- Point to the top-right corner: **"Scene 1 of 5"** label is visible
- Make a choice on Scene 1 (e.g., select the first race option)
- Label updates to **"Scene 2 of 5"**
- On Scene 2, click **"Previous"** — screen rewinds to Scene 1, progress shows **"Scene 1 of 5"** again, your previous selection is gone
- Make a different choice and proceed to confirm your character
- The game loads successfully — no crash

*Fallback if demo fails: Show the before/after screenshots on Slide 5, narrate the flow.*

**Slide 4 (Why This Approach) — 60 seconds**
Explain the undo tracking in simple terms: "We taught the system to remember not just what you chose, but how you chose it — so it can cleanly erase exactly the right thing when you hit Back."

**Roadmap slide — 30 seconds**
"This sets the stage for animated transitions and a full scene history sidebar coming in the next sprint."

---
