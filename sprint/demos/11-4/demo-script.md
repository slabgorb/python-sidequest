# Demo Script — 11-4

**Total runtime: ~6 minutes**

**Setup before presenting:**
```bash
cd /Users/keithavery/Projects/sq-1
python -m pytest tests/test_status_patches.py -v
```

---

**Slide 1 — Title (0:00–0:30)**

Open on the title slide. No live demo yet. Set context: "We just shipped a small fix with outsized narrative impact. Characters in SideQuest can now carry condition effects — and the AI remembers them."

---

**Slide 2 — Problem (0:30–1:30)**

Walk through the before scenario verbally:

> "Imagine Kael just drank from a cursed chalice. The combat agent correctly applies 10 points of poison damage. But the world state agent — the one that writes the memory file — had nowhere to write 'Kael is now poisoned.' Next turn, the Narrator forgets it happened."

Point to the blank `statuses` field — before this fix it was always an empty list with no way to populate it.

*Fallback if terminal not available: Slide 2 alone carries this — the problem is conceptual, not code.*

---

**Slide 3 — What We Built (1:30–3:00)**

Switch to terminal. Show the new patch format live:

```python
patch = {
    "character_updates": {
        "Kael": {
            "statuses_add": ["blinded", "poisoned"],
            "statuses_remove": ["charmed by Lady Ashworth"]
        }
    }
}
state.apply_patch(patch)
print(state.characters[0].statuses)
# Output: ['blinded', 'poisoned']
```

Run it interactively in a Python shell:
```bash
cd /Users/keithavery/Projects/sq-1
python3 -c "
from sidequest.game.character import Character
from sidequest.game.state import GameState
char = Character(name='Kael', char_class='Ranger', race='Human', statuses=['charmed by Lady Ashworth'])
state = GameState(characters=[char])
state.apply_patch({'character_updates': {'Kael': {'statuses_add': ['blinded', 'poisoned'], 'statuses_remove': ['charmed by Lady Ashworth']}}})
print('Kael statuses:', state.characters[0].statuses)
"
```

Expected output: `Kael statuses: ['blinded', 'poisoned']`

*Fallback if Python shell fails: Go to the Before/After slide — it shows the same transition as a static comparison.*

---

**Slide 4 — Why This Approach (3:00–4:00)**

"We didn't build a new system. We extended the one already there." Show the `character_updates` block structure and explain that relationships, emotional state, goals, and now statuses all flow through the same patch channel. One format, one save/load path, one validation layer.

---

**Before/After Slide (4:00–4:30)**

See section below. Walk through the two code blocks — 30 seconds is enough.

---

**Roadmap & Integration (4:30–5:30)**

See section below.

---

**Questions (5:30–6:00)**

---
