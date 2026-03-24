"""Tests for lore hook weaving — minimum anchors for all creation modes.

Story 18-14: Ensure every character exits creation with at least one faction
connection, one named NPC relationship, and one location anchor, regardless
of creation mode. Validate at build() time and index anchors into RAG pipeline.

Acceptance criteria:
  AC1: Mode 1 (Scene-Based) derives anchors from scene choice branching
  AC2: Mode 2 (Guided Conversation) extracts anchors from conversation turns
  AC3: Mode 3 (Freeform Agent Lore Weaving) generates anchors from freeform input
  AC4: Validation & Recovery at build() time — prompt for missing anchors
  AC5: RAG Indexing — anchors indexed into lore pipeline
  AC6: Test Coverage — unit + integration for all modes and RAG
"""

import asyncio

import pytest

from sidequest.game.character import Character, HookType, NarrativeHook
from sidequest.game.character_builder import (
    BuilderIncompleteError,
    BuilderState,
    CharacterBuilder,
    CreationMode,
)
from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    Faction,
    GenrePack,
    Lore,
    NpcArchetype,
    PackMeta,
    PromptExtensions,
    RulesConfig,
)
from sidequest.lore.models import LoreFragment, VALID_SOURCES


# ---------------------------------------------------------------------------
# Anchor type constants — the three required lore anchors
# ---------------------------------------------------------------------------

ANCHOR_FACTION = "faction"
ANCHOR_NPC = "npc_relationship"
ANCHOR_LOCATION = "location"

REQUIRED_ANCHOR_TYPES = frozenset({ANCHOR_FACTION, ANCHOR_NPC, ANCHOR_LOCATION})


# ---------------------------------------------------------------------------
# Fixtures — genre packs with factions, NPCs, and locations for anchor testing
# ---------------------------------------------------------------------------


def _anchor_test_lore() -> Lore:
    """Lore with factions, geography, and named locations for anchor derivation."""
    return Lore(
        world_name="Thornvale",
        history="The Thornvale Compact held three kingdoms together for a century.",
        factions=[
            Faction(name="The Iron Circle", description="Militant guild of smiths and siege engineers.", disposition="neutral"),
            Faction(name="Verdant Covenant", description="Druidic caretakers of the old forests.", disposition="wary"),
        ],
        cosmology="Magic seeps from the roots of the World Tree.",
        geography="Dense forests to the north, salt flats to the south, the Free City of Miravar at the crossroads.",
    )


def _anchor_test_scenes() -> list[CharCreationScene]:
    """Scenes designed to produce all three anchor types through structured choices."""
    return [
        CharCreationScene(
            id="homeland",
            title="Where Is Home?",
            narration="The firelight catches your eyes as you recall your homeland.",
            choices=[
                CharCreationChoice(
                    label="The Free City of Miravar",
                    description="You grew up in Miravar's bustling markets and winding alleys.",
                    mechanical_effects={
                        "race_hint": "Human",
                        "location_anchor": "Free City of Miravar",
                    },
                ),
                CharCreationChoice(
                    label="The Northern Thornwood",
                    description="You were raised among the ancient trees of the Thornwood.",
                    mechanical_effects={
                        "race_hint": "Elf",
                        "location_anchor": "Thornwood",
                    },
                ),
            ],
        ),
        CharCreationScene(
            id="allegiance",
            title="Who Claims Your Loyalty?",
            narration="Every soul in Thornvale owes allegiance to someone.",
            choices=[
                CharCreationChoice(
                    label="The Iron Circle",
                    description="You joined the Iron Circle as an apprentice and never left.",
                    mechanical_effects={
                        "class_hint": "Fighter",
                        "faction_anchor": "The Iron Circle",
                    },
                ),
                CharCreationChoice(
                    label="The Verdant Covenant",
                    description="The Covenant took you in when no one else would.",
                    mechanical_effects={
                        "class_hint": "Ranger",
                        "faction_anchor": "Verdant Covenant",
                    },
                ),
            ],
        ),
        CharCreationScene(
            id="bond",
            title="Who Matters Most?",
            narration="One name rises above all others when you think of trust.",
            choices=[
                CharCreationChoice(
                    label="Kael the Steady",
                    description="Kael pulled you from the river when you were ten. You've been inseparable since.",
                    mechanical_effects={
                        "relationship": "sworn_companion",
                        "npc_anchor": "Kael the Steady",
                    },
                ),
                CharCreationChoice(
                    label="Maren Ashveil",
                    description="Maren taught you everything worth knowing and vanished one winter night.",
                    mechanical_effects={
                        "relationship": "lost_mentor",
                        "npc_anchor": "Maren Ashveil",
                    },
                ),
            ],
        ),
        CharCreationScene(
            id="confirmation",
            title="The Story So Far",
            narration="You step out into the cold air.",
            choices=[],
            allows_freeform=False,
        ),
    ]


