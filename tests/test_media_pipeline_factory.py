"""Tests for Story 58-5: Extract MediaPipelineFactory.

MediaPipelineFactory extracts _init_audio_pipeline() and _init_voice_pipeline()
from Orchestrator into a dedicated factory that constructs media pipelines lazily.

RED phase — all tests FAIL until implementation lands.

Acceptance criteria covered:
  AC1: MediaPipelineFactory class exists with init_audio() and init_voice()
  AC2: init_audio() sets up mixer, backend, queue, music director, effects library
  AC3: init_voice() sets up voice router, TTS engine (Kokoro→Piper fallback), digest processor
  AC4: Factory works standalone via DI (no Orchestrator reference)
  AC5: Graceful degradation without genre_pack, voice_adapter, or audio config
  AC6: Creature voice presets loaded into effects library
  AC7: Orchestrator delegates pipeline init to factory
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from sidequest.genre.models import (
    AudioConfig,
    CreatureVoicePreset,
    GenrePack,
    Lore,
    MixerSettings,
    MoodTrack,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_genre_pack(*, with_audio: bool = True, with_creature_presets: bool = False) -> GenrePack:
    """Build a minimal GenrePack, optionally with audio config."""
    kwargs = {
        "meta": PackMeta(name="test-pack", version="1.0.0", description="Test"),
        "lore": Lore(world_name="Testworld"),
        "rules": RulesConfig(),
        "prompts": PromptExtensions(
            narrator="Test narrator.",
            combat="Test combat.",
            npc="Test npc.",
            world_state="Test world state.",
        ),
    }
    if with_audio:
        creature_presets = {}
        if with_creature_presets:
            creature_presets = {
                "dragon": CreatureVoicePreset(
                    creature_type="dragon",
                    pitch=0.6,
                    effects=[{"type": "reverb", "amount": 0.8}],
                ),
                "goblin": CreatureVoicePreset(
                    creature_type="goblin",
                    pitch=1.4,
                    effects=[{"type": "pitch_shift", "semitones": 3}],
                ),
            }
        kwargs["audio"] = AudioConfig(
            mood_tracks={"calm": [MoodTrack(path="calm_01.ogg")]},
            sfx_library={"footstep": ["step_01.ogg"]},
            mixer=MixerSettings(music_volume=0.5, sfx_volume=0.8),
            creature_voice_presets=creature_presets,
        )
    return GenrePack(**kwargs)
def _make_audio_base_path() -> Path:
    """Return a dummy audio base path."""
    return Path("/tmp/test-audio")


# ---------------------------------------------------------------------------
# AC1: Class existence and interface
# ---------------------------------------------------------------------------


class TestMediaPipelineFactoryExists:
    """MediaPipelineFactory module and class must exist at sidequest/media/pipeline_factory.py."""

    def test_module_importable(self):
        from sidequest.media import pipeline_factory  # noqa: F401

    def test_class_exists(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory  # noqa: F401

    def test_has_init_audio_method(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory()
        assert hasattr(factory, "init_audio")
        assert callable(factory.init_audio)

    def test_has_init_voice_method(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory()
        assert hasattr(factory, "init_voice")
        assert callable(factory.init_voice)

    def test_constructor_accepts_di_params(self):
        """Factory accepts genre_pack, audio_base_path, voice_adapter, enable_tts."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        gp = _make_genre_pack()
        factory = MediaPipelineFactory(
            genre_pack=gp,
            audio_base_path=_make_audio_base_path(),
            voice_adapter=MagicMock(),
            enable_tts=True,
        )
        assert factory is not None


# ---------------------------------------------------------------------------
# AC2: init_audio() sets up audio pipeline components
# ---------------------------------------------------------------------------


