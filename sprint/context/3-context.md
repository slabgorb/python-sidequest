# Epic E3: Art Director

## Epic Overview

E3 delivers the visual layer of the AI Dungeon Master. The core conceit: every narrative beat is a stage direction, and the Art Director is the production designer who interprets those directions into images the player sees in their terminal.

This epic introduces the **Theatre Model** -- a pipeline that treats the game loop like a stage production. The Narrator writes the script. The SceneInterpreter reads it and calls lighting, blocking, and set changes. The PromptComposer translates those calls into the visual language of diffusion models. The workers (SDXL, FLUX) render the final image. The Renderer composites and displays it.

What ships at the end of E3:

- Images appear inline in the terminal during gameplay, generated from narrative context
- Five speed tiers from 2-second tactical sketches to 90-second cartography
- A shared media worker infrastructure that E5 (maps/diagrams) and E6 (voice synthesis) will reuse
- Style consistency enforced through genre packs (from E2), not prompt engineering whack-a-mole
- Scene caching so revisiting the same tavern does not re-render it

The Art Director is not decorative. It is a core DM capability. A low-fantasy game where magic is rare and feared needs visuals that reinforce that -- muddy roads, rusted iron, candlelight through warped glass. The Art Director enforces genre discipline that text alone cannot.

---

## Dependencies

### What E3 needs

| Dependency | What it provides | Status |
|---|---|---|
| **E1: Core Storytelling Loop** | Orchestrator, game state, agent system, narrative log. E3 hooks into the orchestrator's game loop to trigger image generation after each narrative beat. | In progress (1-7 active) |
| **E2: Genre Packs** | Style blocks (positive/negative prompt suffixes, model selection, guidance scale, base seed). Without genre packs, PromptComposer has no style vocabulary. | Backlog |

E3 can begin work on stories 3-1 through 3-3 in parallel with E2, since those are infrastructure. 3-6 (PromptComposer) is the hard dependency on E2 -- it consumes genre pack style blocks directly.

### What depends on E3

| Consumer | What it needs from E3 |
|---|---|
| **E5: Tactical Maps** | Renderer abstraction, FLUX worker (text rendering for labels), worker subprocess pattern |
| **E6: Voice Synthesis** | Worker subprocess pattern (JSON stdin/stdout protocol), Renderer's async media pipeline |

The worker subprocess pattern (3-3) is the most reused piece. Design it as a generic protocol, not an image-specific one.

---

## Architecture: The Theatre Model

The Theatre Model is the conceptual framework that unifies visual (and later audio) media generation in Sidequest. It borrows from theatrical production:

```
  SCRIPT            STAGE DIRECTIONS       PRODUCTION          RENDERING
  ------            ----------------       ----------          ---------
  Narrator          SceneInterpreter       PromptComposer      SDXL/FLUX
  agent writes  ->  extracts visual    ->  builds diffusion ->  workers
  narrative         cues (StageCues)       prompts from         generate
  prose             from the text          cues + genre pack    images
```

### Key concepts

**The Script** is the narrative text produced by the Narrator (or Combat, or NPC) agent. It is prose written for the player. The Art Director never modifies it.

**StageCues** are structured extractions from the script. A StageCue is not a prompt -- it is a semantic description of what changed visually. Think of it as the stage manager's notes:

```python
@dataclass
class StageCue:
    cue_type: Literal["scene", "action", "portrait", "map", "mood_shift"]
    location: str | None          # "dimly lit tavern", "forest clearing"
    characters_present: list[str] # who is visible
    mood: str                     # "tense", "peaceful", "ominous"
    lighting: str                 # "candlelight", "overcast dawn", "torchlit"
    key_objects: list[str]        # "rusted sword on the table", "wanted poster"
    motion: str | None            # "the door swings open" -- action cues
    tier_hint: int                # 1-5, suggested speed tier
```

