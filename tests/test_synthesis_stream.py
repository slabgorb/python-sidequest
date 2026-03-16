"""Tests for async synthesis stream — concurrent streaming TTS with cancellation.

Story 6-5: Streaming synthesis — sentence-level text and audio streaming
RED phase — these tests define the streaming synthesis layer.

Acceptance criteria covered:
  AC2: Async Synthesis Stream — accept VoiceRouter output, concurrent synthesis,
       async iterator of (text, audio, preset) tuples, cancellation support.
  AC3: SynthesisEngine Integration — compose with segmenter, AudioMixer compatibility,
       no full-narration buffering.
"""

import asyncio

import pytest

from sidequest.voice.protocol import AudioSegment, VoicePreset


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_preset(name: str = "narrator") -> VoicePreset:
    return VoicePreset(name=name)


def _make_audio(length: int = 100) -> AudioSegment:
    return AudioSegment(
        data=b"\x00" * length,
        sample_rate=22050,
        channels=1,
    )


# ---------------------------------------------------------------------------
# AC2: SynthesisStream — import and basic interface
# ---------------------------------------------------------------------------


class TestSynthesisStreamImport:
    """AC2: SynthesisStream can be imported and instantiated."""

    def test_import(self):
        from sidequest.voice.stream import SynthesisStream  # noqa: F401

    def test_instantiate_with_engine(self):
        from sidequest.voice.stream import SynthesisStream

        # SynthesisStream requires a SynthesisEngine
        from sidequest.voice.piper import PiperEngine

        engine = PiperEngine()
        stream = SynthesisStream(engine=engine)
        assert stream is not None


# ---------------------------------------------------------------------------
# AC2: Accept VoiceRouter output
# ---------------------------------------------------------------------------


class TestStreamAcceptsVoiceRouterOutput:
    """AC2: SynthesisStream accepts VoiceRouter output — list of (text, VoicePreset) pairs."""

    @pytest.mark.asyncio
    async def test_synthesize_accepts_routed_pairs(self):
        """synthesize() accepts list of (text, VoicePreset) tuples from VoiceRouter."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        pairs = [
            ("The forest was dark.", _make_preset("narrator")),
            ("Watch out!", _make_preset("aldric")),
        ]

        results = []
        async for item in stream.synthesize(pairs):
            results.append(item)

        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_empty_input_yields_nothing(self):
        """Empty pair list yields no results."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        results = []
        async for item in stream.synthesize([]):
            results.append(item)

        assert results == []


# ---------------------------------------------------------------------------
# AC2: Async iterator of (text, audio, preset) tuples
# ---------------------------------------------------------------------------


class TestStreamYieldsTuples:
    """AC2: Stream returns async iterator of (sentence_text, AudioSegment, VoicePreset) tuples."""

    @pytest.mark.asyncio
    async def test_yields_three_element_tuples(self):
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        pairs = [("Hello.", _make_preset())]

        async for item in stream.synthesize(pairs):
            assert isinstance(item, tuple)
            assert len(item) == 3

    @pytest.mark.asyncio
    async def test_tuple_contains_text_audio_preset(self):
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        pairs = [("Hello.", _make_preset("narrator"))]

        async for text, audio, preset in stream.synthesize(pairs):
            assert isinstance(text, str)
            assert isinstance(audio, AudioSegment)
            assert isinstance(preset, VoicePreset)

    @pytest.mark.asyncio
    async def test_text_matches_input(self):
        """The text in each result matches the input sentence."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        pairs = [
            ("The forest was dark.", _make_preset()),
            ("Rain began to fall.", _make_preset()),
        ]

        texts = []
        async for text, audio, preset in stream.synthesize(pairs):
            texts.append(text)

        assert "The forest was dark." in texts
        assert "Rain began to fall." in texts

    @pytest.mark.asyncio
    async def test_preset_matches_input(self):
        """The preset in each result matches the input preset."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        narrator = _make_preset("narrator")
        aldric = _make_preset("aldric")
        pairs = [("Line one.", narrator), ("Line two.", aldric)]

        preset_names = set()
        async for text, audio, preset in stream.synthesize(pairs):
            preset_names.add(preset.name)

        assert "narrator" in preset_names
        assert "aldric" in preset_names


# ---------------------------------------------------------------------------
# AC2: Concurrent synthesis
# ---------------------------------------------------------------------------


class TestConcurrentSynthesis:
    """AC2: Launch synthesis tasks concurrently for each sentence."""

    @pytest.mark.asyncio
    async def test_concurrent_execution(self):
        """Multiple sentences should be synthesized concurrently, not sequentially."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        # FakeEngine with 0.1s delay — 3 sentences sequentially = 0.3s,
        # concurrently should be closer to 0.1s
        engine = FakeEngine(delay=0.1)
        stream = SynthesisStream(engine=engine)

        pairs = [
            ("Sentence one.", _make_preset()),
            ("Sentence two.", _make_preset()),
            ("Sentence three.", _make_preset()),
        ]

        results = []
        start = asyncio.get_event_loop().time()
        async for item in stream.synthesize(pairs):
            results.append(item)
        elapsed = asyncio.get_event_loop().time() - start

        assert len(results) == 3
        # Concurrent: should complete in well under sequential time
        assert elapsed < 0.25, f"Expected concurrent execution, took {elapsed:.2f}s"

    @pytest.mark.asyncio
    async def test_results_preserve_order(self):
        """Even with concurrent execution, results should be yielded in input order."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        pairs = [
            ("First.", _make_preset()),
            ("Second.", _make_preset()),
            ("Third.", _make_preset()),
        ]

        texts = []
        async for text, audio, preset in stream.synthesize(pairs):
            texts.append(text)

        assert texts == ["First.", "Second.", "Third."]


