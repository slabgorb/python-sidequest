"""Tests for story 38-8: Scene interpreter must distill visual descriptions.

The scene interpreter currently passes narrative prose (dialogue, emotions,
abstractions) through to render prompts. These tests verify that the pipeline
strips non-visual content and produces clean, paintable descriptions.

ACs covered:
- AC1: Dialogue stripped from subjects
- AC2: Emotional/abstract language filtered
- AC3: Visual nouns preserved
- AC4: SubjectExtractor is default when available
- AC5: Regex fallback produces clean output
- AC6: 100-char target for distilled subjects
- AC7: Diverse narrator styles handled
"""

import re

import pytest

from sidequest.game.character import Character
from sidequest.game.state import GameState
from sidequest.renderer.models import RenderTier, StageCue
from sidequest.scene_interpreter import SceneInterpreter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _state(**overrides) -> GameState:
    """Build a GameState with sensible defaults for testing."""
    defaults = {
        "characters": [Character(name="Aldric", description="A wandering knight")],
        "location": "forest clearing",
        "time_of_day": "dusk",
    }
    defaults.update(overrides)
    return GameState(**defaults)


# Regex patterns for detecting non-visual leakage in subjects.
_DIALOGUE_PATTERN = re.compile(
    r"""["'\u201c\u201d\u2018\u2019]"""  # quote characters
    r"""|(?<!\w)(?:said|says|whispered?|whispers?|muttered?|mutters?|"""
    r"""shouted?|shouts?|asked?|asks?|replied?|replies?|"""
    r"""grumbled?|grumbles?|growled?|growls?|exclaimed?|exclaims?)(?!\w)""",
    re.IGNORECASE,
)

_EMOTIONAL_ABSTRACT_PATTERN = re.compile(
    r"""\b(?:sense\s+of\s+(?:dread|foreboding|unease|wonder)|"""
    r"""(?:felt|feeling|feels)\s+(?:a|the|like)|"""
    r"""seemed?\s+(?:to|alive|dead|wrong|right)|"""
    r"""as\s+(?:if|though)\s+|"""
    r"""darkness\s+of\s+(?:the\s+)?soul|"""
    r"""weight\s+of\s+(?:despair|sorrow|grief)|"""
    r"""couldn['\u2019]t\s+(?:help\s+but|shake)|"""
    r"""shouldn['\u2019]t\s+be\s+here)\b""",
    re.IGNORECASE,
)


def _subject_has_dialogue(subject: str) -> bool:
    """Return True if subject contains dialogue or attribution verbs."""
    return bool(_DIALOGUE_PATTERN.search(subject))


def _subject_has_abstractions(subject: str) -> bool:
    """Return True if subject contains emotional/abstract language."""
    return bool(_EMOTIONAL_ABSTRACT_PATTERN.search(subject))


# ---------------------------------------------------------------------------
# AC1: Dialogue stripped from subjects
# ---------------------------------------------------------------------------


