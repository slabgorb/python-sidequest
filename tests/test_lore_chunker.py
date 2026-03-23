"""Tests for LoreChunker — Story 53-5.

Auto-chunk genre pack lore fields into LoreFragment objects at load time.
Paragraph-level splitting so each idea gets its own embedding vector.

TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: chunk() returns LoreFragment list from a fully-populated Lore
  AC2: Fragment IDs follow the convention
  AC3: Empty lore fields produce no fragments
  AC4: Minimum chunk length — short chunks merged into previous
  AC5: Token estimate is positive and proportional to content length
  AC6: Faction fragment content format
  AC7: Faction slug handles special characters
  AC8: Ordering is deterministic
  AC9: Metadata dict is populated correctly
"""

from __future__ import annotations

import pytest

from sidequest.genre.models import Faction, Lore
from sidequest.lore.models import LoreFragment


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_lore(**kwargs) -> Lore:
    """Build a Lore with sensible defaults, overriding as needed."""
    defaults = {
        "world_name": "Test World",
        "history": "",
        "cosmology": "",
        "geography": "",
        "factions": [],
    }
    defaults.update(kwargs)
    return Lore(**defaults)


def _make_faction(
    name: str = "Iron Guard",
    description: str = "Elite soldiers",
    disposition: str = "neutral",
) -> Faction:
    return Faction(name=name, description=description, disposition=disposition)


# ===========================================================================
# Import test — chunker module must exist
# ===========================================================================


class TestChunkerImport:
    """The chunker module must be importable."""

    def test_import_chunk_lore(self):
        from sidequest.lore.chunker import chunk_lore  # noqa: F401

    def test_chunk_lore_is_callable(self):
        from sidequest.lore.chunker import chunk_lore

        assert callable(chunk_lore)


# ===========================================================================
# AC1: chunk() returns LoreFragment list from a fully-populated Lore
# ===========================================================================


class TestAC1FullyPopulatedLore:
    """chunk_lore() on a fully-populated Lore returns the correct count."""

    def test_returns_list(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="First era.\n\nSecond era.\n\nThird era.",
            cosmology="The cosmos is vast.",
            geography="Mountains to the north.\n\nDesert to the south.",
            factions=[_make_faction("A", "Desc A"), _make_faction("B", "Desc B")],
        )
        result = chunk_lore(lore)
        assert isinstance(result, list)

    def test_fragment_count(self):
        """3 history + 1 cosmology + 2 geography + 2 factions = 8."""
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="First era of great conflict and war.\n\nSecond era of peace and rebuilding.\n\nThird era of exploration.",
            cosmology="The cosmos is vast and unknowable to mortals.",
            geography="Mountains to the north, impassable in winter.\n\nDesert to the south, ruled by nomads.",
            factions=[_make_faction("A", "Desc A"), _make_faction("B", "Desc B")],
        )
        result = chunk_lore(lore)
        assert len(result) == 8

    def test_all_fragments_are_lore_fragments(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="A long paragraph about the ancient kingdom and its people.",
            factions=[_make_faction()],
        )
        result = chunk_lore(lore)
        for frag in result:
            assert isinstance(frag, LoreFragment)

    def test_all_fragments_have_genre_pack_source(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="A long paragraph about the ancient kingdom and its people.",
            factions=[_make_faction()],
        )
        result = chunk_lore(lore)
        for frag in result:
            assert frag.source == "genre_pack"


# ===========================================================================
# AC2: Fragment IDs follow the convention
# ===========================================================================


class TestAC2FragmentIDs:
    """Fragment IDs use genre:{field}:{index} for text, genre:faction:{slug} for factions."""

    def test_history_ids(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="First paragraph with enough content to be valid.\n\nSecond paragraph also long enough to stand alone.",
        )
        result = chunk_lore(lore)
        ids = [f.id for f in result]
        assert "genre:history:0" in ids
        assert "genre:history:1" in ids

    def test_cosmology_id(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(cosmology="The stars align in mystical patterns above.")
        result = chunk_lore(lore)
        assert result[0].id == "genre:cosmology:0"

    def test_geography_ids(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            geography="Rivers carve through the eastern valleys.\n\nVolcanic islands dot the western sea.",
        )
        result = chunk_lore(lore)
        ids = [f.id for f in result]
        assert "genre:geography:0" in ids
        assert "genre:geography:1" in ids

    def test_faction_id_slug(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("Merchant Consortium", "Traders")]
        )
        result = chunk_lore(lore)
        assert result[0].id == "genre:faction:merchant-consortium"


