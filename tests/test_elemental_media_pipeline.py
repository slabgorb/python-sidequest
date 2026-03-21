"""Tests for story 32-13: Fix elemental_harmony media pipeline bugs.

RED phase — these tests cover 6 bugs found during interactive Discord debug:

1. Audio pipeline: elemental_harmony audio.yaml loads with non-empty mood_tracks
2. Dialogue filter: SubjectExtractor/SceneInterpreter reject quoted speech as subjects
3. HP default: Default character (no creation flow) has non-zero HP
4. Render delivery logging: Image delivery callback logs when posting to Discord
5. mutant_wasteland field: VisualStyle reads positive_suffix correctly
6. CLIP truncation: Prompt budget system keeps prompts under 77 tokens
"""

from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import yaml

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import AudioConfig, VisualStyle
from sidequest.media.prompt_composer import (
    ComposedPrompt,
    PromptComposer,
    _estimate_tokens,
    _CLIP_TOKEN_LIMIT,
)
from sidequest.renderer.models import RenderResult, RenderTier, StageCue
from sidequest.scene_interpreter import SceneInterpreter


# ---------------------------------------------------------------------------
# Bug 1: Audio pipeline — elemental_harmony audio.yaml has mood_tracks
# ---------------------------------------------------------------------------


class TestElementalHarmonyAudio:
    """elemental_harmony audio.yaml must load with non-empty mood_tracks."""

    def test_audio_yaml_exists(self):
        path = Path("genre_packs/elemental_harmony/audio.yaml")
        assert path.exists(), f"Expected {path} to exist"

    def test_audio_yaml_has_mood_tracks(self):
        path = Path("genre_packs/elemental_harmony/audio.yaml")
        raw = yaml.safe_load(path.read_text())
        assert raw is not None, "audio.yaml should not be empty"
        assert "mood_tracks" in raw, "audio.yaml must have mood_tracks key"
        assert len(raw["mood_tracks"]) > 0, "mood_tracks must not be empty"

    def test_audio_yaml_parses_to_config(self):
        path = Path("genre_packs/elemental_harmony/audio.yaml")
        raw = yaml.safe_load(path.read_text())
        config = AudioConfig.model_validate(raw)
        assert isinstance(config, AudioConfig)
        assert len(config.mood_tracks) > 0

    def test_elemental_harmony_has_combat_mood(self):
        path = Path("genre_packs/elemental_harmony/audio.yaml")
        raw = yaml.safe_load(path.read_text())
        config = AudioConfig.model_validate(raw)
        assert "combat" in config.mood_tracks, "Must have combat mood tracks"
        assert len(config.mood_tracks["combat"]) > 0

    def test_elemental_harmony_has_exploration_mood(self):
        path = Path("genre_packs/elemental_harmony/audio.yaml")
        raw = yaml.safe_load(path.read_text())
        config = AudioConfig.model_validate(raw)
        assert "exploration" in config.mood_tracks, "Must have exploration mood tracks"
        assert len(config.mood_tracks["exploration"]) > 0

    def test_full_pack_loads_with_audio(self):
        """Full elemental_harmony genre pack loads with audio config."""
        loader = GenrePackLoader()
        pack = loader.load("elemental_harmony")
        assert isinstance(pack.audio, AudioConfig)
        assert len(pack.audio.mood_tracks) > 0, (
            "elemental_harmony pack must have non-empty mood_tracks"
        )


# ---------------------------------------------------------------------------
# Bug 2: Dialogue filter — SubjectExtractor rejects dialogue as subjects
# ---------------------------------------------------------------------------


