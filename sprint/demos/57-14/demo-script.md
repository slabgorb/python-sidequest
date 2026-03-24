# Demo Script — 57-14

**Pre-demo setup:** Have the dev server running locally with a fresh game session ready. Open the browser to the client. Have a terminal visible for fallback.

**[Slide 1 — Title] 0:00–0:30**
Introduce the story: "Today we're shipping the first thing a new player sees — character creation."

**[Slide 2 — Problem] 0:30–1:00**
"Before this change, opening the client as a new player gave you nothing. The game server was ready, but the client had no way to start. We needed a front door."

**[Slide 3 — What We Built] 1:00–2:30**
Switch to live browser. Start a new session. The first scene appears: narration text from the server ("The campfire crackles as the elder asks...") with three choice buttons below it. Point out:
- The progress counter in the top-left: **"1 of 5"**
- The three labeled choice cards (e.g., "The warrior's path", "The scholar's road", "Something else entirely")
- Click "The warrior's path" — the next scene loads immediately, counter updates to **"2 of 5"**

On a name-entry scene, point out the text input: type **"Aberu Kisu"** and press Enter. Show the character preview panel updating in real time to show `archetype: Warrior`.

*Fallback: if live demo fails, show the screenshot of the component on Slide 3 and narrate what would happen.*

**[Slide 4 — Why This Approach] 2:30–3:30**
"We didn't build a separate system. The component listens to the same WebSocket stream the rest of the game uses — it just filters for character creation messages and displays the latest scene. When it's done, it hands the character data to the game view and disappears."

**[Before/After — optional] 3:30–4:00**
Before: blank screen on new session start. After: guided multi-step flow with choices, text entry, and live preview.

**[Roadmap] 4:00–4:30**
"This is the foundation. Next we wire in genre-specific styling so a fantasy campaign looks different from a sci-fi one, and we surface character personality signals for the narrator to use."

**[Questions] 4:30+**

---
