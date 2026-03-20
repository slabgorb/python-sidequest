# Epic 25: TUI as Primary Local Play Experience

## Overview

Make the Textual TUI the default `sidequest` entry point and wire five disconnected subsystems into the live application. The six stories in this epic are a pure wiring sprint — nearly all target code is already written and tested, but none of it is reachable from the running game. Completing this epic makes the TUI a fully functional local play environment: sessions are saveable and restorable, combat events render with Rich formatting, images adapt to small terminals, audio state reflects reality in real time, and the Piper TTS pipeline speaks narration through the local audio device. The Discord dependency disappears for day-to-day playtesting.

**Priority:** P1
**Repo:** sidequest
**Stories:** 6 stories, 12 points total

## Background

### The Problem

The Textual TUI (`sidequest/ui/app.py`) was built alongside a Rich-based CLI REPL (`sidequest/main.py`). The REPL is still the registered `sidequest` CLI entry point in `pyproject.toml`. The TUI is only reachable via `python -m sidequest`, which is an undiscoverable path for developers and players. More critically, several TUI subsystems are in a built-but-disconnected state:

- `SessionPickerScreen` exists with full save/load/delete logic but no command or key binding opens it
- `combat_narrative.py` has `format_damage`, `format_combat_event`, and friends, but `app.py` and `narrative.py` never import it
- `ImagePanel` hides entirely below 120 columns — no overlay or collapse fallback
- `AudioStatus` only refreshes post-command, leaving stale state during long narrations
- The Piper TTS pipeline in `Orchestrator` requires a `voice_adapter` to activate; the TUI never provides one

The Sunday 2026-03-22 game session is using local playtesting as a primary rehearsal loop. Every story in this epic directly reduces friction in that loop.

### The Disconnection Pattern

SideQuest has a recurring pattern: subsystems are fully built and unit-tested in isolation, then left unconnected because the entry point changed or the wiring story was deferred. Epic 19 addressed this for the orchestrator layer. Epic 25 addresses the same pattern at the TUI layer.

### What's Already Done

The TUI itself is functional end-to-end: character creation (`CharacterCreationScreen`), genre theming (`_GenreThemeDescriptor`), narrative scrolling, party status, quest log, action bar, turn order display, image rendering via imgcat, and the orchestrator worker loop (`_handle_command`). The auto-save path (`saves/autosave.json`) and the save directory structure are also implemented.

## Technical Architecture

### TUI Widget Tree

```
SidequestApp (App)
├── VerticalScroll #narrative          ← NarratorMessage / PlayerMessage / SystemMessage
│     └── LoadingIndicator #thinking   ← shown during orchestrator call
├── PartyStatusPanel #party-status     ← responsive: hidden < 80 cols
├── QuestLogPanel #quest-log           ← responsive: hidden < 120 cols
├── TurnOrderDisplay #turn-order       ← responsive: hidden < 60 cols; combat-only
├── ActionBar #action-bar              ← combat-only (always hidden outside combat)
├── CommandInput #input-widget         ← always visible
├── ImagePanel #image-panel            ← responsive: hidden < 120 cols  ← GAP (25-4)
├── AudioStatus #audio-status          ← stale post-command only          ← GAP (25-5)
└── Static #info-bar                   ← responsive: hidden < 80 cols

Screens (pushed over base app):
├── CharacterCreationScreen            ← wired (on_mount when no game_state)
├── CharacterSheetScreen               ← wired (/party command)
└── SessionPickerScreen                ← EXISTS, NOT WIRED                ← GAP (25-2)
```

### Responsive Layout Breakpoints

`sidequest/ui/responsive.py` — `WIDE_MIN = 120`, `MEDIUM_MIN = 80`, `NARROW_MIN = 60`

| Width | Visible panels |
|-------|---------------|
| ≥ 120 | narrative, input, party-status, quest-log, image-panel, info-bar, turn-order |
| 80–119 | narrative, input, party-status, info-bar, turn-order |
| 60–79 | narrative, input, info-bar, turn-order |
| < 60 | narrative, input only |

`image-panel` only appears at ≥ 120. No overlay or collapsed fallback exists for narrower terminals.

### Component Map