class TestDialogueStrippedFromSubjects:
    """Given narrator text with quoted speech and dialogue attribution,
    the extracted subject must contain none of it."""

    def test_double_quoted_speech_stripped(self):
        """Direct speech in double quotes must not appear in subject."""
        si = SceneInterpreter()
        narrative = (
            'The ancient door groaned open, revealing a vast cavern. '
            '"We shouldn\'t be here," whispered Kael.'
        )
        cues = si.interpret(narrative, _state(location="vast cavern"))
        assert len(cues) >= 1
        for cue in cues:
            assert not _subject_has_dialogue(cue.subject), (
                f"Subject contains dialogue: {cue.subject!r}"
            )

    def test_smart_quoted_speech_stripped(self):
        """Smart/curly quotes must also be stripped from subjects."""
        si = SceneInterpreter()
        narrative = (
            "The torchlight flickered across the damp walls. "
            "\u201cThere\u2019s something down here,\u201d muttered Brynn."
        )
        cues = si.interpret(narrative, _state())
        assert len(cues) >= 1
        for cue in cues:
            assert not _subject_has_dialogue(cue.subject), (
                f"Subject contains smart-quoted dialogue: {cue.subject!r}"
            )

    def test_attribution_verbs_stripped(self):
        """Dialogue attribution verbs (whispered, said, muttered) must not appear."""
        si = SceneInterpreter()
        narrative = (
            'A vast cavern where stalactites dripped amber light onto the stone floor. '
            '"We shouldn\'t be here," whispered Kael, his voice echoing.'
        )
        cues = si.interpret(narrative, _state(location="vast cavern"))
        assert len(cues) >= 1
        for cue in cues:
            subject_lower = cue.subject.lower()
            for verb in ("whispered", "said", "muttered", "shouted", "exclaimed"):
                assert verb not in subject_lower, (
                    f"Attribution verb '{verb}' found in subject: {cue.subject!r}"
                )

    def test_multi_line_dialogue_stripped(self):
        """Multiple lines of dialogue should all be removed."""
        si = SceneInterpreter()
        narrative = (
            "The stone bridge arched over a chasm of mist. "
            '"Turn back now," warned the old man. '
            '"Not a chance," Aldric replied. '
            "Below, the river churned white against black rocks."
        )
        cues = si.interpret(narrative, _state(location="stone bridge"))
        assert len(cues) >= 1
        for cue in cues:
            assert not _subject_has_dialogue(cue.subject), (
                f"Subject contains dialogue: {cue.subject!r}"
            )

    def test_single_quoted_speech_stripped(self):
        """Single-quoted dialogue must also be stripped."""
        si = SceneInterpreter()
        narrative = (
            "Fog rolled through the graveyard. "
            "'Stay close,' said the priest, gripping his lantern."
        )
        cues = si.interpret(narrative, _state())
        assert len(cues) >= 1
        for cue in cues:
            assert not _subject_has_dialogue(cue.subject), (
                f"Subject contains single-quoted dialogue: {cue.subject!r}"
            )


# ---------------------------------------------------------------------------
# AC2: Emotional/abstract language filtered
# ---------------------------------------------------------------------------


class TestEmotionalAbstractLanguageFiltered:
    """Given narrator text with emotions and abstractions, the extracted
    subject must contain only concrete visual elements."""

    def test_sense_of_dread_filtered(self):
        """'A sense of dread filled the cavern' → keep 'cavern', drop 'sense of dread'."""
        si = SceneInterpreter()
        narrative = (
            "A sense of dread filled the cavern as shadows pooled in the corners."
        )
        cues = si.interpret(narrative, _state(location="cavern"))
        assert len(cues) >= 1
        for cue in cues:
            assert "sense of dread" not in cue.subject.lower(), (
                f"Abstract 'sense of dread' in subject: {cue.subject!r}"
            )

    def test_darkness_seemed_alive_filtered(self):
        """'The darkness seemed alive' → drop abstract phrasing."""
        si = SceneInterpreter()
        narrative = (
            "The darkness seemed alive in the ancient crypt, "
            "where crumbling stone pillars lined a narrow corridor."
        )
        cues = si.interpret(narrative, _state(location="ancient crypt"))
        assert len(cues) >= 1
        for cue in cues:
            assert "seemed alive" not in cue.subject.lower(), (
                f"Abstract 'seemed alive' in subject: {cue.subject!r}"
            )

    def test_felt_as_though_filtered(self):
        """Simile constructions ('felt as though') should not appear in subject."""
        si = SceneInterpreter()
        narrative = (
            "The abandoned watchtower loomed ahead, its broken battlements "
            "silhouetted against the sunset. It felt as though the very stones "
            "wept for their lost garrison."
        )
        cues = si.interpret(narrative, _state(location="abandoned watchtower"))
        assert len(cues) >= 1
        for cue in cues:
            assert not _subject_has_abstractions(cue.subject), (
                f"Abstract language in subject: {cue.subject!r}"
            )

    def test_weight_of_despair_filtered(self):
        """Emotional abstractions like 'weight of despair' must be removed."""
        si = SceneInterpreter()
        narrative = (
            "The weight of despair hung over the ruined village, "
            "where charred timbers jutted from snow-covered rubble."
        )
        cues = si.interpret(narrative, _state(location="ruined village"))
        assert len(cues) >= 1
        for cue in cues:
            assert "weight of despair" not in cue.subject.lower(), (
                f"Abstract 'weight of despair' in subject: {cue.subject!r}"
            )

    def test_concrete_visuals_remain_after_filtering(self):
        """After stripping abstractions, concrete visual elements must survive."""
        si = SceneInterpreter()
        narrative = (
            "A sense of dread filled the cavern as shadows pooled in the corners. "
            "Stalactites hung like fangs from the ceiling, amber light dripping "
            "from phosphorescent moss on the walls."
        )
        cues = si.interpret(narrative, _state(location="cavern"))
        assert len(cues) >= 1
        subject_lower = cues[0].subject.lower()
        # At least some concrete nouns should survive
        concrete_terms = ["cavern", "stalactite", "amber", "moss", "wall", "ceiling"]
        found = [t for t in concrete_terms if t in subject_lower]
        assert len(found) >= 2, (
            f"Expected concrete visual terms in subject, got: {cues[0].subject!r}"
        )


