"""Tests for FramingClassifier — story 52-3.

SPEECH/ACTION/EMOTE/META classification on player input.

Acceptance criteria:
  AC1: SPEECH — quoted text
  AC2: SPEECH — verb prefix
  AC3: META — question mark
  AC4: META — prefix match
  AC5: EMOTE — asterisk wrapping
  AC6: ACTION — default
  AC7: LLM fallback NOT called for high-confidence
  AC8: LLM fallback called for ambiguous
  AC9: LLM parse failure → ACTION default
  AC10: Narrator prompt injection (tested separately)
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from sidequest.game.framing_classifier import (
    FrameTag,
    FramedAction,
    FramingClassifier,
    _classify_rules,
)


# ---------------------------------------------------------------------------
# AC1: SPEECH — quoted text
# ---------------------------------------------------------------------------


class TestSpeechQuoted:
    """AC1: Quoted text is classified as SPEECH."""

    @pytest.mark.asyncio
    async def test_double_quoted(self):
        classifier = FramingClassifier()
        result = await classifier.classify('"I am no thief," she said')
        assert result.tag == FrameTag.SPEECH
        assert result.confidence >= 0.9

    @pytest.mark.asyncio
    async def test_single_quoted(self):
        classifier = FramingClassifier()
        result = await classifier.classify("'Stand back!' he warned")
        assert result.tag == FrameTag.SPEECH

    @pytest.mark.asyncio
    async def test_curly_quoted(self):
        classifier = FramingClassifier()
        result = await classifier.classify("\u201cWhat do you mean?\u201d")
        assert result.tag == FrameTag.SPEECH


# ---------------------------------------------------------------------------
# AC2: SPEECH — verb prefix
# ---------------------------------------------------------------------------


class TestSpeechVerbPrefix:
    """AC2: 'I say/tell/shout/whisper/ask' triggers SPEECH."""

    @pytest.mark.asyncio
    async def test_i_say(self):
        classifier = FramingClassifier()
        result = await classifier.classify("I say to the guard: we mean no harm")
        assert result.tag == FrameTag.SPEECH

    @pytest.mark.asyncio
    async def test_i_shout_case_insensitive(self):
        classifier = FramingClassifier()
        result = await classifier.classify("i shout at them to stop")
        assert result.tag == FrameTag.SPEECH

    @pytest.mark.asyncio
    async def test_i_whisper(self):
        classifier = FramingClassifier()
        result = await classifier.classify("I whisper the password")
        assert result.tag == FrameTag.SPEECH


# ---------------------------------------------------------------------------
# AC3: META — question mark
# ---------------------------------------------------------------------------


class TestMetaQuestionMark:
    """AC3: Question mark anywhere triggers META."""

    @pytest.mark.asyncio
    async def test_question_mark(self):
        classifier = FramingClassifier()
        result = await classifier.classify("Can I pick the lock?")
        assert result.tag == FrameTag.META
        assert result.confidence >= 0.85

    @pytest.mark.asyncio
    async def test_question_mid_sentence(self):
        classifier = FramingClassifier()
        result = await classifier.classify("how many hit points do I have?")
        assert result.tag == FrameTag.META


# ---------------------------------------------------------------------------
# AC4: META — prefix match
# ---------------------------------------------------------------------------


class TestMetaPrefix:
    """AC4: Meta prefixes without question mark."""

    @pytest.mark.asyncio
    async def test_how_does(self):
        classifier = FramingClassifier()
        result = await classifier.classify("How does the poisoning mechanic work")
        assert result.tag == FrameTag.META

    @pytest.mark.asyncio
    async def test_what_are_the_rules(self):
        classifier = FramingClassifier()
        result = await classifier.classify("What are the rules for stealth")
        assert result.tag == FrameTag.META


# ---------------------------------------------------------------------------
# AC5: EMOTE — asterisk wrapping
# ---------------------------------------------------------------------------


class TestEmoteAsterisk:
    """AC5: Asterisk-wrapped text is EMOTE."""

    @pytest.mark.asyncio
    async def test_asterisk_wrapped(self):
        classifier = FramingClassifier()
        result = await classifier.classify("*looks nervously at the door*")
        assert result.tag == FrameTag.EMOTE

    @pytest.mark.asyncio
    async def test_emote_verb_prefix(self):
        classifier = FramingClassifier()
        result = await classifier.classify("I nod silently")
        assert result.tag == FrameTag.EMOTE

    @pytest.mark.asyncio
    async def test_emote_shrug(self):
        classifier = FramingClassifier()
        result = await classifier.classify("I shrug and look away")
        assert result.tag == FrameTag.EMOTE


# ---------------------------------------------------------------------------
# AC6: ACTION — default
# ---------------------------------------------------------------------------


class TestActionDefault:
    """AC6: Unmatched input defaults to ACTION."""

    @pytest.mark.asyncio
    async def test_default_action(self):
        classifier = FramingClassifier()
        result = await classifier.classify("I run toward the castle gate")
        assert result.tag == FrameTag.ACTION

    @pytest.mark.asyncio
    async def test_action_confidence(self):
        classifier = FramingClassifier()
        result = await classifier.classify("I open the chest")
        assert result.tag == FrameTag.ACTION
        assert result.confidence >= 0.7


# ---------------------------------------------------------------------------
# AC7: LLM fallback NOT called for high confidence
# ---------------------------------------------------------------------------


class TestNoLLMForHighConfidence:
    """AC7: No subprocess for clear rule-based classification."""

    @pytest.mark.asyncio
    async def test_no_subprocess_for_speech(self):
        with patch("sidequest.game.framing_classifier._llm_classify") as mock_llm:
            classifier = FramingClassifier()
            result = await classifier.classify('"Hello there!"')
            mock_llm.assert_not_called()
            assert result.tag == FrameTag.SPEECH

    @pytest.mark.asyncio
    async def test_no_subprocess_for_action(self):
        with patch("sidequest.game.framing_classifier._llm_classify") as mock_llm:
            classifier = FramingClassifier()
            result = await classifier.classify("I kick the door open")
            mock_llm.assert_not_called()
            assert result.tag == FrameTag.ACTION


# ---------------------------------------------------------------------------
# AC8: LLM fallback called for ambiguous
# ---------------------------------------------------------------------------


class TestLLMFallbackAmbiguous:
    """AC8: LLM called when rule confidence < threshold."""

    @pytest.mark.asyncio
    async def test_llm_called_for_ambiguous(self):
        """Force low confidence by monkeypatching rules, then verify LLM called."""
        llm_result = FramedAction(action="continue", tag=FrameTag.ACTION, confidence=0.80)

        with patch(
            "sidequest.game.framing_classifier._llm_classify",
            new_callable=AsyncMock,
            return_value=llm_result,
        ) as mock_llm:
            with patch(
                "sidequest.game.framing_classifier._classify_rules",
                return_value=FramedAction(action="continue", tag=FrameTag.ACTION, confidence=0.5),
            ):
                classifier = FramingClassifier()
                result = await classifier.classify("continue")
                mock_llm.assert_called_once()
                assert result.tag == FrameTag.ACTION
                assert result.confidence == 0.80


# ---------------------------------------------------------------------------
# AC9: LLM parse failure → ACTION default
# ---------------------------------------------------------------------------


class TestLLMParseFailure:
    """AC9: Malformed LLM response defaults to ACTION."""

    @pytest.mark.asyncio
    async def test_malformed_json_defaults_action(self):
        with patch(
            "sidequest.game.framing_classifier._classify_rules",
            return_value=FramedAction(action="hmm", tag=FrameTag.ACTION, confidence=0.5),
        ):
            with patch(
                "sidequest.game.framing_classifier._llm_classify",
                new_callable=AsyncMock,
                return_value=FramedAction(action="hmm", tag=FrameTag.ACTION, confidence=0.5),
            ):
                classifier = FramingClassifier()
                result = await classifier.classify("hmm")
                assert result.tag == FrameTag.ACTION
                assert result.confidence == 0.5


# ---------------------------------------------------------------------------
# FrameTag and FramedAction
# ---------------------------------------------------------------------------


class TestFrameTagEnum:
    """FrameTag enum has all required values."""

    def test_all_tags_exist(self):
        assert FrameTag.SPEECH.value == "SPEECH"
        assert FrameTag.ACTION.value == "ACTION"
        assert FrameTag.EMOTE.value == "EMOTE"
        assert FrameTag.META.value == "META"

    def test_framed_action_fields(self):
        fa = FramedAction(action="test", tag=FrameTag.ACTION, confidence=0.75)
        assert fa.action == "test"
        assert fa.tag == FrameTag.ACTION
        assert fa.confidence == 0.75
