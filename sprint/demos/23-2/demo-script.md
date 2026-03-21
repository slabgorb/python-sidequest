# Demo Script — 23-2

**Total runtime:** ~8 minutes

---

**Slide 1: Title** *(30 seconds)*
Introduce the story: "This is a bug fix that prevented the game from ever getting confused about where players are." No live demo yet — set the stage.

---

**Slide 2: Problem** *(90 seconds)*
Walk through the race condition visually using the diagram on the slide. Say: "Imagine two workers both start at exactly the same millisecond — one writing the new room, one painting the screen. The painter was faster. So every player move looked fine to the narrator but broke the map."

Fallback: If slide fails, draw the two boxes ("Location Updater" / "Screen Painter") on a whiteboard and draw an arrow showing the painter beating the updater.

---

**Before/After Slide** *(2 minutes)*
Run live terminal demo — type:

```bash
cd ~/Projects/sq-2
python -m pytest tests/test_world_state_patch_race.py -v --tb=short
```

Show the output: **14 tests, all green**. Point to:
- `TestRenderWaitsForStateUpdate::test_render_sees_updated_location_not_stale` — "This is the core race test. Before the fix, this failed every time."
- `TestMalformedJsonLogging::test_apply_state_update_logs_raw_output_on_failure` — "This proves that when the AI sends garbage, we now see what it sent."

Fallback: If pytest hangs, switch to **Slide 3** and show the test file code excerpt directly.

---

**Slide 3: What We Built** *(60 seconds)*
Three bullet points (see Slide Outline below). Walk through each one, then say: "The safety net is the key addition — even if the world-state AI crashes entirely, we read the story text and extract where the player ended up."

---

**Slide 4: Why This Approach** *(60 seconds)*
"We could have added locks and queues, but the simplest fix was just to await the one thing that had to happen first. One line of logic change, backed by 14 new tests."

---

**Roadmap Slide** *(90 seconds)*
Reference the upcoming work (see Roadmap section below).

---

**Questions Slide** *(open-ended)*

---
