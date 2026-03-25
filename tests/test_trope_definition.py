"""Tests for TropeDefinition model and genre pack schema integration.

Story 16-1: TropeDefinition model and genre pack schema
TDD RED — all tests should fail until implementation exists.

The TropeDefinition model defines narrative tropes that the Narrative Trope Engine
uses for dynamic story generation. Tropes are narrative patterns (e.g., "The Chosen One",
"Mentor's Death") that genre packs declare to guide storytelling.

Acceptance criteria:
  AC1: TropeDefinition Pydantic model with fields (id auto-gen, name, description,
       category, triggers, narrative_hints, tension_level, resolution_hints, tags)
  AC2: TropeCategory enum (origin, conflict, revelation, climax, resolution, recurring)
  AC3: TropeDefinition integrates into GenrePack as optional tropes list
  AC4: Genre pack loader reads tropes.yaml and populates GenrePack.tropes
  AC5: Validation — required fields enforced, tension_level bounded, defaults sensible
  AC6: Serialization round-trip (model_dump / model_validate)
  AC7: Extra keys preserved (ConfigDict extra="allow")
"""

from pathlib import Path

import pytest
import yaml

from sidequest.genre.models import (
    GenrePack,
    Lore,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    TropeCategory,
    TropeDefinition,
)
from sidequest.genre import GenrePackLoader


# ---------------------------------------------------------------------------
# AC2: TropeCategory enum
# ---------------------------------------------------------------------------


class TestTropeCategory:
    """AC2: TropeCategory enum covers major narrative beat types."""

    def test_origin_value(self):
        assert TropeCategory.ORIGIN == "origin"

    def test_conflict_value(self):
        assert TropeCategory.CONFLICT == "conflict"

    def test_revelation_value(self):
        assert TropeCategory.REVELATION == "revelation"

    def test_climax_value(self):
        assert TropeCategory.CLIMAX == "climax"

    def test_resolution_value(self):
        assert TropeCategory.RESOLUTION == "resolution"

    def test_recurring_value(self):
        assert TropeCategory.RECURRING == "recurring"

    def test_category_is_string_enum(self):
        """TropeCategory values are strings for YAML serialization."""
        for member in TropeCategory:
            assert isinstance(member.value, str)


# ---------------------------------------------------------------------------
# AC1: TropeDefinition model fields and defaults
# ---------------------------------------------------------------------------


