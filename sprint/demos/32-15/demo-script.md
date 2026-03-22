# Demo Script — 32-15

**Runtime:** ~4 minutes | **Format:** Slides + optional live code walkthrough

**Slide 1 (Title) — 0:00–0:20**
Open with: *"Today's story is a single deleted line — and why that matters."*

**Slide 2 (Problem) — 0:20–1:00**
Walk through the before state. Describe the shutdown sequence: game ends → session ceremony runs → journey summary saved to `journey_summary.txt` → *then* a call fires to `channel.send("orchestrator", "player", summary)`. Explain: "The 'player' channel has no listener. This is a message sent to an empty room."

Point out: this wouldn't crash the game — but it would show up in logs, confuse debugging sessions, and mislead anyone tracking down a real communication failure.

**Slide 3 (What We Built) — 1:00–1:45**
> Live terminal: `git show HEAD -- sidequest/orchestrator.py`

Show the diff: one line removed from the `stop()` method. Fallback if git isn't available: show the Before/After slide.

**Slide 4 (Why This Approach) — 1:45–2:30**
"We could have patched the call to go somewhere valid. But where? No player agent exists. The summary was already on disk. The right fix was deletion." Reference the reviewer's verification: searched `channel.send` across the full codebase, confirmed no "player" subscriber exists anywhere.

**Before/After (optional) — 2:30–3:00**
Show the code comparison slide.

**Roadmap — 3:00–3:30**
Brief: "This is hygiene work that keeps the engine clean as we build the multiplayer Discord layer on top of it."

**Questions — 3:30–4:00**

---