**The PromptComposer** takes a StageCue and a genre pack style block and produces the actual diffusion model prompt (positive, negative, model choice, step count, guidance scale, seed). This is where art direction happens. The genre pack says "Russian Constructivist propaganda poster aesthetic, bold geometric shapes" and the StageCue says "tavern, candlelight, tense" and the PromptComposer merges them into a coherent generation request.

**Workers** are isolated subprocesses that own the GPU. Only one worker touches the GPU at a time (MPS limitation). They receive JSON on stdin, produce JSON on stdout, and hold the model warm between generations. They know nothing about the game -- they just render what they are told.

**The Renderer** is the async orchestration layer that manages the pipeline. It decides when to generate (not every narrative beat needs an image), queues work, and handles display. Critically, it runs generation in parallel with TTS narration (E6) so the player never stares at a loading bar.

### Why this layering matters

Without it, you end up with prompt engineering scattered across every agent, GPU contention between image and voice workers, and no way to swap art styles without rewriting prompts. The Theatre Model gives each concern exactly one owner:

- SceneInterpreter owns **what** to depict (semantic extraction)
- PromptComposer owns **how** to depict it (art direction)
- Workers own **rendering** (GPU management)
- Renderer owns **when** and **where** to display (async orchestration)

---

## Story Dependency Graph

```
3-1 (Renderer)  ─────────────────────────────────┐
                                                   ├──> 3-7 (Terminal display)
3-3 (Worker protocol) ──┬──> 3-4 (SDXL worker) ─┤
                          │                        ├──> 3-8 (Scene cache)
                          └──> 3-5 (FLUX worker)  │
                                                   │
3-2 (SceneInterpreter) ──> 3-6 (PromptComposer) ┘
```

**Phase 1 (no dependencies, start immediately):**
- 3-1: Renderer abstraction
- 3-2: SceneInterpreter
- 3-3: Worker subprocess pattern

**Phase 2 (depends on 3-3):**
- 3-4: SDXL worker (depends on 3-3)
- 3-5: FLUX worker (depends on 3-3)

**Phase 3 (depends on E2 + earlier E3 stories):**
- 3-6: PromptComposer (depends on 3-2 for StageCue schema, E2 for genre packs)

**Phase 4 (integration):**
- 3-7: Terminal display (depends on 3-1 Renderer, 3-4/3-5 for actual images)
- 3-8: Scene cache (depends on 3-1 Renderer, 3-4/3-5 for cache key design)

---

## Per-Story Technical Detail

### 3-1: Renderer abstraction and async game loop (3pts, P1)

**What it is:** The top-level media orchestration layer. It sits between the orchestrator and the media workers, deciding when to generate images and coordinating async output.

**Key decisions:**

- The Renderer hooks into `Orchestrator.handle_player_input()` as a post-processing step. After a narrative response is produced, the Renderer receives the response text and decides whether to generate an image.
- Not every beat gets an image. The Renderer should generate on: location changes, combat initiation, significant NPC introductions, dramatic moments. It should skip: minor dialogue, inventory management, repeated actions in the same scene.
- Use `asyncio` for the game loop refactor. The current `main.py` loop is synchronous. The Renderer needs to fire-and-forget image generation while the text response is already displayed (and later, while TTS is playing).
- Define the `MediaRequest` and `MediaResult` types that flow through the pipeline.

**File placement:** `sidequest/media/renderer.py`

**New package:** `sidequest/media/` -- all E3 code lives here.

**Integration point:** The Orchestrator gets a `renderer: Renderer | None` field. When present, it passes narrative responses through the Renderer after returning text to the player. The Renderer is optional -- the game works without it.

```python
# Rough shape
class Renderer:
    async def on_narrative_beat(self, text: str, state: GameState) -> None:
        """Evaluate whether this beat needs media, queue if so."""

    async def display_when_ready(self, console: Console) -> None:
        """Check for completed media and display inline."""
```

### 3-2: SceneInterpreter -- rules-based narrative to StageCue extraction (3pts, P1)