class TestTropeDefinitionModel:
    """AC1: TropeDefinition has all required fields with sensible defaults."""

    def test_minimal_creation(self):
        """TropeDefinition requires name, description, and category."""
        trope = TropeDefinition(
            name="The Chosen One",
            description="A hero marked by destiny to save the world.",
            category=TropeCategory.ORIGIN,
        )
        assert trope.name == "The Chosen One"
        assert trope.description == "A hero marked by destiny to save the world."
        assert trope.category == TropeCategory.ORIGIN

    def test_id_auto_generated(self):
        """TropeDefinition.id is auto-generated as a non-empty string."""
        trope = TropeDefinition(
            name="Dark Lord Rising",
            description="An ancient evil awakens.",
            category=TropeCategory.CONFLICT,
        )
        assert trope.id != ""
        assert isinstance(trope.id, str)

    def test_ids_are_unique(self):
        """Each trope gets a unique id."""
        t1 = TropeDefinition(
            name="Trope A", description="Desc A", category=TropeCategory.ORIGIN
        )
        t2 = TropeDefinition(
            name="Trope B", description="Desc B", category=TropeCategory.ORIGIN
        )
        assert t1.id != t2.id

    def test_explicit_id(self):
        """TropeDefinition accepts an explicit id, overriding auto-gen."""
        trope = TropeDefinition(
            id="custom-trope-1",
            name="Custom",
            description="Custom trope",
            category=TropeCategory.RECURRING,
        )
        assert trope.id == "custom-trope-1"

    def test_default_triggers(self):
        """Triggers default to an empty list."""
        trope = TropeDefinition(
            name="T", description="D", category=TropeCategory.ORIGIN
        )
        assert trope.triggers == []

    def test_default_narrative_hints(self):
        """Narrative hints default to an empty list."""
        trope = TropeDefinition(
            name="T", description="D", category=TropeCategory.ORIGIN
        )
        assert trope.narrative_hints == []

    def test_default_resolution_hints(self):
        """Resolution hints default to an empty list."""
        trope = TropeDefinition(
            name="T", description="D", category=TropeCategory.ORIGIN
        )
        assert trope.resolution_hints == []

    def test_default_tags(self):
        """Tags default to an empty list."""
        trope = TropeDefinition(
            name="T", description="D", category=TropeCategory.ORIGIN
        )
        assert trope.tags == []

    def test_default_tension_level(self):
        """Tension level defaults to 0.5 (mid-range)."""
        trope = TropeDefinition(
            name="T", description="D", category=TropeCategory.ORIGIN
        )
        assert trope.tension_level == 0.5

    def test_full_construction(self):
        """TropeDefinition with all fields populated."""
        trope = TropeDefinition(
            id="mentors-death",
            name="Mentor's Death",
            description="The wise guide falls, forcing the hero to stand alone.",
            category=TropeCategory.CLIMAX,
            triggers=["mentor_present", "act_two_midpoint"],
            narrative_hints=[
                "Foreshadow the mentor's vulnerability",
                "The hero must witness the fall",
            ],
            tension_level=0.9,
            resolution_hints=["Hero inherits mentor's wisdom or artifact"],
            tags=["emotional", "high_stakes", "character_growth"],
        )
        assert trope.name == "Mentor's Death"
        assert trope.category == TropeCategory.CLIMAX
        assert len(trope.triggers) == 2
        assert len(trope.narrative_hints) == 2
        assert trope.tension_level == 0.9
        assert len(trope.resolution_hints) == 1
        assert "emotional" in trope.tags


# ---------------------------------------------------------------------------
# AC5: Validation — required fields, tension_level bounds
# ---------------------------------------------------------------------------


class TestTropeDefinitionValidation:
    """AC5: Required fields enforced and tension_level bounded."""

    def test_missing_name_raises(self):
        with pytest.raises(Exception):
            TropeDefinition(description="No name", category=TropeCategory.ORIGIN)

    def test_missing_description_defaults_empty(self):
        """Description defaults to empty string (abstract tropes inherit it)."""
        t = TropeDefinition(name="No desc", category=TropeCategory.ORIGIN)
        assert t.description == ""

    def test_missing_category_defaults_recurring(self):
        """Category defaults to recurring (abstract tropes may omit it)."""
        t = TropeDefinition(name="No cat", description="Has description")
        assert t.category == "recurring"

    def test_tension_level_min_zero(self):
        """Tension level must be >= 0.0."""
        with pytest.raises(Exception):
            TropeDefinition(
                name="T",
                description="D",
                category=TropeCategory.ORIGIN,
                tension_level=-0.1,
            )

    def test_tension_level_max_one(self):
        """Tension level must be <= 1.0."""
        with pytest.raises(Exception):
            TropeDefinition(
                name="T",
                description="D",
                category=TropeCategory.ORIGIN,
                tension_level=1.5,
            )

    def test_tension_level_zero_valid(self):
        trope = TropeDefinition(
            name="T",
            description="D",
            category=TropeCategory.ORIGIN,
            tension_level=0.0,
        )
        assert trope.tension_level == 0.0

    def test_tension_level_one_valid(self):
        trope = TropeDefinition(
            name="T",
            description="D",
            category=TropeCategory.ORIGIN,
            tension_level=1.0,
        )
        assert trope.tension_level == 1.0

    def test_category_string_coercion(self):
        """Category accepts a raw string matching an enum value."""
        trope = TropeDefinition(
            name="T", description="D", category="conflict"
        )
        assert trope.category == TropeCategory.CONFLICT

    def test_invalid_category_accepted_as_string(self):
        """Category field is typed as str (use_enum_values=True), so arbitrary
        strings are accepted — validation happens at the genre pack loader level."""
        trope = TropeDefinition(
            name="T", description="D", category="not_a_category"
        )
        assert trope.category == "not_a_category"