def _anchor_test_genre_pack(
    scenes: list[CharCreationScene] | None = None,
    lore: Lore | None = None,
) -> GenrePack:
    """Build a genre pack with factions, NPCs, and locations for anchor testing."""
    return GenrePack(
        meta=PackMeta(name="anchor_test", version="1.0.0", description="Anchor test pack"),
        lore=lore or _anchor_test_lore(),
        rules=RulesConfig(
            allowed_classes=["Fighter", "Ranger", "Rogue"],
            allowed_races=["Human", "Elf", "Dwarf"],
        ),
        prompts=PromptExtensions(),
        char_creation=scenes or _anchor_test_scenes(),
    )


def _no_anchor_scenes() -> list[CharCreationScene]:
    """Scenes that produce hooks but NO lore anchors (faction, NPC, location)."""
    return [
        CharCreationScene(
            id="personality",
            title="Your Nature",
            narration="What kind of soul are you?",
            choices=[
                CharCreationChoice(
                    label="Cautious",
                    description="You think twice before acting.",
                    mechanical_effects={"personality_trait": "Cautious"},
                ),
            ],
        ),
        CharCreationScene(
            id="goal",
            title="Your Drive",
            narration="What pushes you forward?",
            choices=[
                CharCreationChoice(
                    label="Revenge",
                    description="Someone wronged you.",
                    mechanical_effects={"goals": "revenge"},
                ),
            ],
        ),
        CharCreationScene(
            id="confirmation",
            title="Confirm",
            narration="Done.",
            choices=[],
            allows_freeform=False,
        ),
    ]


@pytest.fixture
def anchor_pack() -> GenrePack:
    return _anchor_test_genre_pack()


@pytest.fixture
def no_anchor_pack() -> GenrePack:
    return _anchor_test_genre_pack(scenes=_no_anchor_scenes())


def _build_through_scenes(
    builder: CharacterBuilder,
    choices: list[int] | None = None,
) -> None:
    """Start and apply choices through all content scenes."""
    builder.start()
    content_scenes = [s for s in builder.scenes if s.choices or s.allows_freeform]
    if choices is None:
        choices = [0] * len(content_scenes)
    for idx in choices:
        builder.apply_choice(idx)


# ---------------------------------------------------------------------------
# AC1: Mode 1 (Scene-Based) — derive anchors from scene choice branching
# ---------------------------------------------------------------------------


