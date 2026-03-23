# Demo Script — 45-4

**Total runtime: ~4 minutes**

**Scene 1 — Title (Slide 1, 0:00–0:20)**
Open with the app running. Say: "Today's demo is about something small but important — putting players in control of their own audio experience."

**Scene 2 — The Problem (Slide 2, 0:20–0:50)**
Show the game in a previous state (or describe it): "Until now, every player heard music at the same volume, with no way to turn it down. Let's see what we fixed."

**Scene 3 — What We Built (Slide 3, 0:50–2:00)**
Launch the client. Point to the audio status bar at the bottom of the UI — three sliders labeled **Music**, **SFX**, and **Narrator**.

- Drag the **Music** slider from 80 down to 30. The background track volume drops noticeably in real time.
- Drag the **SFX** slider to 0. "Completely silenced — useful if you're in a quiet room and don't want jump-scare hits."
- Drag the **Narrator** slider to 60. The AI voice gets quieter.

*Fallback if UI is unavailable:* Show Slide 3 with a screenshot of the three-slider bar and describe the interaction.

**Scene 4 — Persistence (Slide 3 continued, 2:00–2:40)**
Close the app and relaunch it:
```bash
sidequest
```
Point to the sliders — they reopen at 30, 0, and 60 exactly as you left them. "Your mix is saved. No setup needed next session."

*Fallback if demo environment is reset:* Navigate to `~/.sidequest/client_prefs.json` in a terminal and `cat` the file to show the saved JSON: `{"music_volume": 30, "sfx_volume": 0, "narrator_volume": 60}`.

**Scene 5 — Why This Approach (Slide 4, 2:40–3:20)**
No live demo needed. Talk through the three points: always visible, non-disruptive debounce, durable file-based persistence.

**Scene 6 — Roadmap (Roadmap Slide, 3:20–3:50)**
"This is the foundation for per-player volume in multiplayer, and for dynamic ducking — where music automatically lowers when the narrator speaks."

**Scene 7 — Questions (Questions Slide, 3:50–4:00)**

---
