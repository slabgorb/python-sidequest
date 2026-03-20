# Demo Script — 25-2

**Total time: ~8 minutes**

**Scene 1 — Title (0:00–0:30)**
*Slide 1: Title*
Open with: "Today we're closing the loop on session persistence — save, load, and auto-save are all wired and working."

**Scene 2 — The Problem (0:30–2:00)**
*Slide 2: Problem*
Describe the three broken states. Show the before behavior verbally: "Before this fix, typing `/save` did nothing. Auto-saves went somewhere the UI couldn't find them. And loading a game left the AI confused about what world it was in."

**Scene 3 — What We Built (2:00–3:30)**
*Slide 3: What We Built*
Summarize the three fixes: command routing, orchestrator reinit, auto-save subdirectory. Keep it to one sentence each.

**Scene 4 — Live Demo: Save a Session (3:30–5:30)**
*Slide 3 (live terminal)*
Run the game:
```bash
sidequest
```
Start a quick session, then type `/save` in the command input. Show the session picker screen opening. Enter a save name (e.g., `"sunday-campaign"`). Confirm the file appears at:
```
saves/sunday-campaign/state.json
saves/sunday-campaign/metadata.json
```
**Fallback:** If the terminal fails, show Slide 3 and describe: "The `/save` command now pushes the session picker screen, which writes two files — state and metadata — into a named subdirectory."

**Scene 5 — Live Demo: Load a Session (5:30–7:00)**
*Slide 3 (live terminal, continued)*
From a fresh game start, type `/load`. Show the session picker listing `sunday-campaign` and the auto-save (`autosave`). Select `sunday-campaign`. Show the party status panel and quest log refreshing with the loaded data. Point out that the AI narrator is now aware of the loaded state.
**Fallback:** Show Before/After slide with the two behaviors described.

**Scene 6 — Roadmap (7:00–7:30)**
*Roadmap slide*
"This unlocks multi-session campaigns. Next up is the multiplayer Discord layer."

**Scene 7 — Questions (7:30–8:00)**
*Questions slide*

---