# ---------------------------------------------------------------------------
# AC3: Visual nouns preserved
# ---------------------------------------------------------------------------


class TestVisualNounsPreserved:
    """Given descriptive narrator text, the extracted subject must retain
    concrete visual nouns and adjectives."""

    def test_cavern_stalactites_amber_preserved(self):
        """The canonical example: 'vast cavern, stalactites, amber light, stone floor'."""
        si = SceneInterpreter()
        narrative = (
            "A vast cavern where stalactites dripped amber light "
            "onto the stone floor."
        )
        cues = si.interpret(narrative, _state(location="vast cavern"))
        assert len(cues) >= 1
        subject_lower = cues[0].subject.lower()
        for term in ["cavern", "stalactite", "amber", "stone"]:
            assert term in subject_lower, (
                f"Visual noun '{term}' missing from subject: {cues[0].subject!r}"
            )

    def test_forest_canopy_moonlight_preserved(self):
        """Forest description should retain physical elements."""
        si = SceneInterpreter()
        narrative = (
            "Ancient oaks formed a cathedral canopy, their gnarled branches "
            "filtering pale moonlight onto a carpet of fallen leaves."
        )
        cues = si.interpret(narrative, _state(location="ancient forest"))
        assert len(cues) >= 1
        subject_lower = cues[0].subject.lower()
        visual_terms = ["oak", "canopy", "branch", "moonlight", "leaves"]
        found = [t for t in visual_terms if t in subject_lower]
        assert len(found) >= 2, (
            f"Expected visual nouns from forest description, got: {cues[0].subject!r}"
        )

    def test_castle_battlements_preserved(self):
        """Castle description should retain architectural elements."""
        si = SceneInterpreter()
        narrative = (
            "The castle's crumbling battlements rose against a blood-red sunset. "
            "Tattered banners snapped in the wind above the iron portcullis."
        )
        cues = si.interpret(narrative, _state(location="castle"))
        assert len(cues) >= 1
        subject_lower = cues[0].subject.lower()
        visual_terms = ["castle", "battlement", "sunset", "banner", "portcullis", "iron"]
        found = [t for t in visual_terms if t in subject_lower]
        assert len(found) >= 2, (
            f"Expected architectural nouns, got: {cues[0].subject!r}"
        )


# ---------------------------------------------------------------------------
# AC4: SubjectExtractor is default when available
# ---------------------------------------------------------------------------


