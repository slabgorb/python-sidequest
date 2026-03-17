# E12: Discord Media Delivery -- Epic Context

## 1. Epic Overview

E12 wires the existing image generation pipeline to Discord. The entire rendering stack already works: `SceneInterpreter` extracts `StageCue` objects from narrative text, `RenderQueue` processes them asynchronously through a `Renderer` backend, and `RenderResult` objects come out the other end with an `image_path`, dimensions, and tier metadata. What does not exist yet is the last mile -- getting those images from a local file path into a Discord DM alongside the narration they illustrate.

This epic is deliberately narrow. No new rendering logic, no new image generation models, no changes to the SceneInterpreter's pattern-matching rules. The work is: (1) wire `RenderQueue.on_complete` to upload images to Discord, (2) embed scene illustrations with narration, (3) embed NPC portraits and thumbnails, (4) fire character portrait generation during character creation and post the result, and (5) implement the `/map` slash command that serves the current area map on demand.

The PRD functional requirements covered are FR19 (scene illustrations in DMs), FR20 (NPC portraits and thumbnails in DMs), FR21 (`/map` command), and FR22 (character portrait on creation).

### What "Done" Looks Like

- Scene illustrations arrive in each player's DM, attached to (or shortly after) the narration they depict
- NPC portraits and thumbnails appear inline when the narrative introduces visually described characters
- Character creation produces a portrait image that is posted to the game channel and/or the player's DM
- Any player can type `/map` and receive the current area map
- Text-only mode (NullRenderer) continues to work -- no images, no errors, no empty embeds
- All image tiers (`LANDSCAPE`, `SCENE_ILLUSTRATION`, `PORTRAIT`, `TACTICAL_SKETCH`, `CARTOGRAPHY`) route through the same delivery mechanism

## 2. Dependencies

### Hard Dependencies (Must Exist Before E12 Work Starts)

| Dependency | Epic/Story | Status | Why |
|---|---|---|---|
| DM delivery pipeline | 10-4 | Backlog | 12-1 wires `on_complete` to send files via DM -- needs the DM send infrastructure |
| Slash command registration | 9-4 | Backlog | 12-3 (`/map`) is a slash command -- needs the command framework |
| Character creation via DM | 9-6 | Backlog | 12-4 fires portrait generation during character creation -- needs the DM-based CharacterBuilder flow |
| RenderQueue + Renderer pipeline | Existing | Done | `RenderQueue`, `Renderer` ABC, `SceneInterpreter`, all render models exist and are tested |

### Soft Dependencies (Can Develop in Parallel)

| Dependency | Epic | Status | Why |
|---|---|---|---|
| CachedRenderQueue | Existing | Done | Cache-aware variant exists; Discord delivery works with either `RenderQueue` or `CachedRenderQueue` |
| Genre pack art style hints | E2 | Done | Genre packs can influence image style, but delivery is style-agnostic |
| Perception rewriter | E11 | Backlog | Rewritten narration may trigger different StageCues, but that is upstream of delivery |

### Downstream Dependencies

None. No other epic depends on E12. Image delivery is a leaf node in the dependency graph.

### Timing Recommendation

E12 cannot start until 10-4 (DM delivery pipeline) is complete, since every story in this epic sends files through Discord DMs. Stories 12-3 and 12-4 additionally depend on 9-4 and 9-6 respectively. The recommended order is:

1. **12-1** first (core callback wiring) -- all other stories depend on it
2. **12-2** and **12-5** next (scene illustrations and NPC portraits) -- both depend only on 12-1
3. **12-3** and **12-4** last -- these wait on Epic 9 stories

## 3. The Existing Rendering Pipeline

Understanding the pipeline that already exists is essential. E12 adds nothing to it -- only consumes its output.

### Data Flow

```
Narrative text (from Orchestrator)
       |
       v
SceneInterpreter.interpret(narrative, state)
       |
       v
list[StageCue]  (0-2 cues per turn)
       |
       v
RenderQueue.submit(cue)
       |
       v
Renderer.render(cue)  [async, 10-60s depending on tier]
       |
       v
RenderResult  (image_path, width, height, tier, generation_time_ms)
       |
       v
on_complete(result)   <-- THIS IS WHERE E12 PLUGS IN
```

