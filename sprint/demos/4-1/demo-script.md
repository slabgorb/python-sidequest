# Demo Script — 4-1

**Total runtime:** ~5 minutes

**Slide 1 (Title) — 0:00–0:30**
Open with: "We're building an AI Dungeon Master. Today you're seeing the stage it performs on."

**Slide 2 (Problem) — 0:30–1:00**
Describe the before state: raw text scrolling in a terminal with no structure. No way to see party status, no dedicated input area, no space for images.

**Slide 3 (What We Built) — 1:00–2:30**
Run the live demo:
```bash
cd /Users/keithavery/Projects/sidequest
python -m sidequest
```
Point out each panel by name as it appears:
- Top-left large area: "This is where the story narrator writes — every piece of narration appears here as a scrolling log."
- Right sidebar: "Party status — health, level, who's in your group."
- Bottom input bar: "Type here to give commands to the DM."
- Right panel below party: "This will hold AI-generated scene art."
- Footer strip: "Info bar — hints, turn count, session info."

*If live demo fails:* Switch to Slide 3's screenshot showing the five-panel layout.

**Slide 4 (Why This Approach) — 2:30–3:30**
"We chose Textual because it lets us write CSS just like a website — resize your terminal and the panels reflow automatically." Show the CSS file briefly: `sidequest/ui/styles.css`. No need to read it; just gesture at it as "the single file that controls all visual layout."

**Roadmap Slide — 3:30–4:30**
Walk through what slots into each panel over the next sprints (see Roadmap section below).

**Questions — 4:30–5:00**

---
