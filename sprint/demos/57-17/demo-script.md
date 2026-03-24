# Demo Script — 57-17

**Total runtime: ~5 minutes**

**Scene 1 — Setup (Slide 2: Problem, 0:00–0:45)**
Open the game client. A narration is playing. Say: "Before this change, there was no way to check your character mid-scene. You'd have to break out of the game entirely."

**Scene 2 — Character Sheet (Slide 3: What We Built, 0:45–2:00)**
With the game active and no text input focused, press `C`.
- Show: overlay backdrop dims the screen, character sheet slides in
- Point out: portrait image top-left, name and class/level line ("Level 3 Ranger"), stat grid (Strength: 14, Dexterity: 18, etc.), abilities list, backstory text
- Press `C` again — panel closes. Say: "Toggle. No mouse needed."
- Fallback: if client isn't running, show a screenshot of the character sheet component

**Scene 3 — Inventory Panel (Slide 3 continued, 2:00–3:00)**
Press `I`.
- Show: inventory panel with items grouped by type — "weapon" section has Elven Longbow marked Equipped, "consumable" section has Healing Potion x3, gold total shown top-right as "42 gold"
- Press `C` — inventory closes, character sheet opens. Say: "Only one panel at a time — switching is instant."
- Press `Escape` — everything closes

**Scene 4 — Input Suppression (Slide 4: Why This Approach, 3:00–3:45)**
Click into the chat/command input field. Press `C` and `I`.
- Show: nothing happens. Say: "The system knows you're typing. No accidental popups mid-sentence."
- Click outside the input, press `C` — panel opens normally

**Scene 5 — Wrap (Slide 6: Roadmap, 3:45–5:00)**
Close the panel. Say: "This is the foundation — the data already flows in from the server. Next step is connecting live WebSocket updates so stats change in real time."

---