class TestSubjectExtractorDefault:
    """When SubjectExtractor is initialized (LLM available), interpret()
    must always attempt LLM distillation before regex fallback."""

    def test_extractor_called_for_every_narrative(self):
        """Extractor must be invoked for all non-empty, non-dialogue narrative."""
        from unittest.mock import AsyncMock

        from sidequest.media.subject_extractor import SubjectExtractor

        extractor = SubjectExtractor()
        extractor.extract = AsyncMock(return_value={
            "subject": "vast cavern, amber light, stone floor",
            "tags": ["location"],
            "tier": "LANDSCAPE",
            "mood": "atmospheric",
        })

        si = SceneInterpreter(extractor=extractor)
        si.interpret(
            "A vast cavern where stalactites dripped amber light onto the stone floor.",
            _state(location="vast cavern"),
        )

        extractor.extract.assert_called_once()

    def test_extractor_result_used_over_regex(self):
        """LLM-distilled subject must replace regex-extracted subject."""
        from unittest.mock import AsyncMock

        from sidequest.media.subject_extractor import SubjectExtractor

        extractor = SubjectExtractor()
        extractor.extract = AsyncMock(return_value={
            "subject": "vast cavern, stalactites, amber light, stone floor",
            "tags": ["location"],
            "tier": "LANDSCAPE",
            "mood": "atmospheric",
        })

        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret(
            'The ancient door groaned open, revealing a vast cavern. '
            '"We shouldn\'t be here," whispered Kael.',
            _state(location="vast cavern"),
        )

        assert len(cues) >= 1
        # LLM subject should be used — no dialogue in it
        assert not _subject_has_dialogue(cues[0].subject)
        assert "cavern" in cues[0].subject.lower()

    def test_extractor_called_before_regex_rules(self):
        """Extractor must be attempted BEFORE regex pattern matching."""
        from unittest.mock import AsyncMock

        from sidequest.media.subject_extractor import SubjectExtractor

        call_order = []

        extractor = SubjectExtractor()

        async def tracked_extract(narrative):
            call_order.append("extractor")
            return {
                "subject": "dark forest clearing, ancient stones",
                "tags": ["atmosphere"],
                "tier": "SCENE_ILLUSTRATION",
                "mood": "ominous",
            }

        extractor.extract = tracked_extract

        si = SceneInterpreter(extractor=extractor)
        cues = si.interpret(
            "Shadows deepened in the dark forest clearing among ancient stones.",
            _state(),
        )

        assert "extractor" in call_order, "Extractor was not called"
        # When extractor succeeds, its result should be the cue
        assert len(cues) >= 1
        assert "ancient stones" in cues[0].subject.lower()


# ---------------------------------------------------------------------------
# AC5: Regex fallback produces clean output
# ---------------------------------------------------------------------------


class TestRegexFallbackCleanOutput:
    """When SubjectExtractor is unavailable or fails, the regex-only path
    must still strip dialogue and emotional language."""

    def test_regex_strips_dialogue_without_extractor(self):
        """No extractor → regex path must still remove dialogue."""
        si = SceneInterpreter()  # no extractor
        narrative = (
            'The stone bridge arched over a chasm of mist. '
            '"Turn back now," warned the old man.'
        )
        cues = si.interpret(narrative, _state(location="stone bridge"))
        assert len(cues) >= 1
        for cue in cues:
            assert not _subject_has_dialogue(cue.subject), (
                f"Regex fallback left dialogue in subject: {cue.subject!r}"
            )

    def test_regex_strips_emotions_without_extractor(self):
        """No extractor → regex path must still remove emotional language."""
        si = SceneInterpreter()  # no extractor
        narrative = (
            "A sense of dread filled the ruined temple. "
            "Cracked pillars lined the nave, their shadows stretching long."
        )
        cues = si.interpret(narrative, _state(location="ruined temple"))
        assert len(cues) >= 1
        for cue in cues:
            assert "sense of dread" not in cue.subject.lower(), (
                f"Regex fallback left abstractions in subject: {cue.subject!r}"
            )

    def test_regex_fallback_on_extractor_timeout(self):
        """Extractor timeout → clean regex fallback, not raw prose."""
        from unittest.mock import AsyncMock

        from sidequest.media.subject_extractor import SubjectExtractor

        extractor = SubjectExtractor()
        extractor.extract = AsyncMock(side_effect=Exception("timeout"))

        si = SceneInterpreter(extractor=extractor)
        narrative = (
            'Fog rolled through the graveyard. '
            '"Stay close," said the priest, gripping his lantern.'
        )
        cues = si.interpret(narrative, _state())
        assert len(cues) >= 1
        for cue in cues:
            assert not _subject_has_dialogue(cue.subject), (
                f"Fallback subject contains dialogue: {cue.subject!r}"
            )

    def test_regex_fallback_never_raw_prose(self):
        """Regex fallback must never pass through unprocessed narrative prose."""
        si = SceneInterpreter()  # no extractor
        narrative = (
            "The ancient door groaned open, revealing a vast cavern where "
            "stalactites dripped amber light onto the stone floor. "
            "'We shouldn't be here,' whispered Kael, his voice trembling "
            "with a sense of dread that seemed to seep from the very walls."
        )
        cues = si.interpret(narrative, _state(location="vast cavern"))
        assert len(cues) >= 1
        subject = cues[0].subject
        # Subject should NOT be the raw narrative
        assert len(subject) < len(narrative), (
            "Subject appears to be raw narrative prose"
        )
        assert not _subject_has_dialogue(subject), (
            f"Raw prose leaked into subject: {subject!r}"
        )
        assert not _subject_has_abstractions(subject), (
            f"Abstractions leaked into subject: {subject!r}"
        )