class TestDialogueSubjectRejection:
    """SceneInterpreter must reject subjects that look like quoted speech.

    The LLM extractor returns subjects, and SceneInterpreter must filter out
    any that are dialogue (quoted speech, speech verbs) rather than visual
    descriptions. Tests use a mock extractor to simulate LLM output.
    """

    def _make_state(self) -> GameState:
        return GameState(
            characters=[Character(name="Kira", hp=10, max_hp=10)],
            location="Village square",
            time_of_day="noon",
        )

    def _make_interpreter_with_mock_result(self, llm_result: dict) -> SceneInterpreter:
        """Create a SceneInterpreter with a mock extractor returning llm_result."""
        mock_extractor = MagicMock()
        mock_extractor.extract = AsyncMock(return_value=llm_result)
        si = SceneInterpreter(extractor=mock_extractor)
        return si

    def test_rejects_subject_starting_with_quote(self):
        """Subject starting with a double quote is dialogue — reject it."""
        llm_result = {
            "subject": '"Left three days ago," the merchant murmured',
            "tags": ["character"],
            "tier": "scene_illustration",
            "mood": "atmospheric",
        }
        si = self._make_interpreter_with_mock_result(llm_result)
        state = self._make_state()
        cues = si.interpret("The merchant spoke softly about the road.", state)
        # Should produce NO cues from dialogue subject, or fall through to regex rules
        for cue in cues:
            assert not cue.subject.startswith('"'), (
                f"Subject should not start with quote: {cue.subject!r}"
            )

    def test_rejects_subject_with_said_in_middle(self):
        """Subject with 'said' in the middle should be rejected as dialogue."""
        llm_result = {
            "subject": "the old woman said the temple was cursed",
            "tags": ["character"],
            "tier": "scene_illustration",
            "mood": "atmospheric",
        }
        si = self._make_interpreter_with_mock_result(llm_result)
        state = self._make_state()
        cues = si.interpret("The old woman warned them about the temple.", state)
        # The dialogue filter should catch 'said' even mid-string
        for cue in cues:
            assert "said" not in cue.subject.lower(), (
                f"Subject should not contain 'said': {cue.subject!r}"
            )

    def test_rejects_subject_with_replied(self):
        """Subject containing 'replied' should also be rejected as dialogue."""
        llm_result = {
            "subject": "the guard replied with a stern warning about the pass",
            "tags": ["character"],
            "tier": "scene_illustration",
            "mood": "tense",
        }
        si = self._make_interpreter_with_mock_result(llm_result)
        state = self._make_state()
        cues = si.interpret("The guard gave a stern warning.", state)
        for cue in cues:
            assert "replied" not in cue.subject.lower(), (
                f"Subject should not contain 'replied': {cue.subject!r}"
            )

    def test_rejects_subject_with_shouted(self):
        """Subject containing 'shouted' should be rejected as dialogue."""
        llm_result = {
            "subject": "the captain shouted orders across the deck",
            "tags": ["character"],
            "tier": "scene_illustration",
            "mood": "dramatic",
        }
        si = self._make_interpreter_with_mock_result(llm_result)
        state = self._make_state()
        cues = si.interpret("The captain bellowed from the deck.", state)
        for cue in cues:
            assert "shouted" not in cue.subject.lower(), (
                f"Subject should not contain 'shouted': {cue.subject!r}"
            )

    def test_accepts_visual_description_subject(self):
        """A proper visual description should NOT be rejected."""
        llm_result = {
            "subject": "old stone tower in a misty forest clearing",
            "tags": ["location", "atmosphere"],
            "tier": "landscape",
            "mood": "atmospheric",
        }
        si = self._make_interpreter_with_mock_result(llm_result)
        state = self._make_state()
        cues = si.interpret("Before them stood an old stone tower in a misty forest clearing.", state)
        # This is a valid visual subject — it should produce a cue
        assert any(
            cue.subject == "old stone tower in a misty forest clearing"
            for cue in cues
        ), f"Visual description should be accepted as subject. Cues: {[c.subject for c in cues]}"

    def test_scene_interpreter_filters_dialogue_subjects(self):
        """SceneInterpreter.interpret() should produce no cues from pure dialogue."""
        si = SceneInterpreter()
        state = self._make_state()
        narrative = (
            '"Left three days ago," the merchant said. '
            '"Took the mountain road," replied the innkeeper.'
        )
        cues = si.interpret(narrative, state)
        for cue in cues:
            assert not re.search(
                r'\b(?:said|replied|whispered|shouted|asked|muttered)\b',
                cue.subject,
                re.IGNORECASE,
            ), f"Cue subject should not contain dialogue verbs: {cue.subject!r}"


# ---------------------------------------------------------------------------
# Bug 3: HP default — default character must have non-zero HP
# ---------------------------------------------------------------------------


