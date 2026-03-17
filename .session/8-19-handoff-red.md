# Handoff: red -> green
**Story:** 8-19  |  **Agent:** tea  |  **Timestamp:** 2026-03-17T07:15:00Z

## Summary
Wrote 45 failing tests across 3 test files covering all 7 acceptance criteria for SDXL/Flux renderer integration. 26 tests are in RED state (require new code), 19 validate existing infrastructure. Tests define the contract for GPU detection, renderer factory with NullRenderer fallback, and entry point wiring.

## Deliverables
- `tests/test_gpu_detection.py`: 13 tests for GPU/CUDA/MPS detection module (AC2)
- `tests/test_renderer_factory.py`: 10 tests for renderer factory with graceful fallback (AC3, AC6)
- `tests/test_renderer_integration_8_19.py`: 22 tests for timeout handling (AC1), scene transitions (AC4), imgcat/text fallback (AC5), entry point wiring (AC6), non-blocking errors (AC7)

## Key Decisions
- **GpuInfo as dataclass**: Tests expect `GpuInfo(available, backend, device_name)` — simple data holder, not Pydantic model
- **detect_gpu() checks CUDA first, then MPS**: Priority order matches torch convention (CUDA > MPS > none)
- **Torch not installed = graceful degradation**: `detect_gpu()` must handle missing torch without crashing
- **create_renderer() is async**: Factory may need to start/warm worker subprocess
- **Factory catches ALL errors**: Any failure during renderer creation falls back to NullRenderer, never crashes
- **AST-based entry point tests**: AC6 tests use AST parsing to verify main.py/app.py import create_renderer and don't hardcode NullRenderer()

## Open Questions
- Should `create_renderer()` accept a config parameter for preferred backend (SDXL vs Flux)?
- Should the factory log at WARNING or INFO level when falling back to NullRenderer?

## Test Status
- 26 FAILING (RED) — new implementation needed
- 19 PASSING — existing infrastructure validated
- 0 ERRORS