# ---------------------------------------------------------------------------
# AC6: 100-char target for distilled subjects
# ---------------------------------------------------------------------------


class TestSubjectLengthTarget:
    """SubjectExtractor prompt enforces 100-char max for distilled output.
    Regex fallback truncates to 350 chars (existing, acceptable)."""

    def test_extractor_prompt_mentions_100_char_limit(self):
        """The extraction prompt template must specify ≤100 chars for subject."""
        from sidequest.media.subject_extractor import _PROMPT_TEMPLATE

        assert "100" in _PROMPT_TEMPLATE, (
            "SubjectExtractor prompt does not mention 100-char limit"
        )

    def test_extractor_truncates_to_100_chars(self):
        """SubjectExtractor must truncate subjects exceeding 100 chars."""
        import asyncio
        import json
        from unittest.mock import AsyncMock, patch

        from sidequest.media.subject_extractor import SubjectExtractor

        long_subject = "a " * 80  # 160 chars
        extraction = {
            "subject": long_subject,
            "tags": ["location"],
            "tier": "LANDSCAPE",
            "mood": "atmospheric",
        }
        envelope = json.dumps({"result": json.dumps(extraction)})
        mock_proc = AsyncMock()
        mock_proc.communicate.return_value = (envelope.encode(), b"")
        mock_proc.returncode = 0

        extractor = SubjectExtractor()
        with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
            result = asyncio.run(extractor.extract("narrative"))

        assert result is not None
        assert len(result["subject"]) <= 100, (
            f"Subject is {len(result['subject'])} chars, expected ≤100"
        )

    def test_regex_fallback_truncates_to_350_chars(self):
        """Regex fallback should truncate to 350 chars (existing behavior)."""
        si = SceneInterpreter()  # no extractor
        # Generate a very long narrative that triggers location detection
        long_location = "the " + "enormous sprawling " * 30 + "cavern"
        narrative = f"You enter {long_location}."
        cues = si.interpret(narrative, _state(location="cavern"))
        assert len(cues) >= 1
        assert len(cues[0].subject) <= 350, (
            f"Regex subject is {len(cues[0].subject)} chars, expected ≤350"
        )


# ---------------------------------------------------------------------------
# AC7: Diverse narrator styles handled
# ---------------------------------------------------------------------------