class TestDefaultCharacterHP:
    """A character created without explicit HP should have sensible defaults."""

    def test_default_hp_nonzero(self):
        """Character with no HP specified should default to > 0."""
        char = Character(name="Unnamed Adventurer")
        assert char.hp > 0, (
            f"Default HP should be > 0, got {char.hp}"
        )

    def test_default_max_hp_nonzero(self):
        """Character with no max_hp specified should default to > 0."""
        char = Character(name="Unnamed Adventurer")
        assert char.max_hp > 0, (
            f"Default max_hp should be > 0, got {char.max_hp}"
        )

    def test_default_hp_equals_max_hp(self):
        """Default character should start at full health."""
        char = Character(name="Unnamed Adventurer")
        assert char.hp == char.max_hp, (
            f"HP ({char.hp}) should equal max_hp ({char.max_hp}) at creation"
        )

    def test_explicit_hp_still_works(self):
        """Explicit HP should override defaults."""
        char = Character(name="Thrain", hp=20, max_hp=20)
        assert char.hp == 20
        assert char.max_hp == 20


# ---------------------------------------------------------------------------
# Bug 4: Render delivery logging — image delivery logs on success
# ---------------------------------------------------------------------------


class TestRenderDeliveryLogging:
    """DiscordImageCallback must log when successfully posting an image."""

    @pytest.fixture
    def mock_bot(self):
        bot = MagicMock()
        bot.game_channel = AsyncMock()
        bot.game_channel.name = "game"
        bot.game_channel.send = AsyncMock()
        bot.orchestrator = MagicMock()
        bot.orchestrator.state = MagicMock()
        bot.orchestrator.state.location = "Village"
        bot.orchestrator.turn_count = 5
        return bot

    @pytest.fixture
    def render_result(self, tmp_path):
        img = tmp_path / "test_scene.png"
        img.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject="A dark forest clearing",
            location="Village",
            turn_id=5,
        )
        return RenderResult(
            image_path=img,
            width=512,
            height=512,
            generation_time_ms=1500,
            tier=RenderTier.SCENE_ILLUSTRATION,
            cue=cue,
            worker="sdxl",
        )

    def test_logs_on_successful_delivery(self, mock_bot, render_result, caplog):
        """Successful image delivery must produce an INFO log line."""
        from sidequest.discord.image_delivery import DiscordImageCallback

        callback = DiscordImageCallback(mock_bot)

        with patch("sidequest.renderer.stale.is_discardable", return_value=False):
            with patch("discord.File"):
                with caplog.at_level(logging.INFO, logger="sidequest.discord.image_delivery"):
                    asyncio.get_event_loop().run_until_complete(callback(render_result))

        delivery_logs = [
            r for r in caplog.records
            if "delivered" in r.getMessage().lower()
            or "image_delivery" in r.getMessage().lower()
        ]
        assert len(delivery_logs) > 0, (
            "Expected an INFO log confirming image delivery, got none. "
            f"All logs: {[r.getMessage() for r in caplog.records]}"
        )


# ---------------------------------------------------------------------------
# Bug 5: mutant_wasteland field — visual_style.yaml uses positive_suffix
# ---------------------------------------------------------------------------


class TestMutantWastelandVisualStyle:
    """mutant_wasteland visual_style.yaml must use positive_suffix, not style_prompt."""

    def test_visual_style_yaml_exists(self):
        path = Path("genre_packs/mutant_wasteland/visual_style.yaml")
        assert path.exists()

    def test_uses_positive_suffix_not_style_prompt(self):
        """visual_style.yaml must use 'positive_suffix', not 'style_prompt'."""
        path = Path("genre_packs/mutant_wasteland/visual_style.yaml")
        raw = yaml.safe_load(path.read_text())
        assert "positive_suffix" in raw, (
            f"Expected 'positive_suffix' in visual_style.yaml, got keys: {list(raw.keys())}"
        )
        assert "style_prompt" not in raw, (
            "visual_style.yaml should NOT use 'style_prompt' — use 'positive_suffix' instead"
        )

    def test_parses_to_visual_style_with_suffix(self):
        """visual_style.yaml must parse to VisualStyle with non-empty positive_suffix."""
        path = Path("genre_packs/mutant_wasteland/visual_style.yaml")
        raw = yaml.safe_load(path.read_text())
        style = VisualStyle.model_validate(raw)
        assert style.positive_suffix != "", (
            "positive_suffix must not be empty after parsing"
        )

    def test_full_pack_loads_with_visual_style(self):
        """Full mutant_wasteland genre pack loads with correct visual style."""
        loader = GenrePackLoader()
        pack = loader.load("mutant_wasteland")
        assert pack.visual_style.positive_suffix != "", (
            "mutant_wasteland pack must have non-empty positive_suffix"
        )


