---
parent: context-epic-58.md
workflow: tdd
---
# Story 58-5: Extract MediaPipelineFactory — _init_audio_pipeline and _init_voice_pipeline as lazy factories

## Business Context

The Orchestrator's `_init_audio_pipeline()` (lines ~515-571) and `_init_voice_pipeline()` (lines ~573-650) handle complex initialization of audio mixer, music director, audio queue, voice router, TTS synthesis stream, effects library, and digest processor. These are expensive operations (TTS model loading) that should be lazy — only initialized when the genre pack requires them.

Extracting to a MediaPipelineFactory enables: (1) lazy initialization per genre pack, (2) clean teardown on genre swap (58-7), (3) testable media setup without full Orchestrator.

## Technical Guardrails

### Key Files to Create/Modify

| File | Change |
|------|--------|
| `sidequest/media/pipeline_factory.py` | **CREATE** — MediaPipelineFactory with `init_audio()`, `init_voice()`, and lazy accessors |
| `sidequest/orchestrator.py` | **MODIFY** — Delegate `_init_audio_pipeline()` and `_init_voice_pipeline()` to factory |
| Tests | New tests in `tests/test_media_pipeline_factory.py` |

### What Moves

From `orchestrator.py`:
- `_init_audio_pipeline()` (lines ~515-571) — AudioMixer, LibraryBackend, AudioInterpreter, MusicDirector, AudioQueue, EffectsPresetLibrary setup
- `_init_voice_pipeline()` (lines ~573-650) — VoicePresetRegistry, VoiceRouter, SynthesisStream (Kokoro/Piper fallback), DigestProcessor, voice model validation

### MediaPipelineFactory Design

```python
class MediaPipelineFactory:
    def __init__(
        self,
        genre_pack: GenrePack | None = None,
        audio_base_path: Path | None = None,
        voice_adapter: Any | None = None,
        enable_tts: bool = True,
    ):
        ...

    def init_audio(self) -> None:
        """Initialize audio pipeline (mixer, backend, queue, music director)."""

    def init_voice(self) -> None:
        """Initialize voice pipeline (router, TTS engine, digest processor)."""

    # Lazy accessors
    @property
    def audio_mixer(self) -> AudioMixer | None: ...
    @property
    def voice_router(self) -> VoiceRouter | None: ...
    # etc.
```

### Critical Constraints

- TTS engine loading (Kokoro/Piper) is heavy — must preserve the try/except fallback chain exactly
- EffectsPresetLibrary loads creature voice presets from genre pack audio config
- Voice model validation must still run when genre pack specifies required models
- `voice_adapter` is injected from outside (server-side TTS adapter) — not owned by factory
- Backward compat: Orchestrator attributes (`self.audio_mixer`, `self.voice_router`, etc.) must still work

## Scope Boundaries

**In scope:**
- Extract both pipeline init methods to MediaPipelineFactory
- Wire factory into Orchestrator's `bind_genre()`
- Backward-compat property accessors on Orchestrator
- Tests for factory in isolation

**Out of scope:**
- ScenarioInitializer (58-6)
- Session manager (58-7)
- Changing TTS engine selection logic

## AC Context

1. `MediaPipelineFactory` class exists at `sidequest/media/pipeline_factory.py`
2. `init_audio()` sets up mixer, backend, queue, music director, effects library
3. `init_voice()` sets up voice router, TTS engine (Kokoro→Piper fallback), digest processor
4. Factory works standalone via DI (no Orchestrator reference)
5. Orchestrator delegates pipeline init to factory in `bind_genre()`
6. All existing tests pass, new unit tests verify factory in isolation
