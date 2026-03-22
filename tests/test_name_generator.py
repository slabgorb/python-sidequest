"""Tests for the template-based name generator."""

import random

import pytest

from sidequest.procgen.markov import MarkovChain
from sidequest.procgen.names import NameGenerator, SlotGenerator, build_from_culture


ENGLISH_WORDS = """
alexander benjamin caroline dorothea elizabeth
frederick gabriella henrietta isabella josephine
"""

FRENCH_WORDS = """
monsieur madame bonjour merci bienvenue chateau
jardin fontaine montagne riviere lumiere
"""


def _trained_chain(text: str, lookback: int = 2, seed: int = 42) -> MarkovChain:
    chain = MarkovChain(lookback=lookback, rng=random.Random(seed))
    chain.train(text)
    return chain


class TestSlotGenerator:
    def test_static_word_list(self):
        rng = random.Random(42)
        slot = SlotGenerator(word_list=["grey", "silver", "dark"], rng=rng)
        word = slot.generate()
        assert word in ["grey", "silver", "dark"]

    def test_markov_slot(self):
        chain = _trained_chain(ENGLISH_WORDS)
        slot = SlotGenerator(chain=chain, min_length=2, rng=random.Random(42))
        word = slot.generate()
        assert isinstance(word, str)
        assert len(word) > 0

    def test_blended_corpus(self):
        """Corpora trained into one chain blend at character level."""
        chain = MarkovChain(lookback=2, rng=random.Random(42))
        chain.train(ENGLISH_WORDS)
        chain.train(FRENCH_WORDS)
        slot = SlotGenerator(chain=chain, min_length=2, rng=random.Random(42))
        words = [slot.generate() for _ in range(50)]
        assert len(words) == 50
        assert all(isinstance(w, str) for w in words)

    def test_empty_slot_returns_empty(self):
        slot = SlotGenerator()
        assert slot.generate() == ""


class TestNameGenerator:
    def test_simple_pattern(self):
        rng = random.Random(42)
        gen = NameGenerator(
            slots={
                "given_name": SlotGenerator(
                    word_list=["kael", "mira", "thorne"], rng=rng
                ),
                "family_name": SlotGenerator(
                    word_list=["blackwood", "greymoor", "ashvale"], rng=rng
                ),
            },
            person_patterns=["{given_name} {family_name}"],
            rng=rng,
        )
        name = gen.generate_person()
        parts = name.split()
        assert len(parts) == 2
        assert parts[0] in ["Kael", "Mira", "Thorne"]
        assert parts[1] in ["Blackwood", "Greymoor", "Ashvale"]

    def test_literal_words_preserved(self):
        rng = random.Random(42)
        gen = NameGenerator(
            slots={
                "given_name": SlotGenerator(word_list=["kael"], rng=rng),
                "family_name": SlotGenerator(word_list=["morvaine"], rng=rng),
            },
            person_patterns=["{given_name} de {family_name}"],
            rng=rng,
        )
        name = gen.generate_person()
        assert name == "Kael de Morvaine"

    def test_patronymic_pattern(self):
        rng = random.Random(42)
        gen = NameGenerator(
            slots={
                "given_name": SlotGenerator(word_list=["bjorn"], rng=rng),
                "patronymic": SlotGenerator(word_list=["erik"], rng=rng),
            },
            person_patterns=["{given_name} {patronymic}son"],
            rng=rng,
        )
        name = gen.generate_person()
        assert name == "Bjorn Erikson"

    def test_place_pattern(self):
        rng = random.Random(42)
        gen = NameGenerator(
            slots={
                "adjective": SlotGenerator(
                    word_list=["grey", "silver", "dark"], rng=rng
                ),
                "place_noun": SlotGenerator(
                    word_list=["hollow", "ford", "keep"], rng=rng
                ),
            },
            place_patterns=["{adjective} {place_noun}"],
            rng=rng,
        )
        name = gen.generate_place()
        parts = name.split()
        assert len(parts) == 2

    def test_multiple_patterns_random_selection(self):
        rng = random.Random(42)
        gen = NameGenerator(
            slots={
                "given_name": SlotGenerator(word_list=["kael"], rng=rng),
                "family_name": SlotGenerator(word_list=["grey"], rng=rng),
                "patronymic": SlotGenerator(word_list=["morveth"], rng=rng),
            },
            person_patterns=[
                "{given_name} {family_name}",
                "{given_name} {patronymic}son",
            ],
            rng=rng,
        )
        # Generate many names — should see both patterns
        names = [gen.generate_person() for _ in range(20)]
        patterns_seen = set()
        for n in names:
            if "son" in n.lower():
                patterns_seen.add("patronymic")
            else:
                patterns_seen.add("family")
        assert len(patterns_seen) == 2

    def test_no_patterns_raises(self):
        gen = NameGenerator(slots={})
        with pytest.raises(ValueError, match="No person patterns"):
            gen.generate_person()
        with pytest.raises(ValueError, match="No place patterns"):
            gen.generate_place()

    def test_explicit_pattern_override(self):
        rng = random.Random(42)
        gen = NameGenerator(
            slots={
                "given_name": SlotGenerator(word_list=["kael"], rng=rng),
                "family_name": SlotGenerator(word_list=["grey"], rng=rng),
            },
            person_patterns=["{given_name} {family_name}"],
            rng=rng,
        )
        # Override with a custom pattern
        name = gen.generate_person(pattern="{given_name} the {family_name}")
        assert "the" in name.lower()

    def test_with_markov_chains(self):
        """Full integration: Markov-generated words in templates."""
        rng = random.Random(42)
        chain = _trained_chain(ENGLISH_WORDS, seed=42)
        gen = NameGenerator(
            slots={
                "given_name": SlotGenerator(chain=chain, min_length=2, rng=rng),
                "family_name": SlotGenerator(
                    word_list=["blackwood", "ashvale"], rng=rng
                ),
            },
            person_patterns=["{given_name} {family_name}"],
            rng=rng,
        )
        name = gen.generate_person()
        parts = name.split()
        assert len(parts) == 2
        # First part is Markov-generated, second from word list
        assert parts[1] in ["Blackwood", "Ashvale"]