class TestMode1AnchorDerivation:
    """Scene-based creation (QUICK_START) should derive all three anchor types."""

    def test_scene_choice_produces_faction_anchor(self, anchor_pack: GenrePack) -> None:
        """Choosing a faction-affiliated scene should create a faction anchor."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        anchors = builder.get_lore_anchors()
        faction_anchors = [a for a in anchors if a["type"] == ANCHOR_FACTION]
        assert len(faction_anchors) >= 1
        assert faction_anchors[0]["name"] == "The Iron Circle"

    def test_scene_choice_produces_npc_anchor(self, anchor_pack: GenrePack) -> None:
        """Choosing a bond scene should create a named NPC relationship anchor."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        anchors = builder.get_lore_anchors()
        npc_anchors = [a for a in anchors if a["type"] == ANCHOR_NPC]
        assert len(npc_anchors) >= 1
        assert npc_anchors[0]["name"] == "Kael the Steady"

    def test_scene_choice_produces_location_anchor(self, anchor_pack: GenrePack) -> None:
        """Choosing a homeland scene should create a location anchor."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        anchors = builder.get_lore_anchors()
        location_anchors = [a for a in anchors if a["type"] == ANCHOR_LOCATION]
        assert len(location_anchors) >= 1
        assert "Miravar" in location_anchors[0]["name"]

    def test_all_three_anchors_present_after_full_scene_walkthrough(
        self, anchor_pack: GenrePack
    ) -> None:
        """Complete scene walkthrough should produce all three required anchor types."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        anchors = builder.get_lore_anchors()
        anchor_types = {a["type"] for a in anchors}
        assert REQUIRED_ANCHOR_TYPES.issubset(anchor_types)

    def test_second_choice_variant_produces_different_anchors(
        self, anchor_pack: GenrePack
    ) -> None:
        """Choosing second options should produce different but valid anchors."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder, choices=[1, 1, 1])
        anchors = builder.get_lore_anchors()
        anchor_types = {a["type"] for a in anchors}
        assert REQUIRED_ANCHOR_TYPES.issubset(anchor_types)
        # Verify they're the second-choice variants
        faction_anchors = [a for a in anchors if a["type"] == ANCHOR_FACTION]
        assert faction_anchors[0]["name"] == "Verdant Covenant"

    def test_anchor_has_source_scene_field(self, anchor_pack: GenrePack) -> None:
        """Each anchor should track which scene it came from."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        anchors = builder.get_lore_anchors()
        for anchor in anchors:
            assert "source_scene" in anchor
            assert isinstance(anchor["source_scene"], str)

    def test_revert_removes_anchor_from_reverted_scene(
        self, anchor_pack: GenrePack
    ) -> None:
        """Reverting a scene should remove its anchor."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        builder.start()
        builder.apply_choice(0)  # homeland → location anchor
        builder.apply_choice(0)  # allegiance → faction anchor
        anchors_before = builder.get_lore_anchors()
        faction_count = len([a for a in anchors_before if a["type"] == ANCHOR_FACTION])
        assert faction_count >= 1

        builder.revert_last_scene()
        anchors_after = builder.get_lore_anchors()
        faction_count_after = len([a for a in anchors_after if a["type"] == ANCHOR_FACTION])
        assert faction_count_after < faction_count


# ---------------------------------------------------------------------------
# AC2: Mode 2 (Guided Conversation) — extract anchors from dialogue turns
# ---------------------------------------------------------------------------


class TestMode2GuidedAnchors:
    """Guided conversation mode should extract anchors from dialogue turns."""

    def test_guided_mode_extracts_faction_from_conversation(
        self, anchor_pack: GenrePack
    ) -> None:
        """Guided mode should extract a faction anchor from conversation text."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.GUIDED)
        builder.start()
        builder.apply_guided_turn(
            "I've been a member of The Iron Circle since I was old enough to hold a hammer."
        )
        anchors = builder.get_lore_anchors()
        faction_anchors = [a for a in anchors if a["type"] == ANCHOR_FACTION]
        assert len(faction_anchors) >= 1
        assert "Iron Circle" in faction_anchors[0]["name"]

    def test_guided_mode_extracts_npc_from_conversation(
        self, anchor_pack: GenrePack
    ) -> None:
        """Guided mode should extract a named NPC relationship from conversation."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.GUIDED)
        builder.start()
        builder.apply_guided_turn(
            "My closest friend is Kael the Steady. He saved my life once."
        )
        anchors = builder.get_lore_anchors()
        npc_anchors = [a for a in anchors if a["type"] == ANCHOR_NPC]
        assert len(npc_anchors) >= 1
        assert "Kael" in npc_anchors[0]["name"]

    def test_guided_mode_extracts_location_from_conversation(
        self, anchor_pack: GenrePack
    ) -> None:
        """Guided mode should extract a location anchor from conversation."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.GUIDED)
        builder.start()
        builder.apply_guided_turn(
            "I grew up in the Free City of Miravar, on the east side near the docks."
        )
        anchors = builder.get_lore_anchors()
        location_anchors = [a for a in anchors if a["type"] == ANCHOR_LOCATION]
        assert len(location_anchors) >= 1
        assert "Miravar" in location_anchors[0]["name"]

    def test_guided_mode_multiple_turns_accumulate_anchors(
        self, anchor_pack: GenrePack
    ) -> None:
        """Multiple guided conversation turns should accumulate different anchors."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.GUIDED)
        builder.start()
        builder.apply_guided_turn("I'm from the Thornwood, deep in the northern forests.")
        builder.apply_guided_turn("I joined the Verdant Covenant three winters ago.")
        builder.apply_guided_turn("Maren Ashveil taught me to read the wind.")
        anchors = builder.get_lore_anchors()
        anchor_types = {a["type"] for a in anchors}
        assert REQUIRED_ANCHOR_TYPES.issubset(anchor_types)


# ---------------------------------------------------------------------------
# AC3: Mode 3 (Freeform Agent Lore Weaving) — agent-generated anchors
# ---------------------------------------------------------------------------


class TestMode3FreeformAnchors:
    """Freeform mode should use agent lore weaving to generate anchors."""

    def test_freeform_mode_derives_anchors_from_backstory(
        self, anchor_pack: GenrePack
    ) -> None:
        """Freeform input containing lore references should produce anchors."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.FREEFORM)
        builder.start()
        builder.apply_freeform(
            "I was born in Miravar to a family of Iron Circle blacksmiths. "
            "Kael the Steady was my childhood friend."
        )
        anchors = builder.get_lore_anchors()
        anchor_types = {a["type"] for a in anchors}
        assert ANCHOR_FACTION in anchor_types
        assert ANCHOR_NPC in anchor_types
        assert ANCHOR_LOCATION in anchor_types

    def test_freeform_mode_generates_missing_anchors_at_build(
        self, anchor_pack: GenrePack
    ) -> None:
        """Freeform mode should auto-generate missing anchors if backstory is sparse."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.FREEFORM)
        builder.start()
        builder.apply_freeform("I am a wanderer with no ties.")
        # Even sparse input should have anchors after build's validation step
        builder.set_name("Wanderer")
        builder.generate_stats()
        character = builder.build()
        anchors = character.lore_anchors
        anchor_types = {a["type"] for a in anchors}
        assert REQUIRED_ANCHOR_TYPES.issubset(anchor_types)

    def test_freeform_anchors_reference_genre_pack_entities(
        self, anchor_pack: GenrePack
    ) -> None:
        """Generated anchors should reference entities from the genre pack lore."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.FREEFORM)
        builder.start()
        builder.apply_freeform("I am a mysterious stranger.")
        builder.set_name("Stranger")
        builder.generate_stats()
        character = builder.build()
        anchors = character.lore_anchors
        # Faction anchor should match one of the genre pack factions
        faction_anchors = [a for a in anchors if a["type"] == ANCHOR_FACTION]
        pack_faction_names = {f.name for f in anchor_pack.lore.factions}
        assert any(a["name"] in pack_faction_names for a in faction_anchors)


