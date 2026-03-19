# Demo Script — 19-11

**Total runtime: ~6 minutes**

---

**Scene 1 — Opening (0:00–0:30) | Slide 1: Title**
Open with the title slide. Say: "This sprint we fixed a bug that was making our NPCs forget who they were. Let me show you what that looked like, and what it looks like now."

---

**Scene 2 — The Problem (0:30–1:30) | Slide 2: Problem**
Walk through the problem slide. Use the analogy: "Imagine hiring an actor to play a medieval blacksmith, but handing them a script written for a completely different character. That's what was happening every time a player started a conversation."

Point to the before behavior: "The NPC agent was receiving the player's character sheet — their name, their class, their stats — instead of the NPC's own profile."

*Fallback: If live demo is unavailable, show the Before/After slide instead.*

---

**Scene 3 — What We Built (1:30–3:00) | Slide 3: What We Built**
Walk through the three components. Use the phone operator analogy from the What Changed section.

**Live demo (optional):** Open a terminal and run:
```bash
python -m pytest tests/test_npc_context_routing.py -v
```
Show the passing tests. Point to a test name like `test_npc_receives_own_context_not_player` — "This test is literally checking that the innkeeper gets the innkeeper's file, not the player's."

*Fallback: If tests fail to run, show the Slide 3 bullet points and describe the routing logic verbally.*

---

**Scene 4 — Before/After (3:00–4:30) | Before/After Slide**
Show side-by-side comparison. 

**Before:** Player says "Speak to Aldric the guard." NPC agent receives: `{player_name: "Kira", class: "Rogue", health: 42}`. Response is generic and off-character.

**After:** Player says "Speak to Aldric the guard." IntentRouter extracts `{npc_name: "Aldric", npc_role: "guard"}`. Orchestrator looks up Aldric's NPC record and passes `format_npc_context(aldric_npc_object)`. Response reflects Aldric's personality, duties, and current disposition.

---

**Scene 5 — Why This Approach (4:30–5:15) | Slide 4: Why This Approach**
"We didn't redesign NPCs. We fixed the wiring. All the data was already there — we just needed to make sure it was going to the right place."

---

**Scene 6 — Roadmap (5:15–6:00) | Roadmap Slide**
"This fix is a foundation. Now that NPCs reliably know who they are, we can build more sophisticated behaviors on top — memory, relationships, dynamic reactions."

Close for questions.

---
