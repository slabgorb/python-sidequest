# Playtest Report — Mutant Wasteland (2026-03-23)

## Session Summary
- **Genre:** mutant_wasteland
- **Client:** PySide6 + QWebEngineView, controlled via qt-pilot MCP
- **Player:** Kael (auto-created)
- **Duration:** ~45 minutes active play
- **Actions tested:** ~12 player actions across exploration, NPC interaction, combat, inventory, world-building

## Infrastructure Fixes Made During Playtest

### qt-pilot MCP (macOS support)
- Patched `~/.claude/plugins/qt-pilot/server/main.py` — skip Xvfb on Darwin, use native display
- Patched `harness.py` — signal/slot cross-thread dispatch (QTimer doesn't fire under qasync), added `--function` flag for non-main entry points
- Need `python_paths` param pointing to project venv site-packages

### Client streaming narration
- Added `NARRATION_CHUNK` and `NARRATION_END` handlers to client dispatch table (`sidequest/client/app.py`)
- Without these, streaming text was dropped — only non-streaming `NARRATION` messages displayed

### Empty narration guard
- Added `response.strip()` check before creating `NarrationSegment` (`sidequest/server/app.py`)
- Empty narrator responses caused Pydantic validation crash in voice dispatch
- Added narration completion logging: chunk count, char count, response preview

### keyPressEvent crash
- Fixed `self.input_bar._input` → `self.input_bar._action_input` (attribute renamed in multi-line refactor)

## What Works

| Feature | Status | Notes |
|---------|--------|-------|
| Connect/disconnect | OK | Default URL works, clean connection flow |
| Streaming narration text | OK | After NARRATION_CHUNK fix |
| TTS voice playback | OK | Voice adapter connects, reads narration aloud |
| Session persistence | OK | Remembers location, character across server restarts |
| World-building ("Yes, And") | OK | Introduced bunker + red cloth marker, narrator referenced it 2 turns later |
| NPC interaction | OK | NPCs respond in character with wasteland flavor |
| Location changes | OK | Travel actions produce new scene descriptions |
| Beat filter | OK | Suppresses same-location renders, passes on location change |
| Cold start time | Improved | Noticeably faster than previous sessions |

## What's Broken

### Critical

**1. Genre theme CSS never applied**
- `narrative_view.set_genre_theme(css)` exists but nothing calls it
- Every genre looks identical — generic navy blue, no wasteland atmosphere
- Fix: Call it from `_do_connect()` after switching to game view

**2. Streaming markdown never converts**
- `finalize_narration_block()` tries `marked.parse()` but marked.js never loaded
- Fix: Use existing `simpleMarkdown()` JS function instead

**3. Renders fail — unsupported tiers**
- Renderer daemon only configured for 2 of 7 tiers (TEXT_OVERLAY, CARTOGRAPHY)
- Dev added FluxTierConfig for SCENE_ILLUSTRATION, PORTRAIT, LANDSCAPE, TACTICAL_SKETCH
- **Renderer daemon needs restart** to pick up changes — it's a separate process

**4. Audio cues never fire**
- AudioInterpreter has fantasy-only keywords (forest, tavern, sword)
- Zero overlap with wasteland prose (ruins, radiation, mutant)
- Dev added wasteland keywords + new MoodCategory enums (SETTLEMENT, RUINS, REST)
- **Renderer daemon restart needed** for audio too

**5. Empty narration responses on combat/complex actions**
- Narrator returns empty string for some actions (especially combat-style)
- Voice dispatch crashed with Pydantic validation error (now guarded)
- Root cause unclear — narrator LLM producing empty output, needs investigation

### Major

**6. Combat agent never triggers**
- All combat handled as pure narration — no mechanical resolution
- HP unchanged (10/10), inventory empty despite narrator describing combat and loot
- Known issue: crunch layer completely disconnected from narrative

**7. Game state never updates**
- HP, inventory, progression all stuck at defaults
- Narrator describes finding items but game state doesn't reflect it
- World state agent not updating character records

**8. TTS reads markdown artifacts**
- `**bold**` rendered as "asterisk asterisk bold asterisk asterisk"
- Fix: Strip markdown before creating VOICE_TEXT segments

**9. Duplicate character issue**
- Game state has Rust, DebugBot, Kael from previous sessions
- Narrator treats stale characters as NPCs in the scene
- "Double Kael" — player character duplicated as apparent NPC companion
- Fix: Clear stale characters on new session, or detect PC/NPC name collisions

**10. Aside toggle missing (47-2 regression)**
- `_toggle_aside()` exists but nothing calls it — no button, no Shift+Enter
- Story 47-2 added proper `_AsideInput` with Shift+Enter → expand, Escape → collapse
- Changes lost in merge conflict — current code is pre-47-2 state
- Fix: Restore from commit `4e8f16ba`

### Minor

**11. Connect screen unthemed** — plain Qt widgets, zero genre atmosphere
**12. Web font never loaded** — "Special Elite" specified in theme.yaml but no @import
**13. No loading state on Connect** — no spinner or "Connecting..." feedback
**14. Player actions visually indistinct from narration** — same text flow
**15. No location header** — no persistent indicator of current location
**16. Party panel uses unstyled Qt widgets** — clashes with web-rendered narrative
**17. Keyboard shortcuts undiscoverable** — M/C/I for overlays with no hint
**18. Input placeholder generic** — "What do you do?" could be genre-themed
**19. DevTools port collision** — client crashes if previous QWebEngine process lingers on port 9222

## Playtest Screenshots

01. Connect screen (unthemed)
02. After connect (game view)
03. Game view (first look)
04. First action — look around wasteland
05. Text/voice desync investigation
06. NPC talk response
07. Streaming text working (after fix)
08. Wasteland travel + render submitted
09. Combat approach
10. Empty narration debug
11. Double Kael issue
12. Reconnect — session persistence confirmed
13. Landmarks exploration
14. Bunker callback — world persistence confirmed

## Dev Changes Made (in working tree, uncommitted)

| File | Change |
|------|--------|
| `sidequest/client/app.py` | NARRATION_CHUNK/END handlers, keyPressEvent fix |
| `sidequest/server/app.py` | Empty narration guard, completion logging |
| `sidequest/media/flux_config.py` | 4 new FluxTierConfig entries |
| `sidequest/renderer/queue.py` | supports_tier() guard before render |
| `sidequest/audio/interpreter.py` | Wasteland mood + SFX keywords |
| `sidequest/audio/models.py` | SETTLEMENT, RUINS, REST enum values |
| `tests/test_flux_config.py` | Updated tier count expectations |
| `tests/test_audio_models.py` | Updated mood count expectations |

## Next Steps (Priority Order)

1. **Restart renderer daemon** and verify renders + audio with Dev's changes
2. **Wire genre theme CSS** — one-line fix, transforms visual experience
3. **Fix streaming markdown finalization** — use simpleMarkdown() not marked.js
4. **Restore aside toggle** from 47-2 commit
5. **Strip markdown from TTS** text
6. **Investigate empty narrator responses** on combat actions
7. **Wire combat agent** to narrative pipeline (epic-level work)
8. **Wire world state updates** — narrator output → game state sync
