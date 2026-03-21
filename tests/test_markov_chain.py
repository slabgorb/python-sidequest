"""Tests for the Markov chain word generator."""

import random

import pytest

from sidequest.procgen.markov import MarkovChain


# A small but sufficient training corpus — English-ish words
TRAINING_WORDS = """
alexander benjamin caroline dorothea elizabeth
frederick gabriella henrietta isabella josephine
katherine leonidas magdalena nathaniel octavian
penelope quintessence reginald sebastian theodore
valentine wellington xavier yolanda zachariah
"""

FRENCH_WORDS = """
monsieur madame bonjour merci bienvenue chateau
jardin fontaine montagne riviere lumiere
histoire bibliotheque magnifique extraordinaire
"""


class TestMarkovChain:
    def test_make_word_returns_string(self):
        chain = MarkovChain(lookback=2)
        chain.train(TRAINING_WORDS)
        word = chain.make_word()
        assert isinstance(word, str)
        assert len(word) > 0

    def test_make_word_produces_lowercase(self):
        chain = MarkovChain(lookback=2)
        chain.train(TRAINING_WORDS)
        for _ in range(20):
            word = chain.make_word()
            assert word == word.lower()

    def test_deterministic_with_seed(self):
        words1 = []
        words2 = []
        for seed_val in [42]:
            for word_list in [words1, words2]:
                chain = MarkovChain(lookback=2, rng=random.Random(seed_val))
                chain.train(TRAINING_WORDS)
                word_list.extend(chain.make_word() for _ in range(10))
        assert words1 == words2

    def test_different_seeds_produce_different_words(self):
        chains = []
        for seed_val in [1, 2]:
            chain = MarkovChain(lookback=2, rng=random.Random(seed_val))
            chain.train(TRAINING_WORDS)
            chains.append([chain.make_word() for _ in range(20)])
        # Not all words should be the same
        assert chains[0] != chains[1]

    def test_lookback_2_produces_words(self):
        chain = MarkovChain(lookback=2, rng=random.Random(42))
        chain.train(TRAINING_WORDS)
        words = chain.make_words(10)
        assert len(words) == 10
        assert all(isinstance(w, str) for w in words)

    def test_lookback_3_produces_words(self):
        chain = MarkovChain(lookback=3, rng=random.Random(42))
        chain.train(TRAINING_WORDS)
        words = chain.make_words(10)
        assert len(words) == 10

    def test_unicode_filtering(self):
        """Punctuation, numbers, and special chars should be stripped."""
        chain = MarkovChain(lookback=2, rng=random.Random(42))
        chain.train("hello! world? 123 café résumé naïve")
        word = chain.make_word()
        assert isinstance(word, str)
        # All generated characters should be letters
        assert all(c.isalpha() for c in word)

    def test_empty_chain_raises(self):
        chain = MarkovChain(lookback=2)
        with pytest.raises(RuntimeError, match="no training data"):
            chain.make_word()

    def test_make_words_respects_length_bounds(self):
        chain = MarkovChain(lookback=2, rng=random.Random(42))
        chain.train(TRAINING_WORDS)
        words = chain.make_words(10, min_length=3, max_length=8)
        assert all(3 <= len(w) <= 8 for w in words)

    def test_make_words_returns_unique(self):
        chain = MarkovChain(lookback=2, rng=random.Random(42))
        chain.train(TRAINING_WORDS)
        words = chain.make_words(20)
        assert len(words) == len(set(words))

    def test_gutenberg_stripping(self):
        """train_file should skip Gutenberg front matter."""
        gutenberg_text = """The Project Gutenberg EBook of Something
        Produced by Someone

        *** START OF THE PROJECT GUTENBERG EBOOK ***

        alexander benjamin caroline dorothea elizabeth
        frederick gabriella henrietta isabella josephine

        *** END OF THE PROJECT GUTENBERG EBOOK ***

        More legal stuff down here that should be ignored.
        """
        chain = MarkovChain(lookback=2, rng=random.Random(42))
        chain.train_file(gutenberg_text)
        words = chain.make_words(5)
        assert len(words) == 5

    def test_train_file_without_gutenberg_markers(self):
        """Plain text without Gutenberg markers should train normally."""
        chain = MarkovChain(lookback=2, rng=random.Random(42))
        chain.train_file(TRAINING_WORDS)
        words = chain.make_words(5)
        assert len(words) == 5

    def test_reject_words_filtered(self):
        """Words in reject set should not appear in make_words output."""
        chain = MarkovChain(lookback=2, rng=random.Random(42))
        chain.train(TRAINING_WORDS)
        # Generate some words first to know what we'd get
        baseline = chain.make_words(20, min_length=3)
        # Now reject some of them
        chain2 = MarkovChain(lookback=2, rng=random.Random(42))
        chain2.train(TRAINING_WORDS)
        for w in baseline[:5]:
            chain2.reject_words.add(w)
        filtered = chain2.make_words(20, min_length=3)
        for w in baseline[:5]:
            assert w not in filtered

    def test_load_reject_file(self, tmp_path):
        """load_reject_file should populate reject_words."""
        reject_file = tmp_path / "reject.txt"
        reject_file.write_text("hello\nworld\ntest\n")
        chain = MarkovChain(lookback=2)
        chain.load_reject_file(reject_file)
        assert "hello" in chain.reject_words
        assert "world" in chain.reject_words
        assert "test" in chain.reject_words

    def test_different_corpora_produce_different_character(self):
        """French and English corpora should produce different-sounding words."""
        rng_seed = 42

        en_chain = MarkovChain(lookback=2, rng=random.Random(rng_seed))
        en_chain.train(TRAINING_WORDS)
        en_words = en_chain.make_words(20)

        fr_chain = MarkovChain(lookback=2, rng=random.Random(rng_seed))
        fr_chain.train(FRENCH_WORDS)
        fr_words = fr_chain.make_words(20)

        # The word sets should be mostly different
        overlap = set(en_words) & set(fr_words)
        assert len(overlap) < len(en_words) // 2