# ===========================================================================
# AC3: Empty lore fields produce no fragments
# ===========================================================================


class TestAC3EmptyFields:
    """Empty or missing fields produce zero fragments."""

    def test_all_empty(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(history="", cosmology="", geography="", factions=[])
        result = chunk_lore(lore)
        assert result == []

    def test_whitespace_only_fields(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(history="   \n\n   ", cosmology="  ", geography="\n\n")
        result = chunk_lore(lore)
        assert result == []

    def test_single_field_populated(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(history="One paragraph with sufficient content length.")
        result = chunk_lore(lore)
        assert len(result) == 1

    def test_only_factions_populated(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(factions=[_make_faction(), _make_faction("B", "Desc B")])
        result = chunk_lore(lore)
        assert len(result) == 2


# ===========================================================================
# AC4: Minimum chunk length — short chunks merged into previous
# ===========================================================================


class TestAC4MinChunkLength:
    """Chunks shorter than 20 characters are merged into the previous chunk."""

    def test_short_trailing_chunk_merged(self):
        """'OK' (2 chars) should merge into previous paragraph."""
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="A long first paragraph with real content about the kingdom.\n\nOK"
        )
        result = chunk_lore(lore)
        assert len(result) == 1

    def test_merged_content_contains_both_parts(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="A long first paragraph with real content about the kingdom.\n\nOK"
        )
        result = chunk_lore(lore)
        assert "A long first paragraph" in result[0].content
        assert "OK" in result[0].content

    def test_short_middle_chunk_merged(self):
        """A short middle chunk merges into the previous, next stays separate."""
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="The ancient kingdom rose from the ashes of the old world.\n\nBrief.\n\nA third long paragraph describing the modern era of the kingdom."
        )
        result = chunk_lore(lore)
        # "Brief." (6 chars) merges into first paragraph; third stands alone
        assert len(result) == 2

    def test_all_chunks_short_produces_one_fragment(self):
        """If all paragraphs are short, everything merges into one."""
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(history="Hi.\n\nOk.\n\nNo.")
        result = chunk_lore(lore)
        # All under 20 chars — first stands, rest merge into it
        # But even the first is < 20 chars... it becomes the seed, others merge in
        assert len(result) == 1

    def test_exactly_20_chars_not_merged(self):
        """A chunk of exactly 20 chars should NOT be merged."""
        from sidequest.lore.chunker import chunk_lore

        # "12345678901234567890" is exactly 20 chars
        lore = _make_lore(
            history="A long first paragraph with enough content to stand alone.\n\n12345678901234567890"
        )
        result = chunk_lore(lore)
        assert len(result) == 2

    def test_19_chars_is_merged(self):
        """A chunk of 19 chars should be merged."""
        from sidequest.lore.chunker import chunk_lore

        # "1234567890123456789" is 19 chars
        lore = _make_lore(
            history="A long first paragraph with enough content to stand alone.\n\n1234567890123456789"
        )
        result = chunk_lore(lore)
        assert len(result) == 1


# ===========================================================================
# AC5: Token estimate is positive and proportional to content length
# ===========================================================================


class TestAC5TokenEstimate:
    """Token estimate uses max(1, len(content.split()) * 4 // 3)."""

    def test_seven_word_content(self):
        """7 words → max(1, 7 * 4 // 3) = max(1, 9) = 9."""
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="Three generations ago the kingdom shattered completely forever"
        )
        result = chunk_lore(lore)
        # 7 words: "Three generations ago the kingdom shattered completely" — wait
        # Let me count: "Three" "generations" "ago" "the" "kingdom" "shattered" "completely" "forever" = 8
        # Actually the content is the full string; let's just check the formula
        content = result[0].content
        word_count = len(content.split())
        expected = max(1, word_count * 4 // 3)
        assert result[0].token_estimate == expected

    def test_single_word_content(self):
        """1 word → max(1, 1 * 4 // 3) = max(1, 1) = 1."""
        from sidequest.lore.chunker import chunk_lore

        # Need a single word that is >= 20 chars to avoid being merged
        lore = _make_lore(history="Supercalifragilisticexpialidocious")
        result = chunk_lore(lore)
        assert result[0].token_estimate == 1

    def test_token_estimate_always_positive(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="Long paragraph one with many words in it.\n\nLong paragraph two also has many words.",
            factions=[_make_faction()],
        )
        result = chunk_lore(lore)
        for frag in result:
            assert frag.token_estimate >= 1

    def test_faction_token_estimate(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("Iron Guard", "Elite soldiers who patrol the northern border", "hostile")]
        )
        result = chunk_lore(lore)
        content = result[0].content
        word_count = len(content.split())
        expected = max(1, word_count * 4 // 3)
        assert result[0].token_estimate == expected


# ===========================================================================
# AC6: Faction fragment content format
# ===========================================================================


class TestAC6FactionContentFormat:
    """Faction content: '{name}: {description} (disposition: {disposition})'."""

    def test_faction_content_format(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("Ashen Veil", "Hunted mages", "hostile")]
        )
        result = chunk_lore(lore)
        assert result[0].content == "Ashen Veil: Hunted mages (disposition: hostile)"

    def test_default_disposition(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[Faction(name="Traders Guild", description="Merchants and brokers")]
        )
        result = chunk_lore(lore)
        assert result[0].content == "Traders Guild: Merchants and brokers (disposition: neutral)"


# ===========================================================================
# AC7: Faction slug handles special characters
# ===========================================================================


class TestAC7FactionSlug:
    """Faction slugs: lowercase, spaces→hyphens, non-alphanumeric removed."""

    def test_spaces_to_hyphens(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("Order of the Ashen Veil", "Mages")]
        )
        result = chunk_lore(lore)
        assert result[0].id == "genre:faction:order-of-the-ashen-veil"

    def test_hyphens_preserved(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("The Iron-Guard", "Soldiers")]
        )
        result = chunk_lore(lore)
        assert result[0].id == "genre:faction:the-iron-guard"

    def test_apostrophes_and_periods_removed(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("St. Crispin's", "Holy order")]
        )
        result = chunk_lore(lore)
        assert result[0].id == "genre:faction:st-crispins"

    def test_multiple_special_characters(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("The 3rd Legion!", "Warriors")]
        )
        result = chunk_lore(lore)
        assert result[0].id == "genre:faction:the-3rd-legion"

    def test_consecutive_spaces_become_single_hyphen(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("Order  of   Dawn", "Paladins")]
        )
        result = chunk_lore(lore)
        # Multiple spaces should collapse to single hyphens
        assert "--" not in result[0].id
        assert result[0].id == "genre:faction:order-of-dawn"


