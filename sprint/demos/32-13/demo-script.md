# Demo Script — 32-13

**Total time: ~8 minutes**

**Scene 1 (Slide 2 — Problem) — 90 seconds**
Open the Discord server. Show the `#game` channel from a previous session. Point to a message where the narrator said something like *"The guard replied with a warning"* and explain: "Before this fix, the game would try to generate an image of that sentence — the AI painter has no idea what a 'reply' looks like."

If no historical example is available: show the test file at `tests/test_elemental_media_pipeline.py` lines 140–155, which demonstrates the exact problematic subject string: `"the guard replied with a stern warning about the pass"`.

**Scene 2 (Slide 3 — What We Built) — 2 minutes**
Run the test suite live:
```bash
python -m pytest tests/test_elemental_media_pipeline.py -v --tb=short
```
Expected output: 26 tests passing. Point to the six test class names matching the six bugs. Note: "Each class name is one bug. All green means all six are fixed."

Fallback if tests fail: Switch to Slide 3 bullets and narrate the six fixes verbally.

**Scene 3 (Before/After — Audio) — 90 seconds**
Open two terminal panes side by side:
```bash
# Before (simulated — show the old file contents)
cat /dev/null  # was: themes: []

# After
python -c "
import yaml; from pathlib import Path
data = yaml.safe_load(Path('genre_packs/elemental_harmony/audio.yaml').read_text())
print(f'Moods: {list(data[\"mood_tracks\"].keys())}')
print(f'Total tracks: {sum(len(v) for v in data[\"mood_tracks\"].values())}')
"
```
Expected output: `Moods: ['exploration', 'combat', 'tension', 'teahouse', 'spirit', 'sorrow', 'rest', 'triumph']` and `Total tracks: 16`.

Fallback: Show Slide 5 (Before/After) with the `themes: []` → full YAML comparison.

**Scene 4 (Slide 4 — Why This Approach) — 60 seconds**
Show the dialogue filter regex (one line in `sidequest/scene_interpreter.py`):
```bash
grep -n "said\|replied\|whispered" sidequest/scene_interpreter.py
```
Point to the word-boundary pattern. "One line of code, covering six speech verbs. Surgical fix, minimum blast radius, two days before game day."

**Scene 5 (Slide 6 — Roadmap) — 60 seconds**
Verbal only — no commands needed. Transition to roadmap slide.

---