# ---------------------------------------------------------------------------
# AC6: Serialization round-trip
# ---------------------------------------------------------------------------


class TestTropeDefinitionSerialization:
    """AC6: model_dump / model_validate round-trip."""

    def test_model_dump_contains_all_fields(self):
        trope = TropeDefinition(
            name="The Betrayal",
            description="A trusted ally turns traitor.",
            category=TropeCategory.REVELATION,
            triggers=["ally_trusted"],
            tension_level=0.8,
            tags=["betrayal", "twist"],
        )
        data = trope.model_dump()
        assert data["name"] == "The Betrayal"
        assert data["category"] == "revelation"
        assert data["tension_level"] == 0.8
        assert "betrayal" in data["tags"]

    def test_model_validate_from_dict(self):
        data = {
            "name": "Prophecy Fulfilled",
            "description": "Ancient words come to pass.",
            "category": "resolution",
            "triggers": ["prophecy_known"],
            "tension_level": 0.7,
        }
        trope = TropeDefinition.model_validate(data)
        assert trope.name == "Prophecy Fulfilled"
        assert trope.category == TropeCategory.RESOLUTION

    def test_round_trip(self):
        """model_dump → model_validate produces equivalent model."""
        original = TropeDefinition(
            name="The Quest",
            description="Heroes embark on a journey.",
            category=TropeCategory.ORIGIN,
            triggers=["call_to_adventure"],
            narrative_hints=["Begin with reluctance"],
            tension_level=0.3,
            resolution_hints=["Return transformed"],
            tags=["journey", "classic"],
        )
        data = original.model_dump()
        restored = TropeDefinition.model_validate(data)
        assert restored.name == original.name
        assert restored.category == original.category
        assert restored.triggers == original.triggers
        assert restored.tension_level == original.tension_level
        assert restored.tags == original.tags

    def test_yaml_compatible_dump(self):
        """model_dump output is YAML-serializable."""
        trope = TropeDefinition(
            name="Exile",
            description="The hero is cast out.",
            category=TropeCategory.CONFLICT,
        )
        data = trope.model_dump()
        yaml_str = yaml.dump(data)
        reloaded = yaml.safe_load(yaml_str)
        assert reloaded["name"] == "Exile"


# ---------------------------------------------------------------------------
# AC7: Extra keys preserved
# ---------------------------------------------------------------------------


class TestTropeDefinitionExtraKeys:
    """AC7: Extra keys in trope YAML are preserved (ConfigDict extra='allow')."""

    def test_extra_keys_preserved(self):
        trope = TropeDefinition(
            name="T",
            description="D",
            category=TropeCategory.ORIGIN,
            custom_field="custom_value",
        )
        assert trope.custom_field == "custom_value"

    def test_extra_keys_survive_round_trip(self):
        trope = TropeDefinition(
            name="T",
            description="D",
            category=TropeCategory.ORIGIN,
            genre_specific={"setting": "medieval"},
        )
        data = trope.model_dump()
        assert data["genre_specific"] == {"setting": "medieval"}
        restored = TropeDefinition.model_validate(data)
        assert restored.genre_specific == {"setting": "medieval"}


# ---------------------------------------------------------------------------
# AC3: TropeDefinition integrates into GenrePack
# ---------------------------------------------------------------------------