# ===========================================================================
# AC8: Ordering is deterministic
# ===========================================================================


class TestAC8Ordering:
    """Ordering: history → cosmology → geography → factions, stable across calls."""

    def test_field_ordering(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="The ancient kingdom of Valdris stood for a thousand years.",
            cosmology="Twin moons orbit the world in an eternal dance.",
            geography="The Ironspine Mountains divide the continent in half.",
            factions=[_make_faction("Guild", "Merchants and traders")],
        )
        result = chunk_lore(lore)
        ids = [f.id for f in result]
        assert ids == [
            "genre:history:0",
            "genre:cosmology:0",
            "genre:geography:0",
            "genre:faction:guild",
        ]

    def test_deterministic_across_calls(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="First era of kings and queens.\n\nSecond era of empires stretching across the continent.",
            cosmology="The cosmos is a living thing that breathes.",
            factions=[_make_faction("A", "Desc A"), _make_faction("B", "Desc B")],
        )
        result1 = chunk_lore(lore)
        result2 = chunk_lore(lore)
        assert [f.id for f in result1] == [f.id for f in result2]
        assert [f.content for f in result1] == [f.content for f in result2]

    def test_faction_order_matches_input(self):
        from sidequest.lore.chunker import chunk_lore

        factions = [
            _make_faction("Zebra Clan", "Last alphabetically"),
            _make_faction("Alpha Order", "First alphabetically"),
        ]
        lore = _make_lore(factions=factions)
        result = chunk_lore(lore)
        assert result[0].id == "genre:faction:zebra-clan"
        assert result[1].id == "genre:faction:alpha-order"

    def test_history_chunks_in_paragraph_order(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="First era of prosperity and growth.\n\nSecond era of decline and famine.\n\nThird era of rebirth and renewal."
        )
        result = chunk_lore(lore)
        assert result[0].id == "genre:history:0"
        assert "First era" in result[0].content
        assert result[1].id == "genre:history:1"
        assert "Second era" in result[1].content
        assert result[2].id == "genre:history:2"
        assert "Third era" in result[2].content


# ===========================================================================
# AC9: Metadata dict is populated correctly
# ===========================================================================


