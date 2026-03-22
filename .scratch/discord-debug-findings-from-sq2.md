# Discord Debug Session Findings — 2026-03-22

Deep interactive playtest across 4 genres (low_fantasy/shattered_reach, mutant_wasteland, elemental_harmony, low_fantasy/pinwheel_coast), 30+ turns per genre, exercising narration, combat, NPC interaction, trade, slash commands, and render pipeline.

## Bugs Fixed This Session (15 fixes, 4 commits pushed)

1. **Kokoro TTS model 404** — model renamed on HuggingFace, updated reference (voice/kokoro.py)
2. **MusicDirector schema mismatch** — system/user prompt JSON schemas unified (agents/music_director.py)
3. **Silent exception swallowing** — background task done callback now logs warnings (orchestrator.py)
4. **Missing `_bg_audio` skip log** — debug log added when audio_queue is None (orchestrator.py)
5. **NPC disposition `int_parsing`** — isinstance guard for string→int coercion (game/state.py)
6. **Opus not auto-loaded on macOS ARM64** — ctypes.util.find_library discovery at startup (discord/bot.py)
7. **Duplicate bot startup guard** — pgrep check prevents multiple bot instances (main.py)
8. **Stage channel support** — auto-discover and connect to stage channels (discord/bot.py)
9. **TACTICAL_SKETCH prompt contamination** — skip genre art style for Flux tiers (prompt_composer.py)
10. **Map seeding missing in Discord mode** — seed_discovery_from_origins call added (main.py)
11. **Stage speaker timing** — poll voice state before unsuppress, retry on NotFound (discord/bot.py)
12. **WorldStatePatch type coercion** — location dict→str, inventory dict→str, hp str→int (agents/world_state.py)
13. **Robust JSON extraction in validate_patch** — multi-strategy parsing like MusicDirector (agents/world_state.py)
14. **Killed garbage fallback regex** — _fallback_location_from_narrative removed, location stays unchanged on failure (orchestrator.py)
15. **World auto-detection** — auto-pick single world directory when DISCORD_WORLD not set (main.py)

## In Progress (Dev working)

- **discord.py migration** — pycord replaced by discord.py 2.7.1 (already installed). Bot code needs API updates: Bot class, 13 slash commands, voice receiver stub. DAVE voice support comes free with this.
- **`_voice_is_active = False`** — bundled with migration. Stops 15-message-per-turn spam.
- **TEXT_OVERLAY scene interpreter rule** — re-applying document detection for notices/letters/scrolls
- **`DISCORD_PRESET` in Discord mode** — world builder presets (fresh/early/mid/veteran) not wired into Discord mode

## Future Stories (for PM to prioritize)

### Epic: Combat & Crunch System

**Context:** Across 30+ turns in 3 genres including explicit fights, the combat agent NEVER triggered. All combat is narrator-driven. The narrator writes beautiful combat but with no mechanical consequences — HP resets, no death risk, no XP, no resource pressure.

| Story | Description | Size | Priority |
|-------|-------------|------|----------|
| **Intent router → combat agent** | The orchestrator's intent router always sends to narrator, never to combat agent. Need combat detection and agent switching. | L | P1 |
| **Mechanical combat rounds** | Initiative, attack rolls, damage calculations, turn order. Genre packs define rules but nothing enforces them. | L | P1 |
| **HP persistence & death risk** | HP changes from combat must persist. Type coercion fix deployed but narrator needs permission to let players fail/die. | M | P1 |
| **XP & progression wiring** | Genre packs define progression (affinities, milestones). Nothing awards XP or tracks advancement. | M | P2 |
| **Character creation in Discord** | No character builder flow in Discord mode. Narrator assigns "Human Fighter Level 1" on its own. | M | P2 |

### Epic: Render Pipeline Quality

| Story | Description | Size | Priority |
|-------|-------------|------|----------|
| **Beat filter tuning** | Default-allow renders too aggressively (fishmongers, herb sellers). Fix built, tested, reverted. Need default-deny with explicit high-signal allow patterns + turn cooldown. | M | P2 |
| **Genre art style overwhelms subjects** | SDXL treats "fantasy" as "armored" and "post-apocalyptic" as "power armor." Barkeeps rendered in full battle gear. Prompt composer needs smarter subject-vs-style balance. | M | P2 |
| **Tactical map quality** | Flux tactical maps are functional but rough. Need clearer position labels, readable layouts, proper legend. | M | P3 |
| **Image timing / delivery order** | Renders appear AFTER narration text, at bottom. Old images linger while new narrative has moved on. Consider inline delivery or edit-based reveal. | S | P3 |
| **Visual map rendering** | `/map` returns text, not visual overlay. World slug and cartography gates still failing for some genres. Tier 1 (fog of war PNG) never fires. | M | P2 |