# ---------------------------------------------------------------------------
# AC4: Validation & Recovery — build() validates and prompts for missing anchors
# ---------------------------------------------------------------------------


class TestAnchorValidation:
    """build() should validate all three anchor types exist and handle gaps."""

    def test_build_with_all_anchors_succeeds(self, anchor_pack: GenrePack) -> None:
        """build() should succeed when all three anchor types are present."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Thorin")
        builder.generate_stats()
        character = builder.build()
        assert isinstance(character, Character)
        anchors = character.lore_anchors
        anchor_types = {a["type"] for a in anchors}
        assert REQUIRED_ANCHOR_TYPES.issubset(anchor_types)

    def test_build_auto_fills_missing_faction_anchor(
        self, no_anchor_pack: GenrePack
    ) -> None:
        """build() should auto-fill a missing faction anchor from genre pack."""
        builder = CharacterBuilder(no_anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Nobody")
        builder.generate_stats()
        character = builder.build()
        anchors = character.lore_anchors
        faction_anchors = [a for a in anchors if a["type"] == ANCHOR_FACTION]
        assert len(faction_anchors) >= 1

    def test_build_auto_fills_missing_npc_anchor(
        self, no_anchor_pack: GenrePack
    ) -> None:
        """build() should auto-fill a missing NPC anchor from genre pack archetypes."""
        builder = CharacterBuilder(no_anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Nobody")
        builder.generate_stats()
        character = builder.build()
        anchors = character.lore_anchors
        npc_anchors = [a for a in anchors if a["type"] == ANCHOR_NPC]
        assert len(npc_anchors) >= 1

    def test_build_auto_fills_missing_location_anchor(
        self, no_anchor_pack: GenrePack
    ) -> None:
        """build() should auto-fill a missing location anchor from genre pack geography."""
        builder = CharacterBuilder(no_anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Nobody")
        builder.generate_stats()
        character = builder.build()
        anchors = character.lore_anchors
        location_anchors = [a for a in anchors if a["type"] == ANCHOR_LOCATION]
        assert len(location_anchors) >= 1

    def test_character_has_lore_anchors_attribute(self, anchor_pack: GenrePack) -> None:
        """Character model should have a lore_anchors field."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Test")
        builder.generate_stats()
        character = builder.build()
        assert hasattr(character, "lore_anchors")
        assert isinstance(character.lore_anchors, list)

    def test_anchor_dict_structure(self, anchor_pack: GenrePack) -> None:
        """Each lore anchor should have type, name, and source_scene keys."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Test")
        builder.generate_stats()
        character = builder.build()
        for anchor in character.lore_anchors:
            assert "type" in anchor
            assert "name" in anchor
            assert anchor["type"] in REQUIRED_ANCHOR_TYPES

    def test_get_missing_anchors_returns_absent_types(
        self, no_anchor_pack: GenrePack
    ) -> None:
        """get_missing_anchors() should return anchor types not yet present."""
        builder = CharacterBuilder(no_anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        missing = builder.get_missing_anchors()
        assert REQUIRED_ANCHOR_TYPES.issubset(set(missing))

    def test_get_missing_anchors_returns_empty_when_all_present(
        self, anchor_pack: GenrePack
    ) -> None:
        """get_missing_anchors() should return empty list when all anchors are present."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        missing = builder.get_missing_anchors()
        assert missing == []


