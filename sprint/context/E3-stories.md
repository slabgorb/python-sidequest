# E3: Art Director — Story-Level Technical Context

## Package Structure

All E3 code lives in `sidequest/media/`. Worker scripts in `sidequest/media/workers/` run as subprocesses in isolated venvs — they are never imported by the main package.

```
sidequest/media/
├── __init__.py
├── types.py                    # E3-1/E3-2: StageCue, MediaRequest, MediaResult, TierConfig
├── renderer.py                 # E3-1: Async media orchestration
├── scene_interpreter.py        # E3-2: Narrative -> StageCue extraction
├── worker.py                   # E3-3: Parent-side WorkerManager
├── prompt_composer.py          # E3-6: StageCue + genre pack -> prompt
├── display.py                  # E3-7: iTerm2 imgcat + fallbacks
├── cache.py                    # E3-8: Scene cache
└── workers/
    ├── __init__.py
    ├── base_worker.py           # E3-3: Worker-side base class
    ├── sdxl_worker.py           # E3-4: SDXL generation
    └── flux_worker.py           # E3-5: FLUX generation
```

---

## E3-1: Renderer Abstraction and Async Game Loop (3pts)

### Dependencies

None. Phase 1 — start immediately.

### Acceptance Criteria

1. `Renderer` class exists at `sidequest/media/renderer.py` with async interface.
2. `Orchestrator` accepts an optional `renderer: Renderer | None` field. When `None`, the game loop behaves exactly as it does today — no media, no async, no regressions.
3. `Renderer.on_narrative_beat(text, state)` evaluates whether a beat needs media and returns immediately (fire-and-forget queuing). It never blocks the text response.
4. `Renderer.display_when_ready(console)` checks for completed media and displays inline. Returns immediately if nothing is ready.
5. `MediaRequest` and `MediaResult` dataclasses defined in `sidequest/media/types.py` with all fields documented.
6. `TierConfig` enum/dataclass defined in `types.py` with tiers 1-5 and their step count, guidance scale, resolution, and target time ranges.
7. The main game loop in `main.py` is refactored to `async`. The synchronous `while True` loop becomes `async for` or an equivalent `asyncio.run()` wrapper. All existing functionality preserved.
8. Beat filtering logic: Renderer generates images on location changes, combat initiation, significant NPC introductions, and dramatic moments. Skips minor dialogue, inventory management, and repeated actions in the same scene.
9. When the player types their next action before an image is ready, tier 1-2 images are discarded, tier 3+ images are displayed eagerly before the next prompt.

### Technical Design

**File: `sidequest/media/types.py`**

```python
from __future__ import annotations
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Literal

class Tier(IntEnum):
    SKETCH = 1          # 2-4s, 512x512, SDXL+LCM 1-2 steps
    FAST = 2            # 5-10s, 768x768, SDXL+LCM 4-8 steps
    FULL = 3            # 15-40s, 1024x1024, SDXL 15-30 steps
    TEXT = 4            # 8-15s, 1024x1024, FLUX schnell 4 steps
    CARTOGRAPHY = 5     # 50-90s, 1024x1024, FLUX dev 20 steps

@dataclass
class TierConfig:
    tier: Tier
    worker_type: str            # "sdxl" or "flux"
    steps: tuple[int, int]      # (min_steps, max_steps)
    guidance: tuple[float, float]  # (min_guidance, max_guidance)
    width: int
    height: int
    target_seconds: tuple[int, int]  # (min_seconds, max_seconds)

TIER_CONFIGS: dict[Tier, TierConfig] = {
    Tier.SKETCH: TierConfig(Tier.SKETCH, "sdxl", (1, 2), (0.0, 1.0), 512, 512, (2, 4)),
    Tier.FAST: TierConfig(Tier.FAST, "sdxl", (4, 8), (1.0, 2.0), 768, 768, (5, 10)),
    Tier.FULL: TierConfig(Tier.FULL, "sdxl", (15, 30), (7.0, 9.0), 1024, 1024, (15, 40)),
    Tier.TEXT: TierConfig(Tier.TEXT, "flux", (4, 4), (3.5, 3.5), 1024, 1024, (8, 15)),
    Tier.CARTOGRAPHY: TierConfig(Tier.CARTOGRAPHY, "flux", (20, 20), (3.5, 3.5), 1024, 1024, (50, 90)),
}

@dataclass
class StageCue:
    cue_type: Literal["scene", "action", "portrait", "map", "mood_shift"]
    location: str | None = None
    characters_present: list[str] = field(default_factory=list)
    mood: str = "neutral"
    lighting: str = "ambient"
    key_objects: list[str] = field(default_factory=list)
    motion: str | None = None
    tier_hint: int = 3

@dataclass
class MediaRequest:
    request_id: str                 # UUID
    stage_cue: StageCue
    positive_prompt: str
    negative_prompt: str
    worker_type: str                # "sdxl" or "flux"
    tier: Tier
    steps: int
    guidance_scale: float
    width: int
    height: int
    seed: int

@dataclass
class MediaResult:
    request_id: str
    image_data: bytes               # PNG bytes
    seed: int
    steps: int
    tier: Tier
    generation_time_ms: int
    cache_key: str                  # For E3-8
```

**File: `sidequest/media/renderer.py`**

```python
class Renderer:
    def __init__(self, worker_manager: WorkerManager | None = None):
        self._queue: asyncio.Queue[MediaRequest] = asyncio.Queue()
        self._results: asyncio.Queue[MediaResult] = asyncio.Queue()
        self._pending: MediaRequest | None = None
        self._worker_manager = worker_manager

    async def on_narrative_beat(self, text: str, state: GameState) -> None:
        """Evaluate beat, extract StageCue, queue MediaRequest if needed."""

    async def display_when_ready(self, console: Console) -> None:
        """Non-blocking check for completed results. Display if available."""

    def should_generate(self, text: str, state: GameState, previous_location: str | None) -> bool:
        """Beat filtering: location change, combat, NPC intro, dramatic moment."""

    async def _generation_loop(self) -> None:
        """Background task: pull from queue, dispatch to worker, push results."""
```

**Integration with `Orchestrator`** (in `sidequest/orchestrator.py`):

Add `renderer: Renderer | None = None` to `Orchestrator.__init__`. After `handle_player_input` returns the response text, call `await self.renderer.on_narrative_beat(response, self.state)` if renderer is present. The `handle_player_input` method signature does not change for callers — the async fire-and-forget is internal.

**Async game loop refactor** (in `sidequest/main.py`):

Wrap `main()` body in `asyncio.run(_async_main())`. The prompt loop uses `asyncio.get_event_loop().run_in_executor(None, Prompt.ask, ...)` to make Rich's synchronous prompt non-blocking, allowing the renderer's background generation loop to run concurrently.

### Test Strategy

