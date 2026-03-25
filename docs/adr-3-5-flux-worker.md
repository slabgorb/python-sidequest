# ADR 3-5: Flux Worker — schnell for text, dev for cartography

## Status

Accepted (retrospective — Flux is the production image generation backend; SDXL has been removed)

## Context

Epic 3 (Art Director) defines SDXL as the primary art-direction backend and Flux for text/maps. Stories 3-3 and 3-4 established the MediaWorker subprocess pattern and SDXL worker respectively. This story adds the Flux worker, covering two distinct use cases:

- **Text overlays** — title cards, scroll text, banners — where Flux's superior text rendering is needed (schnell model, ~2-4s)
- **Cartography** — maps and dungeon layouts — where Flux dev's quality justifies longer generation (dev model, ~30-60s)

The SDXL worker (3-4) provides a direct structural template.

## Decision

### New RenderTier: TEXT_OVERLAY

Add `TEXT_OVERLAY = "text_overlay"` to `RenderTier` in `renderer/models.py`. This is a new tier distinct from the existing five, representing fast text-heavy image generation.

### Tier-to-Model Mapping

| Tier | Flux Model | Steps | Guidance | Resolution | Approx Speed |
|------|-----------|-------|----------|------------|-------------|
| `TEXT_OVERLAY` | `black-forest-labs/FLUX.1-schnell` | 4 | 0.0 | 768×512 | ~2-4s |
| `CARTOGRAPHY` | `black-forest-labs/FLUX.1-dev` | 28 | 3.5 | 1024×1024 | ~30-60s |

**schnell** is a distilled rectified-flow model — no classifier-free guidance needed, 1-4 steps. TEXT_OVERLAY uses 4 steps for quality text rendering at a landscape-oriented 768×512 (natural for banners/title cards).

**dev** is the full Flux model with guidance support. CARTOGRAPHY uses 28 steps at 1024×1024 for detailed map generation.

### File Layout (mirrors SDXL pattern)

```
sidequest/media/
├── flux_config.py                    # FluxTierConfig dataclass + FLUX_TIER_CONFIGS table
└── workers/
    └── flux_worker.py                # Subprocess worker (no sidequest imports)
```

### flux_config.py — Canonical Tier Configuration

```python
@dataclass(frozen=True)
class FluxTierConfig:
    model_variant: str        # "schnell" or "dev"
    steps: int
    guidance_scale: float
    width: int
    height: int

FLUX_TIER_CONFIGS: dict[RenderTier, FluxTierConfig] = {
    RenderTier.TEXT_OVERLAY: FluxTierConfig(
        model_variant="schnell", steps=4, guidance_scale=0.0,
        width=768, height=512,
    ),
    RenderTier.CARTOGRAPHY: FluxTierConfig(
        model_variant="dev", steps=28, guidance_scale=3.5,
        width=1024, height=1024,
    ),
}

FLUX_SUPPORTED_TIERS: frozenset[RenderTier] = frozenset(FLUX_TIER_CONFIGS)
```

Key difference from SDXLTierConfig: `model_variant` field selects which Flux checkpoint to load, replacing SDXL's `use_lcm_lora` boolean.

### flux_worker.py — Subprocess Worker

Structural clone of `sdxl_worker.py` with these differences:

1. **Two pipelines, loaded on demand.** Unlike SDXL (one pipeline + LoRA swap), Flux schnell and dev are separate checkpoints. Load the first model at startup based on configuration; lazy-load the second on first request for that tier. This avoids ~8GB idle memory for a model that may never be used in a session.

2. **No negative prompts.** Flux is a rectified-flow model — negative prompts have no effect. `_compose_prompt()` returns only a positive prompt string.

3. **No LoRA management.** No scheduler swapping or adapter load/unload logic.

4. **Text-specific prompt augmentation.** For TEXT_OVERLAY tier, prepend "text reading" to the subject and append ", clean typography, readable text, sharp lettering" to tags. This steers schnell toward legible text output.