# ---------------------------------------------------------------------------
# AC5: RAG Indexing — anchors indexed into lore pipeline
# ---------------------------------------------------------------------------


class TestAnchorRAGIndexing:
    """Lore anchors should be converted to LoreFragments and indexed into RAG."""

    def test_anchor_produces_lore_fragment(self, anchor_pack: GenrePack) -> None:
        """Each lore anchor should produce a LoreFragment for RAG indexing."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Thorin")
        builder.generate_stats()
        character = builder.build()
        fragments = character.to_lore_fragments()
        assert len(fragments) >= 3  # one per anchor type at minimum
        assert all(isinstance(f, LoreFragment) for f in fragments)

    def test_anchor_fragment_source_is_character_anchor(
        self, anchor_pack: GenrePack
    ) -> None:
        """LoreFragments from anchors should use 'character_anchor' as source."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Thorin")
        builder.generate_stats()
        character = builder.build()
        fragments = character.to_lore_fragments()
        for frag in fragments:
            assert frag.source == "character_anchor"

    def test_character_anchor_is_valid_lore_source(self) -> None:
        """'character_anchor' should be in VALID_SOURCES for LoreFragment."""
        assert "character_anchor" in VALID_SOURCES

    def test_anchor_fragment_contains_character_name(
        self, anchor_pack: GenrePack
    ) -> None:
        """LoreFragment content should reference the character's name."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Thorin")
        builder.generate_stats()
        character = builder.build()
        fragments = character.to_lore_fragments()
        # At least one fragment should mention the character name
        assert any("Thorin" in f.content for f in fragments)

    def test_anchor_fragment_contains_anchor_name(
        self, anchor_pack: GenrePack
    ) -> None:
        """LoreFragment content should reference the anchor entity name."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Thorin")
        builder.generate_stats()
        character = builder.build()
        fragments = character.to_lore_fragments()
        contents = " ".join(f.content for f in fragments)
        assert "Iron Circle" in contents
        assert "Kael" in contents
        assert "Miravar" in contents

    def test_anchor_fragment_has_metadata_with_anchor_type(
        self, anchor_pack: GenrePack
    ) -> None:
        """LoreFragment metadata should include the anchor type."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Thorin")
        builder.generate_stats()
        character = builder.build()
        fragments = character.to_lore_fragments()
        for frag in fragments:
            assert "anchor_type" in frag.metadata

    def test_anchor_fragment_id_is_deterministic(
        self, anchor_pack: GenrePack
    ) -> None:
        """Fragment IDs should be deterministic for the same character + anchor."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Thorin")
        builder.generate_stats()
        char1 = builder.build()
        frags1 = char1.to_lore_fragments()

        builder2 = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder2)
        builder2.set_name("Thorin")
        builder2.generate_stats()
        char2 = builder2.build()
        frags2 = char2.to_lore_fragments()

        ids1 = sorted(f.id for f in frags1)
        ids2 = sorted(f.id for f in frags2)
        assert ids1 == ids2

    def test_index_worker_receives_anchor_fragments(
        self, anchor_pack: GenrePack
    ) -> None:
        """LoreIndexWorker.enqueue should accept anchor-sourced fragments."""
        from sidequest.lore.worker import LoreIndexWorker

        enqueued = []

        async def fake_embed(text: str) -> list[float]:
            return [0.0] * 384

        worker = LoreIndexWorker(embed_fn=fake_embed)
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Thorin")
        builder.generate_stats()
        character = builder.build()

        fragments = character.to_lore_fragments()
        for frag in fragments:
            worker.enqueue(frag)  # should not raise

        assert worker._queue.qsize() >= 3


