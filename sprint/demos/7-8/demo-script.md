# Demo Script — 7-8

**Before you start:** Have the game running in a terminal. Open a second terminal side-by-side for reference.

---

**Scene 1 — The Problem (Slide 2: Problem)**
*~1 minute*

Say: "Before this update, our panels were passive. They showed a snapshot of the world at one point in time."

Show: Launch the old behavior by describing it verbally — "If a character took damage mid-combat, the party status panel kept showing the old health value until something manually triggered a redraw. Players saw outdated stats."

If live demo fails: Go to Slide 2 and walk through the bullet points describing the stale-state problem.

---

**Scene 2 — What We Built (Slide 3: What We Built)**
*~2 minutes*

Say: "We wired the game state to broadcast three types of messages."

Show live:
```bash
cd ~/Projects/sq-1
python -m pytest tests/test_reactive_ui.py -v --tb=short
```

Point out the 17 passing tests — specifically the names: `test_character_stats_changed_emitted`, `test_party_status_panel_refreshes`, `test_quest_log_panel_refreshes`, `test_combat_panel_refreshes`.

Say: "Each test proves a different panel responds to its specific event. No test fakes the messages — they come from real state mutations."

If tests fail: Go to Slide 3, show the three message types (CharacterStatsChanged, QuestLogChanged, CombatStateChanged) as a simple list.

---

**Scene 3 — Live Behavior (Slide 3, continued)**
*~2 minutes*

```bash
sidequest
```

Walk through a character taking damage — point to the party status panel updating immediately. Complete a quest — show the quest log refreshing without any manual action. Enter and exit combat — show the combat panel responding.

Say: "Zero polling. The panel knows because the state told it."

If the app crashes or misbehaves: Switch to Slide 3 and show the before/after screenshots (if prepared) or describe the behavior verbally.

---

**Scene 4 — Roadmap (Slide: Roadmap)**
*~1 minute*

Say: "This is the foundation. Every new panel we add going forward gets this behavior for free."

---