```
pyproject.toml
  sidequest = "sidequest.main:main"          ← Rich REPL  ← GAP (25-1)
  (should be) "sidequest.__main__:main"      ← TUI boot path

sidequest/__main__.py
  GenrePackLoader → SidequestApp(genre_pack, theme, genre_pack_dir)
  → app.run()

sidequest/main.py                            ← OLD REPL — becomes discord-only or removed
  argparse → character_creation_flow() → Orchestrator → Rich game loop

sidequest/ui/app.py  (SidequestApp)
  on_mount()
    └─ push CharacterCreationScreen if no game_state
  on_command_input_submitted()
    └─ run_worker(_handle_command())
  _handle_command()
    └─ asyncio.to_thread(asyncio.run(orchestrator.handle_player_input()))
    └─ append_narrative(response)
    └─ _render_scene_images(response)
    └─ audio_snapshot() → AudioStatus.update_state()   ← post-command only (25-5)
    └─ game_state.save(saves_dir / "autosave.json")    ← flat file (25-2)
  on_session_loaded()
    └─ self.game_state = event.game_state              ← no orchestrator reinit (25-2)
  on_new_session_requested()
    └─ push CharacterCreationScreen

sidequest/ui/session_picker.py (SessionPickerScreen)    ← NOT REACHABLE (25-2)
  list_sessions(saves_dir) → scans for <slot>/metadata.json subdirs
  _do_load() → GameState.load(<slot>/state.json) → post SessionLoaded
  _do_save() → saves_dir/<timestamp>/state.json + metadata.json
  _do_new_game() → post NewSessionRequested
  [NO command/binding in app.py opens this screen]

sidequest/ui/combat_narrative.py                        ← NEVER IMPORTED (25-3)
  format_damage(amount) → "[red bold]-N HP[/red bold]"
  format_healing(amount) → "[green bold]+N HP[/green bold]"
  format_indicator(type) → crit / miss / dodge markup
  format_combat_event(event_dict) → full attack line with markup
  [app.py and narrative.py never import or call these]

sidequest/ui/image_panel.py (ImagePanel)                ← HIDDEN < 120 COLS (25-4)
  display_render_result(RenderResult) → imgcat_encode or text fallback
  fallback_mode = not is_iterm2()
  [no overlay or collapsible behavior for narrow terminals]

sidequest/ui/audio_status.py (AudioStatus)              ← STALE BETWEEN COMMANDS (25-5)
  update_state(MixerSnapshot) → refreshes widget
  [only called from _handle_command after orchestrator returns]
  [no background poll or push during long narrations]

sidequest/orchestrator.py
  audio_snapshot() → MixerSnapshot (polls audio_mixer + audio_queue.current_mood)
  voice_adapter — None in TUI context; TTS pipeline inactive when None
  _process_voice_narration() → PiperEngine → voice_adapter.stream_voice()
  [TUI never sets voice_adapter, so TTS is dead (25-6)]
```

### Identified Gaps per Story

| Story | Gap | Location | Fix |
|-------|-----|----------|-----|
| 25-1 | CLI entry point wrong | `pyproject.toml` line 27 | Change `sidequest.main:main` → `sidequest.__main__:main`; preserve `--discord` flag path |
| 25-2 | SessionPickerScreen unreachable | `app.py` — no trigger | Add `/save` and `/load` commands in `on_command_input_submitted`; push `SessionPickerScreen(saves_dir, game_state)`; fix `on_session_loaded` to reinit orchestrator + child widgets; fix auto-save path to use `<slot>/state.json` + `metadata.json` |
| 25-3 | Combat formatters unused | `combat_narrative.py` never imported | Import in `app.py`; use in `append_narrative` or a new `append_combat_event` method for combat-typed messages from orchestrator |
| 25-4 | Image panel hidden < 120 cols | `responsive.py` WIDE_MIN + `_apply_responsive_layout` | Add overlay variant: at 80–119 cols show a collapsible/togglable image panel, or show image-panel as a popup screen on render result; fallback to description-only text at < 80 |
| 25-5 | AudioStatus only updates post-command | `_handle_command` line 276–277 | Add Textual `set_interval` timer in `on_mount` polling `orchestrator.audio_snapshot()` every N seconds; or push `MixerSnapshot` events from orchestrator background task |
| 25-6 | Piper TTS dead in TUI | `orchestrator.py` voice_adapter is None | Implement a `LocalVoiceAdapter` that wraps pygame/sounddevice; instantiate in `__main__.py` or `_prime_orchestrator`; pass to `Orchestrator`; reuse `PiperEngine` already initialized in orchestrator |