**What it is:** A deterministic (non-LLM) parser that extracts visual cues from narrative text. It produces `StageCue` objects.

**Why rules-based, not LLM:** Speed and cost. The SceneInterpreter runs on every narrative beat. An LLM call would add 1-3 seconds of latency and burn tokens. Rules-based extraction using keyword matching, sentence structure, and game state context is fast enough and good enough. We can always add an LLM fallback for ambiguous cases later.

**Extraction strategy:**

1. **Location detection:** Compare narrative text against `GameState.location`. If the location changed (state patch has a new location), that is a scene-change cue.
2. **Character detection:** Match character names from `GameState.characters` appearing in the text.
3. **Mood inference:** Keyword-based mood mapping. Words like "shadow", "creak", "dread" map to "ominous". Words like "sunlight", "laughter", "warm" map to "peaceful". Keep the dictionary in a separate config for easy tuning.
4. **Lighting inference:** Time of day from game state + location keywords. "tavern" implies interior lighting. "forest" + "night" implies moonlight.
5. **Tier selection:** Scene changes get tier 3 (full render). Combat actions get tier 1-2 (fast sketches). Map requests get tier 5.
6. **Key object extraction:** Named entities that are not characters or locations. "a rusted sword on the table" -> key_object.

**File placement:** `sidequest/media/scene_interpreter.py`

**The StageCue dataclass** lives in `sidequest/media/types.py` along with `MediaRequest`, `MediaResult`, and tier configuration.

### 3-3: Media worker subprocess pattern -- JSON stdin/stdout protocol (3pts, P1)

**What it is:** The generic subprocess protocol for GPU-bound media workers. This is the most reused component in the media stack -- E5 and E6 will use the same pattern.

**Protocol design:**

Workers are long-running Python subprocesses. They communicate via JSON lines on stdin/stdout. They hold models warm in GPU memory between requests.

```
PARENT (Renderer)                    WORKER (subprocess)
      |                                    |
      |--- {"type": "init", ...} --------->|  (load model, warm up)
      |<-- {"type": "ready"}  -------------|
      |                                    |
      |--- {"type": "generate", ...} ----->|  (produce output)
      |<-- {"type": "progress", pct: 50} --|  (optional progress)
      |<-- {"type": "result", ...}  -------|
      |                                    |
      |--- {"type": "shutdown"} ---------->|
      |<-- {"type": "bye"}  --------------|
```

**Key design rules:**

1. **One worker per GPU resource.** MPS does not handle concurrent GPU workloads well. The Renderer must serialize GPU access -- only one worker active at a time, or use explicit model offloading.
2. **Workers run in their own venv.** The SDXL worker uses `~/.venvs/sd` (torch 2.9.1, diffusers 0.36.0). The FLUX worker uses `~/.venvs/flux` (torch 2.6.0, diffusers 0.36.0). The parent process (sidequest) does not need torch installed.
3. **Crash isolation.** If a worker segfaults (torch MPS bugs are real), the game continues. The Renderer logs the failure and skips the image. Workers must be restartable.
4. **Warm-up on init.** Workers do a dummy generation on startup to force MPS compilation and memory allocation. This front-loads the latency instead of surprising the player on the first real generation.

**File placement:**
- `sidequest/media/worker.py` -- parent-side WorkerManager class
- `sidequest/media/workers/base_worker.py` -- worker-side base class (runs in subprocess)

**The WorkerManager:**

```python
class WorkerManager:
    """Manages a pool of media worker subprocesses."""

    async def start_worker(self, worker_type: str, venv_path: Path) -> None:
        async def send_request(self, worker_type: str, request: dict) -> dict:
    async def shutdown(self) -> None:
```

### 3-4: SDXL worker -- tier config, LCM-LoRA, MPS warm-up (3pts, P1)

**What it is:** The primary image generation worker. Handles tiers 1-3 (tactical sketches through full scene renders).

