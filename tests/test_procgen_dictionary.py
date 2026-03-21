"""Tests for procgen dictionary mapping (English -> fantasy words)."""

import random

from sidequest.procgen.markov import MarkovChain, generate_dictionary
from sidequest.procgen.names import translate_word_list


def _trained_chain(seed: int = 42) -> MarkovChain:
    """Return a MarkovChain trained on sample text for testing."""
    rng = random.Random(seed)
    chain = MarkovChain(lookback=2, rng=rng)
    # Train on enough text to produce varied output
    chain.train(
        "kaelin morvaine solara theron zareth kova sindara"
        " pelara torvaine asharen delvara quorin"
        " maelith sendara korvaine thuranel galadri"
    )
    return chain


def test_generate_dictionary_produces_unique_mappings():
    chain = _trained_chain()
    words = ["forge", "river", "gate", "shrine", "caldera"]
    result = generate_dictionary(chain, words)

    fantasy_words = list(result.values())
    assert len(fantasy_words) == len(set(fantasy_words)), "Fantasy words must be unique"


def test_generate_dictionary_all_words_mapped():
    chain = _trained_chain()
    words = ["forge", "river", "gate"]
    result = generate_dictionary(chain, words)

    for word in words:
        assert word in result, f"'{word}' should be mapped in dictionary"


def test_translate_word_list_replaces_known_words():
    dictionary = {"forge": "tokū", "river": "kassei", "gate": "morvaine"}
    word_list = ["forge", "river", "gate"]

    translated = translate_word_list(word_list, dictionary)

    assert translated == ["tokū", "kassei", "morvaine"]


def test_translate_word_list_preserves_unknown_words():
    dictionary = {"forge": "tokū"}
    word_list = ["forge", "mountain", "shrine"]

    translated = translate_word_list(word_list, dictionary)

    assert translated == ["tokū", "mountain", "shrine"]