- **Unit: `tests/media/test_renderer.py`**
  - `test_should_generate_on_location_change` — state with new location returns True.
  - `test_should_skip_minor_dialogue` — dialogue-only text returns False.
  - `test_should_skip_repeated_scene` — same location/mood twice returns False.
  - `test_queue_and_result_flow` — mock WorkerManager, verify MediaRequest enqueued, MediaResult dequeued.
  - `test_discard_stale_tier1` — verify tier 1-2 results discarded when player has already acted.
  - `test_eager_display_tier3` — verify tier 3+ results displayed even after player action.
- **Unit: `tests/media/test_types.py`**
  - `test_tier_config_completeness` — all 5 tiers have configs.
  - `test_media_request_roundtrip` — serialize/deserialize.
- **Integration: `tests/test_orchestrator_renderer.py`**
  - `test_orchestrator_works_without_renderer` — `renderer=None`, game loop unchanged.
  - `test_async_main_loop` — mock orchestrator + renderer, verify async flow.

### Implementation Notes

- The parent process (`sidequest`) must never import `torch`. All torch usage is worker-side only. The Renderer communicates with workers via JSON over subprocess stdin/stdout.
- `asyncio.Queue` is the right primitive — it is thread-safe within a single event loop and supports non-blocking `get_nowait()` for `display_when_ready`.
- The Renderer background task is started via `asyncio.create_task` when the first beat arrives (lazy start).
- Rich's `Console` is not async-aware. When displaying an image, flush the console output first, then write raw escape codes for imgcat (E3-7 handles this).

---

## E3-2: SceneInterpreter — Rules-Based Narrative to StageCue Extraction (3pts)

### Dependencies

None. Phase 1 — start immediately. Shares `StageCue` definition with E3-1 (both define types in `types.py`; coordinate or let E3-1 land first).

### Acceptance Criteria

1. `SceneInterpreter` class at `sidequest/media/scene_interpreter.py` with a single public method: `interpret(text: str, state: GameState, previous_state: GameState | None) -> StageCue | None`.
2. Returns `None` when the beat does not warrant an image (minor dialogue, inventory actions).
3. Location detection: compares `state.location` against `previous_state.location`. Changed location produces a `cue_type="scene"` with tier 3.
4. Character detection: matches character names from `state.characters` appearing in the narrative text. Populates `characters_present`.
5. Mood inference: keyword dictionary mapping words to mood categories (`ominous`, `peaceful`, `tense`, `celebratory`, `somber`). Dictionary lives in a separate data structure (dict constant or YAML file) for tuning.
6. Lighting inference: derives from `state.time_of_day` combined with location keywords. Interior locations default to artificial light. Exterior locations follow time-of-day.
7. Tier selection: scene changes get tier 3, combat actions get tier 1-2, map requests get tier 5, mood shifts get tier 2.
8. Key object extraction: identifies noun phrases in the text that are not character names or known locations.
9. Processing time under 50ms for a typical 200-word narrative beat (no LLM calls).

### Technical Design

**File: `sidequest/media/scene_interpreter.py`**

```python
# Mood keyword dictionary — kept as module-level constant for easy tuning
MOOD_KEYWORDS: dict[str, list[str]] = {
    "ominous": ["shadow", "creak", "dread", "dark", "whisper", "chill", "menace",
                 "lurk", "omen", "foreboding", "eerie"],
    "peaceful": ["sunlight", "laughter", "warm", "gentle", "quiet", "calm",
                  "birdsong", "breeze", "meadow"],
    "tense": ["grip", "sweat", "narrow", "steel", "blade", "glare", "standoff",
              "silence", "watch", "ready"],
    "celebratory": ["cheer", "toast", "victory", "feast", "dance", "song", "triumph"],
    "somber": ["grave", "loss", "mourn", "rain", "ash", "ruin", "fallen", "weep"],
}

LIGHTING_MAP: dict[str, str] = {
    "dawn": "pale golden light",
    "morning": "bright daylight",
    "noon": "harsh overhead sun",
    "afternoon": "warm slanted light",
    "dusk": "amber twilight",
    "evening": "fading light",
    "night": "moonlight and shadow",
    "midnight": "deep darkness",
}

INTERIOR_KEYWORDS = ["tavern", "inn", "hall", "room", "dungeon", "cave", "temple",
                      "house", "shop", "cellar", "tower", "keep", "chamber"]

class SceneInterpreter:
    def interpret(self, text: str, state: GameState,
                  previous_state: GameState | None = None) -> StageCue | None:
        """Extract a StageCue from narrative text + game state. Returns None if no image needed."""

    def _detect_location_change(self, state: GameState, previous_state: GameState | None) -> bool: ...
    def _detect_characters(self, text: str, state: GameState) -> list[str]: ...
    def _infer_mood(self, text: str) -> str: ...
    def _infer_lighting(self, state: GameState) -> str: ...
    def _select_tier(self, cue_type: str, text: str) -> int: ...
    def _extract_key_objects(self, text: str, characters: list[str], location: str) -> list[str]: ...
    def _classify_cue_type(self, text: str, location_changed: bool) -> str | None: ...
```

Key object extraction uses simple NLP: split on sentences, look for noun phrases following "a/an/the" that are not character names or known location words. No spaCy dependency — keep it regex + string matching.

Cue type classification logic:
- Location changed -> `"scene"`
- Combat keywords (attack, fight, dodge, cast) -> `"action"`
- NPC introduction language ("you see a figure", "a stranger approaches") -> `"portrait"`
- Map/cartography request ("you study the map", "the terrain stretches") -> `"map"`
- Mood shift without scene change -> `"mood_shift"`
- None of the above -> return `None` (skip generation)

### Test Strategy

- **Unit: `tests/media/test_scene_interpreter.py`**
  - `test_location_change_produces_scene_cue` — new location in state triggers `cue_type="scene"`, tier 3.
  - `test_same_location_no_scene_cue` — same location, minor dialogue returns `None`.
  - `test_mood_inference_ominous` — text with "shadow" and "dread" produces `mood="ominous"`.
  - `test_mood_inference_peaceful` — text with "sunlight" and "laughter" produces `mood="peaceful"`.
  - `test_character_detection` — characters in state found in text populate `characters_present`.
  - `test_lighting_interior_override` — tavern location uses `"candlelight"` regardless of time_of_day.
  - `test_lighting_exterior_time_based` — forest at dusk uses `"amber twilight"`.
  - `test_combat_action_tier` — combat text gets tier 1 or 2.
  - `test_key_object_extraction` — "a rusted sword on the table" extracts `"rusted sword on the table"`.
  - `test_performance_under_50ms` — benchmark with 200-word sample text.
  - `test_returns_none_for_inventory_actions` — "You pick up the torch" with same location returns `None`.

### Implementation Notes

- The `previous_state` parameter is essential for detecting changes. The Renderer must snapshot `GameState` before each beat and pass the previous snapshot. Since `GameState` is a Pydantic model, use `state.model_copy(deep=True)` for the snapshot.
- The mood keyword dictionary should be case-insensitive matching. Use `text.lower()` and match against word boundaries to avoid partial matches ("shadow" should not match "foreshadowing" — or maybe it should; use whole-word regex `\bshadow\b`).
- Key object extraction is the weakest part of the rules-based approach. Start simple and iterate. If it extracts too much noise, tighten the filters; if it misses too much, the PromptComposer will still produce usable prompts from location + mood alone.

