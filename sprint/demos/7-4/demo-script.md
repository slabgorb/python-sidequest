# Demo Script — 7-4

**Pre-demo setup (before presenting):**
```bash
cd /Users/keithavery/Projects/sq-1
python -m pytest tests/test_combat_roundtrip.py -v --tb=short
```
Confirm all 38 tests pass. Keep this terminal window open.

---

**Scene 1 — Open (Slide 1: Title) | ~1 min**

Say: "Today we're showing something players feel immediately — the combat screen coming alive."

---

**Scene 2 — The Problem (Slide 2: Problem) | ~2 min**

Reference Slide 2. Say: "Before this sprint, our combat AI was narrating a fight, but the screen wasn't listening. Health bars stayed static. Turn indicators didn't move. Players were reading a story with no scoreboard."

If you have a screen recording of the old behavior, show it here. If not, stay on Slide 2 and describe: "Imagine your character takes a sword hit — the narrator says '12 damage' — but the HP bar doesn't move. That's what we fixed."

---

**Scene 3 — What We Built (Slide 3: What We Built) | ~3 min**

Reference Slide 3. Transition to live terminal demo:

```bash
python -m pytest tests/test_combat_roundtrip.py -k "test_apply_combat_patch" -v
```

Point to the output: "Each test name maps to a specific thing players see — HP updates, effect tracking, turn order, round transitions. 38 tests, all green."

Then run:
```bash
python -m pytest tests/test_combat_roundtrip.py -k "test_ui_refresh" -v
```

Say: "This test suite covers the exact screen refresh path — from the AI's output to the player's display."

**Fallback:** If terminal fails, switch to Slide 3 and read the four acceptance criteria as bullet points. Say: "All four are now tested and passing."

---

**Scene 4 — Why This Approach (Slide 4: Why This Approach) | ~2 min**

Reference Slide 4. Say: "We chose a patch model — the AI reports only what changed, and the game validates it before applying it. HP is clamped between 0 and max. Unknown fields are rejected. This means the AI can't accidentally corrupt the game state."

Show one concrete example from the test file if possible:
```bash
grep -A 8 "def test_hp_clamping" tests/test_combat_roundtrip.py
```

Point to the test: "If the AI tries to set HP to -50 or 9999, the engine clamps it. The screen only ever shows valid numbers."

**Fallback:** If grep fails, stay on Slide 4 and say: "The validation rules are enforced in code — negative HP rounds to zero, over-max HP rounds down to the cap."

---

**Scene 5 — Roadmap (Roadmap slide) | ~1 min**

Reference Roadmap slide. Say: "This is the plumbing that makes the next features possible — animated status effects, persistent debuffs across encounters, and eventually a combat replay system."

---
