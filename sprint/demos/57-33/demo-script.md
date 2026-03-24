# Demo Script — 57-33

**Total runtime: ~6 minutes**

**Scene 1 — Title & Context (0:00–0:30) | Slide 1**
Open on the title slide. Say: "Today we're showing how the game's UI panels came alive. This is the wiring story — the moment the interface started reflecting the actual game world."

**Scene 2 — The Problem (0:30–1:30) | Slide 2**
Advance to the Problem slide. Walk through the before state: "Until last week, these four panels existed in the codebase but showed nothing. A player could be in the middle of a fight and the party panel would be blank. The data existed — it just wasn't connected."

Fallback: If the before-state screenshot isn't available, describe it verbally: "Imagine a car dashboard with working gauges but no wires behind them."

**Scene 3 — What We Built (1:30–3:00) | Slide 3**
Switch to the demo environment. Open the React client with a pre-populated game state showing:
- Party: "Aberu Kisu" (7/10 HP), "Kira Shadowblade" (10/10 HP)
- Location: "Whispering Woods"
- Inventory: "Rusty Sword", "Health Potion"

Point to each panel in turn:
1. Party Panel — "Two characters, correct HP for each"
2. Map Overlay — "Location: Whispering Woods, loaded from cache"
3. Inventory Panel — "Rusty Sword and Health Potion, exactly what's in the game state"
4. Character Sheet — "Aberu Kisu, 7 of 10 HP, status: Blessed"

Say: "All four panels, same data source, zero duplication."

Fallback: If live demo environment is unavailable, go to Slide 3 and show the static before/after screenshots.

**Scene 4 — Live State Update (3:00–4:30) | Slide 3 continued**
Trigger a state update (simulate combat damage — change Aberu Kisu HP from 7 to 3). Point to the Party Panel and Character Sheet simultaneously updating. Say: "One update, every panel reacts. No page refresh, no manual sync."

Fallback: Show the test output instead — the `StateWiring.test.tsx` file includes a test called "PartyPanel re-renders when cache state changes" that demonstrates exactly this scenario with 1 → 3 characters.

**Scene 5 — Why This Approach (4:30–5:15) | Slide 4**
Return to slides. "We chose a single shared state mirror rather than independent data fetches per panel. This eliminates the possibility of panels showing conflicting data — a critical requirement when HP and status effects drive player decisions."

**Scene 6 — Roadmap (5:15–6:00) | Slide 5 (Roadmap)**
"This wiring layer is the foundation for everything interactive coming next — real-time combat updates, multiplayer party visibility, and the Discord bot showing party status to all players at the table."

---