class TestGenrePackTropesField:
    """AC3: GenrePack has an optional tropes list field."""

    def test_genre_pack_tropes_defaults_empty(self):
        """GenrePack.tropes defaults to an empty list when not provided."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        assert pack.tropes == []

    def test_genre_pack_with_tropes(self):
        """GenrePack accepts a list of TropeDefinition objects."""
        trope = TropeDefinition(
            name="The Chosen One",
            description="Destined hero.",
            category=TropeCategory.ORIGIN,
        )
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            tropes=[trope],
        )
        assert len(pack.tropes) == 1
        assert pack.tropes[0].name == "The Chosen One"

    def test_genre_pack_multiple_tropes(self):
        """GenrePack supports multiple tropes."""
        tropes = [
            TropeDefinition(
                name="Chosen One",
                description="Destined hero.",
                category=TropeCategory.ORIGIN,
            ),
            TropeDefinition(
                name="Dark Lord",
                description="Ancient evil.",
                category=TropeCategory.CONFLICT,
            ),
            TropeDefinition(
                name="Final Battle",
                description="Climactic confrontation.",
                category=TropeCategory.CLIMAX,
            ),
        ]
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            tropes=tropes,
        )
        assert len(pack.tropes) == 3
        categories = [t.category for t in pack.tropes]
        assert TropeCategory.ORIGIN in categories
        assert TropeCategory.CONFLICT in categories
        assert TropeCategory.CLIMAX in categories


# ---------------------------------------------------------------------------
# AC4: Genre pack loader reads tropes.yaml
# ---------------------------------------------------------------------------


class TestGenrePackLoaderTropes:
    """AC4: Loader reads tropes.yaml and populates GenrePack.tropes."""

    def _make_pack_dir(self, tmp_path, tropes_yaml=None):
        """Helper to create a minimal genre pack directory."""
        pack_dir = tmp_path / "test_tropes_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Trope Test\nversion: '1.0.0'\ndescription: Test pack with tropes\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: TropeLand\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")
        if tropes_yaml is not None:
            (pack_dir / "tropes.yaml").write_text(tropes_yaml)
        return pack_dir

    def test_load_pack_with_tropes_yaml(self, tmp_path):
        """Loader reads tropes.yaml and creates TropeDefinition list."""
        tropes_yaml = """\
- name: The Chosen One
  description: A hero marked by destiny.
  category: origin
  triggers:
    - character_creation
  tension_level: 0.3
  tags:
    - destiny
    - heroic
- name: Mentor's Death
  description: The wise guide falls.
  category: climax
  tension_level: 0.9
"""
        self._make_pack_dir(tmp_path, tropes_yaml)
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_tropes_pack")
        assert len(pack.tropes) == 2
        assert pack.tropes[0].name == "The Chosen One"
        assert pack.tropes[0].category == TropeCategory.ORIGIN
        assert pack.tropes[1].tension_level == 0.9

    def test_load_pack_without_tropes_yaml(self, tmp_path):
        """Missing tropes.yaml defaults to empty list (optional file)."""
        self._make_pack_dir(tmp_path, tropes_yaml=None)
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_tropes_pack")
        assert pack.tropes == []

    def test_load_empty_tropes_yaml(self, tmp_path):
        """Empty tropes.yaml defaults to empty list."""
        self._make_pack_dir(tmp_path, tropes_yaml="")
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_tropes_pack")
        assert isinstance(pack.tropes, list)
        assert len(pack.tropes) == 0

    def test_load_tropes_with_extra_keys(self, tmp_path):
        """Extra keys in tropes.yaml items are preserved."""
        tropes_yaml = """\
- name: Custom Trope
  description: Has extra fields.
  category: recurring
  genre_flavor: "dark and brooding"
"""
        self._make_pack_dir(tmp_path, tropes_yaml)
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_tropes_pack")
        assert pack.tropes[0].genre_flavor == "dark and brooding"

    def test_load_tropes_invalid_category_accepted(self, tmp_path):
        """Category field is typed as str, so non-enum values are accepted
        at the model level (category validation is loose)."""
        tropes_yaml = """\
- name: Bad Trope
  description: Invalid category.
  category: not_real
"""
        self._make_pack_dir(tmp_path, tropes_yaml)
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("test_tropes_pack")
        assert pack.tropes[0].category == "not_real"

    def test_load_tropes_missing_required_field_raises(self, tmp_path):
        """Missing required field in tropes.yaml item raises error."""
        tropes_yaml = """\
- description: No name field.
  category: origin
