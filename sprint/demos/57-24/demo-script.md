# Demo Script — 57-24

**Total runtime:** ~6 minutes

---

**Scene 1 — Set the stage (Slide 2: Problem)**
*Timing: 0:00–0:45*

Open the game in a browser tab. Show a chat log with several messages already in it. Say: "Before this change, handouts appeared inline in chat — and that was it. If you scrolled past it or refreshed the page, it was gone." Refresh the page to demonstrate the empty state. The chat resets. No images remain.

*Fallback: If live game is unavailable, show Slide 2 with the before/after screenshot.*

---

**Scene 2 — Receive a handout (Slide 3: What We Built)**
*Timing: 0:45–2:00*

Trigger a handout delivery from the narrator (or have one queued). The image appears in chat as normal — a parchment letter, for example, with description "A weathered letter found in the captain's quarters." Point out that nothing looks different to the player yet. Say: "Behind the scenes, the moment this image arrived marked as a handout, it was filed into the player's journal automatically."

*Fallback: Show a screenshot of the handout arriving in chat.*

---

**Scene 3 — Slash command lookup (Slide 3 continued)**
*Timing: 2:00–3:00*

In the chat input, type exactly:
```
/journal
```
The system responds immediately:
```
Handouts:
• A weathered letter found in the captain's quarters (3/24/2026)
```
Say: "One command. No scrolling. The journal gives you a dated list of everything the narrator has revealed."

---

**Scene 4 — Visual gallery with lightbox (Slide 3 continued)**
*Timing: 3:00–4:30*

Switch to the Journal tab/view in the UI. Show the grid gallery — thumbnails arranged in a responsive grid, most recent first. Point out the description text beneath each image. Click the letter thumbnail. A full-screen lightbox opens with the image centered on a dark backdrop. Press Escape. The lightbox closes instantly. Click the backdrop instead — same result. Say: "Players can inspect handouts at full resolution any time, then dismiss them with one key or one click."

*Fallback: Show the Slide 3 screenshot of the gallery and lightbox side by side.*

---

**Scene 5 — Persistence across reload (Slide 4: Why This Approach)**
*Timing: 4:30–5:30*

Hard-refresh the browser tab (`Cmd+Shift+R`). Navigate back to the Journal view. The handout is still there. Type `/journal` in chat — it still responds with the same entry. Say: "The journal is stored in the browser itself. No server round-trip. No login required. It's just there, every time."

*Fallback: Show Slide 4 bullet: "Zero server dependency — works offline, survives refresh."*

---

**Scene 6 — Wrap (Slide: Roadmap)**
*Timing: 5:30–6:00*

"Every handout the narrator ever delivers is now automatically preserved, searchable, and viewable at full resolution. Players stay immersed. GMs don't have to re-send assets. And this is just the foundation — next up is filtering by type and session."

---