### Critical Bug: Session Load Doesn't Reinit Orchestrator

`on_session_loaded` (app.py lines 315–317) only assigns `self.game_state = event.game_state`. The orchestrator keeps its reference to the old state object, all child widgets keep stale references, and `_agents_ready` is unchanged. After a load, commands will be processed against the pre-load state. Story 25-2 must reinitialize the orchestrator (or patch it in-place with `orchestrator.state = new_state`) and refresh all child widgets — the same pattern used in `_on_character_created` (lines 408–413).

### Critical Bug: Auto-Save Path Mismatch

`_handle_command` auto-saves to `saves_dir/autosave.json` (a flat file). `SessionPickerScreen.list_sessions()` scans for subdirectories containing `metadata.json`. Auto-saves are invisible to the picker. Story 25-2 must migrate auto-save to `saves_dir/autosave/state.json` + `saves_dir/autosave/metadata.json`.

### Double Event Loop Pattern

`_handle_command` uses `asyncio.to_thread(lambda: asyncio.run(...))` to call the orchestrator, which itself runs blocking subprocess calls (`claude -p`). This pattern is a known workaround for running a second event loop from within Textual's event loop. Story 25-5's polling timer and 25-6's voice streaming must respect this boundary — voice audio output must happen outside the Textual event loop thread, either via the worker mechanism or a separate thread with its own loop.

### Dependency Chain

```
25-1 (entry point)       — no deps
25-2 (session picker)    — no deps
25-3 (combat narrative)  — no deps
25-4 (image panel)       — no deps
25-5 (audio updates)     — no deps
25-6 (voice/TTS)         — depends on 25-5 (audio status must reflect TTS ducking state)
```

Stories 25-1 through 25-5 are fully independent and can be worked in parallel.

### Key Files

| File | Role |
|------|------|
| `pyproject.toml` | `[project.scripts]` — change entry point (25-1) |
| `sidequest/__main__.py` | TUI boot path — target entry point after 25-1 |
| `sidequest/main.py` | Old Rich REPL — redirect to `--discord` only or deprecate |
| `sidequest/ui/app.py` | Central wiring target for 25-2, 25-3, 25-4, 25-5, 25-6 |
| `sidequest/ui/session_picker.py` | SessionPickerScreen — wire in 25-2 |
| `sidequest/ui/combat_narrative.py` | Format functions — wire in 25-3 |
| `sidequest/ui/image_panel.py` | ImagePanel — responsive overlay in 25-4 |
| `sidequest/ui/responsive.py` | `WIDE_MIN = 120`, `get_visible_panels()` — extend in 25-4 |
| `sidequest/ui/audio_status.py` | `AudioStatus.update_state()` — real-time push in 25-5 |
| `sidequest/orchestrator.py` | `audio_snapshot()`, `voice_adapter`, `_process_voice_narration()` — 25-5, 25-6 |

## Cross-Epic Dependencies

**Depends on:**
- Epic 22 (Voice/WebSocket) — `PiperEngine` and `SynthesisStream` are already initialized in the orchestrator when a `voice_adapter` is set; 25-6 reuses this pipeline without modification. The WebSocket cleanup work (22-5) ensures clean lifecycle management that the local adapter must mirror.
- Epic 19 (Integration Wiring) — the `_on_character_created` pattern for reinitializing child widgets after state change (19-2 context formatting, 19-6 NPC instantiation) is the exact template 25-2 must follow for session load.
- Epic 24 (Character Progression) — `ProgressionState` data will surface in `PartyStatusPanel` once 24-1 through 24-3 land; 25-2's session load must preserve progression state correctly through the `GameState.load()` path.

**Depended on by:**
- Sunday 2026-03-22 game session — 25-1 and 25-2 are blocking for frictionless local rehearsal. The TUI must be the default and sessions must be restorable before the session date.
- Future local-only genre packs — the `LocalVoiceAdapter` introduced in 25-6 becomes the reference implementation for any TTS sink that is not Discord.
