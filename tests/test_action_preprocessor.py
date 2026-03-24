"""Tests for the action preprocessor — Story 57-37.

Verifies that raw STT transcripts are cleaned and reframed into three
perspective-appropriate versions (you, named, intent) for display and
narrator consumption.

The preprocessor calls haiku via claude -p. Tests mock the LLM call and
verify the contract, not the LLM output quality.
"""

from __future__ import annotations

import json
import re

import pytest

# The module under test — will fail to import until implementation exists.
from sidequest.action_preprocessor import ActionPreprocessor, PreprocessedAction


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def preprocessor():
    """Create a preprocessor instance."""
    return ActionPreprocessor()


def _mock_response(you: str, named: str, intent: str) -> str:
    """Build a mock JSON response as the LLM would return."""
    return json.dumps({"you": you, "named": named, "intent": intent})


# ---------------------------------------------------------------------------
# AC-1: Output contract — three versions as JSON
# ---------------------------------------------------------------------------

class TestOutputContract:
    """Single haiku call produces three versions (you, named, intent) as JSON."""

    def test_returns_preprocessed_action_with_three_fields(self, preprocessor):
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You approach the rocks",
                "Kael approaches the rocks",
                "approach the rocks",
            ))
            result = preprocessor.preprocess("I go to the rocks", "Kael")

        assert isinstance(result, PreprocessedAction)
        assert result.you.startswith("You")
        assert result.named.startswith("Kael")
        assert len(result.intent) > 0

    def test_named_version_starts_with_character_name(self, preprocessor):
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You draw your sword",
                "Aberu Kisu draws their sword",
                "draw sword",
            ))
            result = preprocessor.preprocess("I draw my sword", "Aberu Kisu")

        assert result.named.startswith("Aberu Kisu")

    def test_you_version_starts_with_you(self, preprocessor):
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You look around",
                "Kael looks around",
                "look around",
            ))
            result = preprocessor.preprocess("I look around", "Kael")

        assert result.you.startswith("You")


# ---------------------------------------------------------------------------
# AC-2: Disfluency removal
# ---------------------------------------------------------------------------

class TestDisfluencyRemoval:
    """Disfluencies removed (uh, um, like, false starts, repetitions)."""

    FILLERS = ["uh", "um", "like", "you know", "I guess", "I mean"]

    def test_output_contains_no_filler_words(self, preprocessor):
        """Verify common fillers are absent from all three outputs."""
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You go to the tavern",
                "Kael goes to the tavern",
                "go to the tavern",
            ))
            result = preprocessor.preprocess(
                "uh I like go to like the tavern you know", "Kael"
            )

        for filler in self.FILLERS:
            assert filler not in result.you.lower(), f"Filler '{filler}' found in 'you'"
            assert filler not in result.named.lower(), f"Filler '{filler}' found in 'named'"
            assert filler not in result.intent.lower(), f"Filler '{filler}' found in 'intent'"


# ---------------------------------------------------------------------------
# AC-3: Perspective reframing
# ---------------------------------------------------------------------------

class TestPerspectiveReframing:
    """Actions reframed to 2nd and 3rd person correctly."""

    def test_first_person_to_second_person(self, preprocessor):
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You walk to the door",
                "Kael walks to the door",
                "walk to the door",
            ))
            result = preprocessor.preprocess("I walk to the door", "Kael")

        assert "I " not in result.you
        assert "You" in result.you

    def test_first_person_to_third_person(self, preprocessor):
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You walk to the door",
                "Kael walks to the door",
                "walk to the door",
            ))
            result = preprocessor.preprocess("I walk to the door", "Kael")

        assert "I " not in result.named
        assert "Kael" in result.named


# ---------------------------------------------------------------------------
# AC-4: Mixed action/dialogue — dialogue preserved verbatim
# ---------------------------------------------------------------------------