class TestInitAudio:
    """init_audio() must set up mixer, backend, queue, music director, effects library."""

    def test_audio_mixer_initialized(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        assert factory.audio_mixer is not None

    def test_audio_backend_initialized(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        assert factory.audio_backend is not None

    def test_audio_queue_initialized(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        assert factory.audio_queue is not None

    def test_music_director_initialized(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        assert factory.music_director is not None

    def test_effects_library_initialized(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        assert factory.effects_library is not None

    def test_mixer_volume_configured(self):
        """Mixer channels should be configured from genre pack mixer settings."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        gp = _make_genre_pack(with_audio=True)
        factory = MediaPipelineFactory(
            genre_pack=gp,
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        mixer = factory.audio_mixer
        assert mixer is not None
        # Mixer should have been configured with genre pack settings
        # mixer.channels is a pygame object, so just verify it exists
        assert hasattr(mixer, "channels")

    def test_voice_adapter_passed_to_queue(self):
        """AudioQueue should receive the voice_adapter as voice_backend."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        adapter = MagicMock()
        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True),
            audio_base_path=_make_audio_base_path(),
            voice_adapter=adapter,
        )
        factory.init_audio()
        assert factory.audio_queue is not None
        assert factory.audio_queue._voice_backend is adapter


# ---------------------------------------------------------------------------
# AC3: init_voice() sets up voice pipeline components
# ---------------------------------------------------------------------------


class TestInitVoice:
    """init_voice() must set up voice router, registry, TTS engine, digest processor."""

    def test_voice_router_initialized(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(),
            voice_adapter=MagicMock(),
        )
        factory.init_voice()
        assert factory.voice_router is not None

    def test_voice_registry_initialized(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(),
            voice_adapter=MagicMock(),
        )
        factory.init_voice()
        assert factory.voice_registry is not None

    def test_digest_processor_initialized(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(),
            voice_adapter=MagicMock(),
        )
        factory.init_voice()
        assert factory.digest_processor is not None

    def test_synthesis_stream_attempted(self):
        """Factory should attempt to create a SynthesisStream (Kokoro or Piper)."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(),
            voice_adapter=MagicMock(),
        )
        factory.init_voice()
        # synthesis_stream may be None if both TTS engines fail in test env,
        # but the attribute must exist
        assert hasattr(factory, "synthesis_stream") or hasattr(factory, "_synthesis_stream")

    def test_kokoro_fallback_to_piper(self):
        """When Kokoro is unavailable, factory should fall back to Piper."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        with patch(
            "sidequest.voice.kokoro.KokoroEngine",
            side_effect=ImportError("no kokoro"),
        ):
            factory = MediaPipelineFactory(
                genre_pack=_make_genre_pack(),
                voice_adapter=MagicMock(),
            )
            factory.init_voice()
            # Should not crash — graceful fallback
            assert factory.voice_router is not None

    def test_voice_registry_from_genre_config(self):
        """Voice presets from genre pack should be loaded into registry."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        gp = _make_genre_pack()
        gp.voice_presets = {"narrator": {"voice_id": 1, "rate": 1.0}}
        factory = MediaPipelineFactory(
            genre_pack=gp,
            voice_adapter=MagicMock(),
        )
        factory.init_voice()
        assert factory.voice_registry is not None


# ---------------------------------------------------------------------------
# AC4: Factory works standalone via DI (no Orchestrator reference)
# ---------------------------------------------------------------------------


class TestStandaloneDI:
    """MediaPipelineFactory must work without any Orchestrator reference."""

    def test_no_orchestrator_import(self):
        """Factory module should not import Orchestrator."""
        import importlib
        import inspect

        mod = importlib.import_module("sidequest.media.pipeline_factory")
        source = inspect.getsource(mod)
        assert "from sidequest.orchestrator" not in source
        assert "import orchestrator" not in source

    def test_factory_standalone_audio(self):
        """Can init audio pipeline without Orchestrator."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        assert factory.audio_mixer is not None
        assert factory.music_director is not None

    def test_factory_standalone_voice(self):
        """Can init voice pipeline without Orchestrator."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(),
            voice_adapter=MagicMock(),
        )
        factory.init_voice()
        assert factory.voice_router is not None


# ---------------------------------------------------------------------------
# AC5: Graceful degradation
# ---------------------------------------------------------------------------


class TestGracefulDegradation:
    """Factory must degrade gracefully when optional deps are missing."""

    def test_no_genre_pack_audio(self):
        """init_audio() with no genre pack sets all components to None."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(genre_pack=None)
        factory.init_audio()
        assert factory.audio_mixer is None
        assert factory.audio_backend is None
        assert factory.audio_queue is None
        assert factory.music_director is None
        assert factory.effects_library is None

    def test_no_voice_adapter(self):
        """init_voice() with no voice adapter disables voice pipeline."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(),
            voice_adapter=None,
        )
        factory.init_voice()
        assert factory.voice_router is None
        assert factory.digest_processor is None

    def test_no_audio_config_on_genre_pack(self):
        """Genre pack without audio config → audio pipeline is None."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=False),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        assert factory.audio_mixer is None
        assert factory.music_director is None

    def test_no_audio_base_path(self):
        """Missing audio_base_path → audio pipeline is None even with config."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True),
            audio_base_path=None,
        )
        factory.init_audio()
        assert factory.audio_mixer is None

    def test_both_tts_engines_fail(self):
        """When both Kokoro and Piper fail, voice pipeline still initializes (no TTS)."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        with patch.dict("sys.modules", {
            "sidequest.voice.kokoro": None,
            "sidequest.voice.piper": None,
        }):
            factory = MediaPipelineFactory(
                genre_pack=_make_genre_pack(),
                voice_adapter=MagicMock(),
            )
            factory.init_voice()
            # Router/digest should still work, just no synthesis
            assert factory.voice_router is not None
            assert factory.digest_processor is not None

    def test_default_construction(self):
        """Factory with all defaults should not raise."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory()
        factory.init_audio()
        factory.init_voice()
        # All components should be None
        assert factory.audio_mixer is None
        assert factory.voice_router is None


# ---------------------------------------------------------------------------
# AC6: Creature voice presets loaded into effects library
# ---------------------------------------------------------------------------


class TestCreatureVoicePresets:
    """Creature voice presets from audio config must be loaded into EffectsPresetLibrary."""

    def test_creature_presets_loaded(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True, with_creature_presets=True),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        lib = factory.effects_library
        assert lib is not None
        # Presets should be queryable
        dragon = lib.get_preset("dragon")
        assert dragon is not None
        assert dragon["effects"] == [{"type": "reverb", "amount": 0.8}]

    def test_goblin_preset_loaded(self):
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True, with_creature_presets=True),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        lib = factory.effects_library
        assert lib is not None
        goblin = lib.get_preset("goblin")
        assert goblin is not None
        assert goblin["effects"] == [{"type": "pitch_shift", "semitones": 3}]

    def test_no_creature_presets_empty(self):
        """Without creature presets, effects library is still created but empty."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        factory = MediaPipelineFactory(
            genre_pack=_make_genre_pack(with_audio=True, with_creature_presets=False),
            audio_base_path=_make_audio_base_path(),
        )
        factory.init_audio()
        lib = factory.effects_library
        assert lib is not None
        # Should not raise when no presets are configured
        with pytest.raises(KeyError):
            lib.get_preset("dragon")