### SceneInterpreter (`sidequest/scene_interpreter.py`)

Rules-based extractor. Scans narrative text for patterns and produces `StageCue` objects:

- Location change keywords ("enters," "arrives," "steps into") produce a `LANDSCAPE` cue
- Combat keywords ("attacks," "draws weapon," "initiative") produce a `TACTICAL_SKETCH` cue
- Character description patterns (appearance + clothing/features) produce a `PORTRAIT` cue
- Magic/special effect keywords produce a `SCENE_ILLUSTRATION` cue with tags
- Atmosphere keywords ("fog," "shadow," "torchlight") produce a `SCENE_ILLUSTRATION` cue

Maximum 2 cues per narrative. Dialogue-only text produces zero cues. No changes needed for Discord delivery.

### RenderQueue (`sidequest/renderer/queue.py`)

Async background worker. Accepts `StageCue` objects via `submit()`, processes them one at a time through the `Renderer`, and calls `on_complete(result)` when each finishes. The `on_complete` callback is injected at construction time:

```python
class RenderQueue:
    def __init__(
        self,
        renderer: Renderer,
        on_complete: Callable[[RenderResult], Awaitable[None]],
    ) -> None:
```

This is the primary integration point for E12. The callback signature is `async (RenderResult) -> None`. E12's job is to provide an implementation that uploads `result.image_path` to the appropriate Discord DMs.

A `CachedRenderQueue` variant also exists, wrapping a `SceneCache` to avoid re-rendering identical cues. It exposes the same `on_complete` interface. Discord delivery works identically with either variant.

### RenderResult (`sidequest/renderer/models.py`)

The output of a render. Key fields for Discord delivery:

- `image_path: Path` -- local file path to the generated image
- `tier: RenderTier` -- which type of image (landscape, portrait, scene illustration, etc.)
- `width: int`, `height: int` -- image dimensions
- `cue: StageCue` -- the original request, useful for logging and for determining context (e.g., which location or characters are depicted)

### RenderTier (`sidequest/renderer/models.py`)

Six tiers exist. Discord delivery should handle all of them:

| Tier | Typical Use | Delivery Context |
|---|---|---|
| `TACTICAL_SKETCH` | Combat overview | Sent with combat narration |
| `SCENE_ILLUSTRATION` | Mood/atmosphere, magic effects | Sent with narration |
| `PORTRAIT` | NPC or character introduction | Sent with narration or on character creation |
| `LANDSCAPE` | Location change panorama | Sent with narration |
| `TEXT_OVERLAY` | Title cards, chapter headers | Sent standalone |
| `CARTOGRAPHY` | Maps | Sent via `/map` command or with narration |

### NullRenderer

When no renderer is configured (text-only mode), the `NullRenderer` is used. It produces no `RenderResult` objects, so `on_complete` is never called. Discord delivery code must tolerate this gracefully -- no "image missing" errors, no empty embeds.

## 4. Design Decisions

### Image Timing Strategy

This is the most important design decision in the epic. The rendering pipeline is asynchronous -- narration is available immediately, but image generation takes 10-60 seconds depending on the tier and backend. Three options were considered:

**Option A: Send narration first, image follows when ready.**
The bot sends the narration DM immediately. When the image finishes rendering (seconds to a minute later), the bot sends a second message with the image. The player reads the narration and the illustration arrives as a follow-up.

**Option B: Hold narration until image is ready.**
The bot waits for the image to render before sending anything. The player sees narration and image together, but waits 10-60 seconds of silence after submitting their action.

**Option C: Send narration with placeholder, edit when image arrives.**
The bot sends narration with an "image generating..." placeholder. When the image is ready, the bot edits the message to add the image. The player sees the narration immediately and the image appears in-place.

**Decision: Option A -- narration first, image follows.**

Reasoning:

1. **Responsiveness matters more than visual pairing.** After a 4-player barrier-sync, every player is already waiting for the Orchestrator's LLM call to complete. Adding another 30-60 seconds of silence (Option B) would make the game feel broken. Players should see narration within seconds of the turn resolving.

