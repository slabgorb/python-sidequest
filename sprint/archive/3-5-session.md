---
story_id: "3-5"
jira_key: null
epic: "3"
epic_title: "Art Director"
workflow: "tdd"
---

# Story 3-5: Flux worker — schnell for text, dev for cartography

## Story Details

- **ID:** 3-5
- **Title:** Flux worker — schnell for text, dev for cartography
- **Points:** 3
- **Priority:** p1
- **Epic:** 3 - Art Director
- **Jira Key:** Not created (no external tracking required)
- **Workflow:** tdd
- **Stack Parent:** none (follows 3-4 SDXL worker)
- **Repository:** sidequest (.)

## Context

This story implements the Flux image generation worker as part of the Art Director epic's media infrastructure. Stories 3-1 through 3-4 have been completed:

- 3-1: Renderer abstraction and async game loop
- 3-2: SceneInterpreter — rules-based narrative to StageCue extraction
- 3-3: Media worker subprocess pattern — JSON stdin/stdout protocol
- 3-4: SDXL worker — tier config, LCM-LoRA, MPS warm-up

The Flux worker will mirror the SDXL worker pattern (3-4) but use Flux models:
- **schnell** for fast text overlay generation
- **dev** for cartography/map generation

The implementation should follow the established subprocess pattern from 3-3 and integrate with the existing worker infrastructure.

## Acceptance Criteria

1. Flux worker module implemented with schnell and dev model variants
2. JSON stdin/stdout protocol compliance (from 3-3 pattern)
3. Integration with the media worker orchestration system
4. Test coverage for model selection, prompt passing, and output validation
5. Documentation of tier mappings for text vs. cartography use cases

## Workflow Tracking

**Workflow:** tdd (Test-Driven Development)
**Phase:** review
**Phase Started:** 2026-03-15T20:16:09Z

### Phase History

| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-15 | 2026-03-15T20:02:04Z | 20h 2m |
| red | 2026-03-15T20:02:04Z | 2026-03-15T20:06:42Z | 4m 38s |
| green | 2026-03-15T20:06:42Z | 2026-03-15T20:10:28Z | 3m 46s |
| spec-check | 2026-03-15T20:10:28Z | 2026-03-15T20:11:34Z | 1m 6s |
| verify | 2026-03-15T20:11:34Z | 2026-03-15T20:16:09Z | 4m 35s |
| review | 2026-03-15T20:16:09Z | - | - |

## Delivery Findings

No upstream findings at this time.

### TEA (test design)
- No upstream findings during test design.

### Dev (implementation)
- No upstream findings during implementation.

## Design Deviations

### TEA (test design)
- **TEXT_OVERLAY resolution differs from epic context**
  - Spec source: sprint/context/3-stories.md, E3-5 tier table
  - Spec text: "Tier 4 | FLUX.1 schnell | 4 | 1024x1024 | 8-15s | Text in images"
  - Implementation: Design uses 768×512 (landscape) instead of 1024×1024
  - Rationale: Architect decision — landscape orientation better suits banners/title cards. Tests validate 768×512 per ADR.
  - Severity: minor
  - Forward impact: PromptComposer (3-6) will need to account for non-square text overlay resolution

### Dev (implementation)
- No deviations from spec.

## Architect Assessment

**Design:** `.session/3-5-design.md` | **ADR:** `docs/adr-3-5-flux-worker.md`

**Approach:** Mirror SDXL worker pattern with Flux-specific adaptations.

**Key decisions:**
1. New `TEXT_OVERLAY` RenderTier — maps to Flux schnell (4 steps, 768×512, ~2-4s)
2. `CARTOGRAPHY` tier maps to Flux dev (28 steps, 1024×1024, ~30-60s)
3. Two files: `flux_config.py` (canonical config) + `workers/flux_worker.py` (subprocess)
4. Lazy model loading — schnell at startup, dev on first cartography request
5. No negative prompts (rectified-flow model)
6. No LoRA/scheduler swapping — separate pipelines per variant
7. Text-specific prompt augmentation for TEXT_OVERLAY tier
8. Clean tier separation — SDXL: 4 tiers, Flux: 2 tiers, no overlap

**Reuse:** MediaWorker, SubprocessRenderer, WorkerRequest/Response protocol, echo_worker test fixture — all from 3-3/3-4. No new infrastructure needed.

**Risks:** None significant. Direct pattern replication with well-understood model differences.

## Architect Assessment (spec-check)

**Spec Alignment:** Aligned
**Mismatches Found:** None

