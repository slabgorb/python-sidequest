---
story_id: "3-6"
jira_key: null
epic: "3"
workflow: "tdd"
---
# Story 3-6: PromptComposer — genre pack style blocks, visual tags, negative prompts

## Story Details
- **ID:** 3-6
- **Title:** PromptComposer — genre pack style blocks, visual tags, negative prompts
- **Jira Key:** Not assigned
- **Workflow:** tdd
- **Epic:** 3 - Art Director
- **Stack Parent:** none

## Context

This is the 6th story in the Art Director epic (E3), which delivers the Theatre Model foundation and image generation infrastructure.

**Prior Stories (Complete):**
- 3-2: SceneInterpreter — rules-based narrative to StageCue extraction
- 3-3: Media worker subprocess pattern — JSON stdin/stdout protocol
- 3-5: Flux worker — schnell for text, dev for cartography

**Replaces:** Placeholder prompt composition in SDXL/Flux workers with genre-aware PromptComposer that reads style blocks from genre packs.

**Depends on:** 3-5 (Flux worker) and 3-3 (worker subprocess pattern) are complete and provide the infrastructure for this story.

## Story Acceptance Criteria

1. PromptComposer reads style blocks from genre pack definitions
2. Style blocks support visual tags (e.g., "watercolor", "oil painting", "digital art")
3. Negative prompts are configurable per genre pack
4. SDXL and Flux workers use PromptComposer for prompt generation
5. Prompt composition integrates with StageCue data from SceneInterpreter
6. Tests cover genre pack style variations

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-15T20:22:01Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15T20:22:01Z | - | - |

## Delivery Findings

No upstream findings.

## Architect Assessment (design)

### Codebase Reconciliation

The E3 context doc (`sprint/context/3-stories.md`) describes `Tier` as an IntEnum and `StageCue` as a dataclass. The actual codebase diverges:

| Context Doc | Actual Codebase | Resolution |
|-------------|-----------------|------------|
| `Tier` IntEnum (1-5) | `RenderTier` str Enum (6 values) | Use `RenderTier` — it's deployed and tested |
| `StageCue` dataclass with `tier_hint`, `lighting`, `key_objects`, `motion` | `StageCue` Pydantic model with `tier`, `mood`, `location`, `characters`, `tags`, `seed`, `metadata` | Use actual `StageCue` — adapting PromptComposer to its fields |
| `VisualStyleBlock` (not yet defined) | `VisualStyle` empty stub in `genre/models.py` | Extend `VisualStyle` with required fields |
| `MediaRequest` dataclass in `types.py` | `WorkerRequest` Pydantic model in `protocol.py` | PromptComposer returns a new `ComposedPrompt` DTO; renderer wraps it into `WorkerRequest.params` |
| `TIER_CONFIGS` dict in `types.py` | Tier configs duplicated in each worker | No new tier config needed — PromptComposer only handles prompt text + seed + worker selection |

### Design

#### 1. Extend `VisualStyle` model (`sidequest/genre/models.py`)

```python
class VisualStyle(BaseModel):
    model_config = ConfigDict(extra="allow")

    positive_suffix: str = ""           # Appended to all positive prompts
    negative_prompt: str = ""           # Genre-specific negative exclusions
    preferred_model: str = "sdxl"       # "sdxl" or "flux" for tiers 1-4
    base_seed: int | None = None        # Session seed for deterministic rendering
    visual_tag_overrides: dict[str, str] = {}  # Genre-specific tag overrides
```

**Why `extra="allow"`:** Already set — genre packs can add custom fields without breaking validation.

#### 2. New `PromptComposer` class (`sidequest/media/prompt_composer.py`)

```python
class ComposedPrompt(BaseModel):
    """Output of PromptComposer — ready for worker dispatch."""
    positive_prompt: str
    negative_prompt: str
    worker_type: str        # "sdxl" or "flux"
    seed: int

class PromptComposer:
    def __init__(self, visual_tag_overrides: dict[str, str] | None = None):
        self._tags = {**VISUAL_TAGS, **(visual_tag_overrides or {})}

    def compose(self, cue: StageCue, style: VisualStyle) -> ComposedPrompt:
        ...
```

**Key methods:**
- `_build_positive(cue, style) -> str` — subject + location tags + mood + style suffix
- `_build_negative(cue, style) -> str` — BASE_NEGATIVES + genre negatives + tier negatives
- `_resolve_tag(location) -> str | None` — substring match against visual tag dict
- `_derive_seed(cue, style) -> int` — deterministic via `hashlib.md5`, not `hash()`
- `_select_worker(cue, style) -> str` — flux for TEXT_OVERLAY/CARTOGRAPHY, else genre preference