# ---------------------------------------------------------------------------
# AC6: Cross-mode anchor consistency
# ---------------------------------------------------------------------------


class TestCrossModeConsistency:
    """All three modes should produce structurally consistent anchors."""

    def test_mode1_anchors_have_same_structure_as_mode2(
        self, anchor_pack: GenrePack
    ) -> None:
        """Mode 1 and Mode 2 anchors should have the same dict structure."""
        # Mode 1
        builder1 = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder1)
        anchors1 = builder1.get_lore_anchors()

        # Mode 2 — apply guided turns
        builder2 = CharacterBuilder(anchor_pack, mode=CreationMode.GUIDED)
        builder2.start()
        builder2.apply_guided_turn("I'm from Miravar in the Free City.")
        builder2.apply_guided_turn("I serve the Iron Circle.")
        builder2.apply_guided_turn("Kael the Steady is my oldest friend.")
        anchors2 = builder2.get_lore_anchors()

        # Both should have the same key structure
        keys1 = set().union(*(a.keys() for a in anchors1))
        keys2 = set().union(*(a.keys() for a in anchors2))
        assert keys1 == keys2

    def test_all_modes_produce_indexable_fragments(
        self, anchor_pack: GenrePack
    ) -> None:
        """Characters from all three modes should produce valid LoreFragments."""
        for mode in (CreationMode.QUICK_START, CreationMode.GUIDED, CreationMode.FREEFORM):
            builder = CharacterBuilder(anchor_pack, mode=mode)
            builder.start()
            if mode == CreationMode.QUICK_START:
                for scene in builder.scenes:
                    if scene.choices:
                        builder.apply_choice(0)
            elif mode == CreationMode.GUIDED:
                builder.apply_guided_turn("I'm from Miravar, serve the Iron Circle, and know Kael.")
            elif mode == CreationMode.FREEFORM:
                builder.apply_freeform(
                    "Born in Miravar, raised by Iron Circle smiths, best friend is Kael the Steady."
                )
            builder.set_name(f"Test_{mode.value}")
            builder.generate_stats()
            character = builder.build()
            fragments = character.to_lore_fragments()
            assert len(fragments) >= 3, f"Mode {mode.value} should produce >= 3 fragments"
            assert all(isinstance(f, LoreFragment) for f in fragments)


