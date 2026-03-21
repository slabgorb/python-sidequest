"""Tests for culture configuration in genre packs."""

import random
from pathlib import Path

import pytest

from sidequest.genre import GenrePackLoader
from sidequest.genre.models import CultureConfig, CorpusRef, NamingSlot
from sidequest.procgen.names import build_from_culture

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"
LOW_FANTASY_DIR = Path(__file__).parent.parent / "genre_packs"


class TestCultureModels:
    def test_culture_config_validates(self):
        config = CultureConfig(
            name="TestCulture",
            description="A test culture",
            slots={
                "given_name": NamingSlot(
                    corpora=[CorpusRef(corpus="english.txt", weight=1.0)],
                    lookback=2,
                )
            },
            person_patterns=["{given_name}"],
        )
        assert config.name == "TestCulture"
        assert len(config.slots) == 1

    def test_culture_config_defaults(self):
        config = CultureConfig(name="Minimal")
        assert config.description == ""
        assert config.slots == {}
        assert config.person_patterns == []
        assert config.place_patterns == []

    def test_naming_slot_defaults(self):
        slot = NamingSlot()
        assert slot.corpora == []
        assert slot.word_list == []
        assert slot.lookback == 2

    def test_corpus_ref_defaults(self):
        ref = CorpusRef(corpus="english.txt")
        assert ref.weight == 1.0


class TestCultureLoading:
    def test_cultures_loaded_from_fixture(self):
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")
        assert len(pack.cultures) == 1
        assert pack.cultures[0].name == "TestCulture"
        assert "given_name" in pack.cultures[0].slots
        assert "family_name" in pack.cultures[0].slots

    def test_no_cultures_defaults_to_empty(self):
        """A pack without cultures.yaml should default to empty list."""
        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR)
        # Use low_fantasy but temporarily remove cultures to test default
        # Instead, test via model directly — a GenrePack without cultures field
        from sidequest.genre.models import GenrePack, PackMeta, Lore, RulesConfig, PromptExtensions
        pack = GenrePack(
            meta=PackMeta(name="test", version="0.1.0", description="test", min_sidequest_version="0.1.0"),
            lore=Lore(world_name="Test"),
            rules=RulesConfig(tone="test", lethality="low", magic_level="low"),
            prompts=PromptExtensions(),
        )
        assert pack.cultures == []

    def test_low_fantasy_cultures_load(self):
        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR)
        pack = loader.load("low_fantasy")
        assert len(pack.cultures) >= 2
        culture_names = {c.name for c in pack.cultures}
        assert "Brevonne" in culture_names
        assert "Nordmark" in culture_names

    def test_missing_corpus_file_raises(self, tmp_path):
        """Referencing a nonexistent corpus file should fail at load time."""
        pack_dir = tmp_path / "bad_pack"
        pack_dir.mkdir()

        # Minimal required files with correct field names
        (pack_dir / "pack.yaml").write_text(
            "name: bad_pack\nversion: 0.1.0\n"
            "description: test\nmin_sidequest_version: 0.1.0\n"
        )
        (pack_dir / "lore.yaml").write_text(
            "world_name: TestWorld\n"
        )
        (pack_dir / "rules.yaml").write_text(
            "tone: test\nlethality: low\nmagic_level: low\n"
        )
        (pack_dir / "prompts.yaml").write_text(
            "narrator: test\nnpc: test\n"
            "combat: test\nworld_state: test\n"
        )
        (pack_dir / "cultures.yaml").write_text(
            "- name: BadCulture\n"
            "  slots:\n"
            "    given_name:\n"
            "      corpora:\n"
            "        - corpus: nonexistent.txt\n"
        )

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises(FileNotFoundError, match="nonexistent.txt"):
            loader.load("bad_pack")


class TestCultureIntegration:
    def test_build_generator_from_loaded_culture(self):
        """End-to-end: load genre pack, build name generator, generate names."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")

        culture = pack.cultures[0]
        corpus_dir = FIXTURES_DIR / "test_pack" / "corpus"

        gen = build_from_culture(culture, corpus_dir, rng=random.Random(42))
        name = gen.generate_person()
        parts = name.split()
        assert len(parts) == 2
        # Family name should come from word list
        assert parts[1].lower() in ["blackwood", "ashvale", "greymoor"]

    def test_low_fantasy_cultures_generate_names(self):
        """All low_fantasy cultures should produce names."""
        loader = GenrePackLoader(genre_packs_dir=LOW_FANTASY_DIR)
        pack = loader.load("low_fantasy")
        corpus_dir = LOW_FANTASY_DIR / "low_fantasy" / "corpus"

        for culture in pack.cultures:
            gen = build_from_culture(culture, corpus_dir, rng=random.Random(42))
            name = gen.generate_person()
            assert isinstance(name, str)
            assert len(name) > 0