**Positive prompt ordering:** subject → location visual tags → mood atmosphere → genre positive_suffix

**Negative prompt tiers (adapted to RenderTier):**
- TACTICAL_SKETCH, SCENE_ILLUSTRATION: empty (accept sketch quality)
- PORTRAIT, LANDSCAPE: "low quality, blurry, amateur"
- TEXT_OVERLAY: "blurry, distorted text"
- CARTOGRAPHY: "blurry, distorted text, low detail"

**Worker selection (adapted to RenderTier):**
- TEXT_OVERLAY → always "flux"
- CARTOGRAPHY → always "flux"
- All others → `style.preferred_model` (default "sdxl")

**Seed derivation:** `(base_seed + int(hashlib.md5(key_str.encode()).hexdigest(), 16)) % (2**32)` — deterministic across processes, unlike Python's `hash()`.

#### 3. Visual tag dictionary (module-level `VISUAL_TAGS`)

20 entries from context doc covering: tavern, forest, road, village, castle, dungeon, cave, market, temple, harbor, mountain, swamp, battlefield, throne_room, cemetery, bridge, camp, library, prison, farm.

Genre packs override via `VisualStyle.visual_tag_overrides`. PromptComposer merges at init: `{**VISUAL_TAGS, **(overrides or {})}`.

Tag resolution: substring match — `"tavern" in location.lower()`. First match wins. Unknown locations use raw location string as fallback.

#### 4. Worker integration (`sdxl_worker.py`, `flux_worker.py`)

Workers check for pre-composed prompts in params before calling internal `_compose_prompt()`:

```python
# In render():
if "positive_prompt" in params:
    positive = params["positive_prompt"]
    negative = params.get("negative_prompt", "")
else:
    positive, negative = self._compose_prompt(params)
```

This preserves backward compatibility — workers still function if called directly without PromptComposer.

#### 5. SubprocessRenderer integration (`sidequest/media/renderer.py`)

The `render()` method gains a PromptComposer + VisualStyle dependency. Before dispatching to worker:

```python
async def render(self, cue: StageCue, style: VisualStyle | None = None) -> RenderResult:
    params = cue.model_dump()
    if style is not None and self._composer is not None:
        composed = self._composer.compose(cue, style)
        params["positive_prompt"] = composed.positive_prompt
        params["negative_prompt"] = composed.negative_prompt
        params["seed"] = composed.seed
    request = WorkerRequest(method="render", params=params)
    ...
```

#### 6. Genre pack YAML update (`genre_packs/low_fantasy/visual_style.yaml`)

Replace the stub with:
```yaml
positive_suffix: "oil painting, dramatic lighting, muted earth tones, detailed"
negative_prompt: "anime, cartoon, 3d render, modern, sci-fi, neon"
preferred_model: "sdxl"
base_seed: null
visual_tag_overrides: {}
```

### Files to Create/Modify

| File | Action | Purpose |
|------|--------|---------|
| `sidequest/media/prompt_composer.py` | CREATE | PromptComposer class + ComposedPrompt model + VISUAL_TAGS + BASE_NEGATIVES + TIER_NEGATIVES |
| `sidequest/genre/models.py` | MODIFY | Extend VisualStyle with 5 fields |
| `sidequest/media/workers/sdxl_worker.py` | MODIFY | Check for pre-composed prompts in params |
| `sidequest/media/workers/flux_worker.py` | MODIFY | Check for pre-composed prompts in params |
| `sidequest/media/renderer.py` | MODIFY | Wire PromptComposer into render flow |
| `genre_packs/low_fantasy/visual_style.yaml` | MODIFY | Replace stub with real style block |
| `tests/media/test_prompt_composer.py` | CREATE | Unit tests per context doc test strategy |

### Risks & Mitigations

1. **Visual tag collisions** — "The Castle Road" matches both "castle" and "road". First-match-wins is acceptable for now; substring priority could be added later by sorting keys longest-first.
2. **Seed determinism** — Using `hashlib.md5` instead of `hash()` ensures cross-process consistency.
3. **Worker isolation** — Workers cannot import sidequest, so `ComposedPrompt` stays parent-side. Workers receive plain dict params with `positive_prompt`/`negative_prompt` string fields.

### Decision

Proceed to TEA (Igor) for RED phase test design.

## Design Deviations

### TEA (test design)
_(to be filled by TEA)_

### Dev (implementation)
_(to be filled by Dev)_
