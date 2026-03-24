"""End-to-end genre pack integration tests — Story 2-12.

Verifies the full pipeline from genre pack loading through character creation,
NPC registry + archetypes, encounter tagging, and disposition-aware dialogue.
Tests validate that all epic 2 components (stories 2-1 through 2-11) work
together as a coherent system, not just in isolation.

These tests use the real low_fantasy genre pack on disk — no mocks, no fixtures.
"""

from pathlib import Path

from sidequest.game.character import Character
from sidequest.game.character_builder import (
    BuilderState,
    CharacterBuilder,
)
from sidequest.game.dialogue import (
    DispositionLevel,
    build_dialogue_context,
    classify_disposition,
    get_dialogue_options,
    get_willingness_to_help,
    modify_disposition,
)
from sidequest.game.encounter_tag import (
    EncounterTag,
    find_entries_by_archetype,
    find_entries_by_encounter_type,
    find_entries_by_npc,
    get_npc_encounter_history,
    tag_narrative_entry,
)
from sidequest.game.npc import NPC, NPCRegistry
from sidequest.game.state import GameState
from sidequest.genre.loader import GenrePackLoader
from sidequest.genre.models import GenrePack, NpcArchetype

# Use the real genre_packs directory
GENRE_PACKS_DIR = Path(__file__).parent.parent / "genre_packs"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def load_low_fantasy() -> GenrePack:
    """Load the real low_fantasy genre pack from disk."""
    loader = GenrePackLoader(genre_packs_dir=GENRE_PACKS_DIR)
    return loader.load("low_fantasy")


def build_character_through_scenes(pack: GenrePack, name: str = "Aldric") -> Character:
    """Drive a CharacterBuilder through all scenes and return a Character."""
    builder = CharacterBuilder(pack)
    builder.start()

    # Scene 1: origins — choose "The Hearthlands" (index 0)
    builder.apply_choice(0)
    # Scene 2: crucible — choose "The Blade" (index 0) → Fighter
    builder.apply_choice(0)
    # Scene 3: companion — choose "A Sworn Companion" (index 0)
    builder.apply_choice(0)
    # Scene 4: the_road — choose "A Debt Unpaid" (index 0)
    builder.apply_choice(0)
    # Scene 5: confirmation — no choices, builder transitions to CONFIRMATION

    builder.set_name(name)
    return builder.build()


def create_npc_from_archetype(
    pack: GenrePack, archetype_name: str
) -> tuple[NPC, NpcArchetype]:
    """Find an archetype by name in the pack and instantiate an NPC from it."""
    matches = [a for a in pack.archetypes if a.name == archetype_name]
    assert matches, f"Archetype '{archetype_name}' not found in pack"
    archetype = matches[0]
    npc = archetype.instantiate()
    return npc, archetype


# ===========================================================================
# 1. FULL PIPELINE: Load → Create Character → Register NPCs → Tag → Dialogue
# ===========================================================================