2. **Option C is fragile.** Discord message editing has rate limits and can fail silently. If the edit fails, the player never sees the image. Option A's failure mode is better: worst case, the image message fails to send, but the narration was already delivered.

3. **Option A matches the tabletop metaphor.** A DM describes the scene verbally first, then reveals an illustration. The slight delay between narration and image feels natural, not broken.

4. **Implementation simplicity.** Option A requires no coordination between narration delivery and image delivery. The `on_complete` callback fires independently. No message references to track, no edits to manage.

5. **Option A is what the ADR specifies.** The architecture decision record explicitly designs `on_complete` as an independent fire-and-forget callback.

### One Callback, All Tiers

The `on_complete` callback handles all `RenderTier` values through the same code path. There is no reason to route different tiers to different delivery mechanisms -- they all end up as image files attached to Discord DM messages. The `RenderResult.tier` field is available for logging and for optional embed formatting (e.g., portraits might use a smaller embed, landscapes a larger one), but the delivery mechanism is the same.

### Image File Format

`RenderResult.image_path` points to a local file. Discord accepts PNG, JPEG, GIF, and WebP. The renderer backend determines the format. The Discord delivery code should not assume a specific format -- it passes the file path to `nextcord.File()` and lets Discord handle it. Discord will display any supported image format inline.

### Character Portrait Delivery

Character portrait generation during creation (12-4) is a special case. Unlike scene illustrations that follow narration, the character portrait is a one-time event tied to the `CharacterBuilder.build()` completion. The flow:

1. Player finishes character creation via DM (Epic 9-6)
2. The CharacterBuilder produces a `Character` object
3. A `PORTRAIT` StageCue is constructed from the character's description
4. The cue is submitted to the RenderQueue
5. When the portrait renders, `on_complete` sends it to the player's DM and optionally to the game channel with the character announcement

This means 12-4 needs to construct a `StageCue` manually rather than relying on `SceneInterpreter` (which analyzes narrative text, not character objects). The cue's `subject` field should contain the character's physical description.

### /map Command Delivery

The `/map` slash command (12-3) is request-response, not fire-and-forget. The player types `/map`, expects a map, and should get one promptly. Two sub-cases:

1. **A map already exists** (previously rendered `CARTOGRAPHY` for the current location): serve it from cache immediately.
2. **No map exists**: submit a `CARTOGRAPHY` StageCue and deliver it when rendering completes. The player should see an acknowledgment ("Generating map...") and receive the map when it is ready.

The `CachedRenderQueue` handles case 1 automatically via `SceneCache`. For case 2, the `/map` handler needs to either (a) submit a cue and use `on_complete` to deliver the result, or (b) await the render directly. Option (a) is simpler and consistent with the rest of the pipeline.

### NullRenderer Graceful Degradation

When running with `NullRenderer` (text-only mode), the `/map` command should respond with a text description of the current location rather than an error. Scene narration should proceed without image embeds. No "image unavailable" messages -- the absence of images should be invisible to the player.

## 5. Integration Points

### RenderQueue.on_complete Wiring

The primary integration point. At bot startup, when the `RenderQueue` (or `CachedRenderQueue`) is constructed, the `on_complete` callback is set to a function that uploads the image to Discord:

```python
async def on_render_complete(result: RenderResult) -> None:
    """Upload rendered image to all active player DMs."""
    file = nextcord.File(str(result.image_path))
    for player_id in session.players:
        user = bot.get_user(int(player_id))
        if user:
            dm = await user.create_dm()
            await dm.send(file=file)
```

This callback needs access to the `SidequestBot` (for `get_user`) and `MultiplayerSession` (for `session.players`). It should be defined as a method on the bot or session, or as a closure that captures both references.

### SidequestBot.send_to_player

Story 10-4 establishes a `send_to_player` method for delivering narration. Image delivery should use the same DM channel references. The `on_complete` callback should ideally call a shared delivery function rather than reimplementing DM channel lookup.

### SceneInterpreter Integration

