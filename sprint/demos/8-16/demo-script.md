# Demo Script — 8-16

**Setup (before session):**
```bash
cd /Users/keithavery/Projects/sq-1
sidequest --genre low_fantasy
```
Have a saved game ready with audio files loaded (not placeholder 0-byte files).

---

**Slide 1: Title** — Open with: "We finished the audio dashboard this week. Let me show you what the game looks like now."

**Slide 2: Problem** (2 min)
- Pull up a screenshot of the old TUI with the blank AudioStatus panel.
- Point to the empty widget: "This panel existed but showed nothing. The audio was playing — you just couldn't see it."

**Slide 3: What We Built** (3 min)
- Launch the game live: `sidequest --genre low_fantasy`
- Load the saved session at the picker screen.
- Type a player action into the input bar (e.g., `examine the tavern`).
- **Point to the AudioStatus panel updating after the turn resolves.** Show: track name, mood tag, volume level, channel states.
- Say: "Every time you take an action, the audio panel refreshes. You can see the mood shift when the story does."
- *Fallback if live demo fails: Show Slide 3 screenshot of populated AudioStatus widget with mood "tense" and track "dungeon_ambience.mp3" visible.*

**Slide 4: Why This Approach** (2 min)
- Reference the diff stat: "316 of 347 lines are tests. The implementation itself was tiny — we just needed to connect existing pieces."
- Show the four-file change list: mixer, queue, orchestrator, app.

**Optional Before/After slide** (1 min)
- Side-by-side: blank panel vs. panel showing `mood: tense | track: dungeon_ambience | vol: 0.8 | ducked: false`

**Roadmap slide** (1 min)
- "This unblocks the final story in the epic — a full end-to-end TUI playtest."

**Questions**

---