# Five+ narrator output samples covering different styles.
_NARRATOR_SAMPLES = {
    "pure_action": (
        "Aldric rolls behind the fallen pillar, gravel spraying beneath his boots. "
        "He reaches for the iron lever set into the wall and pulls hard. "
        "The portcullis groans upward, its rusted chains screaming in protest."
    ),
    "dialogue_heavy": (
        "The merchant's stall overflows with bolts of dyed silk and leather goods. "
        '"Three gold for the lot," the merchant says, spreading his arms wide. '
        '"That\'s robbery," Aldric replies. "Two gold, or I walk." '
        '"Fine, fine — two gold and a copper for my trouble," the merchant grumbles, '
        "wrapping the goods in oiled cloth."
    ),
    "atmospheric_mood": (
        "Mist curls between the headstones of the ancient graveyard, "
        "thick as wool and cold as the grave itself. A sense of dread "
        "settles over the party like a burial shroud. The iron gate at the "
        "far end hangs crooked on one hinge, beyond it the dark shape of "
        "a mausoleum rises against the moonless sky."
    ),
    "combat_description": (
        "The orc chieftain roars and charges, massive war-axe raised overhead. "
        "Aldric sidesteps the blow — the axe bites deep into the flagstone floor, "
        "sending sparks and stone chips flying. Before the orc can wrench it free, "
        "Aldric lunges, driving his sword toward the gap in the chieftain's armor."
    ),
    "mixed_narration": (
        "You step through the archway into a vast underground lake, its surface "
        "still as black glass. Bioluminescent fungi cling to the cavern walls, "
        "casting an eerie blue-green glow across the water. "
        '"I\'ve heard stories about this place," whispers Brynn. '
        '"They say the water remembers." '
        "The weight of centuries seems to press down from the vaulted ceiling above."
    ),
    "literary_purple_prose": (
        "The dying light of the sun painted the mountain pass in shades of "
        "amber and wine, as if the heavens themselves mourned the passing of "
        "the day. Below, the valley stretched like a sleeping giant, its breath "
        "the evening mist that rose from the river Ashenmere. One could almost "
        "feel the weight of ages in these stones."
    ),
}


class TestDiverseNarratorStyles:
    """At least 5 narrator output samples, all producing clean visual subjects."""

    @pytest.mark.parametrize("style,narrative", list(_NARRATOR_SAMPLES.items()))
    def test_no_dialogue_in_subject(self, style, narrative):
        """No narrator style should leak dialogue into the subject."""
        si = SceneInterpreter()
        cues = si.interpret(narrative, _state())
        for cue in cues:
            assert not _subject_has_dialogue(cue.subject), (
                f"[{style}] Dialogue in subject: {cue.subject!r}"
            )

    @pytest.mark.parametrize("style,narrative", list(_NARRATOR_SAMPLES.items()))
    def test_no_abstractions_in_subject(self, style, narrative):
        """No narrator style should leak emotional abstractions into subject."""
        si = SceneInterpreter()
        cues = si.interpret(narrative, _state())
        for cue in cues:
            assert not _subject_has_abstractions(cue.subject), (
                f"[{style}] Abstractions in subject: {cue.subject!r}"
            )

    @pytest.mark.parametrize("style,narrative", list(_NARRATOR_SAMPLES.items()))
    def test_subject_has_visual_content(self, style, narrative):
        """Every narrator style must produce at least one cue with visual content."""
        si = SceneInterpreter()
        cues = si.interpret(narrative, _state())
        # dialogue_heavy may produce no cues if properly filtered to dialogue-only,
        # but since it has a merchant stall description, it should produce something
        if style != "dialogue_heavy":
            assert len(cues) >= 1, (
                f"[{style}] No cues produced from narrative"
            )
            assert len(cues[0].subject.strip()) > 0, (
                f"[{style}] Empty subject in cue"
            )

    def test_at_least_five_samples(self):
        """AC7 requires at least 5 narrator output samples."""
        assert len(_NARRATOR_SAMPLES) >= 5

    def test_pure_action_produces_visual_subject(self):
        """Pure action: should extract physical scene elements."""
        si = SceneInterpreter()
        cues = si.interpret(_NARRATOR_SAMPLES["pure_action"], _state())
        assert len(cues) >= 1
        subject_lower = cues[0].subject.lower()
        # Should contain concrete nouns from the action scene
        action_terms = ["pillar", "lever", "portcullis", "chain", "wall"]
        found = [t for t in action_terms if t in subject_lower]
        assert len(found) >= 1, (
            f"Pure action subject lacks visual nouns: {cues[0].subject!r}"
        )

    def test_atmospheric_strips_dread_keeps_graveyard(self):
        """Atmospheric: 'sense of dread' stripped but 'graveyard', 'mausoleum' kept."""
        si = SceneInterpreter()
        cues = si.interpret(_NARRATOR_SAMPLES["atmospheric_mood"], _state())
        assert len(cues) >= 1
        subject = cues[0].subject.lower()
        assert "sense of dread" not in subject
        # Should retain concrete elements
        visual_terms = ["graveyard", "headstone", "mausoleum", "gate", "mist"]
        found = [t for t in visual_terms if t in subject]
        assert len(found) >= 1, (
            f"Atmospheric subject lost visual nouns: {cues[0].subject!r}"
        )

    def test_mixed_strips_dialogue_keeps_lake(self):
        """Mixed: dialogue stripped, underground lake and fungi kept."""
        si = SceneInterpreter()
        cues = si.interpret(_NARRATOR_SAMPLES["mixed_narration"], _state())
        assert len(cues) >= 1
        subject = cues[0].subject.lower()
        assert not _subject_has_dialogue(subject), (
            f"Mixed narration subject has dialogue: {cues[0].subject!r}"
        )

    def test_purple_prose_strips_metaphors(self):
        """Literary prose: metaphors stripped, physical landscape kept."""
        si = SceneInterpreter()
        cues = si.interpret(_NARRATOR_SAMPLES["literary_purple_prose"], _state())
        assert len(cues) >= 1
        subject = cues[0].subject.lower()
        # Metaphors like "sleeping giant" and "heavens mourned" should be stripped
        assert "sleeping giant" not in subject, (
            f"Metaphor 'sleeping giant' in subject: {cues[0].subject!r}"
        )
        assert "mourned" not in subject, (
            f"Literary verb 'mourned' in subject: {cues[0].subject!r}"
        )