No changes to `SceneInterpreter` are needed. The existing flow in the Orchestrator (or wherever `SceneInterpreter.interpret()` is called) already feeds cues into the `RenderQueue`. The only E12 concern is that the `on_complete` at the end of the queue points to Discord rather than (or in addition to) the TUI image panel.

### Character Creation Hook

Story 12-4 requires hooking into the character creation completion event. When `CharacterBuilder.build()` returns a `Character`, the Discord handler (from 9-6) needs to:

1. Extract a portrait-worthy description from the character
2. Construct a `StageCue(tier=RenderTier.PORTRAIT, subject=description, ...)`
3. Submit it to the `RenderQueue`
4. The standard `on_complete` delivers it

The hook point is in the Discord character creation handler, not in `CharacterBuilder` itself.

### Slash Command Registration

Story 12-3 registers `/map` as a slash command. This builds on the command framework from 9-4. The handler:

1. Checks if a cached map exists for the current location
2. If yes, sends it immediately
3. If no, acknowledges the request ("Generating map of [location]...") and submits a `CARTOGRAPHY` cue
4. The `on_complete` callback delivers the rendered map

A challenge: the generic `on_complete` sends images to all players, but `/map` was requested by one player. Options: (a) send the map to everyone (it is shared information), (b) send only to the requester. Recommendation: send to the requester only. Other players can type `/map` themselves. This avoids unsolicited images.

For `/map` specifically, the `on_complete` callback may need to be context-aware -- knowing that a particular render was triggered by a `/map` command from a specific player. This can be handled by tagging the `StageCue.metadata` dict with `{"source": "map_command", "requester": player_id}` and checking it in the callback.

## 6. Story Breakdown Recommendations

### 12-1: Wire RenderQueue on_complete to Discord DM Upload (2 pts, P0)

**The foundation story.** Everything else depends on this.

Scope:
- Implement an `on_complete` callback that takes a `RenderResult` and uploads `image_path` as a `nextcord.File` to player DMs
- Wire this callback into the `RenderQueue` (or `CachedRenderQueue`) constructor at bot startup
- Handle errors gracefully: if the file does not exist, if the DM channel is unavailable, if Discord rejects the upload -- log and continue, never crash the queue
- Respect `NullRenderer`: when no renderer is configured, no callback fires, no errors
- Unit test the callback with a mock renderer that produces a known image path

Acceptance criteria:
- When a `RenderResult` is produced, each active player receives the image in their DM
- Errors in image delivery do not crash the render queue or the bot
- NullRenderer produces no image messages

### 12-2: Scene Illustrations Embedded Inline with Narration (2 pts, P1)

Scope:
- Ensure scene illustrations (`SCENE_ILLUSTRATION`, `LANDSCAPE`, `TACTICAL_SKETCH`) arrive in the correct DM context -- associated with the turn's narration, not random
- Consider adding the scene description as embed text or as a caption so the player knows what the image depicts
- Test with the SceneInterpreter producing cues from narration that triggers location, combat, and atmosphere patterns

Acceptance criteria:
- Scene illustration arrives in DM after (not before) the narration it illustrates
- Image includes context (embed title or filename) indicating what it depicts
- Multiple images from one turn (SceneInterpreter can produce up to 2 cues) both arrive

### 12-3: /map Slash Command (2 pts, P1)

Scope:
- Register `/map` as a slash command
- Handler checks for a cached `CARTOGRAPHY` render for the current `state.location`
- If cached, send immediately to the requester
- If not cached, submit a `CARTOGRAPHY` StageCue with `metadata={"source": "map_command", "requester": player_id}`
- Send an ephemeral acknowledgment ("Generating map of [location]...")
- When the render completes, deliver to the requester only (not all players)
- With `NullRenderer`, respond with a text description of the current location instead of an error

Acceptance criteria:
- `/map` sends the current area map to the player who requested it
- Cached maps are served instantly
- Uncached maps show an acknowledgment and deliver when rendering finishes
- Text-only mode provides a graceful text fallback

### 12-4: Character Portrait on Creation (2 pts, P1)