**Tier configuration:**

| Tier | Pipeline | Steps | Guidance | Resolution | Target time |
|------|----------|-------|----------|------------|-------------|
| 1 | SDXL-Turbo or SDXL+LCM-LoRA | 1-2 | 0.0-1.0 | 512x512 | 2-4s |
| 2 | SDXL+LCM-LoRA | 4-8 | 1.0-2.0 | 768x768 | 5-10s |
| 3 | SDXL base | 15-30 | 7.0-9.0 | 1024x1024 | 15-40s |

**LCM-LoRA integration:**
- Download `latent-consistency/lcm-lora-sdxl` (~67MB) on first run. Store in HuggingFace cache alongside existing SDXL checkpoint.
- LCM-LoRA is loaded as a LoRA adapter on the existing SDXL pipeline. Switching between tier 1-2 (LCM) and tier 3 (standard) means loading/unloading the LoRA, not reloading the base model.
- LCM scheduler replaces the default scheduler for tiers 1-2. Swap back for tier 3.

**MPS specifics:**
- Use `torch.device("mps")` throughout. MPS is the Metal Performance Shaders backend for Apple Silicon.
- Warm-up: generate a 512x512 black image on init to force MPS graph compilation. First real generation after warm-up runs at normal speed.
- `torch.mps.empty_cache()` between generations to prevent memory fragmentation.
- Set `torch.backends.mps.enable_fallback_for_unsupported_ops = True` for ops not yet on MPS.

**Model loading strategy:**
- SDXL base is already cached at `~/.cache/huggingface/hub/` (131GB cache includes it).
- Use `DiffusionPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", torch_dtype=torch.float16)` and move to MPS.
- Keep the pipeline loaded between generations. The worker is long-lived precisely so we do not pay load time repeatedly.

**File placement:** `sidequest/media/workers/sdxl_worker.py`

**Output format:** PNG bytes, base64-encoded in the JSON result message. Include metadata (seed, steps, tier, generation time) in the result.

### 3-5: FLUX worker -- schnell for text, dev for cartography (3pts, P1)

**What it is:** Secondary image generation worker for use cases where FLUX outperforms SDXL: in-world text rendering (signs, letters, wanted posters) and cartography.

**Tier configuration:**

| Tier | Model | Steps | Resolution | Target time | Use case |
|------|-------|-------|------------|-------------|----------|
| 4 | FLUX.1 schnell | 4 | 1024x1024 | 8-15s | Text in images |
| 5 | FLUX.1 dev | 20 | 1024x1024 | 50-90s | Maps, cartography |

**FLUX.1 schnell** is a distilled model optimized for speed. It handles text rendering significantly better than SDXL -- readable signs, legible handwriting, clean map labels.

**FLUX.1 dev** is the full model. Use it only for cartography (tier 5) where quality matters and the player expects to wait. Maps are generated once and cached aggressively.

