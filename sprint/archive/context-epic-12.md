# Epic 12: Discord Media Delivery

## Overview

Epic 12 wires the existing image generation pipeline (SceneInterpreter + RenderQueue) to Discord, embedding scene illustrations, NPC portraits, character portraits, and map images directly into player DMs. This is the visual companion to Epic 11's narrative delivery -- players see the world, not just read about it. The rendering infrastructure already exists and is tested; what remains is connecting the RenderQueue's `on_complete` callback to Discord's file upload API and building the slash command and creation-time triggers.

**Priority:** P1
**Repo:** sidequest
**Stories:** 5 (10 points)

## Planning Documents

| Document | Path | Relevant Sections |
|----------|------|-------------------|
| **PRD: Discord Multiplayer Integration** | `sprint/planning/prd-discord-multiplayer.md` | FRs 19-22 (Image Delivery), FR10 (character portrait on creation), Design scenario: party enters ruined temple |
| **PRD Validation** | `sprint/planning/prd-discord-multiplayer-validation.md` | Validation of media delivery requirements |

## Background

### Why This Epic Exists

SideQuest already generates images -- the SceneInterpreter extracts visual cues from narrative text, the RenderQueue manages async generation via Flux/SDXL workers, and results flow back through an `on_complete` callback. In the TUI, this callback updates the image panel. For Discord multiplayer, these images need to reach players as embedded files in their DMs alongside narration text.

The PRD's design scenario makes the value concrete: "The party enters a ruined temple. Each player's DM shows the scene description and a generated image." Without Epic 12, Discord players get text-only narration while the full visual pipeline sits idle.

### Current State of Image Infrastructure

The image pipeline is split across two packages:

- **`sidequest/scene_interpreter.py`** -- `SceneInterpreter` extracts visual scene descriptions from narrative text, producing structured prompts for image generation.
- **`sidequest/renderer/`** -- `RenderQueue` manages async image generation. It accepts render requests, dispatches to workers (Flux or SDXL via `renderer_factory.py`), and fires `on_complete(RenderResult)` when an image is ready. `CachedRenderQueue` adds a cache layer. `RenderResult` contains the generated image data.
- **`sidequest/media/`** -- `PromptComposer` builds generation prompts, worker backends (`flux_worker.py`, `sdxl_worker.py`) handle the actual generation, `ImageCache` manages caching.

The `on_complete` callback pattern is the integration point -- story 12-1 wires a Discord-specific callback that uploads the image to the player's DM channel.

### Design Decision: Inline Embedding

Images embed directly in the DM message containing narration, not as separate messages. This keeps the visual context tied to the narrative moment. Discord's embed API supports image attachments on messages, so the narration delivery path must await image generation before sending (or edit the message to add the image after generation completes).

## Technical Architecture

### Component Diagram

```
Narrative Text (from Orchestrator)
       │
       ▼
SceneInterpreter ──► visual prompt
       │
       ▼
RenderQueue.submit(prompt)
       │
       ▼ (async generation via Flux/SDXL worker)
       │
on_complete(RenderResult)
       │
       ├──► TUI: ImagePanel.update() (existing)
       │
       └──► Discord: upload to player DMs (NEW — 12-1)
                │
                ▼
        discord.File(image_bytes)
                │
                ▼
        player_dm.send(embed=narration_embed, file=image_file)
```

### Key Files

| File | Status | Role |
|------|--------|------|
| `sidequest/renderer/queue.py` | Exists | `RenderQueue` + `CachedRenderQueue` with `on_complete` callback |
| `sidequest/renderer/models.py` | Exists | `RenderResult`, `RenderRequest` models |
| `sidequest/renderer/base.py` | Exists | `Renderer` ABC for worker backends |
| `sidequest/scene_interpreter.py` | Exists | `SceneInterpreter` -- narrative to visual prompt extraction |
| `sidequest/media/renderer_factory.py` | Exists | Factory for selecting Flux vs SDXL worker |
| `sidequest/media/prompt_composer.py` | Exists | Builds generation prompts from scene descriptions |
| `sidequest/media/cache.py` | Exists | `ImageCache` for rendered images |
| `sidequest/discord/bot.py` | Exists | `SidequestBot` -- Discord bot with DM delivery |
| `sidequest/discord/character_create.py` | Exists | Character creation flow in DMs (portrait trigger point for 12-4) |
| `sidequest/discord/commands/map.py` | Exists | `/map` command skeleton (12-3 wires image serving) |
| `sidequest/discord/commands/start.py` | Exists | `/start` command -- session lifecycle |

### Data Flow: Scene Illustration (Story 12-2)

1. **Orchestrator** produces narration text for a turn.
2. **SceneInterpreter** extracts a visual scene description.
3. **RenderQueue** submits generation request to the active worker (Flux/SDXL).
4. Worker completes, `on_complete` fires with `RenderResult`.
5. **Discord callback** (12-1) receives the result, wraps the image bytes as `discord.File`.
6. **DM delivery** embeds the image inline with the narration message for each player.

### Integration Pattern: on_complete Callback

The `RenderQueue` already accepts an `on_complete: Callable[[RenderResult], Awaitable[None]]` in its constructor. For Discord, the callback must:

1. Convert `RenderResult` image data to `discord.File`
2. Determine which players should receive the image (all players for scene illustrations, specific player for character portraits)
3. Attach the file to the narration message in each recipient's DM

This same callback pattern will be reused by Epic 13 for audio delivery -- establishing it cleanly here matters.

### /map Command (Story 12-3)

The `/map` slash command serves the current area's map image on demand. Unlike scene illustrations (pushed automatically), this is pull-based:

1. Player invokes `/map` in the game channel or DM.
2. Bot retrieves the current area's map from the world state.
3. If a rendered map exists in cache, serve it immediately.
4. If not, queue a generation and respond when ready.

### Character Portrait (Story 12-4)

Triggered during character creation (in `character_create.py`), not during normal turn flow:

1. Character creation completes via the CharacterBuilder state machine.
2. A portrait generation request fires based on the character's description and archetype.
3. On completion, the portrait is posted to the game channel (FR10: "Bot announces new characters with a generated portrait").

## Cross-Epic Dependencies

**Depends on:**
- Epic 9 (Discord Bot Foundation) -- provides `SidequestBot`, nextcord integration, DM delivery mechanics
- Epic 10 (Multiplayer Turn Engine) -- provides turn resolution that triggers narration + image delivery
- Epic 11 (Perception & Asymmetric Information) -- perception-altered players may receive different images or captions

**Depended on by:**
- Epic 13 (Discord Audio & Voice Channel) -- follows the same `on_complete` callback pattern for routing audio to Discord; Epic 12 establishes the pattern
- Epic 14 (Discord Session Quality of Life) -- drop-in players (14-3) need to receive current scene images on join
