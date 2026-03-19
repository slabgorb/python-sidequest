# Demo Script — 19-7

**Total time: ~8 minutes**

### Scene 1 — Title (Slide 1) | 0:00–0:30
Open on the title slide. No live demo yet. Say: *"Today we're talking about the unglamorous work that makes everything else reliable."*

### Scene 2 — Problem (Slide 2) | 0:30–2:00
Walk through the problem slide. Refer to the old `main.py` snippet (17 lines of inline logging setup). Talking point: *"Before this change, if you restarted the Discord bot, every log message appeared twice. And our test suite was writing WARNING entries into the same file our on-call team watches."*

Fallback: If live terminal isn't available, stay on Slide 2 and narrate the before-state verbally.

### Scene 3 — What We Built (Slide 3) | 2:00–4:00
Show the new `logging_config.py` file (32 lines, self-contained). Point out:
- The `LOG_FORMAT` constant: `"%(asctime)s [%(name)s] %(levelname)s %(message)s"`
- The `if not any(isinstance(h, logging.FileHandler)...)` guard
- The `testing=True` branch

**Live demo:**
```bash
cat sidequest/logging_config.py
```
Then show a sample log line:
```
2026-03-19 09:12:44 [sidequest.orchestrator] WARNING NPC context missing for goblin_scout
```
Point out the bracketed source name. *"Before, this said `[sidequest]` or nothing at all."*

Fallback: Show the Before/After slide instead.

### Scene 4 — Why This Approach (Slide 4) | 4:00–5:30
Talk through the engineering rationale. Key point: *"This is a 2-point story that unblocks every future debugging story. Clean logs are the foundation of observability."*

### Scene 5 — Before/After (Before/After Slide) | 5:30–7:00
Walk the before/after comparison side by side. Emphasize the line count reduction in `main.py` (from 17 inline lines to 1 import + 1 call).

**Live demo (optional):**
```bash
python -m pytest tests/test_logging.py -v --tb=short
```
Show all 231 lines of new test coverage passing. Point to test names like `test_no_file_handler_in_testing_mode`.

Fallback: Skip live test run, show Slide 4 bullet: "231 lines of new test coverage."

### Scene 6 — Roadmap (Roadmap Slide) | 7:00–7:30
Brief. *"This is the plumbing that lets us add structured log shipping, alerting, and dashboards without touching every module."*

### Scene 7 — Questions | 7:30–8:00

---
