# Demo Script — 24-3

**Total runtime: ~8 minutes**

**Slide 1 — Title (30 sec)**
Introduce the story: "Today we're showing what it took to make characters actually grow during a session."

**Slide 2 — Problem (1 min)**
Describe the frozen-character problem. Say: "Before this fix, every skill gain, every milestone, every level-up sent by the AI was dropped on the floor. The game world just didn't listen."

**Slide 3 — What We Built (1 min)**
Walk through the three things the router now handles: skill progress increments, milestone recording, and level-up with HP recalculation.

**Slide 4 — Why This Approach (1 min)**
Explain the `+N` increment syntax and why silent-skip on bad data matters in a live game session.

**Before/After Slide (2 min — live demo)**

Open a terminal and run:
```bash
cd /Users/keithavery/Projects/sq-2
python -m pytest tests/test_progression_patches.py -v --tb=short 2>&1 | head -60
```

Walk through what the output shows:
- Point to the `TestAffinityProgressPatches` block — "These tests confirm that sending `+10` to swordsmanship actually sticks"
- Point to `TestLevelUpPatch` — "A Fighter who levels up from 3 to 4 now has 40 HP, not 30"
- Point to `TestMalformedProgressionPatches` — "Garbage input doesn't crash the game"

If the terminal fails: fall back to the Before/After slide and narrate the values manually.

**Roadmap Slide (1 min)**
Explain that this is infrastructure — players won't see it directly today, but stories 24-4 through 24-7 all depend on it.

**Questions (1 min)**

---
