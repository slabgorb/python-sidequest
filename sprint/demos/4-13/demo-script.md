# Demo Script — 4-13

**Total runtime: ~8 minutes**

**Scene 1 — Slide 2 (Problem): The Before State (1 min)**
Open a terminal. Run `sidequest` without the session picker. Point out: "Every time you launch, you start over. There is no menu, no list of previous games, no way back in." Close the app. This sets up the pain point.

**Scene 2 — Slide 3 (What We Built): The Session Picker in Action (3 min)**
Run `sidequest` again. The session picker modal appears immediately on launch.
- Show the session list: point out the columns — session name, date/time (e.g., "2026-03-14 9:42 PM"), characters (e.g., "Aldric the Fighter, Mira the Rogue"), location ("The Crossroads Inn").
- Click **New Game** — the picker closes and a fresh character creation flow begins.
- Play for 30 seconds, then trigger the save: type `/save` or navigate to the picker. Enter a save name: `"iron_hills_run"`. Show the confirmation that the session was saved.
- Quit and relaunch. The session picker now shows `iron_hills_run` in the list with the current timestamp and party. Click **Load** — the game resumes at the exact point you left off.

*Fallback: If the app fails to launch, switch to Slide 3 and show the static screenshot of the picker modal.*

**Scene 3 — Slide 4 (Why This Approach): Speed and Safety (2 min)**
Back in the terminal, run:
```bash
ls -la saves/iron_hills_run/
```
Show the two files: `gamestate.json` (the full save) and `metadata.json` (the preview data — tiny, fast to read). Explain: "The picker only reads the small file to build the list. Loading a hundred saves takes the same time as loading one."

Then show the security test output:
```bash
python -m pytest tests/test_session_picker.py -k "safe_path" -v
```
Point to the passing tests named `test_is_safe_path_rejects_traversal` — "We tested that a save name like `../../etc/passwd` is rejected before it ever touches the filesystem."

*Fallback: If pytest is unavailable, show Slide 4 and read the two bullet points.*

**Scene 4 — Slide 6 (Roadmap): Where This Goes Next (2 min)**
Return to slides. No live demo — just talk through the roadmap slide.

---