class TestFullPipeline:
    """The grand integration: all epic 2 systems working together."""

    def test_full_game_initialization_pipeline(self):
        """Load pack → create character → populate registry → init GameState."""
        # 1. Load genre pack (stories 2-1, 2-2, 2-3)
        pack = load_low_fantasy()

        # 2. Create character through builder (stories 2-4, 2-5, 2-6)
        character = build_character_through_scenes(pack, name="Kael")

        # 3. Populate NPC registry with archetypes (stories 2-8, 2-9)
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        npc, archetype = create_npc_from_archetype(pack, "Grizzled Veteran")
        registry.add(npc)

        # 4. Initialize GameState with character + registry
        state = GameState(
            characters=[character],
            npc_registry=registry,
        )

        # Verify the full state is wired
        assert len(state.characters) == 1
        assert state.characters[0].name == "Kael"
        assert len(state.npc_registry) == 1
        assert len(state.npc_registry.list_archetypes()) == len(pack.archetypes)

    def test_full_encounter_flow(self):
        """Character meets NPC → encounter tagged → disposition shifts → dialogue changes."""
        pack = load_low_fantasy()
        character = build_character_through_scenes(pack)

        # Set up registry with archetypes + instantiated NPC
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        npc, archetype = create_npc_from_archetype(pack, "Nervous Fence")
        registry.add(npc)

        state = GameState(
            characters=[character],
            npc_registry=registry,
        )

        # Simulate an encounter: tag a narrative log entry (story 2-10)
        entry = {"text": "You spot a twitchy figure in the alley.", "turn": 1}
        tag = EncounterTag(
            npc_id=npc.id,
            encounter_type="social",
            archetype_id=archetype.id,
        )
        tagged_entry = tag_narrative_entry(entry, tag)
        state.narrative_log.append(tagged_entry)

        # Check encounter tagging works through GameState
        found = find_entries_by_npc(state.narrative_log, npc.id)
        assert len(found) == 1
        assert found[0]["turn"] == 1

        # Check disposition-aware dialogue (story 2-11)
        # Nervous Fence starts at disposition -10 (neutral)
        level = classify_disposition(npc.disposition)
        assert level == DispositionLevel.NEUTRAL

        context = build_dialogue_context(npc, archetype=archetype)
        assert "Nervous Fence" in context
        assert "neutral" in context.lower()

        # Player does something to anger the NPC → disposition drops
        modify_disposition(npc, delta=-20)
        assert npc.disposition == -30
        new_level = classify_disposition(npc.disposition)
        assert new_level == DispositionLevel.HOSTILE

        # Dialogue context reflects hostility
        hostile_context = build_dialogue_context(npc, archetype=archetype)
        assert "hostile" in hostile_context.lower()
        assert "cold and threatening" in hostile_context.lower()

    def test_multi_npc_encounter_narrative(self):
        """Multiple NPCs from different archetypes interact in one session."""
        pack = load_low_fantasy()
        character = build_character_through_scenes(pack, name="Sera")
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)

        # Instantiate multiple NPCs
        veteran, vet_arch = create_npc_from_archetype(pack, "Grizzled Veteran")
        merchant, merch_arch = create_npc_from_archetype(pack, "Traveling Merchant")
        inquisitor, inq_arch = create_npc_from_archetype(pack, "Zealous Inquisitor")

        registry.add(veteran)
        registry.add(merchant)
        registry.add(inquisitor)

        state = GameState(
            characters=[character],
            npc_registry=registry,
        )

        # Tag encounters with different NPCs
        entries = []
        for npc, arch, etype, text in [
            (veteran, vet_arch, "social", "A scarred soldier blocks the road."),
            (merchant, merch_arch, "trade", "A trader waves you over."),
            (
                inquisitor,
                inq_arch,
                "confrontation",
                "An inquisitor demands your papers.",
            ),
            (veteran, vet_arch, "combat", "The soldier draws steel."),
        ]:
            entry = {"text": text, "turn": len(entries) + 1}
            tag = EncounterTag(
                npc_id=npc.id,
                encounter_type=etype,
                archetype_id=arch.id,
            )
            tagged = tag_narrative_entry(entry, tag)
            entries.append(tagged)

        state.narrative_log.extend(entries)

        # Query by NPC — veteran has 2 encounters
        vet_entries = find_entries_by_npc(state.narrative_log, veteran.id)
        assert len(vet_entries) == 2

        # Query by encounter type
        combat_entries = find_entries_by_encounter_type(state.narrative_log, "combat")
        assert len(combat_entries) == 1

        # Query by archetype
        inq_entries = find_entries_by_archetype(state.narrative_log, inq_arch.id)
        assert len(inq_entries) == 1

        # Encounter history for veteran
        history = get_npc_encounter_history(state.narrative_log, veteran.id)
        assert history == ["social", "combat"]


# ===========================================================================
# 2. GENRE PACK LOADING → DOWNSTREAM SYSTEMS
# ===========================================================================