---

## E3-3: Media Worker Subprocess Pattern — JSON stdin/stdout Protocol (3pts)

### Dependencies

None. Phase 1 — start immediately.

### Acceptance Criteria

1. `WorkerManager` class at `sidequest/media/worker.py` manages lifecycle of worker subprocesses.
2. `BaseWorker` class at `sidequest/media/workers/base_worker.py` provides the worker-side protocol implementation.
3. JSON-lines protocol over stdin/stdout with message types: `init`, `ready`, `generate`, `progress`, `result`, `error`, `shutdown`, `bye`.
4. Workers are spawned using a specified venv's Python interpreter (e.g., `~/.venvs/sd/bin/python`). The parent process never imports torch.
5. Workers are started lazily on first request. Once started, they remain warm for the session duration.
6. Crash recovery: if a worker process exits unexpectedly, `WorkerManager` logs the failure and raises a recoverable error. For tier 1-2 requests, the error is swallowed. For tier 3+, the worker is restarted and the request retried once.
7. Only one worker touches the GPU at a time. `WorkerManager` serializes access with an `asyncio.Lock`.
8. `shutdown()` sends the shutdown message and waits up to 5 seconds for `bye` before force-killing the process.
9. Worker stderr is captured and logged (for torch warnings, MPS diagnostics) but never mixed with the JSON protocol on stdout.
10. Protocol is generic — no image-specific fields in the base protocol. Image data is a `result` payload field.

### Technical Design

**File: `sidequest/media/worker.py` (parent-side)**

```python
class WorkerProcess:
    """Wraps a single subprocess communicating via JSON-lines."""

    def __init__(self, worker_type: str, script_path: Path, python_path: Path):
        self.worker_type = worker_type
        self.process: asyncio.subprocess.Process | None = None
        self.script_path = script_path
        self.python_path = python_path      # e.g. ~/.venvs/sd/bin/python
        self._ready = asyncio.Event()

    async def start(self, init_config: dict) -> None:
        """Spawn subprocess, send init, wait for ready."""
        self.process = await asyncio.create_subprocess_exec(
            str(self.python_path), str(self.script_path),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        await self._send({"type": "init", **init_config})
        # Read lines until we get {"type": "ready"}
        await self._wait_for_ready()

    async def _send(self, message: dict) -> None:
        """Write a JSON line to the worker's stdin."""
        line = json.dumps(message) + "\n"
        self.process.stdin.write(line.encode())
        await self.process.stdin.drain()

    async def _read_line(self) -> dict:
        """Read one JSON line from the worker's stdout."""
        line = await self.process.stdout.readline()
        return json.loads(line.decode())

    async def generate(self, request: dict) -> dict:
        """Send a generate request, yield progress, return result."""
        await self._send({"type": "generate", **request})
        while True:
            msg = await self._read_line()
            if msg["type"] == "progress":
                continue  # could emit to a callback
            if msg["type"] == "result":
                return msg
            if msg["type"] == "error":
                raise WorkerError(msg.get("message", "unknown error"))

    async def shutdown(self) -> None:
        """Graceful shutdown with 5-second timeout."""


class WorkerManager:
    """Manages a pool of media worker subprocesses with GPU serialization."""

    def __init__(self):
        self._workers: dict[str, WorkerProcess] = {}
        self._gpu_lock = asyncio.Lock()

    async def ensure_worker(self, worker_type: str) -> WorkerProcess:
        """Start worker if not already running. Lazy initialization."""

    async def send_request(self, worker_type: str, request: dict) -> dict:
        """Acquire GPU lock, send request, release lock."""
        async with self._gpu_lock:
            worker = await self.ensure_worker(worker_type)
            return await worker.generate(request)

    async def shutdown(self) -> None:
        """Shut down all workers."""
```

**File: `sidequest/media/workers/base_worker.py` (worker-side, runs in venv subprocess)**

```python
class BaseWorker(ABC):
    """Base class for GPU media workers. Subclasses implement load_model and generate."""

    def run(self) -> None:
        """Main loop: read JSON from stdin, dispatch, write JSON to stdout."""
        for line in sys.stdin:
            msg = json.loads(line)
            if msg["type"] == "init":
                self.load_model(msg)
                self._warmup()
                self._respond({"type": "ready"})
            elif msg["type"] == "generate":
                try:
                    result = self.generate(msg)
                    self._respond({"type": "result", **result})
                except Exception as e:
                    self._respond({"type": "error", "message": str(e)})
            elif msg["type"] == "shutdown":
                self.cleanup()
                self._respond({"type": "bye"})
                break

    def _respond(self, message: dict) -> None:
        """Write JSON line to stdout. Flush immediately."""
        sys.stdout.write(json.dumps(message) + "\n")
        sys.stdout.flush()

    @abstractmethod
    def load_model(self, config: dict) -> None: ...

    @abstractmethod
    def generate(self, request: dict) -> dict: ...

    def _warmup(self) -> None:
        """Override in subclass to do a dummy generation for MPS compilation."""

    def cleanup(self) -> None:
        """Override to release GPU resources."""
```

**JSON Protocol Spec:**

| Direction | Message Type | Required Fields | Optional Fields |
|-----------|-------------|-----------------|-----------------|
| Parent -> Worker | `init` | `type`, `model_id` | `device`, `dtype`, `tier_config` |
| Worker -> Parent | `ready` | `type` | `warmup_time_ms`, `model_info` |
| Parent -> Worker | `generate` | `type`, `request_id`, `positive_prompt`, `negative_prompt`, `steps`, `guidance_scale`, `width`, `height`, `seed` | `lora_id`, `scheduler` |
| Worker -> Parent | `progress` | `type`, `request_id`, `percent` | `step`, `total_steps` |
| Worker -> Parent | `result` | `type`, `request_id`, `image_base64`, `seed`, `generation_time_ms` | `metadata` |
| Worker -> Parent | `error` | `type`, `message` | `request_id`, `traceback` |
| Parent -> Worker | `shutdown` | `type` | |
| Worker -> Parent | `bye` | `type` | `total_requests`, `total_time_ms` |

**Stderr handling:** Worker stderr is read asynchronously by the parent via `asyncio.create_task(self._drain_stderr())` which logs each line at DEBUG level. This captures torch warnings, MPS fallback notifications, and Python tracebacks without corrupting the JSON protocol.

### Test Strategy

- **Unit: `tests/media/test_worker_protocol.py`**
  - `test_json_lines_roundtrip` — serialize/deserialize all message types.
  - `test_worker_manager_lazy_start` — worker not spawned until first `send_request`.
  - `test_gpu_lock_serializes_access` — two concurrent `send_request` calls execute sequentially.
  - `test_crash_recovery_tier1_swallowed` — mock worker crash on tier 1, verify no retry, error swallowed.
  - `test_crash_recovery_tier3_retried` — mock worker crash on tier 3, verify restart + retry.
  - `test_shutdown_graceful` — verify `shutdown` -> `bye` flow.
  - `test_shutdown_timeout_force_kill` — worker hangs on shutdown, verify force kill after 5s.
  - `test_stderr_captured_not_mixed` — worker writes to stderr, parent reads it without protocol corruption.
