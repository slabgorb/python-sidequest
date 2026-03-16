"""Tests for character voice routing — narrative parsing, preset registry, voice router.

Story 6-3: Character voice routing — narrative segment parsing and voice presets
RED phase — these tests define the voice routing layer.

Acceptance criteria covered:
  AC1: Narrative Segment Parser (narrator vs character speech, dialogue tags, mixed passages)
  AC2: Voice Preset Registry (default narrator, character mapping, fallback for unknowns)
  AC3: Voice Router (text → (text, VoicePreset) pairs, SynthesisEngine integration, genre config)
"""

import pytest


# ---------------------------------------------------------------------------
# AC1: Narrative Segment Parser
# ---------------------------------------------------------------------------


class TestNarrativeSegment:
    """AC1: NarrativeSegment data model."""

    def test_import(self):
        from sidequest.voice.parser import NarrativeSegment  # noqa: F401

    def test_narrator_segment(self):
        from sidequest.voice.parser import NarrativeSegment

        seg = NarrativeSegment(text="The wind howled.", speaker=None)
        assert seg.text == "The wind howled."
        assert seg.speaker is None
        assert seg.is_narration is True

    def test_character_segment(self):
        from sidequest.voice.parser import NarrativeSegment

        seg = NarrativeSegment(text="Stand back!", speaker="Aldric")
        assert seg.text == "Stand back!"
        assert seg.speaker == "Aldric"
        assert seg.is_narration is False


class TestNarrativeSegmentParser:
    """AC1: Parse narrative text to identify speaker segments."""

    def test_import(self):
        from sidequest.voice.parser import NarrativeSegmentParser  # noqa: F401

    def test_pure_narration(self):
        """Pure narration returns a single narrator segment."""
        from sidequest.voice.parser import NarrativeSegmentParser

        parser = NarrativeSegmentParser()
        segments = parser.parse("The forest was dark and still.")
        assert len(segments) == 1
        assert segments[0].speaker is None
        assert segments[0].text == "The forest was dark and still."

    def test_simple_dialogue(self):
        """Quoted dialogue with a tag extracts the speaker."""
        from sidequest.voice.parser import NarrativeSegmentParser

        parser = NarrativeSegmentParser()
        segments = parser.parse('"Watch your step," Aldric warned.')
        assert any(s.speaker == "Aldric" for s in segments)
        assert any("Watch your step" in s.text for s in segments)

    def test_dialogue_tag_before_quote(self):
        """Handle dialogue tag before the quote: Aldric said, '...'"""
        from sidequest.voice.parser import NarrativeSegmentParser

        parser = NarrativeSegmentParser()
        segments = parser.parse('Aldric said, "Follow me."')
        assert any(s.speaker == "Aldric" for s in segments)
        assert any("Follow me" in s.text for s in segments)

    def test_mixed_narration_and_dialogue(self):
        """Mixed passage produces both narrator and character segments."""
        from sidequest.voice.parser import NarrativeSegmentParser

        text = (
            'The door creaked open. "Who goes there?" the guard demanded. '
            "Silence filled the hall."
        )
        parser = NarrativeSegmentParser()
        segments = parser.parse(text)

        speakers = [s.speaker for s in segments]
        # Should have narrator segments (None) and a character segment
        assert None in speakers
        assert any(s is not None for s in speakers)

    def test_multiple_speakers(self):
        """Handles multiple speakers in one passage."""
        from sidequest.voice.parser import NarrativeSegmentParser

        text = (
            '"I will go first," said Aldric. '
            '"No, let me," Brynn insisted.'
        )
        parser = NarrativeSegmentParser()
        segments = parser.parse(text)

        character_names = {s.speaker for s in segments if s.speaker}
        assert "Aldric" in character_names
        assert "Brynn" in character_names

    def test_empty_text(self):
        """Empty text returns empty list."""
        from sidequest.voice.parser import NarrativeSegmentParser

        parser = NarrativeSegmentParser()
        assert parser.parse("") == []

    def test_preserves_text_content(self):
        """All original text is captured across segments (no loss)."""
        from sidequest.voice.parser import NarrativeSegmentParser

        text = 'The sun rose. "Good morning," said Elara.'
        parser = NarrativeSegmentParser()
        segments = parser.parse(text)

        combined = " ".join(s.text for s in segments)
        # Key content words should appear
        assert "sun rose" in combined or "The sun rose" in combined
        assert "Good morning" in combined

    def test_unattributed_dialogue_is_narrator(self):
        """Dialogue without a clear speaker tag falls back to narrator."""
        from sidequest.voice.parser import NarrativeSegmentParser

        parser = NarrativeSegmentParser()
        segments = parser.parse('"Hello there."')
        # With no dialogue tag, speaker should be None (narrator)
        assert len(segments) >= 1
        assert segments[0].speaker is None