class TestDialoguePreservation:
    """Mixed action/dialogue handled — dialogue preserved verbatim in quotes."""

    def test_dialogue_words_preserved_exactly(self, preprocessor):
        """Character's spoken words must appear verbatim in output."""
        dialogue = "dude where's the sword"
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                f'You approach the bartender and say "{dialogue}"',
                f'Kael approaches the bartender and says "{dialogue}"',
                f'approach bartender, say "{dialogue}"',
            ))
            result = preprocessor.preprocess(
                "I walk over to the bartender and I'm like dude where's the sword",
                "Kael",
            )

        assert dialogue in result.you
        assert dialogue in result.named

    def test_framing_verb_cleaned(self, preprocessor):
        """'I'm like' should become 'says' or similar, not be preserved."""
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                'You say "hello there"',
                'Kael says "hello there"',
                'say "hello there"',
            ))
            result = preprocessor.preprocess(
                "I'm like hello there", "Kael"
            )

        assert "I'm like" not in result.you
        assert "I'm like" not in result.named


# ---------------------------------------------------------------------------
# AC-5: No embellishment
# ---------------------------------------------------------------------------

class TestNoEmbellishment:
    """Output contains no adjectives/adverbs/details absent from input."""

    def test_output_not_longer_than_2x_input(self, preprocessor):
        """Length check: output must not be longer than 2x input (prevents hallucination)."""
        raw = "I go to the door"
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You go to the door",
                "Kael goes to the door",
                "go to the door",
            ))
            result = preprocessor.preprocess(raw, "Kael")

        max_len = len(raw) * 2
        assert len(result.you) <= max_len, f"'you' too long: {len(result.you)} > {max_len}"
        assert len(result.intent) <= max_len, f"'intent' too long: {len(result.intent)} > {max_len}"

    def test_no_added_adverbs(self, preprocessor):
        """Output should not contain common adverbs absent from input."""
        raw = "I go to the door"
        embellishment_words = {"cautiously", "carefully", "quickly", "slowly",
                               "nervously", "boldly", "quietly", "eagerly"}
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You go to the door",
                "Kael goes to the door",
                "go to the door",
            ))
            result = preprocessor.preprocess(raw, "Kael")

        for word in embellishment_words:
            assert word not in result.you.lower(), f"Embellishment '{word}' found in 'you'"
            assert word not in result.named.lower(), f"Embellishment '{word}' found in 'named'"


# ---------------------------------------------------------------------------
# AC-7: SOUL agency compliance
# ---------------------------------------------------------------------------

class TestSOULAgencyCompliance:
    """No attributed emotions, intentions, or manner."""

    EMOTION_PATTERNS = [
        r"\bfeel(s|ing)?\b",
        r"\bnervous(ly)?\b",
        r"\banxi(ous|ety)\b",
        r"\bexcited(ly)?\b",
        r"\bhesitant(ly)?\b",
        r"\bconfident(ly)?\b",
        r"\bdetermined(ly)?\b",
    ]

    def test_no_attributed_emotions_in_output(self, preprocessor):
        raw = "I go talk to the guy"
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You approach the man",
                "Kael approaches the man",
                "approach the man",
            ))
            result = preprocessor.preprocess(raw, "Kael")

        for pattern in self.EMOTION_PATTERNS:
            assert not re.search(pattern, result.you, re.IGNORECASE), \
                f"Emotion pattern '{pattern}' found in 'you': {result.you}"
            assert not re.search(pattern, result.named, re.IGNORECASE), \
                f"Emotion pattern '{pattern}' found in 'named': {result.named}"


# ---------------------------------------------------------------------------
# AC-9: Ambiguous dialogue boundaries
# ---------------------------------------------------------------------------

class TestAmbiguousDialogue:
    """Graceful handling of ambiguous dialogue boundaries."""

    def test_ambiguous_boundary_does_not_crash(self, preprocessor):
        """'I walk up and hey man' — unclear where action ends and speech begins."""
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                'You walk up and say "hey man"',
                'Kael walks up and says "hey man"',
                'walk up, say "hey man"',
            ))
            result = preprocessor.preprocess("I walk up and hey man", "Kael")

        assert isinstance(result, PreprocessedAction)
        assert len(result.you) > 0
        assert len(result.named) > 0
        assert len(result.intent) > 0