### Epic: Discord Voice & Audio

| Story | Description | Size | Priority |
|-------|-------------|------|----------|
| **discord.py migration completion** | IN PROGRESS. Bot class, slash commands, voice receiver stub. DAVE voice comes free. | M | P0 |
| **TTS narration delivery** | Sentence-paced text reveal synced with TTS playback. Design exists (`_send_voice_synced`) but needs TTS actually working first. | M | P2 |
| **Voice input (player speech)** | discord.py has no `sinks` module. Need alternative for player speech→text. Consider Whisper via raw UDP or drop voice input. | L | P3 |

### Epic: TUI ↔ Discord Parity

**Context:** Multiple features work in TUI but not Discord. Every feature should be tested in both modes.

| Story | Description | Size | Priority |
|-------|-------------|------|----------|
| **`--preset` in Discord mode** | World builder presets (fresh/early/mid/veteran) only work in TUI. Discord mode always starts fresh. | S | P1 |
| **Cartography seed on save load** | `seed_discovery_from_origins` was missing in Discord. Fixed, but need audit for other TUI-only init steps. | S | P2 |
| **Parity audit** | Systematic comparison of `main.py` TUI flow vs `run_discord()` flow. Document all gaps. | M | P2 |

### Standalone Bugs

| Story | Description | Size | Priority |
|-------|-------------|------|----------|
| **NPC message spam** | Bot sends 15+ messages per NPC turn when `_voice_is_active` is true but TTS isn't streaming. Immediate fix: `return False`. Long-term: message edit-based progressive reveal. | S | P0 |
| **Narrator continuity drift** | Puppy count changed from 2→3 mid-session. Narrator self-corrected but world state should prevent this. Need state validation feeding back to narrator context. | S | P3 |
| **`/status` vs `/inventory` disagreement** | `/status` is narrator-driven (correct but from LLM context). `/inventory` reads game state (now working post-fix). Should unify — `/status` should pull mechanical data from state, narrator fills flavor. | M | P2 |
| **Embed vs content inconsistency** | Some turns deliver narration as message `content`, others as embed-only (MCP can't read). Should be consistent. | S | P3 |
| **`Channel.send()` wrong signature** | `orchestrator.py:732` in stop() method. Dead code, won't crash during gameplay. | S | P4 |
| **5 unwired genre pack fields** | encounter_base_tension, hp_formula, voice_presets, required_voice_models, banned_spells/custom_rules — loaded but never consulted. | M | P3 |

## Player Experience Summary

### Narration Quality: 10/10
- Tested across low_fantasy, mutant_wasteland, elemental_harmony, pinwheel_coast
- Genre swap transforms the entire experience seamlessly — same engine, completely different worlds
- NPCs are distinct, motivated, consistent across 30+ turns (Maren, Dov, Casimir, Petra, Shen Mei, Dockmaster Press)
- Agency consistently respected — narrator never forces player actions
- World coherence excellent — quests thread naturally, details persist, locations feel real
- Writing quality is publication-grade

### Crunch Quality: 2/10
- Combat agent never triggers — all combat narrator-driven
- No mechanical HP tracking, XP, or progression
- Inventory tracking now works (post type-coercion fix) but was completely broken
- `/status` is narrator-driven, not state-driven
- No death risk — narrator protects player from failure
- No character creation flow in Discord mode

### Render Quality: 7/10
- Genre art styles shift correctly (watercolor, digital painting, anime)
- Scene subjects are topical and well-extracted
- TACTICAL_SKETCH now routes to Flux correctly (post prompt-composer fix)
- Characters consistently over-geared (SDXL style bias)
- TEXT_OVERLAY tier exists but nothing produces it (fix in progress)

### Audio: 1/10
- Music pipeline works (MusicDirector fixed, cues generated)
- Audio plays locally via pygame only — players hear nothing
- DAVE protocol blocks all Discord voice — discord.py 2.7.1 migration in progress
- TTS dead until voice works