# ---------------------------------------------------------------------------
# AC2: Voice Preset Registry
# ---------------------------------------------------------------------------


class TestVoicePresetRegistry:
    """AC2: Map characters to voice presets with defaults and fallback."""

    def test_import(self):
        from sidequest.voice.registry import VoicePresetRegistry  # noqa: F401

    def test_default_narrator_preset(self):
        """Registry provides a default narrator voice preset."""
        from sidequest.voice.registry import VoicePresetRegistry

        registry = VoicePresetRegistry()
        narrator = registry.get_narrator_preset()
        assert narrator.name == "narrator"

    def test_register_character_preset(self):
        """Can register a voice preset for a character."""
        from sidequest.voice.protocol import VoicePreset
        from sidequest.voice.registry import VoicePresetRegistry

        registry = VoicePresetRegistry()
        preset = VoicePreset(name="aldric_voice", pitch=0.8, rate=0.9)
        registry.register("Aldric", preset)
        result = registry.get("Aldric")
        assert result.name == "aldric_voice"
        assert result.pitch == 0.8

    def test_get_unknown_character_returns_fallback(self):
        """Unknown character gets a fallback preset, not an error."""
        from sidequest.voice.registry import VoicePresetRegistry

        registry = VoicePresetRegistry()
        fallback = registry.get("UnknownNPC")
        assert fallback is not None
        assert fallback.name is not None

    def test_fallback_differs_from_narrator(self):
        """Fallback preset is distinct from the narrator preset."""
        from sidequest.voice.registry import VoicePresetRegistry

        registry = VoicePresetRegistry()
        narrator = registry.get_narrator_preset()
        fallback = registry.get("SomeRandomNPC")
        # They should be different presets (different names at minimum)
        assert fallback.name != narrator.name or fallback.pitch != narrator.pitch

    def test_custom_narrator_preset(self):
        """Can override the default narrator preset."""
        from sidequest.voice.protocol import VoicePreset
        from sidequest.voice.registry import VoicePresetRegistry

        custom = VoicePreset(name="deep_narrator", pitch=0.7, rate=0.85)
        registry = VoicePresetRegistry(narrator_preset=custom)
        assert registry.get_narrator_preset().name == "deep_narrator"

    def test_custom_fallback_preset(self):
        """Can override the fallback preset for unknown characters."""
        from sidequest.voice.protocol import VoicePreset
        from sidequest.voice.registry import VoicePresetRegistry

        custom_fallback = VoicePreset(name="generic_npc", pitch=1.0)
        registry = VoicePresetRegistry(fallback_preset=custom_fallback)
        result = registry.get("NobodySpecial")
        assert result.name == "generic_npc"

    def test_list_registered_characters(self):
        """Can list all characters with registered presets."""
        from sidequest.voice.protocol import VoicePreset
        from sidequest.voice.registry import VoicePresetRegistry

        registry = VoicePresetRegistry()
        registry.register("Aldric", VoicePreset(name="v1"))
        registry.register("Brynn", VoicePreset(name="v2"))
        characters = registry.list_characters()
        assert "Aldric" in characters
        assert "Brynn" in characters

    def test_case_insensitive_lookup(self):
        """Character name lookup should be case-insensitive."""
        from sidequest.voice.protocol import VoicePreset
        from sidequest.voice.registry import VoicePresetRegistry

        registry = VoicePresetRegistry()
        registry.register("Aldric", VoicePreset(name="aldric_voice"))
        assert registry.get("aldric").name == "aldric_voice"
        assert registry.get("ALDRIC").name == "aldric_voice"


# ---------------------------------------------------------------------------
# AC3: Voice Router
# ---------------------------------------------------------------------------