- **Mock worker for testing:** Create `tests/media/mock_worker.py` — a minimal Python script that speaks the JSON protocol without torch. Uses sleep to simulate generation time. This mock is used by all protocol tests and is reusable by E3-4/E3-5 tests.

### Implementation Notes

- Use `asyncio.create_subprocess_exec` (not `subprocess.Popen`) for non-blocking subprocess I/O.
- The `python_path` for each worker type must be configurable. Default paths: `~/.venvs/sd/bin/python` for SDXL, `~/.venvs/flux/bin/python` for FLUX. Make these configurable via environment variables (`SIDEQUEST_SDXL_PYTHON`, `SIDEQUEST_FLUX_PYTHON`) for CI/testing.
- Worker scripts must be invocable as `python -m sidequest.media.workers.sdxl_worker` or via direct path. The `base_worker.py` includes an `if __name__ == "__main__"` guard.
- Image data is base64-encoded in the JSON result. For a 1024x1024 PNG this is roughly 1-4MB of base64 text per message. This is fine for JSON-lines over a pipe but would be problematic over a network — keep the protocol local.
- The `asyncio.Lock` for GPU access is per-`WorkerManager` instance. There must be exactly one `WorkerManager` per process to enforce the "one GPU user at a time" rule.

---

## E3-4: SDXL Worker — Tier Config, LCM-LoRA, MPS Warm-up (3pts)

### Dependencies

**E3-3** (worker subprocess pattern). Uses `BaseWorker` and the JSON protocol.

### Acceptance Criteria

1. `SDXLWorker` class at `sidequest/media/workers/sdxl_worker.py` extending `BaseWorker`.
2. Loads `stabilityai/stable-diffusion-xl-base-1.0` from HuggingFace cache in float16 on MPS device.
3. Supports tiers 1-3 with correct step counts, guidance scales, and resolutions per `TierConfig`.
4. LCM-LoRA (`latent-consistency/lcm-lora-sdxl`) is loaded as an adapter for tiers 1-2. Automatically downloaded on first run (~67MB).
5. Tier 1-2 uses `LCMScheduler`. Tier 3 uses the default SDXL scheduler (`EulerDiscreteScheduler`). Scheduler swap does not require model reload.
6. Warm-up: generates a 512x512 black image (prompt="black", 1 step) on init to force MPS graph compilation. Warm-up time reported in the `ready` message.
7. Calls `torch.mps.empty_cache()` after every generation.
8. Sets `torch.backends.mps.enable_fallback_for_unsupported_ops = True` on init.
9. Output: PNG bytes, base64-encoded. Result includes seed, steps, tier, and `generation_time_ms`.
10. Worker runs successfully when invoked via `~/.venvs/sd/bin/python sidequest/media/workers/sdxl_worker.py`.

### Technical Design

**File: `sidequest/media/workers/sdxl_worker.py`**

```python
class SDXLWorker(BaseWorker):
    def __init__(self):
        self.pipe: DiffusionPipeline | None = None
        self.lcm_loaded: bool = False

    def load_model(self, config: dict) -> None:
        import torch
        from diffusers import DiffusionPipeline

        torch.backends.mps.enable_fallback_for_unsupported_ops = True

        self.pipe = DiffusionPipeline.from_pretrained(
            "stabilityai/stable-diffusion-xl-base-1.0",
            torch_dtype=torch.float16,
            use_safetensors=True,
        ).to("mps")

    def _ensure_lcm(self) -> None:
        """Load LCM-LoRA adapter if not already loaded."""
        if not self.lcm_loaded:
            self.pipe.load_lora_weights("latent-consistency/lcm-lora-sdxl")
            self.lcm_loaded = True

    def _remove_lcm(self) -> None:
        """Unload LCM-LoRA adapter."""
        if self.lcm_loaded:
            self.pipe.unload_lora_weights()
            self.lcm_loaded = False

    def _set_scheduler_for_tier(self, tier: int) -> None:
        """Swap scheduler: LCMScheduler for tier 1-2, EulerDiscreteScheduler for tier 3."""
        if tier <= 2:
            from diffusers import LCMScheduler
            self._ensure_lcm()
            self.pipe.scheduler = LCMScheduler.from_config(self.pipe.scheduler.config)
        else:
            from diffusers import EulerDiscreteScheduler
            self._remove_lcm()
            self.pipe.scheduler = EulerDiscreteScheduler.from_config(self.pipe.scheduler.config)

    def generate(self, request: dict) -> dict:
        import torch, time, base64, io
        from PIL import Image

        tier = request.get("tier", 3)
        self._set_scheduler_for_tier(tier)

        generator = torch.Generator("mps").manual_seed(request["seed"])
        start = time.monotonic()

        image = self.pipe(
            prompt=request["positive_prompt"],
            negative_prompt=request["negative_prompt"],
            num_inference_steps=request["steps"],
            guidance_scale=request["guidance_scale"],
            width=request["width"],
            height=request["height"],
            generator=generator,
        ).images[0]

        torch.mps.empty_cache()

        elapsed_ms = int((time.monotonic() - start) * 1000)

        buf = io.BytesIO()
        image.save(buf, format="PNG")
        return {
            "request_id": request["request_id"],
            "image_base64": base64.b64encode(buf.getvalue()).decode(),
            "seed": request["seed"],
            "steps": request["steps"],
            "tier": tier,
            "generation_time_ms": elapsed_ms,
        }

    def _warmup(self) -> None:
        """Dummy 512x512 generation to compile MPS graphs."""
        self.generate({
            "request_id": "__warmup__",
            "positive_prompt": "black",
            "negative_prompt": "",
            "steps": 1,
            "guidance_scale": 0.0,
            "width": 512,
            "height": 512,
            "seed": 0,
            "tier": 1,
        })

    def cleanup(self) -> None:
        import torch
        del self.pipe
        torch.mps.empty_cache()

if __name__ == "__main__":
    SDXLWorker().run()
```

### Test Strategy

GPU code cannot run in standard CI. Test strategy is split:

- **Protocol tests (no GPU): `tests/media/test_sdxl_worker_protocol.py`**
  - Mock `DiffusionPipeline` entirely. Verify that `load_model` calls `from_pretrained` with correct args.
  - Verify `_set_scheduler_for_tier` swaps scheduler correctly for each tier.
  - Verify `_ensure_lcm` / `_remove_lcm` toggling.
  - Verify `generate` returns correct output dict shape with all required fields.
  - Verify `cleanup` calls `empty_cache`.
  - Verify `_warmup` calls `generate` with 512x512, 1 step, tier 1.

- **Integration smoke test (requires GPU, manual): `tests/media/test_sdxl_gpu.py`**
  - Marked `@pytest.mark.gpu` — skipped in CI, run manually on dev machine.
  - `test_sdxl_warmup_and_generate` — start worker subprocess, send init, verify ready, generate a 512x512 tier 1 image, verify PNG output.
  - `test_sdxl_tier_switching` — generate tier 1 then tier 3, verify both produce valid PNGs.
  - `test_sdxl_lcm_lora_load_unload` — switch tier 1 -> tier 3 -> tier 1, verify LoRA load/unload cycle.

