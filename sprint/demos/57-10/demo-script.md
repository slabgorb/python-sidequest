# Demo Script — 57-10

**Total runtime: ~6 minutes**

---

**Scene 1 — Set the stage (Slides 1–2, ~1 min)**

Open with Slide 1 (Title). Say: "We shipped voice input for the game client this sprint. Here's why that matters." Move to Slide 2 (Problem). Walk through the typing friction: players breaking immersion, multiplayer dead air, the walkie-talkie vision from the project roadmap.

---

**Scene 2 — Live demo: the full PTT cycle (Slide 3, ~2.5 min)**

Have the game client open in a browser, on the main game screen with a live session.

1. Say: "I'm going to speak an action to the Narrator." Hold Space bar.
2. Point to the "Recording..." badge that appears in the lower overlay. Say: "The mic is live."
3. Speak clearly: *"I walk to the merchant and ask about the missing shipment."*
4. Release Space. Point to "Transcribing..." appearing.
5. After ~1 second, the preview overlay appears with the transcribed text. Read it aloud.
6. Press Enter. Show the text appearing in the message log and the Narrator beginning to respond.

**Fallback if transcription fails:** Switch to Slide 3 (What We Built) and walk through the screenshot of the overlay states side-by-side: Recording → Transcribing → Preview → Idle.

---

**Scene 3 — Edit before confirm (Slide 3 continued, ~1 min)**

Repeat the cycle. This time, speak something with an unusual proper noun from the world (e.g., a conlang NPC name). When the preview appears with a misspelling, click into the text field, correct it, then press Enter. Say: "The player always has the last word. Nothing goes to the Narrator until they approve it."

**Fallback:** Show the screenshot of the editable input field with corrected text.

---

**Scene 4 — Why this approach (Slide 4, ~30 sec)**

Move to Slide 4. Hit the three bullets: local processing, Space key stays out of the way of typing, confirm-before-send. No deep technical explanation needed — "walkie-talkie that waits for a thumbs-up."

---

**Scene 5 — Roadmap (Roadmap slide, ~1 min)**

Transition to the roadmap. Connect this to the always-on group voice (story 57-11+) and the React client rollout. Say: "This is the input side. The next story connects the output — the server serving the game client itself."

---