# ---------------------------------------------------------------------------
# Edge cases and paranoia
# ---------------------------------------------------------------------------


class TestAnchorEdgeCases:
    """Edge cases and boundary conditions for lore anchor weaving."""

    def test_empty_genre_pack_factions_still_produces_faction_anchor(self) -> None:
        """Even with no factions in lore, build() should produce a faction anchor."""
        lore = Lore(world_name="Empty Land")
        pack = _anchor_test_genre_pack(lore=lore)
        builder = CharacterBuilder(pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Lonely")
        builder.generate_stats()
        character = builder.build()
        anchors = character.lore_anchors
        faction_anchors = [a for a in anchors if a["type"] == ANCHOR_FACTION]
        assert len(faction_anchors) >= 1

    def test_anchors_survive_serialization_roundtrip(
        self, anchor_pack: GenrePack
    ) -> None:
        """Anchors should survive builder serialize/deserialize."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        anchors_before = builder.get_lore_anchors()

        data = builder.to_dict()
        restored = CharacterBuilder.from_dict(data, anchor_pack)
        anchors_after = restored.get_lore_anchors()

        assert len(anchors_after) == len(anchors_before)
        for before, after in zip(anchors_before, anchors_after):
            assert before["type"] == after["type"]
            assert before["name"] == after["name"]

    def test_duplicate_faction_anchors_are_deduplicated(
        self, anchor_pack: GenrePack
    ) -> None:
        """If multiple scenes reference the same faction, only one anchor should exist."""
        scenes = [
            CharCreationScene(
                id="s1",
                title="S1",
                narration="S1",
                choices=[
                    CharCreationChoice(
                        label="Iron Circle Again",
                        description="Still in the Iron Circle.",
                        mechanical_effects={"faction_anchor": "The Iron Circle"},
                    ),
                ],
            ),
            CharCreationScene(
                id="s2",
                title="S2",
                narration="S2",
                choices=[
                    CharCreationChoice(
                        label="Iron Circle Once More",
                        description="Yep, Iron Circle.",
                        mechanical_effects={"faction_anchor": "The Iron Circle"},
                    ),
                ],
            ),
            CharCreationScene(
                id="confirmation",
                title="Confirm",
                narration="Done.",
                choices=[],
                allows_freeform=False,
            ),
        ]
        pack = _anchor_test_genre_pack(scenes=scenes)
        builder = CharacterBuilder(pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        anchors = builder.get_lore_anchors()
        faction_anchors = [a for a in anchors if a["type"] == ANCHOR_FACTION]
        # Should be deduplicated to one
        assert len(faction_anchors) == 1

    def test_anchor_names_are_not_empty_strings(
        self, anchor_pack: GenrePack
    ) -> None:
        """No anchor should have an empty name."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Test")
        builder.generate_stats()
        character = builder.build()
        for anchor in character.lore_anchors:
            assert anchor["name"].strip() != ""

    def test_lore_fragment_token_estimate_is_positive(
        self, anchor_pack: GenrePack
    ) -> None:
        """Every generated LoreFragment should have a positive token estimate."""
        builder = CharacterBuilder(anchor_pack, mode=CreationMode.QUICK_START)
        _build_through_scenes(builder)
        builder.set_name("Test")
        builder.generate_stats()
        character = builder.build()
        for frag in character.to_lore_fragments():
            assert frag.token_estimate > 0