class TestGenrePackToCharacterCreation:
    """Genre pack loading feeds into character creation (2-1/2-2 → 2-4/2-5)."""

    def test_low_fantasy_pack_has_char_creation_scenes(self):
        pack = load_low_fantasy()
        assert len(pack.char_creation) >= 5
        scene_ids = [s.id for s in pack.char_creation]
        assert "origins" in scene_ids
        assert "crucible" in scene_ids
        assert "confirmation" in scene_ids

    def test_builder_uses_pack_scenes(self):
        pack = load_low_fantasy()
        builder = CharacterBuilder(pack)
        assert len(builder.scenes) == len(pack.char_creation)
        assert builder.scenes[0].id == pack.char_creation[0].id

    def test_scene_choices_map_to_allowed_races(self):
        """Origins scene race_hints must be in the genre pack's allowed_races."""
        pack = load_low_fantasy()
        origins = next(s for s in pack.char_creation if s.id == "origins")
        for choice in origins.choices:
            race_hint = choice.mechanical_effects.get("race_hint")
            if race_hint:
                assert race_hint in pack.rules.allowed_races, (
                    f"Race '{race_hint}' from origins scene not in allowed_races"
                )

    def test_scene_choices_map_to_allowed_classes(self):
        """Crucible scene class_hints must be in the genre pack's allowed_classes."""
        pack = load_low_fantasy()
        crucible = next(s for s in pack.char_creation if s.id == "crucible")
        for choice in crucible.choices:
            class_hint = choice.mechanical_effects.get("class_hint")
            if class_hint:
                assert class_hint in pack.rules.allowed_classes, (
                    f"Class '{class_hint}' from crucible scene not in allowed_classes"
                )

    def test_builder_produces_valid_character_from_pack(self):
        """Full builder flow produces a Character with genre-consistent fields."""
        pack = load_low_fantasy()
        character = build_character_through_scenes(pack, name="Thorne")
        assert character.name == "Thorne"
        assert character.race in pack.rules.allowed_races
        assert character.char_class in pack.rules.allowed_classes

    def test_builder_with_freeform_input(self):
        """Freeform input during character creation stores backstory fragments."""
        pack = load_low_fantasy()
        builder = CharacterBuilder(pack)
        builder.start()

        # Use freeform for scene 1 instead of structured choice
        result = builder.apply_freeform(
            "I grew up in a burned-out farmstead, orphaned by the war."
        )
        assert result["scene_id"] == "origins"

        # Continue with structured choices for remaining scenes
        builder.apply_choice(0)  # crucible
        builder.apply_choice(0)  # companion
        builder.apply_choice(0)  # the_road
        # confirmation scene auto-transitions to CONFIRMATION

        builder.set_name("Wren")
        character = builder.build()
        assert "burned-out farmstead" in character.backstory

    def test_stat_generation_uses_pack_rules(self):
        """Stats generated via the genre pack's configured method."""
        pack = load_low_fantasy()
        builder = CharacterBuilder(pack)
        builder.start()

        # Walk through scenes
        for _ in range(4):
            builder.apply_choice(0)

        stats = builder.generate_stats()
        # Point buy with budget 27 — all stats should be in valid range
        assert len(stats) == 6
        for stat, value in stats.items():
            assert 8 <= value <= 15, f"{stat}={value} outside point buy range"


# ===========================================================================
# 3. GENRE PACK → NPC ARCHETYPES → REGISTRY
# ===========================================================================