# ---------------------------------------------------------------------------
# AC-10: Fire-and-forget — no confirmation step
# ---------------------------------------------------------------------------

class TestFireAndForget:
    """No player confirmation step required — preprocess returns directly."""

    def test_preprocess_returns_result_not_awaitable(self, preprocessor):
        """preprocess() should return a PreprocessedAction synchronously (or via await),
        not a pending/confirmation object."""
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: _mock_response(
                "You look around",
                "Kael looks around",
                "look around",
            ))
            result = preprocessor.preprocess("I look around", "Kael")

        # Result is a concrete object, not a future or promise
        assert isinstance(result, PreprocessedAction)
        assert not hasattr(result, "confirm")
        assert not hasattr(result, "approve")


# ---------------------------------------------------------------------------
# Edge: malformed LLM response
# ---------------------------------------------------------------------------

class TestMalformedResponse:
    """Preprocessor handles bad LLM output gracefully."""

    def test_invalid_json_returns_passthrough(self, preprocessor):
        """If haiku returns garbage, fall back to raw input."""
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: "not json at all")
            result = preprocessor.preprocess("I attack the goblin", "Kael")

        # Should still return a PreprocessedAction with the raw input
        assert isinstance(result, PreprocessedAction)
        assert "attack" in result.intent.lower() or "attack" in result.you.lower()

    def test_missing_keys_returns_passthrough(self, preprocessor):
        """If haiku omits a key, fall back gracefully."""
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: json.dumps({"you": "You attack"}))
            result = preprocessor.preprocess("I attack the goblin", "Kael")

        assert isinstance(result, PreprocessedAction)

    def test_exception_in_claude_returns_passthrough(self, preprocessor):
        """If the claude call fails entirely, pass through raw input."""
        with pytest.MonkeyPatch.context() as m:
            m.setattr(preprocessor, "_call_claude", lambda prompt: (_ for _ in ()).throw(RuntimeError("boom")))
            result = preprocessor.preprocess("I attack the goblin", "Kael")

        assert isinstance(result, PreprocessedAction)
        assert "attack" in result.intent.lower()


# ---------------------------------------------------------------------------
# Prompt construction
# ---------------------------------------------------------------------------

class TestPromptConstruction:
    """Verify the prompt sent to haiku contains the right instructions."""

    def test_prompt_includes_character_name(self, preprocessor):
        captured_prompt = []
        with pytest.MonkeyPatch.context() as m:
            def capture(prompt):
                captured_prompt.append(prompt)
                return _mock_response("You look", "Kael looks", "look")
            m.setattr(preprocessor, "_call_claude", capture)
            preprocessor.preprocess("I look around", "Kael")

        assert len(captured_prompt) == 1
        assert "Kael" in captured_prompt[0]

    def test_prompt_includes_raw_transcript(self, preprocessor):
        captured_prompt = []
        with pytest.MonkeyPatch.context() as m:
            def capture(prompt):
                captured_prompt.append(prompt)
                return _mock_response("You look", "Kael looks", "look")
            m.setattr(preprocessor, "_call_claude", capture)
            preprocessor.preprocess("uh I like look around you know", "Kael")

        assert "uh I like look around you know" in captured_prompt[0]

    def test_prompt_requests_json_output(self, preprocessor):
        captured_prompt = []
        with pytest.MonkeyPatch.context() as m:
            def capture(prompt):
                captured_prompt.append(prompt)
                return _mock_response("You look", "Kael looks", "look")
            m.setattr(preprocessor, "_call_claude", capture)
            preprocessor.preprocess("I look around", "Kael")

        prompt = captured_prompt[0]
        assert "json" in prompt.lower() or "JSON" in prompt