# ---------------------------------------------------------------------------
# AC7: Orchestrator delegates pipeline init to factory
# ---------------------------------------------------------------------------


class TestOrchestratorDelegation:
    """Orchestrator must delegate to MediaPipelineFactory in bind_genre()."""

    def test_orchestrator_uses_factory(self):
        """bind_genre() should create/use a MediaPipelineFactory."""
        from sidequest.media.pipeline_factory import MediaPipelineFactory

        # Verify the factory is importable from the expected location
        assert MediaPipelineFactory is not None

        # After implementation, Orchestrator.bind_genre() should construct
        # a MediaPipelineFactory and call init_audio() / init_voice()
        import inspect

        from sidequest.orchestrator import Orchestrator

        source = inspect.getsource(Orchestrator.bind_genre)
        assert "MediaPipelineFactory" in source or "pipeline_factory" in source

    def test_orchestrator_exposes_pipeline_attrs(self):
        """Orchestrator attributes (audio_mixer, voice_router, etc.) must still work.

        After extraction, these should delegate to the factory's accessors.
        """
        import inspect

        from sidequest.orchestrator import Orchestrator

        # Orchestrator should have backward-compat attributes
        source = inspect.getsource(Orchestrator)
        # The factory should be stored on the orchestrator
        assert "media_pipeline_factory" in source or "pipeline_factory" in source or "_media_factory" in source
