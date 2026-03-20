# Demo Script — 19-32

**Slide 1 (Title):** Introduce the story — "Cleaning up the AI's briefing packets."

**Slide 2 (Problem):** 
- Walk through the prompt lifecycle: orchestrator assembles instructions → each agent receives them → agent responds → player sees output.
- Point to the moment the briefing packet is assembled. Say: "Right here, geography was being added twice. The `[LORE]` block already included it, and then the orchestrator appended it again as `[GEOGRAPHY]`."
- *Fallback if live demo fails:* Show Slide 2 with the before/after code snippet.

**Slide 3 (What We Built):**
- Open `sidequest/orchestrator.py` at line ~360 in the terminal:
  ```bash
  grep -n "GEOGRAPHY\|format_lore" sidequest/orchestrator.py
  ```
- Show `sidequest/genre/lore.py` to confirm geography is already in `format_lore_context()`:
  ```bash
  cat sidequest/genre/lore.py
  ```
- Point to line 24-25: "See — geography is right here, inside `[LORE]`."

**Slide 4 (Why This Approach):** Explain that the fix required zero new logic. The data was already going to the right place. We just stopped sending it twice.

**Before/After slide:** Show the raw prompt diff — old prompt with two geography blocks vs. new prompt with one clean `[LORE]` section.

**Roadmap slide:** Connect to the broader prompt efficiency work.

**Questions.**

---
