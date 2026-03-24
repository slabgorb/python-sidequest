# Demo Script — 57-31

**Before you present — setup:**
1. Start the game server: `cd sidequest && sidequest`
2. Open the React client in a browser at the local dev URL
3. Have a second browser tab ready showing the test results

---

**Slide 1 — Title (0:00–0:30)**
Open with: "Tonight you're going to watch someone become a hero — in real time, over a live WebSocket connection."

---

**Slide 2 — Problem (0:30–1:30)**
Walk through the old experience: "Before this sprint, clicking Connect dropped you into the game world as a nameless stranger. The character builder existed in the codebase but had no wire connecting it to the live session. Your choices went nowhere."

Show the old connect-then-game flow on screen (screenshot or recording if available). Fallback: stay on Slide 2 and describe it verbally.

---

**Slide 3 — What We Built (1:30–3:00)**
Switch to live demo. In the browser:
1. Type a player name (e.g., `Aldric Stormborn`) and click **Connect**
2. The server sends `SESSION_EVENT { event: "connected", has_character: false }`
3. The Character Creation screen appears — point out the **Step 1 of 3** progress indicator
4. Read the narration aloud (e.g., "The mists part to reveal your origin...")
5. Click **Noble birth** — a loading spinner appears immediately (point this out: "the app is waiting for the server's next scene")
6. The next scene arrives: "Now choose your calling." Click **Warrior**
7. Final scene shows a character preview. Click **Confirm**
8. The creation screen dissolves. The game view appears. You're in.

Fallback if server is unavailable: show the test output — run `cd client && npx vitest run --reporter=verbose src/__tests__/character-creation-wiring.test.tsx` — 16 tests, all green.

---

**Slide 4 — Why This Approach (3:00–4:00)**
Point to the session phase diagram on the slide. "We reused the existing WebSocket protocol — no new endpoints, no new infrastructure. The app listens for two message types it already knew existed and routes accordingly. The loading state is intentional: it keeps the player grounded while the AI narrator composes the next scene."

---

**Before/After Slide (4:00–4:30)**
Before: Connect → immediate game (nameless player).
After: Connect → creation wizard (3 scenes, 4 input types) → named, classed, storied character → game.

Concrete numbers: **16 automated tests** covering 5 acceptance criteria. **4 input types** supported: choice, freeform, name, confirm.

---

**Roadmap Slide (4:30–5:00)**
"This wire is the foundation. Next up: the character preview panel in-game, voice-driven character creation, and returning players seeing their character sheet on reconnect."

---

**Questions (5:00+)**

---