class TestBuildFromCulture:
    """Test the factory function with a mock CultureConfig-like object."""

    def test_build_from_culture_with_corpus(self, tmp_path):
        """Build a generator from culture config with corpus files."""
        # Create a corpus file
        corpus_dir = tmp_path / "corpus"
        corpus_dir.mkdir()
        (corpus_dir / "english.txt").write_text(ENGLISH_WORDS)

        # Create a minimal culture-like object
        culture = _MockCulture(
            slots={
                "given_name": _MockSlot(
                    corpora=[_MockCorpusRef("english.txt", 1.0)],
                    word_list=[],
                    lookback=2,
                ),
                "family_name": _MockSlot(
                    corpora=[],
                    word_list=["blackwood", "ashvale"],
                    lookback=2,
                ),
            },
            person_patterns=["{given_name} {family_name}"],
            place_patterns=[],
        )

        gen = build_from_culture(culture, corpus_dir, rng=random.Random(42))
        name = gen.generate_person()
        parts = name.split()
        assert len(parts) == 2

    def test_missing_corpus_raises(self, tmp_path):
        corpus_dir = tmp_path / "corpus"
        corpus_dir.mkdir()

        culture = _MockCulture(
            slots={
                "given_name": _MockSlot(
                    corpora=[_MockCorpusRef("nonexistent.txt", 1.0)],
                    word_list=[],
                    lookback=2,
                ),
            },
            person_patterns=["{given_name}"],
            place_patterns=[],
        )

        with pytest.raises(FileNotFoundError, match="nonexistent.txt"):
            build_from_culture(culture, corpus_dir)

    def test_chain_cache_reuses_trained_chains(self, tmp_path):
        """Same corpus + lookback should reuse cached chain."""
        corpus_dir = tmp_path / "corpus"
        corpus_dir.mkdir()
        (corpus_dir / "english.txt").write_text(ENGLISH_WORDS)

        culture = _MockCulture(
            slots={
                "given_name": _MockSlot(
                    corpora=[_MockCorpusRef("english.txt", 1.0)],
                    word_list=[],
                    lookback=2,
                ),
                "family_name": _MockSlot(
                    corpora=[_MockCorpusRef("english.txt", 1.0)],
                    word_list=[],
                    lookback=2,
                ),
            },
            person_patterns=["{given_name} {family_name}"],
            place_patterns=[],
        )

        cache: dict = {}
        build_from_culture(culture, corpus_dir, rng=random.Random(42), chain_cache=cache)
        # Only one chain trained for ("english.txt", 2)
        assert len(cache) == 1
        assert ("english.txt", 2) in cache


# --- Mock objects to avoid coupling tests to genre pack models ---


class _MockCorpusRef:
    def __init__(self, corpus: str, weight: float):
        self.corpus = corpus
        self.weight = weight


class _MockSlot:
    def __init__(
        self, corpora: list, word_list: list[str], lookback: int = 2
    ):
        self.corpora = corpora
        self.word_list = word_list
        self.lookback = lookback


class _MockCulture:
    def __init__(
        self,
        slots: dict[str, _MockSlot],
        person_patterns: list[str],
        place_patterns: list[str],
    ):
        self.slots = slots
        self.person_patterns = person_patterns
        self.place_patterns = place_patterns