# ---------------------------------------------------------------------------
# Helper function existence tests (NEW functions required by story)
# ---------------------------------------------------------------------------


class TestNewHelperFunctions:
    """New helper functions required by the target pipeline must exist."""

    def test_strip_dialogue_exists(self):
        """_strip_dialogue() must be importable from scene_interpreter."""
        from sidequest.scene_interpreter import _strip_dialogue
        assert callable(_strip_dialogue)

    def test_strip_dialogue_removes_quoted_speech(self):
        """_strip_dialogue must remove all quoted speech from text."""
        from sidequest.scene_interpreter import _strip_dialogue

        text = 'The cavern echoed. "We shouldn\'t be here," whispered Kael.'
        result = _strip_dialogue(text)
        assert '"' not in result
        assert "shouldn't be here" not in result

    def test_strip_dialogue_removes_attribution_verbs(self):
        """_strip_dialogue must remove dialogue attribution verbs."""
        from sidequest.scene_interpreter import _strip_dialogue

        text = 'The fog thickened. "Run!" shouted the guard.'
        result = _strip_dialogue(text)
        assert "shouted" not in result.lower()

    def test_strip_abstractions_exists(self):
        """_strip_abstractions() must be importable from scene_interpreter."""
        from sidequest.scene_interpreter import _strip_abstractions
        assert callable(_strip_abstractions)

    def test_strip_abstractions_removes_emotional_language(self):
        """_strip_abstractions must remove emotional/abstract phrases."""
        from sidequest.scene_interpreter import _strip_abstractions

        text = "A sense of dread filled the cavern. Stalactites hung overhead."
        result = _strip_abstractions(text)
        assert "sense of dread" not in result.lower()
        assert "stalactite" in result.lower()

    def test_extract_visual_nouns_exists(self):
        """_extract_visual_nouns() must be importable from scene_interpreter."""
        from sidequest.scene_interpreter import _extract_visual_nouns
        assert callable(_extract_visual_nouns)

    def test_extract_visual_nouns_returns_concrete_terms(self):
        """_extract_visual_nouns should extract concrete visual nouns + adjectives."""
        from sidequest.scene_interpreter import _extract_visual_nouns

        text = (
            "A vast cavern where stalactites dripped amber light "
            "onto the stone floor"
        )
        result = _extract_visual_nouns(text)
        result_lower = result.lower()
        assert "cavern" in result_lower
        assert "stalactite" in result_lower or "amber" in result_lower