class TestAC9Metadata:
    """Metadata: {'field': field_name} for text, {'field': 'faction', 'disposition': ...} for factions."""

    def test_history_metadata(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(history="A long paragraph about the founding of the realm.")
        result = chunk_lore(lore)
        assert result[0].metadata == {"field": "history"}

    def test_cosmology_metadata(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(cosmology="The stars burn with ancient fire above.")
        result = chunk_lore(lore)
        assert result[0].metadata == {"field": "cosmology"}

    def test_geography_metadata(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(geography="The great river flows east to the sea forever.")
        result = chunk_lore(lore)
        assert result[0].metadata == {"field": "geography"}

    def test_faction_metadata_with_disposition(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("Guard", "Soldiers", "hostile")]
        )
        result = chunk_lore(lore)
        assert result[0].metadata == {"field": "faction", "disposition": "hostile"}

    def test_faction_default_disposition_in_metadata(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[Faction(name="Neutral Folk", description="Common people")]
        )
        result = chunk_lore(lore)
        assert result[0].metadata == {"field": "faction", "disposition": "neutral"}


# ===========================================================================
# Rule enforcement: Python review checklist
# ===========================================================================


class TestRuleEnforcement:
    """Tests enforcing project rules from the Python review checklist."""

    def test_chunk_lore_has_type_annotations(self):
        """Rule #3: Public functions must have type annotations."""
        import inspect
        from sidequest.lore.chunker import chunk_lore

        sig = inspect.signature(chunk_lore)
        # Parameter 'lore' must be annotated
        assert sig.parameters["lore"].annotation != inspect.Parameter.empty
        # Return type must be annotated
        assert sig.return_annotation != inspect.Signature.empty

    def test_no_mutable_default_in_signature(self):
        """Rule #2: No mutable default arguments."""
        import inspect
        from sidequest.lore.chunker import chunk_lore

        sig = inspect.signature(chunk_lore)
        for name, param in sig.parameters.items():
            if param.default is not inspect.Parameter.empty:
                assert not isinstance(param.default, (list, dict, set)), (
                    f"Parameter {name} has mutable default {type(param.default)}"
                )

    def test_score_is_zero(self):
        """AC8 (implicit): All fragments start with score 0.0."""
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="A paragraph long enough to stand on its own easily.",
            factions=[_make_faction()],
        )
        result = chunk_lore(lore)
        for frag in result:
            assert frag.score == 0.0


# ===========================================================================
# Edge cases
# ===========================================================================


class TestEdgeCases:
    """Edge cases beyond the ACs — paranoid testing."""

    def test_single_newline_does_not_split(self):
        """Single newlines within a paragraph should not split."""
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="Line one of a paragraph that spans.\nLine two of the same paragraph continuing."
        )
        result = chunk_lore(lore)
        assert len(result) == 1

    def test_triple_newline_splits(self):
        """Triple newlines should split (they contain a double-newline)."""
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="First long paragraph about the old world.\n\n\nSecond long paragraph about the new world."
        )
        result = chunk_lore(lore)
        assert len(result) == 2

    def test_empty_faction_list(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="Some long history about the ancient realm.",
            factions=[],
        )
        result = chunk_lore(lore)
        assert all(f.metadata.get("field") != "faction" for f in result)

    def test_faction_with_empty_description(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[Faction(name="Mystery Guild", description="", disposition="unknown")]
        )
        result = chunk_lore(lore)
        assert result[0].content == "Mystery Guild:  (disposition: unknown)"

    def test_lore_with_extra_fields_ignored(self):
        """Lore has extra='allow' — chunker should only process known fields."""
        from sidequest.lore.chunker import chunk_lore

        lore = Lore(
            world_name="Test",
            history="A long paragraph about the realm's history.",
            cosmology="",
            geography="",
            factions=[],
            custom_field="should be ignored",
        )
        result = chunk_lore(lore)
        # Only history fragment, no fragment for custom_field
        assert len(result) == 1
        assert result[0].id == "genre:history:0"

    def test_content_is_stripped(self):
        """Whitespace around chunks should be stripped."""
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            history="  First paragraph with leading whitespace.  \n\n  Second paragraph also padded.  "
        )
        result = chunk_lore(lore)
        for frag in result:
            assert frag.content == frag.content.strip()

    def test_unicode_in_faction_name(self):
        from sidequest.lore.chunker import chunk_lore

        lore = _make_lore(
            factions=[_make_faction("Résistance Éternelle", "French rebels")]
        )
        result = chunk_lore(lore)
        # Accented chars are alphanumeric — should be kept
        assert "rsistance" in result[0].id or "résistance" in result[0].id