# ---------------------------------------------------------------------------
# AC2: Cancellation support
# ---------------------------------------------------------------------------


class TestCancellationSupport:
    """AC2: Support cancellation when player input interrupts narration."""

    @pytest.mark.asyncio
    async def test_cancel_stops_iteration(self):
        """Calling cancel() stops yielding further results."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine(delay=0.05)
        stream = SynthesisStream(engine=engine)

        pairs = [
            ("Sentence one.", _make_preset()),
            ("Sentence two.", _make_preset()),
            ("Sentence three.", _make_preset()),
            ("Sentence four.", _make_preset()),
            ("Sentence five.", _make_preset()),
        ]

        results = []
        async for text, audio, preset in stream.synthesize(pairs):
            results.append(text)
            if len(results) >= 2:
                stream.cancel()

        # Should have stopped after 2 (or at most a few more due to concurrency)
        assert len(results) < 5

    @pytest.mark.asyncio
    async def test_cancel_is_idempotent(self):
        """Calling cancel() multiple times does not raise."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)
        stream.cancel()
        stream.cancel()  # Should not raise

    @pytest.mark.asyncio
    async def test_cancelled_stream_cleans_up_tasks(self):
        """After cancellation, pending synthesis tasks should be cancelled."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine(delay=0.1)
        stream = SynthesisStream(engine=engine)

        pairs = [("S{}.".format(i), _make_preset()) for i in range(10)]

        async for text, audio, preset in stream.synthesize(pairs):
            stream.cancel()
            break

        # Engine should not have synthesized all 10
        assert engine.call_count < 10


# ---------------------------------------------------------------------------
# AC3: SynthesisEngine integration — compose with segmenter
# ---------------------------------------------------------------------------


class TestSynthesisEngineIntegration:
    """AC3: Compose SynthesisEngine with sentence segmenter."""

    @pytest.mark.asyncio
    async def test_synthesize_text_uses_segmenter(self):
        """synthesize_text() segments the input and synthesizes each sentence."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        # Multi-sentence text — should segment then synthesize each sentence
        text = "The forest was dark. Rain began to fall. Lightning struck."
        preset = _make_preset()

        results = []
        async for item in stream.synthesize_text(text, preset):
            results.append(item)

        assert len(results) == 3

    @pytest.mark.asyncio
    async def test_synthesize_text_returns_same_tuple_format(self):
        """synthesize_text() yields the same (text, audio, preset) tuples."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        async for text, audio, preset in stream.synthesize_text(
            "Hello world.", _make_preset()
        ):
            assert isinstance(text, str)
            assert isinstance(audio, AudioSegment)
            assert isinstance(preset, VoicePreset)


# ---------------------------------------------------------------------------
# AC3: AudioMixer queue compatibility
# ---------------------------------------------------------------------------


class TestAudioMixerCompatibility:
    """AC3: Output is compatible with AudioMixer playback queue."""

    @pytest.mark.asyncio
    async def test_audio_segments_have_required_fields(self):
        """Each AudioSegment has data, sample_rate, channels, format."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        async for text, audio, preset in stream.synthesize(
            [("Hello.", _make_preset())]
        ):
            assert audio.data is not None
            assert audio.sample_rate > 0
            assert audio.channels >= 1
            assert audio.format == "pcm_s16le"

    @pytest.mark.asyncio
    async def test_audio_segments_have_positive_duration(self):
        """Synthesized audio should have a non-zero duration."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        async for text, audio, preset in stream.synthesize(
            [("Hello.", _make_preset())]
        ):
            assert audio.duration_ms > 0


# ---------------------------------------------------------------------------
# AC3: No full-narration buffering
# ---------------------------------------------------------------------------


class TestIncrementalEmission:
    """AC3: Synthesize and emit incrementally — no buffering entire narration."""

    @pytest.mark.asyncio
    async def test_first_result_before_all_complete(self):
        """First result should be yielded before all synthesis tasks complete."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        # Slow engine — if buffering, we'd wait for all 5 sentences
        engine = FakeEngine(delay=0.1)
        stream = SynthesisStream(engine=engine)

        pairs = [("S{}.".format(i), _make_preset()) for i in range(5)]

        start = asyncio.get_event_loop().time()
        async for text, audio, preset in stream.synthesize(pairs):
            first_yield = asyncio.get_event_loop().time() - start
            break

        # First result should arrive well before all 5 would complete sequentially (0.5s)
        assert first_yield < 0.3, (
            f"First result took {first_yield:.2f}s — possible full buffering"
        )

    @pytest.mark.asyncio
    async def test_stream_is_async_iterator(self):
        """synthesize() returns an async iterator, not a list."""
        from sidequest.voice.stream import SynthesisStream

        from tests.helpers.fake_engine import FakeEngine

        engine = FakeEngine()
        stream = SynthesisStream(engine=engine)

        result = stream.synthesize([("Hello.", _make_preset())])
        assert hasattr(result, "__aiter__")
        assert hasattr(result, "__anext__")