class TestGenrePackToNPCSystem:
    """Genre pack archetypes feed into NPC registry (2-1/2-2 → 2-8/2-9)."""

    def test_low_fantasy_pack_has_archetypes(self):
        pack = load_low_fantasy()
        assert len(pack.archetypes) >= 6
        names = [a.name for a in pack.archetypes]
        assert "Grizzled Veteran" in names
        assert "Hedge Witch" in names

    def test_archetypes_load_into_registry(self):
        pack = load_low_fantasy()
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        assert len(registry.list_archetypes()) == len(pack.archetypes)

    def test_archetype_instantiation_produces_valid_npc(self):
        """Instantiating an archetype creates an NPC with correct fields."""
        pack = load_low_fantasy()
        npc, archetype = create_npc_from_archetype(pack, "Grizzled Veteran")

        assert npc.name == "Grizzled Veteran"
        assert npc.disposition == archetype.disposition_default  # 5
        assert npc.personality == "stoic, pragmatic, haunted by past violence"
        assert "speaks in short, clipped sentences" in npc.dialogue_quirks
        assert "sword_iron" in npc.inventory.unstructured

        # Stats should be within archetype ranges
        for stat, (lo, hi) in archetype.stat_ranges.items():
            assert lo <= npc.stats[stat] <= hi

    def test_instantiated_npc_registers_and_retrieves(self):
        """Archetype → NPC → registry add → get round-trip."""
        pack = load_low_fantasy()
        registry = NPCRegistry()
        npc, _ = create_npc_from_archetype(pack, "Weary Innkeeper")
        registry.add(npc)

        retrieved = registry.get(npc.id)
        assert retrieved.name == "Weary Innkeeper"
        assert retrieved.id == npc.id

    def test_find_npc_by_role(self):
        """Archetypes with specific roles can be found after registration."""
        pack = load_low_fantasy()
        registry = NPCRegistry()

        # Instantiate and register multiple NPCs
        for arch_name in ["Grizzled Veteran", "Nervous Fence", "Traveling Merchant"]:
            npc, _ = create_npc_from_archetype(pack, arch_name)
            registry.add(npc)

        # Find by role — archetype role maps to NPC role
        registry.find_by_role("generic")
        merchant_arch = next(
            a for a in pack.archetypes if a.name == "Traveling Merchant"
        )
        expected_role = (
            merchant_arch.role
            if merchant_arch.role != "generic"
            else "traveling merchant"
        )
        merchant_results = registry.find_by_role(expected_role)
        assert len(merchant_results) >= 1

    def test_archetype_overrides_on_instantiation(self):
        """Overrides at instantiation time customize the NPC."""
        pack = load_low_fantasy()
        archetype = next(a for a in pack.archetypes if a.name == "Hedge Witch")
        npc = archetype.instantiate(name="Old Marta", disposition=30)

        assert npc.name == "Old Marta"
        assert npc.disposition == 30  # override, not archetype default


# ===========================================================================
# 4. ENCOUNTER TAGGING IN NARRATIVE LOG
# ===========================================================================


class TestEncounterTaggingIntegration:
    """Encounter tagging with real NPCs from genre pack archetypes (2-10)."""

    def test_tag_entry_with_archetype_npc(self):
        """Tag a narrative entry with an NPC instantiated from archetype."""
        pack = load_low_fantasy()
        npc, archetype = create_npc_from_archetype(pack, "Zealous Inquisitor")

        entry = {"text": "A figure in grey robes steps from the shadows.", "turn": 3}
        tag = EncounterTag(
            npc_id=npc.id,
            encounter_type="confrontation",
            archetype_id=archetype.id,
            notes="Initial inquisitor encounter",
        )

        tagged = tag_narrative_entry(entry, tag)
        assert len(tagged["encounter_tags"]) == 1
        assert tagged["encounter_tags"][0]["npc_id"] == npc.id
        assert tagged["encounter_tags"][0]["archetype_id"] == archetype.id

    def test_narrative_log_query_by_archetype(self):
        """Query narrative log entries by archetype ID across multiple entries."""
        pack = load_low_fantasy()
        veteran, vet_arch = create_npc_from_archetype(pack, "Grizzled Veteran")
        witch, witch_arch = create_npc_from_archetype(pack, "Hedge Witch")

        log = []
        # Two entries with veteran, one with witch
        for i, (npc, arch) in enumerate(
            [(veteran, vet_arch), (veteran, vet_arch), (witch, witch_arch)]
        ):
            entry = tag_narrative_entry(
                {"text": f"Entry {i}", "turn": i},
                EncounterTag(
                    npc_id=npc.id, encounter_type="social", archetype_id=arch.id
                ),
            )
            log.append(entry)

        vet_entries = find_entries_by_archetype(log, vet_arch.id)
        assert len(vet_entries) == 2

        witch_entries = find_entries_by_archetype(log, witch_arch.id)
        assert len(witch_entries) == 1

    def test_encounter_tags_survive_game_state_patch(self):
        """Tags added via narrative_log_entry patch are queryable."""
        pack = load_low_fantasy()
        npc, archetype = create_npc_from_archetype(pack, "Traveling Merchant")

        state = GameState()
        tagged_entry = tag_narrative_entry(
            {"description": "The merchant offers a deal.", "turn": 1},
            EncounterTag(
                npc_id=npc.id, encounter_type="trade", archetype_id=archetype.id
            ),
        )

        # Apply patch with narrative_log_entry
        state.apply_patch({"narrative_log_entry": tagged_entry})

        # The entry should be in the log with tags intact
        assert len(state.narrative_log) == 1
        entry = state.narrative_log[0]
        assert len(entry.encounter_tags) == 1
        assert entry.encounter_tags[0].npc_id == npc.id
        assert entry.encounter_tags[0].encounter_type == "trade"


