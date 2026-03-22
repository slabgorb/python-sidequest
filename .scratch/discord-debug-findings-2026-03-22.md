# Discord Debug Session Findings — 2026-03-22

## Bugs Fixed (11 deployed, 2 commits pushed)

1. **Kokoro TTS model 404** — `kokoro-v0.19` → `kokoro-v1_0` (voice/kokoro.py)
2. **MusicDirector schema mismatch** — system/user prompt JSON schemas unified (agents/music_director.py)
3. **Silent exception swallowing** — background task done callback now logs warnings (orchestrator.py)
4. **Missing `_bg_audio` skip log** — debug log added when audio_queue is None (orchestrator.py)
5. **NPC disposition `int_parsing`** — isinstance guard for string→int coercion (game/state.py)
6. **Opus not auto-loaded on macOS ARM64** — ctypes.util.find_library discovery at startup (discord/bot.py)
7. **Duplicate bot startup guard** — pgrep check prevents multiple bot instances (main.py)
8. **Stage channel support** — DAVE E2EE workaround, auto-discover stage channels (discord/bot.py)
9. **TACTICAL_SKETCH prompt contamination** — skip genre art style for Flux tiers (prompt_composer.py)
10. **Map seeding missing in Discord mode** — seed_discovery_from_origins call added (main.py)
11. **Stage speaker timing** — poll voice state before unsuppress, retry on NotFound (discord/bot.py)

## CRITICAL: Game State Disconnected from Narrative

The world state agent pipeline is NOT producing valid patches. The narrator tracks everything
(items, location, NPCs, HP) in its own context, but the mechanical game state is nearly empty:

- `/inventory` always returns "Inventory is empty" even after narrator describes acquiring items
- `/map` returns garbage location ("a worn leather scabbard" instead of "stilt village")
- `/status` works BUT is narrator-driven — it generates correct info from LLM context, not game state
- HP damage from combat (7/10) was never persisted to game state
- No character creation happened — narrator assigned "Human Fighter Level 1" on its own
- Combat agent never triggered across 25+ turns including explicit fights

**Root cause:** The world state agent is either not running, not producing valid JSON patches,
or `apply_patch` is silently failing. The prompt fix (inventory extraction instructions) had no effect.
This needs code-level investigation of the `_bg_state_update` → world_state agent → JSON patch pipeline.

## Bugs Found (not yet fixed, tracked for stories)

### Voice / Audio
- **DAVE protocol blocks voice** — Discord deployed E2EE (DAVE) March 2, 2026. Pycord 2.6 doesn't support it. discord.py 2.7 does. Migration needed (1-2 stories). Stage Channel workaround available (exempt from DAVE).
- **Pygame music plays locally only** — when voice join fails, pygame mixer stays active but audio only comes from host machine speakers, not Discord voice channel. Players hear nothing.

### Render Pipeline
- **TACTICAL_SKETCH routes to SDXL not Flux** — tier is correctly identified but PromptComposer prepends genre art style prefix to ALL tiers including Flux tiers. Flux tactical_sketch should get simple map prompt, not genre art style.
- **Genre art style overwhelms character descriptions** — "fantasy" → armored knight for everyone. "Post-apocalyptic" → power armor and mechs. Barkeeps, gatekeepers, scavengers all rendered in full battle gear. The genre prefix biases SDXL toward trope defaults regardless of the actual subject.
- **Beat filter default-allow** — renders too aggressively. Fishmongers and herb sellers get illustrations. Fix built and tested but reverted (too risky for game day). Default should be deny with explicit allow patterns.
- **TEXT_OVERLAY tier never produced** — no SceneInterpreter rule generates TEXT_OVERLAY. Documents, notices, letters rendered as SCENE_ILLUSTRATION instead. Fix built and tested but reverted.
- **Image timing / spam** — renders appear AFTER narration text, at bottom of message. Old images linger. Players scrolling see text → unrelated old image → new text. Reduces narrative impact.

### Game State
- **Inventory not tracking narrative items** — narrator describes finding items (water pouches, rebar, canister) but `/inventory` returns empty. World state agent not extracting items from narration.
- **`/map` text-only** — returns plain text location, no visual map rendering for mutant_wasteland genre. May need map data in genre pack.

### From SQ-1 Architect Audit (non-crashing)
- `Channel.send()` wrong signature in `orchestrator.py:732` stop() method (dead code)
- 5 unwired genre pack config fields (encounter_base_tension, hp_formula, voice_presets, required_voice_models, banned_spells/custom_rules)

## Player Experience Observations

### Narration Quality: Excellent (both genres)
- Low fantasy: atmospheric, natural quest hooks, in-character NPCs (gatekeeper, barkeep, Alderman Croft, boy Corvin)
- Mutant wasteland: desolate, mysterious, emotionally resonant (injured dog, Maren relationship, scavenger standoff)
- Genre swap transforms the entire experience seamlessly
- Agency consistently respected — narrator never controls the player's response

### Render Quality: Good but over-geared
- Art style shifts correctly between genres (watercolor vs digital painting)
- Scene subjects are topical and well-extracted
- Characters consistently over-equipped (armor/gear bias from genre prefix)
- TACTICAL_SKETCH not using Flux, produces Mondrian-style art instead of simple maps

### Pacing
- Response time ~15-20s per turn — acceptable but noticeable
- Beat filter suppresses same-location dialogue turns (good)
- Beat filter allows too many exploration renders (fishmonger, herb seller)
- No turn-based render cooldown

### Audio
- Music working via local pygame (confirmed by user hearing it)
- No Discord voice delivery (DAVE)
- TTS completely dead until voice connection works

### Slash Commands
- `/map` — works but text-only, no visual map for mutant_wasteland
- `/inventory` — works but always empty (items not tracked from narration)
- `/help`, `/status` — not tested this session
