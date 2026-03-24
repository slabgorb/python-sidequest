# Demo Script — 57-19

**Total runtime:** ~6 minutes

---

**Scene 1 — Slide 1 (Title) | 30 seconds**

Open a browser with the game running at full desktop width (≥1200px). Nothing dramatic yet — this is the baseline every large-monitor player sees today. Say: *"This is what a player on a big screen sees right now. Today's story is about what happens when that screen gets smaller."*

---

**Scene 2 — Slide 2 (Problem) | 60 seconds**

Drag the browser window to approximately 900px wide — laptop territory. Without this story's changes, the party sidebar would have held its full 280px width, squeezing the narrative text into an unreadable column. Reference the before screenshot on the slide.

Say: *"A player on a 13-inch MacBook was getting roughly half the narrative space they should. The game's story is the product. Cutting the reading area in half isn't a layout inconvenience — it's a content problem."*

**Fallback:** If the resize demo is unstable, show the before/after screenshot directly and describe the pixel math verbally.

---

**Scene 3 — Slide 3 (What We Built) | 90 seconds**

Live demo sequence with the current build:

1. Start at full width (≥1200px). Point to the sidebar and the story panel side by side. *"Full sidebar, full story — desktop experience unchanged."*

2. Drag window to ~900px. Say nothing — let the transition speak. Then: *"Watch the sidebar — it just collapsed to an icon strip. The story panel just got wider. That happened live, while I was dragging."*

3. Drag below 768px. *"Now we're mobile. The sidebar is gone. The story owns the screen."*

4. Press **P**. The party panel slides in as a full-screen overlay. *"Your party is still one keypress away."* Press **P** or **Escape** to dismiss. *"And gone."*

**Fallback:** If live resize is unreliable in the demo environment, switch to the three-state screenshot slide showing Desktop / Tablet / Mobile side by side, and narrate the transitions from the still images.

---

**Scene 4 — Slide 4 (Why This Approach) | 60 seconds**

*"We didn't touch the game engine. Not one line of socket code, message state, or data wiring changed. We built the layout layer as its own component — clean separation. The 32 automated tests we wrote cover every breakpoint, every keyboard shortcut, every overlay edge case. Regressions get caught automatically going forward."*

Reference the two-sentence note on slide 4 about separation of concerns.

---

**Scene 5 — Before/After Slide | 30 seconds**

Three-column comparison: Desktop (sidebar full), Tablet (icon strip), Mobile (full narrative). If a physical device is available, open the game on a phone or tablet to close the loop. *"Same codebase, same session — three different devices, three appropriate layouts."*

---

**Scene 6 — Roadmap Slide | 60 seconds**

Be direct about the one known gap: *"The layout is fully built and tested. It is not yet wired into the live game screen — that's the next story. Think of today's delivery as the furniture arriving and being fully assembled. Putting it in the room is a one-story operation."*

Transition to roadmap discussion.

---
