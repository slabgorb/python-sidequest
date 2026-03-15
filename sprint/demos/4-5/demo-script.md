# Demo Script — 4-5

**Total runtime: ~8 minutes**

---

**Scene 1 — Set the Stage (Slides 1–2, 0:00–1:00)**

Open with Slide 1 (Title). Say: "Today we're showing the moment Sidequest went from a pretty picture to an actual game." Move to Slide 2 (Problem). Describe the walkie-talkie analogy — beautiful UI, no connection to the AI.

---

**Scene 2 — The Old World (Slide 2 fallback, 1:00–1:30)**

If running live demo, skip this. If demo fails at any point, return to Slide 2 and describe: "Before this story, a player could type a command and the input field would just sit there. No response. The narrative panel stayed blank."

---

**Scene 3 — Live Demo: The Full Game Loop (Slide 3: What We Built, 1:30–5:00)**

Switch to terminal. Run:

```bash
sidequest
```

Wait for the game to load. The UI should display the narrative panel, party status (Thrain and Elara visible with HP), and the command input at the bottom.

Type exactly:
```
I draw my sword and charge at the nearest goblin
```
Press Enter. Point out:
- The input box clears immediately (clean UX)
- The narrative panel populates with the DM's response within 1–2 seconds
- The speaker label "**DM:**" appears before the text
- Watch the party status panel — if Thrain takes a hit, his HP number updates live

Type next:
```
Elara tries to persuade the hobgoblin captain to stand down
```
Point out that this is a different type of action (social/NPC) and the orchestrator routes it to the NPC specialist agent — same interface, different AI handling it.

Type next:
```
We search the room for traps
```
This goes to the narrator agent. All three command types, same input box, transparent routing.

**If the live demo fails at startup:** Go to Slide 3, show the architecture diagram of the command flow, and describe the three routing paths verbally.

---

**Scene 4 — Error Resilience (Slide 4: Why This Approach, 5:00–6:00)**

In terminal, still in the app (or restart if needed). Explain: "We also handle failures gracefully." No need to demo this live — describe it from Slide 4: "If the AI agent returns an error, instead of crashing, the game displays a message in the story panel like: *'The dungeon master seems momentarily distracted...'* — the player stays in the experience."

---

**Scene 5 — Roadmap (Roadmap Slide, 6:00–7:30)**

Transition to roadmap slide. "This wiring is the foundation. Everything we build from here — voice narration, scene images, multi-player — all flows through this exact pipeline."

---

**Scene 6 — Questions (Questions Slide, 7:30–8:00)**

Open floor.

---