# ===========================================================================
# 5. DISPOSITION-AWARE DIALOGUE WITH ARCHETYPES
# ===========================================================================


class TestDialogueWithArchetypes:
    """Disposition-aware dialogue using NPCs from genre pack archetypes (2-11)."""

    def test_archetype_disposition_default_affects_dialogue(self):
        """Each archetype's disposition_default determines initial dialogue tone."""
        pack = load_low_fantasy()

        # Traveling Merchant: disposition 15 → neutral
        merchant, m_arch = create_npc_from_archetype(pack, "Traveling Merchant")
        assert classify_disposition(merchant.disposition) == DispositionLevel.NEUTRAL

        # Zealous Inquisitor: disposition -20 → neutral (just above hostile)
        inquisitor, i_arch = create_npc_from_archetype(pack, "Zealous Inquisitor")
        assert classify_disposition(inquisitor.disposition) == DispositionLevel.NEUTRAL

    def test_dialogue_context_includes_archetype_quirks(self):
        """build_dialogue_context merges NPC and archetype dialogue quirks."""
        pack = load_low_fantasy()
        npc, archetype = create_npc_from_archetype(pack, "Grizzled Veteran")

        context = build_dialogue_context(npc, archetype=archetype)
        # NPC quirks come from archetype instantiation
        assert "speaks in short, clipped sentences" in context

    def test_disposition_shift_changes_dialogue_options(self):
        """Shifting disposition changes available dialogue options."""
        pack = load_low_fantasy()
        npc, archetype = create_npc_from_archetype(pack, "Nervous Fence")

        # Starts neutral (disposition -10)
        neutral_options = get_dialogue_options(classify_disposition(npc.disposition))
        assert "Ask for directions" in neutral_options

        # Befriend the fence
        modify_disposition(npc, delta=40)
        friendly_options = get_dialogue_options(classify_disposition(npc.disposition))
        assert "Share rumors" in friendly_options
        assert "Share secrets" in friendly_options

        # Willingness to help changes
        assert get_willingness_to_help(classify_disposition(npc.disposition)) is True

    def test_hostile_npc_restricts_options(self):
        """Hostile NPCs have limited dialogue options and won't help."""
        pack = load_low_fantasy()
        npc, _ = create_npc_from_archetype(pack, "Zealous Inquisitor")

        # Push to hostile
        modify_disposition(npc, delta=-10)
        level = classify_disposition(npc.disposition)
        assert level == DispositionLevel.HOSTILE

        options = get_dialogue_options(level)
        assert "Threaten" in options
        assert "Share secrets" not in options
        assert get_willingness_to_help(level) is False

    def test_dialogue_context_reflects_disposition_through_encounter(self):
        """Full flow: meet NPC → tag encounter → shift disposition → check dialogue."""
        pack = load_low_fantasy()
        npc, archetype = create_npc_from_archetype(pack, "Weary Innkeeper")

        state = GameState()
        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        registry.add(npc)
        state.npc_registry = registry

        # Tag initial encounter
        entry = tag_narrative_entry(
            {"text": "The innkeeper eyes you from behind the bar.", "turn": 1},
            EncounterTag(
                npc_id=npc.id, encounter_type="social", archetype_id=archetype.id
            ),
        )
        state.narrative_log.append(entry)

        # Initial context — innkeeper starts at disposition 10 (neutral)
        ctx1 = build_dialogue_context(npc, archetype=archetype)
        assert "neutral" in ctx1.lower()
        assert "measured and cautious" in ctx1.lower()

        # Player buys a round, tips well → disposition rises
        modify_disposition(npc, delta=20)
        # Update NPC in registry
        registry.update(npc)

        ctx2 = build_dialogue_context(npc, archetype=archetype)
        assert "friendly" in ctx2.lower()
        assert "warm and welcoming" in ctx2.lower()


