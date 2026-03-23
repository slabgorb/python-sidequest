"""Tests for Genre Pack Schema and Loader.

Story 2-1: Genre Pack Schema and Loader
TDD RED — all tests should fail until implementation exists.

Acceptance criteria:
  AC1: GenrePack Pydantic model validates a genre pack directory
  AC2: GenrePackLoader.load() returns validated GenrePack or raises clear error
  AC3: Missing optional files default to empty/stub values
  AC4: Extra/unknown keys in YAML are preserved (extra="allow")
  AC5: pack.yaml requires name, version (semver), description, min_sidequest_version
  AC6: --genre CLI flag selects pack directory, defaults to low_fantasy
  AC7: Loader discovers packs from configurable genre_packs_dir
"""

from pathlib import Path
from unittest.mock import patch

import pytest

from sidequest.genre import GenrePack, GenrePackLoader
from sidequest.genre.models import (
    CharCreationChoice,
    CharCreationScene,
    Faction,
    Lore,
    NpcArchetype,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    StatGenMethod,
    VisualStyle,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "genre_packs"


# ---------------------------------------------------------------------------
# AC1: GenrePack Pydantic model validates genre pack structure
# ---------------------------------------------------------------------------


class TestPackMetaModel:
    """AC5: pack.yaml requires name, version, description, min_sidequest_version."""

    def test_valid_pack_meta(self):
        meta = PackMeta(
            name="Low Fantasy",
            version="1.0.0",
            description="A low-fantasy setting",
            min_sidequest_version="0.1.0",
        )
        assert meta.name == "Low Fantasy"
        assert meta.version == "1.0.0"

    def test_missing_name_raises(self):
        with pytest.raises(Exception):
            PackMeta(
                version="1.0.0",
                description="Missing name",
                min_sidequest_version="0.1.0",
            )

    def test_missing_version_raises(self):
        with pytest.raises(Exception):
            PackMeta(
                name="Test",
                description="Missing version",
                min_sidequest_version="0.1.0",
            )

    def test_missing_description_raises(self):
        with pytest.raises(Exception):
            PackMeta(
                name="Test",
                version="1.0.0",
                min_sidequest_version="0.1.0",
            )

    def test_min_sidequest_version_defaults(self):
        meta = PackMeta(
            name="Test",
            version="1.0.0",
            description="Has default min version",
        )
        assert meta.min_sidequest_version == "0.1.0"

    def test_semver_string_accepted(self):
        meta = PackMeta(
            name="Test",
            version="2.13.4",
            description="Semver version",
        )
        assert meta.version == "2.13.4"


class TestLoreModel:
    """AC1: Lore model from lore.yaml."""

    def test_valid_lore(self):
        lore = Lore(world_name="Testlandia")
        assert lore.world_name == "Testlandia"
        assert lore.history == ""
        assert lore.factions == []

    def test_missing_world_name_raises(self):
        with pytest.raises(Exception):
            Lore()

    def test_lore_with_factions(self):
        faction = Faction(name="Guild", description="A guild")
        lore = Lore(world_name="World", factions=[faction])
        assert len(lore.factions) == 1
        assert lore.factions[0].name == "Guild"


class TestSettingAnchor:
    """53-9: setting_anchor field with auto-generation fallback."""

    def test_explicit_anchor_preserved(self):
        """AC2: Explicit setting_anchor is never overwritten."""
        lore = Lore(world_name="Testlandia", setting_anchor="My custom anchor")
        assert lore.setting_anchor == "My custom anchor"

    def test_auto_generates_prose_from_world_name(self):
        """AC1: Auto-gen uses world_name as natural prose."""
        lore = Lore(world_name="The Shattered Reach")
        assert lore.setting_anchor == "The Shattered Reach"

    def test_auto_generates_with_history(self):
        """AC1: Auto-gen appends first sentence of history."""
        lore = Lore(
            world_name="The Shattered Reach",
            history="Three generations ago, the kingdom shattered in civil war. Many fled.",
        )
        assert lore.setting_anchor == (
            "The Shattered Reach. Three generations ago, the kingdom shattered in civil war."
        )

    def test_empty_world_name_leaves_anchor_empty(self):
        lore = Lore(world_name="")
        assert lore.setting_anchor == ""

    def test_empty_history_uses_world_name_only(self):
        lore = Lore(world_name="The Lost Realm", history="")
        assert lore.setting_anchor == "The Lost Realm"

    def test_genre_pack_loading_preserves_anchor(self):
        """AC3: setting_anchor survives genre pack round-trip."""
        lore = Lore(
            world_name="Testlandia",
            setting_anchor="Testlandia. A land of perpetual testing.",
        )
        data = lore.model_dump()
        restored = Lore(**data)
        assert restored.setting_anchor == "Testlandia. A land of perpetual testing."

    def test_serialization_round_trip(self):
        """AC4: Auto-generated anchor serializes and deserializes correctly."""
        lore = Lore(
            world_name="Eldoria",
            history="The old gods vanished. No one knows why.",
        )
        data = lore.model_dump()
        restored = Lore(**data)
        assert restored.setting_anchor == lore.setting_anchor


class TestFactionModel:
    """AC1: Faction nested model."""

    def test_valid_faction(self):
        f = Faction(name="Test", description="Desc")
        assert f.disposition == "neutral"

    def test_missing_name_raises(self):
        with pytest.raises(Exception):
            Faction(description="No name")


class TestStatGenMethod:
    """AC1: StatGenMethod enum."""

    def test_point_buy(self):
        assert StatGenMethod.POINT_BUY == "point_buy"

    def test_four_d6_drop(self):
        assert StatGenMethod.FOUR_D6_DROP == "4d6_drop_lowest"

    def test_standard_array(self):
        assert StatGenMethod.STANDARD_ARRAY == "standard_array"


class TestRulesConfigModel:
    """AC1: RulesConfig from rules.yaml."""

    def test_defaults(self):
        rules = RulesConfig()
        assert rules.stat_generation == StatGenMethod.POINT_BUY
        assert rules.point_buy_budget == 27
        assert rules.magic_level == "low"

    def test_custom_rules_dict(self):
        rules = RulesConfig(custom_rules={"rest_variant": "gritty"})
        assert rules.custom_rules["rest_variant"] == "gritty"


class TestPromptExtensionsModel:
    """AC1: PromptExtensions from prompts.yaml."""

    def test_defaults_empty(self):
        p = PromptExtensions()
        assert p.narrator == ""
        assert p.combat == ""
        assert p.npc == ""
        assert p.world_state == ""

    def test_with_values(self):
        p = PromptExtensions(narrator="Be dramatic")
        assert p.narrator == "Be dramatic"


class TestNpcArchetypeModel:
    """AC1: NpcArchetype from archetypes.yaml."""

    def test_valid_archetype(self):
        a = NpcArchetype(name="Veteran", description="Old soldier")
        assert a.disposition_default == 0
        assert a.personality_traits == []

    def test_missing_name_raises(self):
        with pytest.raises(Exception):
            NpcArchetype(description="No name")


class TestCharCreationModels:
    """AC1: CharCreation models from char_creation.yaml."""

    def test_char_creation_choice(self):
        c = CharCreationChoice(label="Village", description="A village")
        assert c.mechanical_effects == {}

    def test_char_creation_scene(self):
        scene = CharCreationScene(
            id="origin",
            title="Origins",
            narration="Where do you come from?",
        )
        assert scene.allows_freeform is True
        assert scene.choices == []

    def test_scene_missing_id_raises(self):
        with pytest.raises(Exception):
            CharCreationScene(title="No ID", narration="Missing id field")


class TestVisualStyleModel:
    """AC3: VisualStyle is optional, defaults to empty stub."""

    def test_empty_default(self):
        vs = VisualStyle()
        assert vs is not None

    def test_extra_keys_allowed(self):
        vs = VisualStyle(palette="dark", mood="grim")
        assert vs.palette == "dark"
        assert vs.mood == "grim"


class TestGenrePackModel:
    """AC1: GenrePack aggregates all sub-models."""

    def test_valid_genre_pack(self):
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="A test pack"),
            lore=Lore(world_name="World"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
        )
        assert pack.meta.name == "Test"
        assert pack.archetypes == []
        assert pack.char_creation == []
        assert isinstance(pack.visual_style, VisualStyle)

    def test_missing_meta_raises(self):
        with pytest.raises(Exception):
            GenrePack(
                lore=Lore(world_name="World"),
                rules=RulesConfig(),
                prompts=PromptExtensions(),
            )

    def test_missing_lore_raises(self):
        with pytest.raises(Exception):
            GenrePack(
                meta=PackMeta(name="T", version="1.0.0", description="D"),
                rules=RulesConfig(),
                prompts=PromptExtensions(),
            )

    def test_extra_keys_preserved_on_genre_pack(self):
        """AC4: Extra keys at the top level are preserved."""
        pack = GenrePack(
            meta=PackMeta(name="Test", version="1.0.0", description="D"),
            lore=Lore(world_name="W"),
            rules=RulesConfig(),
            prompts=PromptExtensions(),
            custom_section={"foo": "bar"},
        )
        assert pack.custom_section == {"foo": "bar"}


