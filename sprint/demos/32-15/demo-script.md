# Demo Script — 32-15

This story is a cleanup fix with no visible player-facing change, so the demo is a code walkthrough rather than a live gameplay demo.

**Scene 1 — The Problem (Slide 2: Problem)**
Show the old orchestrator code at line 741:
```python
self.channel.send("orchestrator", "player", summary)
```
Explain: "The Channel class routes messages between AI agents. There is no agent named 'player'. This call delivers nothing."

**Scene 2 — The Fix (Slide 3: What We Built)**
Show the current `orchestrator.py` `stop()` method. Point out that the `channel.send()` line is gone. The file-write line below it remains:
```python
(self.save_dir / "journey_summary.txt").write_text(summary, encoding="utf-8")
```
"The summary still lands on disk. Players don't lose anything."

**Scene 3 — Test Suite Green (Slide 3, continued)**
```bash
python -m pytest tests/ --tb=short
```
Show 50/50 passing. "We also removed the test that verified the dead call — no point in testing code we deleted."

**Fallback:** If the terminal isn't available, show Slide 3 with the Before/After diff.

---