### Implementation Notes

- **MPS float16 gotcha:** SDXL runs in float16 on MPS as of torch 2.1+. However, some attention operations may silently fall back to CPU in float32. Monitor stderr for `UserWarning: MPS: no support for ... falling back to CPU`. These are not errors but affect performance.
- **LCM-LoRA scheduler swap:** When switching from LCM back to Euler, you must reconstruct the scheduler from config, not just assign a new instance. `EulerDiscreteScheduler.from_config(self.pipe.scheduler.config)` handles this correctly.
- **Generator device:** `torch.Generator("mps")` — the generator must be on the same device as the pipeline. Do not use `torch.Generator("cpu")` with an MPS pipeline; it will error or produce non-deterministic results.
- **Memory footprint:** SDXL base in float16 uses ~6.5GB of unified memory. With LCM-LoRA loaded, add ~200MB. The 128GB machine has headroom, but `empty_cache()` after each generation prevents fragmentation over long sessions.
- **Model cache:** The SDXL checkpoint is already cached at `~/.cache/huggingface/hub/`. `from_pretrained` will load from cache without network access. First-time runs on a fresh machine will download ~6.5GB.

---

## E3-5: FLUX Worker — Schnell for Text, Dev for Cartography (3pts)

### Dependencies

**E3-3** (worker subprocess pattern). Uses `BaseWorker` and the JSON protocol.

### Acceptance Criteria

1. `FLUXWorker` class at `sidequest/media/workers/flux_worker.py` extending `BaseWorker`.
2. Supports tier 4 (FLUX.1 schnell, 4 steps, text in images) and tier 5 (FLUX.1 dev, 20 steps, cartography).
3. Loads the schnell checkpoint from `~/.venvs/flux` on init. Schnell is the default model.
4. Dev model is loaded on first tier 5 request. If dev checkpoint is not available, falls back to schnell with a warning logged to stderr.
5. Warm-up: generates a 512x512 image with schnell on init.
6. Calls `torch.mps.empty_cache()` after every generation.
7. Handles MPS float32 fallback for attention layers if needed. Tests whether float16 works; if not, uses float32 for FLUX and documents the memory impact.
8. Output: PNG bytes, base64-encoded. Same result format as SDXL worker.
9. Worker runs via `~/.venvs/flux/bin/python sidequest/media/workers/flux_worker.py`.

### Technical Design

**File: `sidequest/media/workers/flux_worker.py`**

```python
class FLUXWorker(BaseWorker):
    def __init__(self):
        self.schnell_pipe = None
        self.dev_pipe = None
        self.dtype = None  # Determined during load

    def load_model(self, config: dict) -> None:
        import torch
        from diffusers import FluxPipeline

        torch.backends.mps.enable_fallback_for_unsupported_ops = True

        # Attempt float16 first; fall back to float32 if MPS chokes
        try:
            self.dtype = torch.float16
            self.schnell_pipe = FluxPipeline.from_pretrained(
                "black-forest-labs/FLUX.1-schnell",
                torch_dtype=torch.float16,
            ).to("mps")
        except Exception:
            self.dtype = torch.float32
            self.schnell_pipe = FluxPipeline.from_pretrained(
                "black-forest-labs/FLUX.1-schnell",
                torch_dtype=torch.float32,
            ).to("mps")
            print("FLUX: float16 failed on MPS, using float32", file=sys.stderr)

    def _ensure_dev(self) -> bool:
        """Load FLUX dev model if available. Returns False if unavailable."""
        if self.dev_pipe is not None:
            return True
        try:
            from diffusers import FluxPipeline
            self.dev_pipe = FluxPipeline.from_pretrained(
                "black-forest-labs/FLUX.1-dev",
                torch_dtype=self.dtype,
            ).to("mps")
            return True
        except Exception as e:
            print(f"FLUX dev unavailable, falling back to schnell: {e}", file=sys.stderr)
            return False

    def generate(self, request: dict) -> dict:
        tier = request.get("tier", 4)
        if tier == 5 and self._ensure_dev():
            pipe = self.dev_pipe
        else:
            pipe = self.schnell_pipe

        # Same generation pattern as SDXL worker
        ...

    def _warmup(self) -> None:
        self.generate({
            "request_id": "__warmup__",
            "positive_prompt": "black",
            "negative_prompt": "",
            "steps": 1,
            "guidance_scale": 0.0,
            "width": 512,
            "height": 512,
            "seed": 0,
            "tier": 4,
        })

if __name__ == "__main__":
    FLUXWorker().run()
```

**Model swap strategy:** Unlike SDXL where tiers 1-3 use the same base model with LoRA swapping, FLUX schnell and dev are separate models. Loading both simultaneously would consume ~25-30GB in float16. On 128GB this fits, but we should only load dev on demand since tier 5 requests (cartography) are rare.

When swapping between SDXL and FLUX workers, the `WorkerManager` GPU lock ensures only one is active. However, both worker processes may hold models in memory simultaneously. If memory pressure becomes an issue, the Renderer can send `shutdown` to the idle worker to free memory before starting the other.

### Test Strategy

- **Protocol tests (no GPU): `tests/media/test_flux_worker_protocol.py`**
  - Mock `FluxPipeline`. Verify `load_model` tries float16, falls back to float32.
  - Verify `_ensure_dev` returns False gracefully when dev checkpoint is missing.
  - Verify `generate` uses correct pipeline for tier 4 vs tier 5.
  - Verify output dict shape matches SDXL worker.

- **Integration smoke test (requires GPU, manual): `tests/media/test_flux_gpu.py`**
  - Marked `@pytest.mark.gpu`.
  - `test_flux_schnell_generates_image` — tier 4, verify valid PNG output.
  - `test_flux_text_rendering` — generate image with prompt containing in-world text, visually inspect.
  - `test_flux_dev_fallback` — tier 5 with no dev checkpoint, verify schnell fallback.

### Implementation Notes

- **Torch version difference:** FLUX venv has torch 2.6.0. The `FluxPipeline` API in diffusers 0.36.0 is the same across both torch versions, but the MPS backend behavior may differ. Torch 2.6.0 has fewer MPS ops implemented than 2.9.1. Expect more CPU fallbacks in the FLUX worker.
- **Float16 vs float32:** FLUX.1 schnell in float16 uses ~12GB. In float32 it uses ~24GB. Both fit in 128GB, but float32 will be noticeably slower. The init-time probe (try float16, catch, fall back) handles this automatically.
- **FLUX.1 schnell checkpoint location:** Already in `~/.venvs/flux`. The exact path may be in `~/.cache/huggingface/hub/` or directly in the venv. The `from_pretrained` call will find it via HuggingFace's cache resolution.
- **FLUX.1 dev download risk:** If dev is not cached, `from_pretrained` will attempt a download (~12GB). This should not happen silently during gameplay. The `_ensure_dev` method catches the failure and falls back. Document that tier 5 requires a manual `huggingface-cli download black-forest-labs/FLUX.1-dev` step.
- **Negative prompts:** FLUX models handle negative prompts differently than SDXL (FLUX guidance is classifier-free but single-prompt). The `negative_prompt` field may be ignored by the FLUX pipeline. Check diffusers docs for FLUX-specific guidance parameters.

