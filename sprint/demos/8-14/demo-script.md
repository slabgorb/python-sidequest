# Demo Script — 8-14

**Pre-demo setup:** Have the game running in iTerm2 with a genre pack that includes image generation enabled. Have a second terminal open with the test suite ready.

---

**Slide 2: Problem**
*(~60 seconds)*
Open the game, create a character, and type a command like `look around`. Point to the image panel on screen — it's empty. Say: "The AI is generating a scene image right now. It finishes. And… nothing appears. The image gets computed and discarded. This is the problem we solved."

---

**Slide 3: What We Built**
*(~90 seconds)*
Restart the game with the fixed build. Create a character — point to the "Scene 1 of 5" counter in the top-right of the creation screen. Navigate forward one scene, show it update to "Scene 2 of 5." Make a choice you want to undo, click "Previous" — watch the counter drop back to "Scene 1 of 5" and the previous scene reload cleanly.

Complete character creation. In the main game, type: `I step into the forest clearing and look around.`

Point to the image panel as the "Rendering scene image..." loading text appears. Wait for the image to resolve and display. Say: "That's the scene the AI just described, visualized in real time."

*Fallback if image generation is slow or unavailable:* Switch to Slide 3 and show the before/after screenshot comparison instead.

---

**Slide 4: Why This Approach**
*(~45 seconds)*
Draw attention to the two-event-loop problem. Use the analogy: "The renderer was cooking on one stove, the screen was watching a different stove. We moved the rendering to the same stove as the display." No queue, no cross-thread handoff — the image travels in a straight line from renderer to panel.

---

**Before/After Slide (optional)**
Show side-by-side: left panel is blank image area with completed text narration; right panel shows the same scene with AI artwork filling the image panel at the top.

---

**Live terminal command for demo:**
```bash
sidequest
```
Then in the game:
```
I draw my sword and enter the tavern.
```

---
