# Demo Script — 57-29

**Pre-demo setup (before presenting):**
- Have the React client running locally: `cd client && npm run dev`
- Open the game in a browser tab, logged in as a player with a character loaded
- Have a second browser tab open showing the InputBar component in Storybook (optional fallback)
- Mute your system microphone initially so the room doesn't hear feedback

---

**Scene 1 — Title & Hook (Slide 1, ~60s)**

Open with: "Last sprint we built all the voice plumbing. This sprint we turned it on."

Show the game UI with the input bar visible at the bottom. Point to it. "Right now, if I press Space, something actually happens."

---

**Scene 2 — The Problem (Slide 2, ~90s)**

Switch to Slide 2. "Typing 'I draw my sword and advance on the goblin' takes five seconds. Saying it takes one. But until today, our voice pipeline was like a fancy radio with no antenna — beautiful engineering, completely silent."

Point to the bullet: "Mic existed. WebRTC existed. Whisper existed. The wires between them did not."

---

**Scene 3 — What We Built (Slide 3, ~2 min)**

Switch to Slide 3 while beginning the live demo.

**Live demo — full PTT cycle:**
1. Click into the game input area so keyboard focus is active
2. Hold Space bar — say clearly: "I investigate the locked chest"
3. **Point out:** The small ptt-indicator dot in the input bar turns active (recording state)
4. Release Space bar
5. Wait ~2–3 seconds — **point out:** "Voice chat unmuted the instant I released — my party could hear me again while this was processing"
6. The transcript preview appears: `I investigate the locked chest`
7. Click Confirm — the action is submitted to the game

"That's the full loop. Press, speak, release, preview, confirm."

**Fallback if live demo fails:** Switch to Slide 3 and show the before/after screenshot of the InputBar with and without the recording indicator class applied.

---

**Scene 4 — Why This Approach (Slide 4, ~90s)**

Switch to Slide 4. Walk through the three design decisions:

- "Mute-first means your party never hears you narrating your own actions — it's instant, not waiting for the AI"
- "Unmute-immediately means you're never locked out of voice chat while we process — Whisper runs in the background"
- "30-second timeout — show of hands, who's had a spinner that never stopped? We kill it at 30 seconds. Clean."

---

**Scene 5 — Roadmap (Roadmap Slide, ~60s)**

"This is the foundation. Next story wires in the genre theme so the game's visual style loads from the server. After that, the full multiplayer join flow. By end of sprint, a new player can open the client, join a session, and be playing — voice and all."

---

**Closing — Questions Slide (~30s)**

"Questions before I hand back?"

---