---

## E3-6: PromptComposer — Genre Pack Style Blocks, Visual Tags, Negative Prompts (3pts)

### Dependencies

- **E3-2** (SceneInterpreter) — consumes `StageCue` dataclass.
- **E2** (Genre Packs) — consumes `VisualStyleBlock` from genre pack definitions.

### Acceptance Criteria

1. `PromptComposer` class at `sidequest/media/prompt_composer.py` with method `compose(cue: StageCue, style: VisualStyleBlock) -> MediaRequest`.
2. Positive prompt construction: StageCue semantic content (location, characters, mood, lighting, key objects) + genre pack `positive_suffix`. Order matters — subject first, style second.
3. Negative prompt construction: base negatives (always included) + genre-specific negatives from `VisualStyleBlock.negative_prompt` + per-tier negatives (tier 1-2 accept sketch quality, no quality-fighting negatives).
4. Visual tag dictionary: maps game concepts to visual descriptors. At least 20 entries covering common fantasy locations and objects. Stored as a module-level dict, genre-overridable.
5. Model selection: respects genre pack `preferred_model` for tiers 1-3 but forces FLUX for tiers 4-5.
6. Seed derivation: `base_seed + hash(location, sorted(characters_present))` for scene consistency. `base_seed` comes from `VisualStyleBlock` (session seed) or random if None.
7. Step count and guidance scale selected from `TierConfig` based on `StageCue.tier_hint`.
8. Returns a complete `MediaRequest` ready for dispatch to `WorkerManager`.

### Technical Design

**File: `sidequest/media/prompt_composer.py`**

```python
# Base negative prompt — always included
BASE_NEGATIVES = "text, watermark, signature, blurry, deformed, extra limbs, disfigured"

# Tier-specific negatives
TIER_NEGATIVES: dict[int, str] = {
    1: "",  # Accept sketch quality
    2: "",  # Accept sketch quality
    3: "low quality, blurry, amateur",
    4: "blurry, distorted text",
    5: "blurry, distorted text, low detail",
}

# Visual tag dictionary — game concepts -> visual descriptors
VISUAL_TAGS: dict[str, str] = {
    "tavern": "wooden beams, hearth fire, ale-stained tables, smoky interior",
    "forest": "gnarled oaks, dappled light, moss-covered stones, undergrowth",
    "road": "rutted dirt path, wheel tracks, wildflowers at the verge",
    "village": "thatched roofs, mud streets, wooden fences, chimney smoke",
    "castle": "weathered stone walls, iron-banded gates, arrow slits, banners",
    "dungeon": "damp stone corridors, flickering torchlight, iron chains, dripping water",
    "cave": "rough rock walls, stalactites, pooling water, deep shadows",
    "market": "merchant stalls, canvas awnings, crowded, barrels and crates",
    "temple": "vaulted ceiling, stone columns, candlelight, incense haze",
    "harbor": "wooden docks, fishing boats, salt spray, coiled rope, seagulls",
    "mountain": "jagged peaks, scree slopes, thin air, distant snow line",
    "swamp": "murky water, twisted trees, mist, reeds, rotting logs",
    "battlefield": "churned earth, broken weapons, carrion birds, bloodstained ground",
    "throne_room": "high ceiling, stone throne, tapestries, torchlit",
    "cemetery": "weathered headstones, iron fence, dead grass, fog",
    "bridge": "stone arch, flowing river below, worn cobblestones",
    "camp": "canvas tents, campfire embers, bedrolls, scattered gear",
    "library": "towering bookshelves, dust motes, reading tables, candelabra",
    "prison": "iron bars, straw bedding, rats, dim light from a high window",
    "farm": "tilled fields, stone walls, barn, livestock, hay bales",
}

class PromptComposer:
    def __init__(self, visual_tag_overrides: dict[str, str] | None = None):
        self._tags = {**VISUAL_TAGS, **(visual_tag_overrides or {})}

    def compose(self, cue: StageCue, style: VisualStyleBlock) -> MediaRequest:
        positive = self._build_positive(cue, style)
        negative = self._build_negative(cue, style)
        tier = Tier(cue.tier_hint)
        config = TIER_CONFIGS[tier]
        worker_type = "flux" if tier.value >= 4 else style.preferred_model
        seed = self._derive_seed(cue, style)
        ...

    def _build_positive(self, cue: StageCue, style: VisualStyleBlock) -> str:
        """Assemble: subject description + location tags + mood/lighting + style suffix."""
        parts = []
        if cue.location:
            tag = self._resolve_tag(cue.location)
            parts.append(tag or cue.location)
        if cue.characters_present:
            parts.append(", ".join(cue.characters_present))
        if cue.mood:
            parts.append(f"{cue.mood} atmosphere")
        if cue.lighting:
            parts.append(cue.lighting)
        for obj in cue.key_objects:
            parts.append(obj)
        if cue.motion:
            parts.append(cue.motion)
        parts.append(style.positive_suffix)
        return ", ".join(parts)

    def _build_negative(self, cue: StageCue, style: VisualStyleBlock) -> str:
        parts = [BASE_NEGATIVES, style.negative_prompt, TIER_NEGATIVES.get(cue.tier_hint, "")]
        return ", ".join(p for p in parts if p)

    def _resolve_tag(self, location: str) -> str | None:
        """Find the best matching visual tag for a location string."""
        location_lower = location.lower()
        for key, value in self._tags.items():
            if key in location_lower:
                return value
        return None

    def _derive_seed(self, cue: StageCue, style: VisualStyleBlock) -> int:
        base = style.base_seed if style.base_seed is not None else random.randint(0, 2**32)
        key_str = f"{cue.location}:{','.join(sorted(cue.characters_present))}"
        return (base + hash(key_str)) % (2**32)
```

### Test Strategy

- **Unit: `tests/media/test_prompt_composer.py`**
  - `test_positive_prompt_includes_location_tag` — tavern cue includes "wooden beams, hearth fire".
  - `test_positive_prompt_includes_style_suffix` — genre pack suffix appears at end of positive prompt.
  - `test_negative_includes_base_negatives` — "watermark" always present.
  - `test_negative_includes_genre_negatives` — low-fantasy "anime, cartoon" in negative.
  - `test_tier_12_no_quality_negatives` — tier 1-2 negative does not include "low quality".
  - `test_tier_45_forces_flux` — tier 4 and 5 always return `worker_type="flux"` regardless of genre pack.
  - `test_seed_determinism` — same location + characters + base_seed produce same seed.
  - `test_seed_changes_with_characters` — adding a character changes the seed.
  - `test_visual_tag_override` — custom tag dict overrides defaults.
  - `test_unknown_location_uses_raw_text` — location "elven citadel" (not in tags) uses raw string.
  - `test_compose_returns_complete_media_request` — all fields populated, no None values.