"""
        self._make_pack_dir(tmp_path, tropes_yaml)
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises(Exception):
            loader.load("test_tropes_pack")


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestTropeDefinitionEdgeCases:
    """Edge cases for TropeDefinition model."""

    def test_empty_triggers_list(self):
        trope = TropeDefinition(
            name="T", description="D", category=TropeCategory.ORIGIN, triggers=[]
        )
        assert trope.triggers == []

    def test_single_trigger(self):
        trope = TropeDefinition(
            name="T",
            description="D",
            category=TropeCategory.ORIGIN,
            triggers=["only_one"],
        )
        assert trope.triggers == ["only_one"]

    def test_many_narrative_hints(self):
        hints = [f"Hint {i}" for i in range(20)]
        trope = TropeDefinition(
            name="T",
            description="D",
            category=TropeCategory.ORIGIN,
            narrative_hints=hints,
        )
        assert len(trope.narrative_hints) == 20

    def test_tension_level_boundary_precision(self):
        """Floating point boundary values should be accepted."""
        trope = TropeDefinition(
            name="T",
            description="D",
            category=TropeCategory.ORIGIN,
            tension_level=0.999,
        )
        assert trope.tension_level == 0.999

    def test_duplicate_tags_allowed(self):
        """Model does not deduplicate tags (no uniqueness constraint)."""
        trope = TropeDefinition(
            name="T",
            description="D",
            category=TropeCategory.ORIGIN,
            tags=["dup", "dup"],
        )
        assert trope.tags == ["dup", "dup"]

    def test_all_categories_used_in_pack(self, tmp_path):
        """A genre pack can contain tropes from every category."""
        tropes = []
        for cat in TropeCategory:
            tropes.append(
                TropeDefinition(
                    name=f"Trope {cat.value}",
                    description=f"A {cat.value} trope.",
                    category=cat,
                )
            )
        pack = GenrePack(
            meta=PackMeta(name="Full", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            tropes=tropes,
        )
        assert len(pack.tropes) == len(TropeCategory)


# ---------------------------------------------------------------------------
# Trope Inheritance
# ---------------------------------------------------------------------------

from sidequest.genre.resolve import _resolve_trope_inheritance, _merge_by_id


class TestTropeInheritanceFields:
    """extends and abstract fields on TropeDefinition."""

    def test_extends_defaults_none(self):
        t = TropeDefinition(name="T", description="D")
        assert t.extends is None

    def test_abstract_defaults_false(self):
        t = TropeDefinition(name="T", description="D")
        assert t.abstract is False

    def test_slug_id_from_name(self):
        t = TropeDefinition(name="The Master Who Walks", description="D")
        assert t.id == "the-master-who-walks"

    def test_abstract_trope(self):
        t = TropeDefinition(name="The Mentor", abstract=True)
        assert t.abstract is True
        assert t.id == "the-mentor"

    def test_extends_field(self):
        t = TropeDefinition(name="The Master", description="D", extends="the-mentor")
        assert t.extends == "the-mentor"


class TestTropeInheritanceResolution:
    """_resolve_trope_inheritance merges parent into child."""

    def _make_parent(self):
        return TropeDefinition(
            name="The Mentor",
            abstract=True,
            category="recurring",
            triggers=["asks to be taught", "encounters beyond ability"],
            tags=["mentor", "identity"],
            narrative_hints=["lessons from stakes"],
            resolution_patterns=["student surpasses master"],
            tension_level=0.5,
        )

    def _make_child(self):
        return TropeDefinition(
            name="The Master Who Walks",
            extends="the-mentor",
            description="Won Pyru, a channeler of impossible breadth",
            triggers=["requires multi-element channeling"],
            tags=["multi-element"],
            narrative_hints=["every technique makes the party visible"],
        )

    def test_child_inherits_parent_tags(self):
        result = _resolve_trope_inheritance(self._make_parent(), self._make_child())
        assert "mentor" in result.tags
        assert "identity" in result.tags
        assert "multi-element" in result.tags

    def test_child_inherits_parent_triggers(self):
        result = _resolve_trope_inheritance(self._make_parent(), self._make_child())
        assert "asks to be taught" in result.triggers
        assert "requires multi-element channeling" in result.triggers

    def test_child_description_wins(self):
        result = _resolve_trope_inheritance(self._make_parent(), self._make_child())
        assert "Won Pyru" in result.description

    def test_child_inherits_resolution_patterns(self):
        result = _resolve_trope_inheritance(self._make_parent(), self._make_child())
        assert "student surpasses master" in result.resolution_patterns

    def test_child_inherits_tension_level(self):
        result = _resolve_trope_inheritance(self._make_parent(), self._make_child())
        assert result.tension_level == 0.5

    def test_resolved_trope_not_abstract(self):
        result = _resolve_trope_inheritance(self._make_parent(), self._make_child())
        assert result.abstract is False

    def test_override_replaces_list(self):
        child = TropeDefinition(
            name="The Master Who Walks",
            extends="the-mentor",
            description="D",
            triggers_override=True,
            triggers=["only this trigger"],
        )
        result = _resolve_trope_inheritance(self._make_parent(), child)
        assert result.triggers == ["only this trigger"]

    def test_child_keeps_own_name(self):
        result = _resolve_trope_inheritance(self._make_parent(), self._make_child())
        assert result.name == "The Master Who Walks"
        assert result.id == "the-master-who-walks"


class TestTropeMergeByIdWithInheritance:
    """_merge_by_id handles extends, abstract filtering, and orphan detection."""

    def _genre_tropes(self):
        return [
            TropeDefinition(
                name="The Mentor",
                abstract=True,
                category="recurring",
                triggers=["asks to be taught"],
                tags=["mentor"],
            ),
            TropeDefinition(
                name="The Sacrifice",
                abstract=False,
                category="climax",
                triggers=["player offers power"],
                tags=["sacrifice"],
            ),
        ]

    def _world_tropes(self):
        return [
            TropeDefinition(
                name="The Master Who Walks",
                extends="the-mentor",
                description="Won Pyru",
                triggers=["multi-element channeling"],
                tags=["multi-element"],
            ),
        ]

    def test_abstract_tropes_excluded_when_no_world(self):
        result = _merge_by_id(self._genre_tropes(), [])
        names = [t.name for t in result]
        assert "The Sacrifice" in names
        assert "The Mentor" not in names

    def test_abstract_replaced_by_world_specialization(self):
        result = _merge_by_id(self._genre_tropes(), self._world_tropes())
        names = [t.name for t in result]
        assert "The Master Who Walks" in names
        assert "The Mentor" not in names

    def test_concrete_genre_tropes_pass_through(self):
        result = _merge_by_id(self._genre_tropes(), self._world_tropes())
        names = [t.name for t in result]
        assert "The Sacrifice" in names

    def test_world_trope_inherits_parent_tags(self):
        result = _merge_by_id(self._genre_tropes(), self._world_tropes())
        master = next(t for t in result if t.name == "The Master Who Walks")
        assert "mentor" in master.tags
        assert "multi-element" in master.tags

    def test_orphan_extends_raises(self):
        world = [
            TropeDefinition(
                name="Bad Trope",
                extends="nonexistent-parent",
                description="D",
            ),
        ]
        with pytest.raises(ValueError, match="no genre trope with that id"):
            _merge_by_id(self._genre_tropes(), world)


class TestTropeStateRoleAssignments:
    """TropeState.role_assignments field."""

    def test_role_assignments_default_empty(self):
        from sidequest.game.state import TropeState

        ts = TropeState(trope_definition_id="the-sacrifice")
        assert ts.role_assignments == {}

    def test_role_assignments_round_trip(self):
        from sidequest.game.state import TropeState

        ts = TropeState(
            trope_definition_id="the-sacrifice",
            role_assignments={"the-one-who-sacrifices": "Aberu Kisu"},
        )
        data = ts.model_dump()
        restored = TropeState.model_validate(data)
        assert restored.role_assignments["the-one-who-sacrifices"] == "Aberu Kisu"


class TestEscalationBeatRoles:
    """EscalationBeat.roles field."""

    def test_roles_default_empty(self):
        from sidequest.genre.models import EscalationBeat

        beat = EscalationBeat(at=0.5, event="test")
        assert beat.roles == []

    def test_roles_round_trip(self):
        from sidequest.genre.models import EscalationBeat

        beat = EscalationBeat(
            at=0.5, event="sacrifice", roles=["the-one-who-sacrifices"]
        )
        data = beat.model_dump()
        restored = EscalationBeat.model_validate(data)
        assert "the-one-who-sacrifices" in restored.roles