class TestVoiceRouter:
    """AC3: Route narrative text to (text, VoicePreset) pairs."""

    def test_import(self):
        from sidequest.voice.router import VoiceRouter  # noqa: F401

    def test_route_pure_narration(self):
        """Pure narration routes to narrator preset."""
        from sidequest.voice.router import VoiceRouter

        router = VoiceRouter()
        pairs = router.route("The forest was quiet.")
        assert len(pairs) == 1
        text, preset = pairs[0]
        assert text == "The forest was quiet."
        assert preset.name == "narrator"

    def test_route_character_dialogue(self):
        """Character dialogue routes to the character's preset."""
        from sidequest.voice.protocol import VoicePreset
        from sidequest.voice.router import VoiceRouter

        router = VoiceRouter()
        router.registry.register(
            "Aldric", VoicePreset(name="aldric_voice", pitch=0.8)
        )
        pairs = router.route('"Stand back!" Aldric shouted.')
        # Should have at least one pair with Aldric's preset
        aldric_pairs = [(t, p) for t, p in pairs if p.name == "aldric_voice"]
        assert len(aldric_pairs) >= 1
        assert "Stand back" in aldric_pairs[0][0]

    def test_route_mixed_passage(self):
        """Mixed passage produces narrator and character pairs."""
        from sidequest.voice.protocol import VoicePreset
        from sidequest.voice.router import VoiceRouter

        router = VoiceRouter()
        router.registry.register(
            "Guard", VoicePreset(name="guard_voice", pitch=0.9)
        )
        text = 'The door opened. "Halt!" the Guard commanded. Rain fell.'
        pairs = router.route(text)

        presets_used = {p.name for _, p in pairs}
        assert "narrator" in presets_used
        assert "guard_voice" in presets_used

    def test_route_unknown_character_uses_fallback(self):
        """Unknown character gets fallback preset, not an error."""
        from sidequest.voice.router import VoiceRouter

        router = VoiceRouter()
        pairs = router.route('"Hello," said Mysterious Stranger.')
        # Should still produce pairs without error
        assert len(pairs) >= 1

    def test_route_empty_text(self):
        """Empty text returns empty list."""
        from sidequest.voice.router import VoiceRouter

        router = VoiceRouter()
        assert router.route("") == []

    def test_router_has_parser_and_registry(self):
        """VoiceRouter composes a parser and registry."""
        from sidequest.voice.parser import NarrativeSegmentParser
        from sidequest.voice.registry import VoicePresetRegistry
        from sidequest.voice.router import VoiceRouter

        router = VoiceRouter()
        assert isinstance(router.parser, NarrativeSegmentParser)
        assert isinstance(router.registry, VoicePresetRegistry)

    def test_router_accepts_custom_registry(self):
        """VoiceRouter can be initialized with a custom registry."""
        from sidequest.voice.protocol import VoicePreset
        from sidequest.voice.registry import VoicePresetRegistry
        from sidequest.voice.router import VoiceRouter

        custom_narrator = VoicePreset(name="epic_narrator", pitch=0.6)
        registry = VoicePresetRegistry(narrator_preset=custom_narrator)
        router = VoiceRouter(registry=registry)
        pairs = router.route("A tale begins.")
        assert pairs[0][1].name == "epic_narrator"

    def test_route_returns_voice_preset_type(self):
        """Each pair contains (str, VoicePreset)."""
        from sidequest.voice.protocol import VoicePreset
        from sidequest.voice.router import VoiceRouter

        router = VoiceRouter()
        pairs = router.route("The wind blew.")
        for text, preset in pairs:
            assert isinstance(text, str)
            assert isinstance(preset, VoicePreset)


# ---------------------------------------------------------------------------
# AC3: Genre pack voice configuration
# ---------------------------------------------------------------------------


class TestGenreVoiceConfig:
    """AC3: Voice configuration from genre packs."""

    def test_registry_from_genre_config(self):
        """Can build a VoicePresetRegistry from genre pack voice config."""
        from sidequest.voice.registry import VoicePresetRegistry

        config = {
            "narrator": {"pitch": 0.9, "rate": 0.85, "model": "en_US-lessac-medium"},
            "characters": {
                "Aldric": {"pitch": 0.8, "rate": 0.9},
                "Brynn": {"pitch": 1.2, "rate": 1.0, "effects": ["reverb"]},
            },
        }
        registry = VoicePresetRegistry.from_genre_config(config)
        assert registry.get_narrator_preset().pitch == 0.9
        assert registry.get("Aldric").pitch == 0.8
        assert registry.get("Brynn").effects == ["reverb"]

    def test_genre_config_missing_narrator_uses_default(self):
        """Genre config without narrator entry still has a default."""
        from sidequest.voice.registry import VoicePresetRegistry

        config = {
            "characters": {
                "Aldric": {"pitch": 0.8},
            },
        }
        registry = VoicePresetRegistry.from_genre_config(config)
        narrator = registry.get_narrator_preset()
        assert narrator.name == "narrator"

    def test_genre_config_empty_dict(self):
        """Empty genre config produces a valid registry with defaults."""
        from sidequest.voice.registry import VoicePresetRegistry

        registry = VoicePresetRegistry.from_genre_config({})
        assert registry.get_narrator_preset() is not None