### Implementation Notes

- The `VisualStyleBlock` comes from E2 genre packs. Until E2 ships, create a stub/default `VisualStyleBlock` for testing:
  ```python
  DEFAULT_STYLE = VisualStyleBlock(
      positive_suffix="oil painting, dramatic lighting, detailed",
      negative_prompt="anime, cartoon, 3d render",
      preferred_model="sdxl",
      guidance_scale=7.5,
      base_seed=None,
  )
  ```
- Visual tag matching uses substring search (`"tavern" in location.lower()`). This means "The Rusty Tankard, a tavern in the old quarter" matches "tavern". If multiple tags match, use the first match. This is good enough for rules-based; an LLM-based tag resolver can come later.
- Prompt ordering matters for diffusion models. Subject/scene first, style last, is the conventional ordering. Negative prompts should list the most important exclusions first.
- The `hash()` function in Python is not deterministic across processes (randomized by default since Python 3.3). Use `hashlib.md5(key_str.encode()).hexdigest()` and convert to int for seed derivation. This ensures the same scene always gets the same seed.

---

## E3-7: Inline Terminal Image Display — iTerm2 imgcat Protocol (2pts)

### Dependencies

- **E3-1** (Renderer) — display is called by Renderer when media is ready.
- **E3-4 or E3-5** (workers) — need actual images to display. Can test with static PNGs.

### Acceptance Criteria

1. `Display` protocol (ABC) at `sidequest/media/display.py` with method `show(image_data: bytes, width: int | None = None) -> None`.
2. `ImgcatDisplay` implements `Display` using the iTerm2 inline image protocol.
3. `FileDisplay` implements `Display` as a fallback — saves PNG to `~/.sidequest/images/` and prints the file path.
4. Terminal detection at startup: checks `$TERM_PROGRAM` for "iTerm.app" or "WezTerm". Falls back to `FileDisplay` for unsupported terminals.
5. `detect_display() -> Display` factory function returns the appropriate implementation.
6. Image sizing: default width 80 columns. `preserveAspectRatio=1` in the imgcat protocol.
7. Output interleaves correctly with Rich console output — the display flushes Rich's buffer before writing raw escape codes.
8. No crash or error on unsupported terminals — always degrades gracefully.

### Technical Design

**File: `sidequest/media/display.py`**

```python
from abc import ABC, abstractmethod
import base64
import os
from pathlib import Path
from datetime import datetime

class Display(ABC):
    """Protocol for displaying generated media in the terminal."""

    @abstractmethod
    def show(self, image_data: bytes, width: int | None = None,
             metadata: dict | None = None) -> None:
        """Display an image. image_data is raw PNG bytes."""

    @abstractmethod
    def is_supported(self) -> bool:
        """Check if this display backend works in the current terminal."""


class ImgcatDisplay(Display):
    """Display images inline using the iTerm2 imgcat protocol."""

    def show(self, image_data: bytes, width: int | None = None,
             metadata: dict | None = None) -> None:
        b64 = base64.b64encode(image_data).decode("ascii")
        width_arg = f"width={width}" if width else "width=80"
        # ESC ] 1337 ; File=inline=1;size=N;width=W;preserveAspectRatio=1 : BASE64 BEL
        osc = f"\033]1337;File=inline=1;size={len(image_data)};{width_arg};preserveAspectRatio=1:"
        sys.stdout.write(osc + b64 + "\a\n")
        sys.stdout.flush()

    def is_supported(self) -> bool:
        term = os.environ.get("TERM_PROGRAM", "")
        return term in ("iTerm.app", "WezTerm")


class FileDisplay(Display):
    """Fallback: save image to disk and print the path."""

    def __init__(self, output_dir: Path | None = None):
        self._dir = output_dir or Path.home() / ".sidequest" / "images"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._counter = 0

    def show(self, image_data: bytes, width: int | None = None,
             metadata: dict | None = None) -> None:
        self._counter += 1
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = self._dir / f"scene_{ts}_{self._counter:04d}.png"
        path.write_bytes(image_data)
        print(f"[Image saved: {path}]")

    def is_supported(self) -> bool:
        return True  # Always works


def detect_display() -> Display:
    """Auto-detect the best display backend for the current terminal."""
    imgcat = ImgcatDisplay()
    if imgcat.is_supported():
        return imgcat
    return FileDisplay()
```

**Rich console interop:** Before calling `display.show()`, the Renderer must call `console.file.flush()` to ensure all Rich-buffered output is written. Then the raw escape codes are written directly to `sys.stdout`. After the image, resume Rich output normally. This prevents image escape codes from appearing mid-panel or mid-table.

### Test Strategy

- **Unit: `tests/media/test_display.py`**
  - `test_imgcat_supported_iterm` — mock `TERM_PROGRAM=iTerm.app`, verify `is_supported()` returns True.
  - `test_imgcat_supported_wezterm` — mock `TERM_PROGRAM=WezTerm`, verify True.
  - `test_imgcat_unsupported_alacritty` — mock `TERM_PROGRAM=Alacritty`, verify False.
  - `test_imgcat_escape_sequence_format` — capture stdout, verify the escape sequence structure: `ESC ] 1337 ; File=inline=1;...`.
  - `test_imgcat_base64_encoding` — provide known PNG bytes, verify base64 in output matches.
  - `test_file_display_saves_png` — provide PNG bytes, verify file created at expected path with correct content.
  - `test_file_display_prints_path` — capture stdout, verify path message printed.
  - `test_detect_display_selects_imgcat` — mock iTerm environment, verify returns `ImgcatDisplay`.
  - `test_detect_display_fallback` — mock unsupported terminal, verify returns `FileDisplay`.
  - `test_file_display_creates_directory` — verify `~/.sidequest/images/` created if missing.

### Implementation Notes