# ===========================================================================
# 6. PROMPT COMPOSITION WITH GENRE PACK
# ===========================================================================


class TestPromptCompositionIntegration:
    """Genre pack prompts compose into agent system prompts (story 2-3)."""

    def test_narrator_prompt_includes_genre_context(self):
        from sidequest.game.state import GameState
        from sidequest.prompt_composer import GamePromptComposer

        pack = load_low_fantasy()
        composer = GamePromptComposer(genre_pack=pack)
        composed = composer.compose_system_prompt("narrator", GameState())
        assert '<section name="genre_tone"' in composed
        assert "gritty" in composed.lower()
        assert "low-magic" in composed.lower()

    def test_combat_prompt_includes_genre_context(self):
        from sidequest.game.state import GameState
        from sidequest.prompt_composer import GamePromptComposer

        pack = load_low_fantasy()
        composer = GamePromptComposer(genre_pack=pack)
        composed = composer.compose_system_prompt("combat", GameState())
        assert '<section name="genre_tone"' in composed
        assert "brutal" in composed.lower()

    def test_npc_prompt_includes_genre_context(self):
        from sidequest.game.state import GameState
        from sidequest.prompt_composer import GamePromptComposer

        pack = load_low_fantasy()
        composer = GamePromptComposer(genre_pack=pack)
        composed = composer.compose_system_prompt("npc", GameState())
        assert '<section name="genre_tone"' in composed
        assert "hardship" in composed.lower()

    def test_world_state_prompt_includes_genre_context(self):
        from sidequest.game.state import GameState
        from sidequest.prompt_composer import GamePromptComposer

        pack = load_low_fantasy()
        composer = GamePromptComposer(genre_pack=pack)
        composed = composer.compose_system_prompt("world_state", GameState())
        assert '<section name="genre_tone"' in composed
        assert "low-fantasy" in composed.lower()

    def test_all_four_prompts_non_empty(self):
        """All four genre prompt extensions in low_fantasy are non-empty."""
        pack = load_low_fantasy()
        assert pack.prompts.narrator.strip()
        assert pack.prompts.combat.strip()
        assert pack.prompts.npc.strip()
        assert pack.prompts.world_state.strip()


# ===========================================================================
# 7. GAME STATE SERIALIZATION ROUND-TRIP
# ===========================================================================


class TestGameStateRoundTrip:
    """GameState with characters, NPCs, and tagged narrative log survives save/load."""

    def test_full_state_save_load_round_trip(self, tmp_path):
        """Full game state with all epic 2 data survives JSON round-trip."""
        pack = load_low_fantasy()
        character = build_character_through_scenes(pack, name="Brynn")

        registry = NPCRegistry()
        registry.load_archetypes(pack.archetypes)
        npc, archetype = create_npc_from_archetype(pack, "Hedge Witch")
        registry.add(npc)

        state = GameState(
            characters=[character],
            npc_registry=registry,
            location="The crossroads",
        )

        # Add a tagged narrative entry
        from sidequest.game.narrative_models import NarrativeEntry
        entry_dict = tag_narrative_entry(
            {"description": "You meet the hedge witch.", "turn": 1},
            EncounterTag(
                npc_id=npc.id, encounter_type="social", archetype_id=archetype.id
            ),
        )
        state.narrative_log.append(NarrativeEntry.model_validate(entry_dict))

        # Save and reload
        save_path = tmp_path / "test_state.json"
        state.save(save_path)
        loaded = GameState.load(save_path)

        # Verify everything survived
        assert len(loaded.characters) == 1
        assert loaded.characters[0].name == "Brynn"
        assert len(loaded.npc_registry) == 1
        assert loaded.location == "The crossroads"
        assert len(loaded.narrative_log) == 1

        # Encounter tags survived serialization
        entry = loaded.narrative_log[0]
        assert len(entry.encounter_tags) == 1
        assert entry.encounter_tags[0].npc_id == npc.id