# ---------------------------------------------------------------------------
# AC2: GenrePackLoader.load() returns validated GenrePack or raises error
# ---------------------------------------------------------------------------


class TestGenrePackLoaderLoad:
    """AC2: Loader loads and validates a genre pack by name."""

    def test_load_valid_pack(self):
        """TDD anchor: load a valid fixture pack, assert all fields populated."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")

        assert isinstance(pack, GenrePack)
        assert pack.meta.name == "Test Pack"
        assert pack.meta.version == "1.0.0"
        assert pack.lore.world_name == "Testlandia"
        assert pack.rules.magic_level == "low"
        assert pack.prompts.narrator != ""
        assert len(pack.archetypes) == 1
        assert pack.archetypes[0].name == "Grizzled Veteran"
        assert len(pack.char_creation) == 1
        assert pack.char_creation[0].id == "origin"

    def test_load_nonexistent_pack_raises(self):
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        with pytest.raises(FileNotFoundError):
            loader.load("does_not_exist")

    def test_load_missing_required_file_raises(self, tmp_path):
        """AC2: Missing required file raises error naming the file."""
        pack_dir = tmp_path / "broken_pack"
        pack_dir.mkdir()
        # Only create pack.yaml, skip lore/rules/prompts
        (pack_dir / "pack.yaml").write_text(
            "name: Broken\nversion: '1.0.0'\ndescription: Missing files\n"
        )

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises(FileNotFoundError, match="lore.yaml"):
            loader.load("broken_pack")

    def test_load_invalid_yaml_content_raises(self, tmp_path):
        """AC2: Invalid YAML content raises error naming file and field."""
        pack_dir = tmp_path / "invalid_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Invalid\nversion: '1.0.0'\ndescription: Has bad lore\n"
        )
        # lore.yaml missing required world_name
        (pack_dir / "lore.yaml").write_text("history: some history\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises(Exception, match="world_name"):
            loader.load("invalid_pack")

    def test_load_malformed_yaml_raises(self, tmp_path):
        """AC2: Malformed YAML raises a clear error."""
        pack_dir = tmp_path / "malformed_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Malformed\nversion: '1.0.0'\ndescription: Bad yaml\n"
        )
        (pack_dir / "lore.yaml").write_text("{{{{ not valid yaml ::::")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises(Exception):
            loader.load("malformed_pack")

    def test_error_message_names_file(self, tmp_path):
        """AC2: Error message includes the filename that failed."""
        pack_dir = tmp_path / "err_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Err\nversion: '1.0.0'\ndescription: D\n"
        )
        # Missing rules.yaml — should mention it in error
        (pack_dir / "lore.yaml").write_text("world_name: W\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises(FileNotFoundError, match="rules.yaml"):
            loader.load("err_pack")


# ---------------------------------------------------------------------------
# AC3: Missing optional files default to empty/stub values
# ---------------------------------------------------------------------------


class TestOptionalFilesDefault:
    """AC3: Missing optional files do not cause failure."""

    def test_no_visual_style_file(self):
        """Fixture test_pack has no visual_style.yaml — should default."""
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        pack = loader.load("test_pack")
        assert isinstance(pack.visual_style, VisualStyle)

    def test_optional_file_present_is_loaded(self, tmp_path):
        """When an optional file IS present, its data populates the model."""
        pack_dir = tmp_path / "full_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Full\nversion: '1.0.0'\ndescription: Full pack\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: W\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")
        (pack_dir / "archetypes.yaml").write_text("[]\n")
        (pack_dir / "char_creation.yaml").write_text("[]\n")
        (pack_dir / "visual_style.yaml").write_text("palette: dark\nmood: grim\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("full_pack")
        assert pack.visual_style.palette == "dark"


# ---------------------------------------------------------------------------
# AC4: Extra/unknown keys in YAML are preserved
# ---------------------------------------------------------------------------


class TestExtraKeysPreserved:
    """AC4: Extra keys in any YAML file are preserved, not rejected."""

    def test_extra_keys_in_pack_yaml(self, tmp_path):
        pack_dir = tmp_path / "extra_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Extra\nversion: '1.0.0'\ndescription: D\ncustom_block:\n  foo: bar\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: W\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("extra_pack")
        assert pack.meta.custom_block == {"foo": "bar"}

    def test_extra_keys_in_lore_yaml(self, tmp_path):
        pack_dir = tmp_path / "extra_lore"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: T\nversion: '1.0.0'\ndescription: D\n"
        )
        (pack_dir / "lore.yaml").write_text(
            "world_name: W\ncustom_lore_field: ancient secrets\n"
        )
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("extra_lore")
        assert pack.lore.custom_lore_field == "ancient secrets"

    def test_extra_keys_survive_round_trip(self, tmp_path):
        """Extra keys survive load → model_dump round-trip."""
        pack_dir = tmp_path / "roundtrip"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: RT\nversion: '1.0.0'\ndescription: D\ncustom: value\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: W\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("roundtrip")
        dumped = pack.meta.model_dump()
        assert dumped["custom"] == "value"


# ---------------------------------------------------------------------------
# AC7: Loader discovers packs from configurable genre_packs_dir
# ---------------------------------------------------------------------------


class TestGenrePackLoaderDiscovery:
    """AC7: Pack discovery from configurable directory."""

    def test_list_packs(self):
        loader = GenrePackLoader(genre_packs_dir=FIXTURES_DIR)
        packs = loader.list_packs()
        assert "test_pack" in packs
        assert "another_pack" in packs

    def test_list_packs_empty_dir(self, tmp_path):
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        packs = loader.list_packs()
        assert packs == []

    def test_custom_genre_packs_dir(self, tmp_path):
        """AC7: Configurable genre_packs_dir."""
        pack_dir = tmp_path / "my_custom_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Custom\nversion: '1.0.0'\ndescription: D\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: W\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("my_custom_pack")
        assert pack.meta.name == "Custom"

    def test_nonexistent_dir_raises(self):
        loader = GenrePackLoader(genre_packs_dir=Path("/nonexistent/path/nowhere"))
        with pytest.raises(FileNotFoundError):
            loader.load("anything")

    def test_default_genre_packs_dir(self):
        """AC7: Default is genre_packs/ relative to project root."""
        loader = GenrePackLoader()
        assert "genre_packs" in str(loader.base_dir)


# ---------------------------------------------------------------------------
# AC6: --genre CLI flag selects the pack directory
# ---------------------------------------------------------------------------


class TestGenreCLIFlag:
    """AC6: --genre CLI flag in main.py selects the genre pack."""

    def test_genre_flag_parsed_from_argv(self):
        """main.py parses --genre from sys.argv."""
        import sys

        from sidequest.main import parse_args

        with patch.object(sys, "argv", ["sidequest", "--genre", "sci_fi"]):
            args = parse_args()
            assert args.genre == "sci_fi"

    def test_genre_flag_defaults_to_low_fantasy(self):
        """AC6: Default genre is low_fantasy when no --genre flag."""
        import sys

        from sidequest.main import parse_args

        with patch.object(sys, "argv", ["sidequest"]):
            args = parse_args()
            assert args.genre == "low_fantasy"

    def test_genre_flag_selects_pack_directory(self, tmp_path):
        """AC6: --genre value is used to load the matching genre pack."""
        # Create a minimal pack
        pack_dir = tmp_path / "dark_fantasy"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: Dark Fantasy\nversion: '1.0.0'\ndescription: D\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: Shadowrealm\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("dark_fantasy")
        assert pack.meta.name == "Dark Fantasy"
        assert pack.lore.world_name == "Shadowrealm"


# ---------------------------------------------------------------------------
# Edge cases: list field defaults + path traversal
# ---------------------------------------------------------------------------


class TestLoaderEdgeCases:
    """Edge cases found during review."""

    def test_empty_archetypes_yaml_returns_list(self, tmp_path):
        """Empty archetypes.yaml should default to a list, not a dict."""
        pack_dir = tmp_path / "empty_list_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: EL\nversion: '1.0.0'\ndescription: D\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: W\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")
        # Empty YAML file — yaml.safe_load returns None
        (pack_dir / "archetypes.yaml").write_text("")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("empty_list_pack")
        assert isinstance(pack.archetypes, list)

    def test_empty_char_creation_yaml_returns_list(self, tmp_path):
        """Empty char_creation.yaml should default to a list, not a dict."""
        pack_dir = tmp_path / "empty_cc_pack"
        pack_dir.mkdir()
        (pack_dir / "pack.yaml").write_text(
            "name: EC\nversion: '1.0.0'\ndescription: D\n"
        )
        (pack_dir / "lore.yaml").write_text("world_name: W\n")
        (pack_dir / "rules.yaml").write_text("{}\n")
        (pack_dir / "prompts.yaml").write_text("{}\n")
        (pack_dir / "char_creation.yaml").write_text("")

        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        pack = loader.load("empty_cc_pack")
        assert isinstance(pack.char_creation, list)

    def test_path_traversal_blocked(self, tmp_path):
        """load() must reject pack names that escape the base directory.

        Even if ../../etc resolves to a valid directory, the loader should
        reject it because the resolved path is outside genre_packs_dir.
        """
        # Create a pack outside genre_packs_dir that could be reached via traversal
        outside_dir = tmp_path / "outside"
        outside_dir.mkdir()
        genre_dir = tmp_path / "genre_packs"
        genre_dir.mkdir()
        # The traversal target exists as a directory
        (outside_dir / "pack.yaml").write_text(
            "name: Evil\nversion: '1.0.0'\ndescription: Escaped\n"
        )
        (outside_dir / "lore.yaml").write_text("world_name: W\n")
        (outside_dir / "rules.yaml").write_text("{}\n")
        (outside_dir / "prompts.yaml").write_text("{}\n")

        loader = GenrePackLoader(genre_packs_dir=genre_dir)
        with pytest.raises((FileNotFoundError, ValueError)):
            loader.load("../outside")

    def test_dotdot_in_pack_name_blocked(self, tmp_path):
        """Pack names containing '..' should be rejected even if target exists."""
        loader = GenrePackLoader(genre_packs_dir=tmp_path)
        with pytest.raises((FileNotFoundError, ValueError)):
            loader.load("../../../passwd")