- The imgcat protocol uses `BEL` (`\a`, ASCII 7) as the terminator, not `ST` (`ESC \`). Some documentation shows `ST` but iTerm2 expects `BEL`.
- `$TERM_PROGRAM` is the most reliable detection method. Do not attempt to probe with `ESC ] 1337 ; ReportCellSize BEL` — it requires reading terminal responses asynchronously, which complicates the sync display path. Reserve probing for a future enhancement.
- Image width in columns: the protocol's `width` parameter accepts column counts (e.g., `width=80`), pixel counts (e.g., `width=800px`), or percentages (e.g., `width=100%`). Use column counts for predictable sizing across terminal font sizes.
- Large images (1024x1024 PNG) produce ~1-4MB of base64 text written to stdout. This is fine for modern terminals but may cause a visible rendering delay on very slow terminal emulators.
- The `Display` ABC enables future backends: a web UI display, a Textual TUI widget, or a Sixel protocol implementation for broader terminal support.

---

## E3-8: Scene Cache — Hash by Location, Characters, Mood, Seed (2pts)

### Dependencies

- **E3-1** (Renderer) — cache is checked by Renderer before dispatching to workers.
- **E3-4 or E3-5** (workers) — need actual generation results to cache.

### Acceptance Criteria

1. `SceneCache` class at `sidequest/media/cache.py` with methods `get(key: str) -> bytes | None` and `put(key: str, image_data: bytes, metadata: dict) -> None`.
2. Cache key: deterministic hash of `(location, sorted(characters_present), mood, seed)`. Uses `hashlib.sha256` for determinism.
3. Cache storage: `~/.sidequest/cache/scenes/` directory. Each entry is `{hash}.png` + `{hash}.json` sidecar.
4. The JSON sidecar contains: StageCue fields, full prompt text, generation metadata (seed, steps, tier, generation_time_ms, timestamp).
5. Max cache size: configurable, default 500MB. LRU eviction by file access time (`os.path.getatime`).
6. Cache hit: Renderer skips the entire generation pipeline — goes straight to display. Cache hits are effectively instant.
7. Invalidation rules: mood change, location change, character roster change, time-of-day change each produce different cache keys naturally (they are part of the hash input). Genre pack changes invalidate the entire cache (clear all files).
8. `clear()` method to wipe the entire cache (used on genre pack change).
9. `stats()` method returns cache size in bytes and entry count.

### Technical Design

**File: `sidequest/media/cache.py`**

```python
import hashlib
import json
import os
import time
from pathlib import Path
from dataclasses import dataclass

@dataclass
class CacheStats:
    total_bytes: int
    entry_count: int
    oldest_access: float  # Unix timestamp
    newest_access: float

class SceneCache:
    def __init__(self, cache_dir: Path | None = None, max_bytes: int = 500 * 1024 * 1024):
        self._dir = cache_dir or Path.home() / ".sidequest" / "cache" / "scenes"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max_bytes = max_bytes

    @staticmethod
    def make_key(location: str, characters: list[str], mood: str, seed: int) -> str:
        """Deterministic cache key from scene parameters."""
        raw = f"{location}|{'|'.join(sorted(characters))}|{mood}|{seed}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    def get(self, key: str) -> bytes | None:
        """Retrieve cached image. Returns None on miss. Updates access time on hit."""
        png_path = self._dir / f"{key}.png"
        if png_path.exists():
            os.utime(png_path)  # Touch to update access time for LRU
            return png_path.read_bytes()
        return None

    def get_metadata(self, key: str) -> dict | None:
        """Retrieve the JSON sidecar for a cached scene."""
        json_path = self._dir / f"{key}.json"
        if json_path.exists():
            return json.loads(json_path.read_text())
        return None

    def put(self, key: str, image_data: bytes, metadata: dict) -> None:
        """Store an image and its metadata. Trigger eviction if over max size."""
        png_path = self._dir / f"{key}.png"
        json_path = self._dir / f"{key}.json"
        png_path.write_bytes(image_data)
        json_path.write_text(json.dumps(metadata, indent=2))
        self._evict_if_needed()

    def _evict_if_needed(self) -> None:
        """LRU eviction: remove oldest-accessed entries until under max_bytes."""
        entries = []
        total = 0
        for png in self._dir.glob("*.png"):
            size = png.stat().st_size
            atime = os.path.getatime(png)
            json_sidecar = png.with_suffix(".json")
            if json_sidecar.exists():
                size += json_sidecar.stat().st_size
            entries.append((atime, png, json_sidecar, size))
            total += size

        if total <= self._max_bytes:
            return

        # Sort by access time ascending (oldest first)
        entries.sort(key=lambda e: e[0])
        for atime, png, json_sc, size in entries:
            if total <= self._max_bytes:
                break
            png.unlink(missing_ok=True)
            json_sc.unlink(missing_ok=True)
            total -= size

    def clear(self) -> None:
        """Wipe the entire cache. Used on genre pack change."""
        for f in self._dir.iterdir():
            f.unlink(missing_ok=True)

    def stats(self) -> CacheStats:
        """Return cache size and entry count."""
        total = 0
        count = 0
        oldest = float("inf")
        newest = 0.0
        for png in self._dir.glob("*.png"):
            total += png.stat().st_size
            atime = os.path.getatime(png)
            oldest = min(oldest, atime)
            newest = max(newest, atime)
            count += 1
        return CacheStats(total, count, oldest if count else 0, newest)
```

**Integration with Renderer:**

```python
# In Renderer.on_narrative_beat():
cache_key = SceneCache.make_key(
    cue.location or "",
    cue.characters_present,
    cue.mood,
    media_request.seed,
)
cached = self._cache.get(cache_key)
if cached is not None:
    # Cache hit — skip generation, go straight to display
    await self._results.put(MediaResult(
        request_id=media_request.request_id,
        image_data=cached,
        seed=media_request.seed,
        steps=0,
        tier=media_request.tier,
        generation_time_ms=0,
        cache_key=cache_key,
    ))
    return

# Cache miss — dispatch to worker, cache result when it arrives
```

### Test Strategy

- **Unit: `tests/media/test_cache.py`**
  - `test_make_key_deterministic` — same inputs produce same key every time.
  - `test_make_key_changes_with_mood` — different mood produces different key.
  - `test_make_key_changes_with_characters` — adding a character changes key.
  - `test_make_key_character_order_independent` — `["Alice", "Bob"]` and `["Bob", "Alice"]` produce same key (sorted).
  - `test_put_and_get` — store PNG bytes, retrieve them, verify identical.
  - `test_get_miss_returns_none` — unknown key returns None.
  - `test_metadata_sidecar` — `put` creates `.json` sidecar, `get_metadata` retrieves it.
  - `test_lru_eviction` — set `max_bytes` low, insert multiple entries, verify oldest evicted.
  - `test_lru_updates_access_time` — `get` touches the file, preventing eviction.
  - `test_clear_removes_all` — `clear()` empties the directory.
  - `test_stats_accuracy` — verify byte count and entry count match actual files.
  - `test_cache_dir_created` — constructor creates directory if missing.
  - Use `tmp_path` pytest fixture for all tests — never write to the real cache directory.

### Implementation Notes

- Cache key uses SHA-256 truncated to 32 hex chars (128 bits). Collision probability is negligible at the scale of a game session (hundreds to low thousands of entries).
- `os.utime(png_path)` without arguments updates both access and modification time to now. This is used for LRU tracking.
- LRU eviction scans the directory on each `put`. For a cache with <1000 entries this is fast (<10ms). If the cache grows larger, consider an in-memory LRU index, but that is premature optimization for E3.
- The sidecar JSON is valuable for debugging ("why does this tavern look like that?") and for future features (prompt editing, regeneration with tweaked parameters).
- Genre pack changes invalidate everything because the art style fundamentally changes. The Renderer should call `cache.clear()` when it detects a new genre pack ID versus the last session.
- Time-of-day is not directly in the cache key, but it affects lighting in the StageCue, which affects the PromptComposer's output, which affects the seed derivation. If time-of-day changes the seed, the cache key changes naturally. If time-of-day does not affect the seed (because it only affects the prompt text), add `time_of_day` to the cache key inputs explicitly.
