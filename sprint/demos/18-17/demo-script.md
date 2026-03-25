# Demo Script — 18-17

**Setup before presenting:**
- `cd /Users/keithavery/Projects/sq-1 && just up` — start the full stack
- Open `http://localhost:5173` in a browser, have a character loaded into the game session
- Have DevTools open on the Console tab, filtered to `[AudioEngine]` log prefix

---

**Scene 1 — The Problem (Slide 2, ~60 seconds)**

Open the game client. Point to the audio bar at the bottom of the screen: "This bar showed up in the last sprint. Looks great. Watch what happens when I move the Music slider." Drag it to zero. Pause. "The music keeps playing. The slider moved, the engine didn't." Open DevTools console to show no `[AudioEngine] setVolume` calls logged. *Fallback: show a screenshot of the bar with "disconnected" annotated if the live demo client is unavailable.*

---

**Scene 2 — The Fix (Slide 3, ~90 seconds)**

Refresh the page. "Same screen, wired up." Drag Music slider to 20% — point to the console: `[AudioEngine] setVolume music 0.2` appears immediately. Drag it back to 80% — console shows `0.8`. Click the SFX mute button — console shows `[AudioEngine] mute sfx`. Click again — `[AudioEngine] unmute sfx`.

Exact commands to type in browser console to confirm live state:
```js
window.__audioEngine?.getVolume('music')   // returns 0.8
window.__audioEngine?.getVolume('sfx')     // returns 1.0 (unmuted)
```

*Fallback: show Slide 3 "What We Built" with the wiring diagram screenshot.*

---

**Scene 3 — Persistence (Slide 3 continued, ~45 seconds)**

Set Music to 40%, Voice to 60%. Hard-refresh the page (`Cmd+Shift+R`). "Notice the sliders come back to exactly where you left them — no re-tuning." Open DevTools → Application → Local Storage → `sq-audio-volumes` key to show the saved JSON: `{"music":0.4,"sfx":1,"voice":0.6,"muted":{"music":false,"sfx":false,"voice":false}}`.

---

**Scene 4 — Test Coverage (Slide 4, ~45 seconds)**

In terminal:
```bash
cd client && npx vitest run --reporter=verbose src/components/AudioStatus.test.tsx src/components/audio-mixer-wiring.test.tsx
```
Show 50/50 green. "Every slider interaction, every mute toggle, local-storage restore, and edge case — all covered."

*Fallback: show a screenshot of the passing test run output.*

---