# ---------------------------------------------------------------------------
# Bug 6: CLIP truncation — prompt budget keeps prompts under 77 tokens
# ---------------------------------------------------------------------------


class TestCLIPPromptBudget:
    """PromptComposer must keep positive prompts under 77 CLIP tokens."""

    def test_short_prompt_stays_under_limit(self):
        """A simple compose should stay under 77 tokens."""
        composer = PromptComposer()
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="old man with a staff",
            mood="mystical",
        )
        style = VisualStyle(positive_suffix="fantasy art, oil painting")
        result = composer.compose(cue, style)
        tokens = _estimate_tokens(result.positive_prompt)
        assert tokens <= _CLIP_TOKEN_LIMIT, (
            f"Prompt is {tokens} tokens, exceeds CLIP limit of {_CLIP_TOKEN_LIMIT}: "
            f"{result.positive_prompt!r}"
        )

    def test_long_subject_gets_trimmed(self):
        """A very long subject should be trimmed to fit within CLIP budget."""
        composer = PromptComposer()
        long_subject = " ".join(["warrior"] * 80)  # ~80 words = ~104 tokens
        cue = StageCue(
            tier=RenderTier.SCENE_ILLUSTRATION,
            subject=long_subject,
            mood="dramatic",
            location="Ancient ruins",
        )
        style = VisualStyle(
            positive_suffix="fantasy digital painting, detailed, dramatic lighting"
        )
        result = composer.compose(cue, style)
        tokens = _estimate_tokens(result.positive_prompt)
        assert tokens <= _CLIP_TOKEN_LIMIT, (
            f"Prompt is {tokens} tokens, exceeds CLIP limit of {_CLIP_TOKEN_LIMIT}"
        )

    def test_long_style_suffix_still_under_limit(self):
        """Even with a very long positive_suffix, total should stay under 77 tokens."""
        composer = PromptComposer()
        # Style suffix alone that's ~50 words = ~65 tokens
        long_suffix = (
            "highly detailed fantasy oil painting, dramatic chiaroscuro lighting, "
            "rich earth tones, medieval aesthetic, intricate armor detailing, "
            "atmospheric volumetric fog, cinematic composition, golden hour, "
            "masterwork quality, museum piece, renaissance influence, "
            "deep shadows, warm highlights, textured canvas"
        )
        cue = StageCue(
            tier=RenderTier.PORTRAIT,
            subject="a grizzled dwarf warrior holding a battle axe",
            mood="dramatic",
            location="Dark cavern",
        )
        style = VisualStyle(positive_suffix=long_suffix)
        result = composer.compose(cue, style)
        tokens = _estimate_tokens(result.positive_prompt)
        assert tokens <= _CLIP_TOKEN_LIMIT, (
            f"Prompt is {tokens} tokens, exceeds CLIP limit of {_CLIP_TOKEN_LIMIT}. "
            f"Style suffix alone is ~{_estimate_tokens(long_suffix)} tokens — "
            f"the budget system must truncate the suffix itself when it exceeds the limit. "
            f"Full prompt: {result.positive_prompt!r}"
        )

    def test_tactical_sketch_with_long_prefix_under_limit(self):
        """TACTICAL_SKETCH has a long tier prefix — total must still fit."""
        composer = PromptComposer()
        cue = StageCue(
            tier=RenderTier.TACTICAL_SKETCH,
            subject="Kira attacks the goblin chieftain in the throne room",
            mood="tense",
            location="Goblin throne room",
            characters=["Kira", "Goblin Chieftain"],
            tags=["combat"],
        )
        style = VisualStyle(
            positive_suffix="dark fantasy ink wash, parchment texture, hand-drawn map style"
        )
        result = composer.compose(cue, style)
        tokens = _estimate_tokens(result.positive_prompt)
        assert tokens <= _CLIP_TOKEN_LIMIT, (
            f"TACTICAL_SKETCH prompt is {tokens} tokens, exceeds CLIP limit of {_CLIP_TOKEN_LIMIT}. "
            f"Full prompt: {result.positive_prompt!r}"
        )

    def test_estimate_tokens_reasonable(self):
        """Token estimator should produce reasonable counts."""
        assert _estimate_tokens("") == 0
        assert _estimate_tokens("hello world") >= 2
        # 10 words × 1.3 = 13 tokens
        ten_words = "one two three four five six seven eight nine ten"
        assert _estimate_tokens(ten_words) == 13