**Venv isolation:**
- FLUX uses `~/.venvs/flux` which has torch 2.6.0 (different from SDXL's 2.9.1). This is why workers must run in separate venvs -- you cannot have two torch versions in one process.
- The schnell checkpoint is already downloaded in this venv.
- FLUX dev may need a separate download. Check `~/.venvs/flux` for existing checkpoints. If not present, first-run download will be needed (mark as a risk).

**MPS considerations for FLUX:**
- FLUX models are larger than SDXL. On 128GB unified memory this is fine, but the Renderer must not run SDXL and FLUX workers simultaneously. Serial access only.
- FLUX on MPS may require float32 for some operations (attention). Test and document any fallbacks.

**File placement:** `sidequest/media/workers/flux_worker.py`

### 3-6: PromptComposer -- genre pack style blocks, visual tags, negative prompts (3pts, P1)

**What it is:** The art direction engine. Takes a StageCue and a genre pack and produces a complete generation request.

**Hard dependency on E2:** Genre packs must define a visual style block. The PromptComposer consumes this structure:

```python
@dataclass
class VisualStyleBlock:
    positive_suffix: str     # "dramatic chiaroscuro lighting, oil painting texture"
    negative_prompt: str     # "anime, cartoon, 3d render, watermark, blurry"
    preferred_model: str     # "sdxl" or "flux"
    guidance_scale: float    # 7.5
    base_seed: int | None    # session seed for consistency, None for random
```

**Prompt construction rules:**

1. Start with the StageCue's semantic content: location, characters, mood, lighting, key objects.
2. Append the genre pack's `positive_suffix` for stylistic consistency.
3. Apply the genre pack's `negative_prompt` to suppress unwanted aesthetics.
4. Override model choice if the StageCue's tier demands it (tiers 4-5 always use FLUX regardless of genre pack preference).
5. Derive seed from `base_seed + hash(location, characters_present)` for scene consistency. Same tavern, same seed, same vibe.

**Visual tag system:**
- Maintain a dictionary mapping game concepts to visual descriptors. "tavern" -> "wooden beams, hearth fire, ale-stained tables". "forest" -> "gnarled oaks, dappled light, moss-covered stones". This is the Art Director's vocabulary.
- Tags are genre-aware. A low-fantasy tavern looks different from a high-fantasy one. The genre pack can override default tags.

**Negative prompt strategy:**
- Always include: "text, watermark, signature, blurry, deformed, extra limbs"
- Genre-specific negatives are critical for low fantasy: "anime, cartoon, bright colors, clean, pristine, glowing magic, sparkles"
- Per-tier negatives: tier 1-2 should not fight for quality -- accept the sketch aesthetic.

**File placement:** `sidequest/media/prompt_composer.py`

### 3-7: Inline terminal image display -- iTerm2 imgcat protocol (2pts, P1)

**What it is:** Display generated images directly in the terminal using the iTerm2 inline image protocol.

**iTerm2 imgcat protocol:**
```
ESC ] 1337 ; File=[args] : [base64 data] BEL
```

Arguments include `name`, `size`, `width`, `height`, `preserveAspectRatio`, `inline=1`.

**Implementation notes:**

- Check terminal support at startup. The protocol works in iTerm2, WezTerm, and some other terminals. Fall back gracefully to a file path message ("Image saved to /tmp/sidequest/scene_001.png") for unsupported terminals.
- Detection: check `$TERM_PROGRAM` for "iTerm.app" or "WezTerm", or probe with `ESC ] 1337 ; ReportCellSize BEL` and check for a response.
- Image sizing: default to 80 columns wide (typical terminal width). Let the protocol handle aspect ratio.
- Use Rich's `Console` to manage the image output so it interleaves correctly with narrative text. Rich does not natively support imgcat, so this will be a custom `Rich.Renderable` or a direct write to stdout outside the Rich console (flush Rich first, then write raw escape codes).

**File placement:** `sidequest/media/display.py`

**Consider:** A `Display` protocol/ABC so that future display backends (web UI, Textual TUI) can be swapped in.

### 3-8: Scene cache -- hash by location, characters, mood, seed (2pts, P2)

**What it is:** A disk cache that prevents re-generating images for scenes we have already rendered.

**Cache key:** Hash of `(location, sorted(characters_present), mood, seed)`. Same tavern with the same people in the same mood produces the same image. If the mood shifts from "peaceful" to "tense", that is a new generation.

**Cache storage:**
- Directory: `~/.sidequest/cache/scenes/`
- File naming: `{hash}.png` with a `{hash}.json` sidecar containing the StageCue, prompt, and generation metadata.
- Max cache size: configurable, default 500MB. LRU eviction by access time.

**Cache invalidation:**
- Mood changes invalidate. Location changes invalidate. Character roster changes invalidate.
- Time of day changes invalidate (same tavern at noon vs midnight).
- Genre pack changes invalidate everything (new art style).

**Integration:** The Renderer checks the cache before dispatching to a worker. Cache hits skip the entire generation pipeline and go straight to display. This makes revisiting locations feel instant.

**File placement:** `sidequest/media/cache.py`

---

## Integration Points

### Orchestrator integration

The Renderer is an optional component of the Orchestrator. When present, the game loop becomes:

```
Player input
  -> Orchestrator routes to agent
  -> Agent produces narrative response
  -> Response displayed to player immediately (text)
  -> Renderer.on_narrative_beat(response, state) fires async
     -> SceneInterpreter extracts StageCue
     -> PromptComposer builds generation request
     -> WorkerManager dispatches to SDXL or FLUX worker
     -> Image appears below the narrative text when ready
  -> (Meanwhile, E6 TTS narrates the text aloud)
```

The critical insight: text is never delayed by image generation. The image appears after the text, possibly while the player is reading. If the player types their next action before the image is ready, the image is either displayed immediately before the next prompt or silently discarded (configurable).

### Agent integration

Agents do not know about the Art Director. They write prose. The SceneInterpreter reads their output. This separation is intentional -- agents should not be writing prompts or thinking about visual style. That is the Art Director's job.

One exception: agents can emit **media hints** in their response metadata (not in the prose). For example, the Combat agent might flag `{"media_hint": "action", "tier": 1}` to indicate a fast sketch is appropriate. This is advisory -- the Renderer can ignore it.

### Genre pack integration

The genre pack (E2) provides the `VisualStyleBlock` that the PromptComposer uses. The genre pack is loaded once at session start and does not change mid-session. If the player starts a new session with a different genre pack, the scene cache is invalidated.

### Game state integration

The Renderer reads `GameState` for:
- `location` -- primary scene context
- `time_of_day` -- lighting inference
- `characters` -- who is in the scene
- `narrative_log` -- recent events for mood tracking

It does not write to game state. The Art Director is read-only with respect to game mechanics.

---

## Performance Considerations

### MPS optimization

- **Unified memory advantage:** M3 Max 128GB means both CPU and GPU see the same RAM. No PCIe transfer bottleneck. Model loading is fast because there is no host-to-device copy -- just a pointer remap.
- **MPS graph compilation:** First inference after model load is slow (MPS compiles the compute graph). Warm-up dummy generation on worker init eliminates this for the player.
- **Float16 default:** SDXL runs well in float16 on MPS. FLUX may need float32 for attention layers -- test empirically.
- **Memory pressure:** SDXL base pipeline uses ~6-7GB in float16. FLUX schnell uses ~12-15GB. With 128GB this is comfortable, but do not load both simultaneously. The Renderer must serialize access.
- **`torch.mps.empty_cache()`:** Call between generations to return memory to the system pool. MPS does not have the same allocator as CUDA -- fragmentation is a real concern on long sessions.

### Parallel generation strategy

The speed tiers exist so that the right amount of compute is spent for each moment. A sword swing does not need a 30-step SDXL render. A first arrival at a major city does.

The parallel pipeline:
1. Player acts -> Narrator responds with text (displayed immediately)
2. SceneInterpreter + PromptComposer run synchronously (fast, <100ms)
3. Worker generation runs async while TTS narration plays
4. Image appears when ready -- either during TTS playback or after

If the player types their next action before generation completes, the Renderer has two options:
- **Eager display:** Show the image immediately, then show the next narrative response below it
- **Discard:** Skip the image if the player has moved on (configurable per tier -- always discard tier 1-2 sketches, always display tier 3+)

### Worker lifecycle

Workers are started lazily (first request) and kept warm for the session. Starting a worker means:
1. Spawn subprocess in the appropriate venv
2. Send `init` message with model configuration
3. Worker loads model, does warm-up generation
4. Worker sends `ready`

Typical warm-up times (estimates for M3 Max):
- SDXL: 15-25 seconds (model load + dummy generation)
- FLUX schnell: 20-35 seconds
- FLUX dev: 25-40 seconds

These happen once per session. After warm-up, generation times match the tier targets.

---

## Risks and Open Questions

### Risks

1. **MPS stability with FLUX.** FLUX on MPS is less battle-tested than SDXL. Some operations may fall back to CPU silently, tanking performance. Mitigation: 3-5 includes explicit MPS compatibility testing and fallback documentation.

2. **Torch version mismatch.** SDXL venv has torch 2.9.1, FLUX venv has torch 2.6.0. If the subprocess protocol has any torch dependency on the parent side, this breaks. Mitigation: the parent process (sidequest) must never import torch. All torch usage is worker-side only.

3. **FLUX dev checkpoint availability.** The schnell checkpoint is confirmed present. FLUX dev may not be downloaded yet. It is a large model (~12GB). Mitigation: make FLUX dev optional -- tier 5 (cartography) degrades to schnell if dev is not available.

4. **LCM-LoRA quality.** LCM-LoRA at 1-2 steps produces very rough images. This is intentional (tactical sketches), but it may look bad enough that players disable it. Mitigation: tier 1 is opt-in, tier 2 (4-8 steps) is the default "fast" option.

5. **Terminal compatibility.** iTerm2 imgcat is not universal. WezTerm supports it, but Terminal.app, Alacritty, and Ghostty do not. Mitigation: graceful fallback to file paths, and document recommended terminal in README.

### Open Questions

1. **Should SceneInterpreter use an LLM for ambiguous cases?** The rules-based approach will miss nuance. A hybrid approach (rules first, LLM fallback for low-confidence extractions) would be more robust but adds latency and token cost. Decision: start rules-only, measure miss rate, add LLM fallback in a future story if needed.

2. **SDXL refiner?** The SDXL refiner model improves detail at the cost of ~50% more generation time. For a CLI game where images are displayed at terminal resolution, the refiner is probably overkill. Decision: skip refiner for E3, revisit if a web UI is added.

3. **Image resolution vs terminal display.** Generating 1024x1024 images that display at ~400px wide in a terminal is wasteful. Should tier 3 generate at a lower resolution to save time? Decision: generate at model-native resolution and cache the full-res image (useful for future web UI), but display a downscaled version.

4. **Worker process supervision.** If a worker crashes mid-generation, should the Renderer restart it and retry, or skip the image? Decision: skip and log for tiers 1-2, restart and retry for tier 3+. Do not make the player wait for crash recovery on ephemeral sketches.

5. **Seed determinism across MPS.** MPS random number generation may not be deterministic across torch versions or OS updates. If scene cache relies on seed-based consistency, cache hits might produce slightly different images after system updates. Decision: cache by output hash (the rendered image), not by input parameters alone. If the cache exists, use it regardless of seed drift.

---

## New Package Structure

After E3, the codebase gains:

```
sidequest/
├── media/                          # NEW - all E3 code
│   ├── __init__.py
│   ├── types.py                    # StageCue, MediaRequest, MediaResult, TierConfig
│   ├── renderer.py                 # 3-1: async media orchestration
│   ├── scene_interpreter.py        # 3-2: narrative -> StageCue extraction
│   ├── worker.py                   # 3-3: parent-side WorkerManager
│   ├── prompt_composer.py          # 3-6: StageCue + genre pack -> prompt
│   ├── display.py                  # 3-7: iTerm2 imgcat + fallbacks
│   ├── cache.py                    # 3-8: scene cache
│   └── workers/                    # Worker subprocess scripts
│       ├── __init__.py
│       ├── base_worker.py          # 3-3: worker-side base class
│       ├── sdxl_worker.py          # 3-4: SDXL generation
│       └── flux_worker.py          # 3-5: FLUX generation
├── agents/
├── game/
├── comms/
├── main.py
└── orchestrator.py
```

The `workers/` subdirectory contains scripts that are executed as subprocesses in their respective venvs. They are not imported by the main sidequest package.
