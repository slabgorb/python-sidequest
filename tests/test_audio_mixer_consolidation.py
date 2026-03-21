"""Tests for story 23-11: Consolidate duplicate AudioMixer implementations.

Verifies that:
- Only one AudioMixer exists (sidequest.audio.mixer)
- The duplicate voice/mixer.py has been deleted
- The canonical mixer has all required capabilities
- No production code references the deleted module
"""

from __future__ import annotations

import ast
import importlib
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SIDEQUEST_ROOT = PROJECT_ROOT / "sidequest"


# ── 1. The duplicate voice/mixer.py must not exist ──────────────────────────


class TestDuplicateRemoved:
    """voice/mixer.py should be deleted after consolidation."""

    def test_voice_mixer_file_does_not_exist(self):
        """The file sidequest/voice/mixer.py must be removed."""
        voice_mixer = SIDEQUEST_ROOT / "voice" / "mixer.py"
        assert not voice_mixer.exists(), (
            f"Duplicate mixer still exists at {voice_mixer}. "
            "It should be deleted as part of consolidation."
        )

    def test_voice_mixer_not_importable(self):
        """sidequest.voice.mixer should not be importable."""
        with pytest.raises(ImportError):
            importlib.import_module("sidequest.voice.mixer")


# ── 2. The canonical audio mixer is importable and correct ──────────────────


class TestCanonicalMixerExists:
    """sidequest.audio.mixer.AudioMixer must be the single source of truth."""

    def test_audio_mixer_importable(self):
        """The canonical AudioMixer is importable from sidequest.audio.mixer."""
        from sidequest.audio.mixer import AudioMixer

        assert AudioMixer is not None

    def test_only_one_audio_mixer_class(self):
        """There should be exactly one AudioMixer class in the codebase.

        Scans all .py files under sidequest/ for 'class AudioMixer'.
        """
        mixer_locations = []
        for py_file in SIDEQUEST_ROOT.rglob("*.py"):
            try:
                tree = ast.parse(py_file.read_text())
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name == "AudioMixer":
                    rel = py_file.relative_to(PROJECT_ROOT)
                    mixer_locations.append(str(rel))

        assert mixer_locations == ["sidequest/audio/mixer.py"], (
            f"Expected exactly one AudioMixer class in sidequest/audio/mixer.py, "
            f"but found: {mixer_locations}"
        )


# ── 3. Canonical mixer has all required capabilities ────────────────────────


class TestCanonicalMixerCapabilities:
    """The canonical AudioMixer must have all capabilities from both mixers."""

    @pytest.fixture
    def mixer_class(self):
        from sidequest.audio.mixer import AudioMixer

        return AudioMixer

    def test_has_master_volume_property(self, mixer_class):
        """Must expose master_volume as a property."""
        assert isinstance(
            mixer_class.master_volume, property
        ), "master_volume must be a property"

    def test_has_play_method(self, mixer_class):
        assert hasattr(mixer_class, "play"), "Missing play() method"
        assert callable(getattr(mixer_class, "play"))

    def test_has_stop_method(self, mixer_class):
        assert hasattr(mixer_class, "stop"), "Missing stop() method"
        assert callable(getattr(mixer_class, "stop"))

    def test_has_stop_all_method(self, mixer_class):
        assert hasattr(mixer_class, "stop_all"), "Missing stop_all() method"
        assert callable(getattr(mixer_class, "stop_all"))

    def test_has_crossfade_method(self, mixer_class):
        assert hasattr(mixer_class, "crossfade"), "Missing crossfade() method"
        assert callable(getattr(mixer_class, "crossfade"))

    def test_has_ducking_params(self, mixer_class):
        """Constructor must accept ducking parameters."""
        import inspect

        sig = inspect.signature(mixer_class.__init__)
        params = set(sig.parameters.keys())
        for required in ("ducking_enabled", "duck_level", "duck_attack_ms", "duck_release_ms"):
            assert required in params, f"Missing constructor param: {required}"

    def test_has_mute_unmute(self, mixer_class):
        assert hasattr(mixer_class, "mute"), "Missing mute() method"
        assert hasattr(mixer_class, "unmute"), "Missing unmute() method"

    def test_has_shutdown(self, mixer_class):
        assert hasattr(mixer_class, "shutdown"), "Missing shutdown() method"

    def test_has_snapshot(self, mixer_class):
        assert hasattr(mixer_class, "snapshot"), "Missing snapshot() method"

    def test_has_notify_channel_done(self, mixer_class):
        assert hasattr(mixer_class, "notify_channel_done"), (
            "Missing notify_channel_done() method"
        )


# ── 4. No production code references the deleted module ─────────────────────


class TestNoStaleImports:
    """No production code should import from sidequest.voice.mixer."""

    def test_no_production_imports_of_voice_mixer(self):
        """Scan all production .py files for imports of sidequest.voice.mixer."""
        stale_imports = []
        for py_file in SIDEQUEST_ROOT.rglob("*.py"):
            try:
                tree = ast.parse(py_file.read_text())
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom) and node.module:
                    if "voice.mixer" in node.module or node.module == "sidequest.voice.mixer":
                        rel = py_file.relative_to(PROJECT_ROOT)
                        stale_imports.append(str(rel))
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        if "voice.mixer" in alias.name:
                            rel = py_file.relative_to(PROJECT_ROOT)
                            stale_imports.append(str(rel))

        assert stale_imports == [], (
            f"Production files still import sidequest.voice.mixer: {stale_imports}"
        )


# ── 5. Orchestrator uses the canonical mixer ────────────────────────────────


class TestOrchestratorUsesCanonical:
    """The orchestrator must import AudioMixer from sidequest.audio.mixer."""

    def test_orchestrator_imports_audio_mixer(self):
        """orchestrator.py must import from sidequest.audio.mixer."""
        orch_path = SIDEQUEST_ROOT / "orchestrator.py"
        tree = ast.parse(orch_path.read_text())

        found_canonical = False
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module == "sidequest.audio.mixer"
            ):
                for alias in node.names:
                    if alias.name == "AudioMixer":
                        found_canonical = True

        assert found_canonical, (
            "orchestrator.py must import AudioMixer from sidequest.audio.mixer"
        )