AC-by-AC verification:
1. **Flux worker with schnell/dev variants** — FluxWorker has TIER_CONFIGS mapping text_overlay→schnell, cartography→dev. MODEL_IDS maps to correct HuggingFace checkpoints. Lazy loading via `_ensure_variant()`. ✓
2. **JSON stdin/stdout protocol** — `main()` and `_respond()` follow identical pattern to SDXL worker. Handles ping/shutdown/render/unknown. ✓
3. **Media worker orchestration integration** — `FLUX_SUPPORTED_TIERS` frozenset exported for SubprocessRenderer wiring. Config/worker separation matches SDXL pattern. ✓
4. **Test coverage** — 72 tests covering config validation, prompt composition, variant selection, lazy loading, render, warm-up, cleanup, protocol loop, tier config duplication. ✓
5. **Tier mapping documentation** — ADR at `docs/adr-3-5-flux-worker.md` and design doc at `.session/3-5-design.md` document all tier mappings. ✓

The one logged deviation (TEXT_OVERLAY at 768×512 vs epic context's 1024×1024) is an intentional architectural decision documented in the ADR. No code-side drift.

**Decision:** Proceed to verify

## TEA Assessment

**Tests Required:** Yes
**Reason:** Story implements new Flux worker module with schnell/dev model variants

**Test Files:**
- `tests/test_flux_config.py` — FluxTierConfig dataclass, tier coverage, model variant mapping, resolution, steps, guidance, immutability, edge cases
- `tests/test_flux_worker.py` — prompt composition, text overlay augmentation, variant selection, lazy loading, render, warm-up, cleanup, protocol loop, tier config duplication

**Tests Written:** 48 tests covering 5 ACs
- AC1 (schnell + dev variants): TestModelVariants, TestVariantSelection, TestLazyLoading
- AC2 (JSON protocol): TestProtocolLoop (ping, shutdown, render, error, sequential)
- AC3 (orchestration integration): TestWorkerTierConfig (canonical config match)
- AC4 (test coverage): All test classes validate model selection, prompts, output
- AC5 (tier mappings): TestTierCoverage, TestResolution, TestSteps, TestGuidanceScale

**Status:** RED (failing — `flux_config` and `flux_worker` modules don't exist yet)

**Handoff:** To Ponder Stibbons for implementation

## Dev Assessment

**Implementation Complete:** Yes
**Files Changed:**
- `sidequest/renderer/models.py` — Added TEXT_OVERLAY to RenderTier enum
- `sidequest/media/flux_config.py` — FluxTierConfig dataclass, FLUX_TIER_CONFIGS, FLUX_SUPPORTED_TIERS
- `sidequest/media/workers/flux_worker.py` — FluxWorker subprocess with lazy model loading, text augmentation, protocol loop
- `tests/test_renderer_models.py` — Updated tier count from 5 to 6
- `tests/test_renderer_edge_cases.py` — Updated concurrent render count to use len(RenderTier)

**Tests:** 1337/1337 passing (GREEN) — 72 new Flux tests + 1265 existing
**Branch:** feat/3-5-flux-worker (pushed)

**Handoff:** To next phase (verify)

## TEA Assessment (verify)

**Verification Result:** PASS
**Tests:** 1337/1337 passing — zero regressions
**Lint:** Clean (ruff) — 1 unused import fixed in `tests/test_flux_config.py`
**Quality Gates:** All passing

### Simplify Report

| Category | Finding |
|----------|---------|
| Reuse | Clean — tier config duplication between `flux_config.py` and `flux_worker.py` is intentional (subprocess isolation) |
| Quality | 1 fix applied: removed unused `FluxTierConfig` import from `tests/test_flux_config.py` |
| Efficiency | Clean — no over-engineering detected |

### Verification Checklist

- [x] All 1337 tests pass (72 Flux + 1265 existing)
- [x] No regressions in existing test suites
- [x] Ruff lint clean after unused import fix
- [x] Flux config tests: 24 passing
- [x] Flux worker tests: 48 passing
- [x] Modified renderer model tests: 20 passing
- [x] Modified renderer edge case tests: 25 passing
- [x] AC1-AC5 coverage confirmed by spec-check
- [x] Design deviation (TEXT_OVERLAY 768×512) documented in ADR

**Fix Applied:**
- `tests/test_flux_config.py`: Removed unused `FluxTierConfig` import (accessed indirectly via `FLUX_TIER_CONFIGS` dict values)

**Decision:** Proceed to review

## Development Notes

- Flux models are faster than SDXL, making them suitable for tactical text overlays (schnell for 2-5s) and rapid cartography (dev for medium-speed map generation)
- Integration point: Media worker orchestration system established in 3-3
- Reference implementation: SDXL worker (3-4) for pattern and structure