Scope:
- After `CharacterBuilder.build()` completes in the Discord DM flow (9-6), construct a `PORTRAIT` StageCue from the character's description
- Submit to `RenderQueue`
- When the portrait renders, send it to the player's DM and post it to the game channel as part of the character announcement
- With `NullRenderer`, the character announcement proceeds without a portrait image

Acceptance criteria:
- New character creation produces a portrait image
- Portrait is delivered to the creating player's DM
- Portrait is posted to the game channel with the character name/announcement
- Text-only mode announces the character without an image

### 12-5: NPC Portrait and Thumbnail Embedding (2 pts, P1)

Scope:
- `PORTRAIT` cues generated by the SceneInterpreter (from NPC descriptions in narrative) are delivered to DMs alongside narration
- Thumbnails (smaller images, potentially resized portraits) embed as compact images rather than full-width
- Consider using Discord embed thumbnails for portrait-tier images vs. full images for landscapes

Acceptance criteria:
- NPC portrait images appear in DMs when narration introduces a visually described character
- Portrait images are visually distinct from landscape/scene images (embed formatting or sizing)
- Multiple image types in a single turn (e.g., landscape + portrait) both deliver correctly

## 7. Risks and Open Questions

### Risks

| Risk | Severity | Mitigation |
|---|---|---|
| Image arrives long after narration, feels disconnected | Medium | Option A (narration first) is acceptable per the ADR. If playtesting shows 60s gaps break immersion, consider holding narration for cached images only (instant) and allowing delays for uncached. |
| Discord file upload rate limits | Low | 4 players x 1-2 images per turn is well within Discord's 50 req/sec limit. Burst scenarios (all players finish creation simultaneously) could queue up, but the RenderQueue processes serially anyway. |
| Large image files rejected by Discord | Low | Discord allows files up to 25MB (50MB with Nitro). Generated images are typically 1-4MB. If a renderer produces unusually large files, add a size check before upload. |
| `on_complete` callback has no context about which turn produced the image | Medium | The `RenderResult.cue` field carries the original `StageCue`, which includes `location` and `characters`. For `/map`, use `StageCue.metadata` to tag the source. For scene images, order-of-arrival is sufficient context. |
| Bot sends images to a player who has left the session | Low | Check that `player_id` is still in `session.players` before sending. If the user has blocked the bot or left the server, `send()` will raise -- catch and log. |
| NullRenderer edge cases | Low | Every delivery path must check whether a renderer is configured. The simplest approach: NullRenderer never produces results, so `on_complete` is never called. The `/map` handler needs an explicit check. |

### Open Questions

1. **Should images use Discord embeds or raw file attachments?** Embeds allow richer formatting (title, description, color bar, thumbnail vs. full image). Raw attachments are simpler. Recommendation: start with raw `nextcord.File` attachments for scene images. Use embeds for character portraits (embed title = character name, thumbnail = portrait). Revisit after playtesting.

2. **Should the `/map` result be ephemeral or visible to all?** Ephemeral means only the requester sees it (and it disappears after a while). Non-ephemeral means all players in the DM see it. Since `/map` runs in a DM (not a channel), ephemeral vs. persistent is moot -- it is already private. If `/map` is ever added to the game channel, make it ephemeral so it does not clutter the shared channel.

3. **Should scene images be sent to all players or only unaffected players?** The perception rewriter (E11) may produce different narration for different players. A scene illustration generated from the "true" narration might not match a perception-rewritten version. For MVP, send the same image to all players. If playtesting reveals this breaks immersion for perception-affected players, consider suppressing images for those players or generating separate images (expensive).

4. **Image ordering guarantee.** If two StageCues are submitted from one turn, the RenderQueue processes them sequentially. But Discord message delivery is async. Can images arrive out of order? In practice, the `on_complete` callbacks fire sequentially (the queue is serial), so Discord messages are sent in order. Network jitter could theoretically reorder them, but this is unlikely for DMs to the same user. Acceptable risk.

5. **Should the bot delete old images to avoid DM clutter?** Over a 2-hour session with images every 2-3 turns, a player might receive 20-40 images. This is fine for Discord DMs (no channel clutter concern). Do not delete -- players may want to scroll back and look at earlier scenes.