5. **Pipeline class.** Uses `FluxPipeline` from diffusers (not `StableDiffusionXLPipeline`).

```python
class FluxWorker:
    TIER_CONFIGS = {
        "text_overlay": {"model": "schnell", "steps": 4, "guidance": 0.0, "w": 768, "h": 512},
        "cartography": {"model": "dev",     "steps": 28, "guidance": 3.5, "w": 1024, "h": 1024},
    }

    MODEL_IDS = {
        "schnell": "black-forest-labs/FLUX.1-schnell",
        "dev":     "black-forest-labs/FLUX.1-dev",
    }

    def __init__(self, output_dir: Path) -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.pipes: dict[str, Any] = {}   # "schnell" → pipeline, "dev" → pipeline
        self._active_variant: str | None = None

    def load_model(self, variant: str = "schnell") -> None:
        """Load a Flux model variant to MPS. First call loads schnell by default."""
        ...

    def _ensure_variant(self, variant: str) -> None:
        """Lazy-load a variant if not already loaded."""
        ...

    def warm_up(self) -> dict:
        """MPS graph compilation with schnell (fastest)."""
        ...

    def render(self, params: dict) -> dict:
        """Generate image. Selects pipeline based on tier→model_variant mapping."""
        ...

    def _compose_prompt(self, params: dict) -> str:
        """Build positive prompt. No negative prompt for Flux."""
        ...

    def cleanup(self) -> None:
        """Release all loaded models and clear MPS cache."""
        ...
```

6. **Protocol loop** — identical `main()` / `_respond()` pattern as SDXL worker: JSON-line stdin/stdout, handles ping/shutdown/render/unknown.

### Wiring via SubprocessRenderer

The existing `SubprocessRenderer` from 3-3 handles all the plumbing. Wiring is:

```python
flux_worker = MediaWorker(
    name="flux",
    command=[sys.executable, str(flux_worker_path)],
    workdir=workdir,
    default_timeout=90.0,    # cartography can be slow
    startup_timeout=30.0,    # model load + warm-up
)

flux_renderer = SubprocessRenderer(
    worker=flux_worker,
    renderer_name="flux",
    supported_tiers=FLUX_SUPPORTED_TIERS,
)
```

### Prompt Composition Differences

| | SDXL | Flux |
|---|---|---|
| Positive prompt | subject, mood + " atmosphere", "set in " + location, tags | Same structure |
| Negative prompt | "blurry, low quality, distorted, watermark, text" | None (not used) |
| Text overlay augmentation | N/A | Prepend "text reading" to subject, append typography tags |
| Default fallback | "fantasy scene" | "fantasy scene" |

### Test Strategy

Mirror the SDXL test structure:

| Test File | Coverage |
|-----------|----------|
| `test_flux_config.py` | Both tiers configured, TEXT_OVERLAY→schnell, CARTOGRAPHY→dev, model variants valid, frozen dataclass, FLUX_SUPPORTED_TIERS correct |
| `test_flux_worker.py` | Prompt composition (with text augmentation), variant selection per tier, lazy model loading, render returns dimensions/elapsed/path, warm-up timing, protocol loop (ping/render/shutdown/error), tier config duplication matches canonical, cleanup releases both models |

Tests mock `diffusers.FluxPipeline` the same way SDXL tests mock `StableDiffusionXLPipeline`.

## Consequences

- **RenderTier gains TEXT_OVERLAY** — existing code using `RenderTier` values is unaffected since it pattern-matches on specific tiers, not exhaustive enums.
- **Two separate Flux checkpoints** (~12GB schnell + ~24GB dev) vs SDXL's single checkpoint + LoRA. Lazy loading mitigates memory pressure when only one variant is used.
- **No tier overlap with SDXL** — clean separation. SDXL: 4 tiers (sketch through landscape). Flux: 2 tiers (text overlay + cartography). Orchestration routes by tier without ambiguity.
- **Warm-up uses schnell** (fastest variant) — dev warm-up happens lazily on first cartography request.