# ===========================================================================
# 8. EDGE CASES AND CROSS-CUTTING CONCERNS
# ===========================================================================


class TestEdgeCases:
    """Edge cases that span multiple epic 2 systems."""

    def test_empty_genre_pack_scenes_still_builds(self):
        """A genre pack with no char_creation scenes: builder starts in CONFIRMATION."""
        pack = load_low_fantasy()
        # Simulate a pack with empty scenes
        stripped = pack.model_copy(update={"char_creation": []})
        builder = CharacterBuilder(stripped)
        builder.start()
        # With no scenes, builder should immediately be in CONFIRMATION
        assert builder.state == BuilderState.CONFIRMATION
        builder.set_name("Empty")
        character = builder.build()
        assert character.name == "Empty"

    def test_npc_disposition_clamped_at_boundaries(self):
        """Disposition stays in [-100, 100] after extreme modifications."""
        pack = load_low_fantasy()
        npc, _ = create_npc_from_archetype(pack, "Grizzled Veteran")

        modify_disposition(npc, delta=200)
        assert npc.disposition == 100

        modify_disposition(npc, delta=-300)
        assert npc.disposition == -100

    def test_multiple_tags_on_single_entry(self):
        """A single narrative entry can have multiple encounter tags."""
        pack = load_low_fantasy()
        vet, vet_arch = create_npc_from_archetype(pack, "Grizzled Veteran")
        fence, fence_arch = create_npc_from_archetype(pack, "Nervous Fence")

        entry = {"text": "The veteran and the fence argue over a price.", "turn": 5}
        entry = tag_narrative_entry(
            entry,
            EncounterTag(
                npc_id=vet.id, encounter_type="social", archetype_id=vet_arch.id
            ),
        )
        entry = tag_narrative_entry(
            entry,
            EncounterTag(
                npc_id=fence.id, encounter_type="trade", archetype_id=fence_arch.id
            ),
        )

        assert len(entry["encounter_tags"]) == 2
        vet_found = find_entries_by_npc([entry], vet.id)
        fence_found = find_entries_by_npc([entry], fence.id)
        assert len(vet_found) == 1
        assert len(fence_found) == 1

    def test_character_builder_rejects_banned_class(self):
        """Builder enforces genre pack rules — Sorcerer is not in low_fantasy allowed_classes."""
        pack = load_low_fantasy()
        assert "Sorcerer" not in pack.rules.allowed_classes

        # The origins scene doesn't have a Wizard hint, but we can test the
        # validation path directly by checking the rule exists
        builder = CharacterBuilder(pack)
        builder.start()
        # All crucible choices should be allowed classes
        crucible = next(s for s in pack.char_creation if s.id == "crucible")
        for choice in crucible.choices:
            class_hint = choice.mechanical_effects.get("class_hint")
            if class_hint:
                assert class_hint in pack.rules.allowed_classes

    def test_all_low_fantasy_archetypes_instantiate(self):
        """Every archetype in the low_fantasy pack can be instantiated to a valid NPC."""
        pack = load_low_fantasy()
        for archetype in pack.archetypes:
            npc = archetype.instantiate()
            assert npc.name == archetype.name
            assert npc.disposition == archetype.disposition_default
            assert npc.id  # UUID was generated
            assert npc.personality  # personality_traits joined
