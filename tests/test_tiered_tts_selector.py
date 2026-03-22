"""Tests for tiered TTS engine selector.

Story 34-6: Tiered engine selector — drama_weight drives Piper vs Kokoro
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: TieredEngineSelector class selects engine based on drama_weight
  AC2: Low drama_weight (< 0.5) → Piper
  AC3: High drama_weight (>= 0.5) → Kokoro
  AC4: Configurable threshold
  AC5: Fallback to Piper if Kokoro unavailable
  AC6: Integrates with VoiceRouter
"""

from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import pytest

from sidequest.voice.protocol import SynthesisEngine, VoicePreset


def _make_mock_engine(name: str, *, available: bool = True) -> MagicMock:
    """Create a mock SynthesisEngine with the given name."""
    engine = MagicMock(spec=SynthesisEngine)
    type(engine).name = PropertyMock(return_value=name)
    engine.synthesize = AsyncMock()
    engine.warm_up = AsyncMock()
    engine.shutdown = AsyncMock()
    engine._available = available
    return engine


# ---------------------------------------------------------------------------
# AC1: TieredEngineSelector exists and selects engines
# ---------------------------------------------------------------------------


class TestTieredEngineSelectorImport:
    """TieredEngineSelector class exists and is importable."""

    def test_importable(self):
        """TieredEngineSelector can be imported."""
        from sidequest.voice.selector import TieredEngineSelector

        assert TieredEngineSelector is not None

    def test_accepts_two_engines(self):
        """Constructor accepts low-tier and high-tier engines."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector is not None

    def test_select_returns_synthesis_engine(self):
        """select() returns a SynthesisEngine instance."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        engine = selector.select(drama_weight=0.3)
        assert engine is not None


# ---------------------------------------------------------------------------
# AC2: Low drama_weight → Piper (fast, lower quality)
# ---------------------------------------------------------------------------


class TestLowDramaWeight:
    """Low drama_weight selects the low-tier (Piper) engine."""

    def test_zero_drama_selects_piper(self):
        """drama_weight=0.0 selects Piper."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=0.0) is piper

    def test_low_drama_selects_piper(self):
        """drama_weight=0.2 selects Piper."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=0.2) is piper

    def test_just_below_threshold_selects_piper(self):
        """drama_weight=0.49 selects Piper (default threshold 0.5)."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=0.49) is piper


# ---------------------------------------------------------------------------
# AC3: High drama_weight → Kokoro (slower, higher quality)
# ---------------------------------------------------------------------------


class TestHighDramaWeight:
    """High drama_weight selects the high-tier (Kokoro) engine."""

    def test_at_threshold_selects_kokoro(self):
        """drama_weight=0.5 (exactly at threshold) selects Kokoro."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=0.5) is kokoro

    def test_high_drama_selects_kokoro(self):
        """drama_weight=0.8 selects Kokoro."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=0.8) is kokoro

    def test_max_drama_selects_kokoro(self):
        """drama_weight=1.0 selects Kokoro."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=1.0) is kokoro


# ---------------------------------------------------------------------------
# AC2/3: None drama_weight defaults to low tier
# ---------------------------------------------------------------------------


class TestNoneDramaWeight:
    """When drama_weight is None, default to low-tier (safe/fast)."""

    def test_none_drama_selects_piper(self):
        """drama_weight=None defaults to Piper."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=None) is piper


# ---------------------------------------------------------------------------
# AC4: Configurable threshold
# ---------------------------------------------------------------------------


class TestConfigurableThreshold:
    """The drama_weight threshold is configurable."""

    def test_custom_threshold_low(self):
        """With threshold=0.3, drama_weight=0.35 selects Kokoro."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(
            low_tier=piper, high_tier=kokoro, threshold=0.3,
        )
        assert selector.select(drama_weight=0.35) is kokoro

    def test_custom_threshold_below(self):
        """With threshold=0.3, drama_weight=0.25 selects Piper."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(
            low_tier=piper, high_tier=kokoro, threshold=0.3,
        )
        assert selector.select(drama_weight=0.25) is piper

    def test_custom_threshold_high(self):
        """With threshold=0.8, drama_weight=0.6 still selects Piper."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(
            low_tier=piper, high_tier=kokoro, threshold=0.8,
        )
        assert selector.select(drama_weight=0.6) is piper

    def test_default_threshold_is_half(self):
        """Default threshold is 0.5."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.threshold == 0.5


# ---------------------------------------------------------------------------
# AC5: Fallback to Piper if Kokoro unavailable
# ---------------------------------------------------------------------------


class TestFallbackBehavior:
    """Falls back to Piper when Kokoro is unavailable."""

    def test_fallback_when_high_tier_none(self):
        """When high_tier is None, always returns low_tier."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        selector = TieredEngineSelector(low_tier=piper, high_tier=None)
        assert selector.select(drama_weight=0.9) is piper

    def test_fallback_when_high_tier_unavailable(self):
        """When high_tier reports unavailable, falls back to low_tier."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro", available=False)
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        # Even with high drama, unavailable Kokoro falls back to Piper
        assert selector.select(drama_weight=0.9) is piper

    def test_no_fallback_when_high_tier_available(self):
        """When high_tier is available, it is used for high drama."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro", available=True)
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=0.9) is kokoro


# ---------------------------------------------------------------------------
# AC6: Integration with VoiceRouter
# ---------------------------------------------------------------------------


class TestVoiceRouterIntegration:
    """TieredEngineSelector integrates with the voice pipeline."""

    def test_selector_is_synthesis_engine_compatible(self):
        """select() returns objects that satisfy the SynthesisEngine interface."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)

        engine = selector.select(drama_weight=0.7)
        # Engine must have the SynthesisEngine interface
        assert hasattr(engine, "synthesize")
        assert hasattr(engine, "name")
        assert hasattr(engine, "warm_up")
        assert hasattr(engine, "shutdown")

    @pytest.mark.asyncio
    async def test_warm_up_warms_both_engines(self):
        """warm_up() warms up both low and high tier engines."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)

        await selector.warm_up()

        piper.warm_up.assert_awaited_once()
        kokoro.warm_up.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_shutdown_shuts_down_both_engines(self):
        """shutdown() cleans up both engines."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)

        await selector.shutdown()

        piper.shutdown.assert_awaited_once()
        kokoro.shutdown.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_synthesize_delegates_to_selected_engine(self):
        """synthesize() on the selected engine actually calls that engine."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)

        engine = selector.select(drama_weight=0.8)
        preset = VoicePreset(name="narrator")
        await engine.synthesize("The dragon roars!", preset)

        kokoro.synthesize.assert_awaited_once_with("The dragon roars!", preset)
        piper.synthesize.assert_not_awaited()


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    """Boundary and edge case behavior."""

    def test_negative_drama_weight_selects_piper(self):
        """Negative drama_weight (invalid but defensive) selects Piper."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=-0.1) is piper

    def test_drama_weight_above_one_selects_kokoro(self):
        """drama_weight > 1.0 (invalid but defensive) selects Kokoro."""
        from sidequest.voice.selector import TieredEngineSelector

        piper = _make_mock_engine("piper")
        kokoro = _make_mock_engine("kokoro")
        selector = TieredEngineSelector(low_tier=piper, high_tier=kokoro)
        assert selector.select(drama_weight=1.5) is kokoro
