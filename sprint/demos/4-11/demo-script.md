# Demo Script — 4-11

**Total runtime: ~6 minutes**

**Scene 1 — Setup (0:00–0:30) | Slide 1: Title**
Open a terminal at full width (120+ columns). Launch the game with `sidequest`. Point out all five panels visible: narrative, party status, quest log, image panel, and the command input at the bottom.

**Scene 2 — The Problem (0:30–1:00) | Slide 2: Problem**
Resize the terminal to about 50 columns wide *before* this fix would have been in place. Reference the screenshot on slide 2 showing overlapping, unreadable text. Say: "This is what players on laptops or split-screen setups were seeing."

**Scene 3 — Live Resize Demo (1:00–3:00) | Slide 3: What We Built**
With the game running, slowly drag the terminal narrower:
1. At ~119 cols — image panel vanishes. "The decorative artwork steps aside first."
2. At ~79 cols — quest log collapses. "Secondary info disappears, story stays."
3. At ~59 cols — party status hides. "Now we're in essential-only mode."

Point out that the narrative text and command prompt never move or disappear.

*Fallback if live resize fails:* Switch to the Before/After slide showing side-by-side screenshots.

**Scene 4 — Combat Always Works (3:00–4:00) | Slide 3 continued**
Type `attack goblin` to enter combat. Resize to under 60 columns. Show that the combat action bar stays visible. "Even at minimum size, you can still fight."

**Scene 5 — Why This Approach (4:00–5:00) | Slide 4: Why This Approach**
Walk through the four breakpoint tiers on the slide. Emphasize: "Priority panels — story and input — are always on. Everything else is optional decoration."

**Scene 6 — Roadmap (5:00–6:00) | Roadmap Slide**
Hand off to roadmap discussion.

---
