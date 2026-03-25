"""Genre pack loader — discovers and validates genre pack directories."""

import logging
import re
from pathlib import Path

logger = logging.getLogger(__name__)

import yaml
from pydantic import ValidationError

from sidequest.genre.models import (
    AchievementDef,
    AssignmentMatrix,
    AtmosphereMatrix,
    AudioConfig,
    AxisConfig,
    BeatVocabulary,
    CartographyConfig,
    CharCreationScene,
    ClueGraph,
    CultureConfig,
    GenrePack,
    GenreTheme,
    IntentRoutingConfig,
    InventoryConfig,
    Legend,
    Lore,
    NpcArchetype,
    PackMeta,
    PacingClock,
    PlayerRole,
    ProgressionConfig,
    PromptExtensions,
    RulesConfig,
    ScenarioMeta,
    ScenarioNpc,
    ScenarioPack,
    TropeDefinition,
    VisualStyle,

    WorldConfig,
    WorldHistory,
    WorldMeta,
)
from sidequest.genre.resolve import resolve

# Maps YAML filename to (model_class, genre_pack_field, is_required, is_list, item_class)
_FILE_MAP: dict[str, tuple] = {
    "pack.yaml": (PackMeta, "meta", True, False, None),
    "lore.yaml": (Lore, "lore", True, False, None),
    "rules.yaml": (RulesConfig, "rules", True, False, None),
    "prompts.yaml": (PromptExtensions, "prompts", True, False, None),
    "archetypes.yaml": (None, "archetypes", False, True, NpcArchetype),
    "char_creation.yaml": (None, "char_creation", False, True, CharCreationScene),
    "visual_style.yaml": (VisualStyle, "visual_style", False, False, None),
    "theme.yaml": (GenreTheme, "theme", False, False, None),
    "audio.yaml": (AudioConfig, "audio", False, False, None),
    "tropes.yaml": (None, "tropes", False, True, TropeDefinition),
    "inventory.yaml": (InventoryConfig, "inventory", False, False, None),
    "progression.yaml": (ProgressionConfig, "progression", False, False, None),
    "cartography.yaml": (CartographyConfig, "cartography", False, False, None),
    "history.yaml": (WorldHistory, "history", False, False, None),
    "axes.yaml": (AxisConfig, "axes", False, False, None),
    "cultures.yaml": (None, "cultures", False, True, CultureConfig),
    "achievements.yaml": (None, "achievements", False, True, AchievementDef),
    "intent_routing.yaml": (IntentRoutingConfig, "intent_routing", False, False, None),
    "voice_presets.yaml": (None, "voice_presets", False, False, None),
    "beat_vocabulary.yaml": (BeatVocabulary, "beat_vocabulary", False, False, None),
}

# World subdirectory file map
_WORLD_FILE_MAP: dict[str, tuple] = {
    "world.yaml": (WorldMeta, "meta", True, False, None),
    "lore.yaml": (Lore, "lore", True, False, None),
    "cartography.yaml": (CartographyConfig, "cartography", False, False, None),
    "history.yaml": (WorldHistory, "history", False, False, None),
    "legends.yaml": (None, "legends", False, True, Legend),
    "cultures.yaml": (None, "cultures", False, True, CultureConfig),
    "archetypes.yaml": (None, "archetypes", False, True, NpcArchetype),
    "tropes.yaml": (None, "tropes", False, True, TropeDefinition),
    "visual_style.yaml": (VisualStyle, "visual_style", False, False, None),
    "audio.yaml": (AudioConfig, "audio", False, False, None),
}

_VALID_PACK_NAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")


def _load_files(
    directory: Path,
    file_map: dict[str, tuple],
    context_name: str,
) -> dict:
    """Load YAML files from a directory using a file map.

    Returns a dict of field_name -> validated model data.
    """
    # Check required files exist
    for filename, (_, _, is_required, _, _) in file_map.items():
        if is_required and not (directory / filename).exists():
            raise FileNotFoundError(
                f"Required file '{filename}' missing from {context_name}"
            )

    data: dict = {}
    for filename, (
        model_cls,
        field_name,
        _,
        is_list,
        item_cls,
    ) in file_map.items():
        filepath = directory / filename
        if not filepath.exists():
            continue

        try:
            raw = yaml.safe_load(filepath.read_text(encoding="utf-8"))
        except yaml.YAMLError as e:
            raise ValueError(
                f"Invalid YAML in '{filename}' of {context_name}: {e}"
            ) from e

        if raw is None:
            raw = [] if is_list else {}

        try:
            if is_list:
                if isinstance(raw, list):
                    data[field_name] = [
                        item_cls.model_validate(item) for item in raw
                    ]
                else:
                    data[field_name] = raw
            else:
                if isinstance(raw, dict) and model_cls is not None:
                    data[field_name] = model_cls.model_validate(raw)
                else:
                    data[field_name] = raw
        except ValidationError as e:
            raise ValueError(
                f"Validation error in '{filename}' of {context_name}: {e}"
            ) from e

    return data


class GenrePackLoader:
    """Loads and validates genre packs from a directory of YAML files."""

    def __init__(self, genre_packs_dir: Path | str | None = None):
        if genre_packs_dir is None:
            genre_packs_dir = Path.cwd() / "genre_packs"
        self.base_dir = Path(genre_packs_dir)

    def list_packs(self) -> list[str]:
        """Return names of available genre packs."""
        if not self.base_dir.is_dir():
            return []
        return sorted(d.name for d in self.base_dir.iterdir() if d.is_dir())

    def list_scenarios(self, pack_name: str) -> list[str]:
        """Return names of available scenarios within a genre pack."""
        scenarios_dir = self.base_dir / pack_name / "scenarios"
        if not scenarios_dir.is_dir():
            return []
        return sorted(
            d.name
            for d in scenarios_dir.iterdir()
            if d.is_dir() and _VALID_PACK_NAME.match(d.name)
        )

    def load_scenario(self, pack_name: str, scenario_name: str) -> ScenarioPack:
        """Load a scenario from genre_packs/{pack}/scenarios/{scenario}/."""
        pack_dir = self.base_dir / pack_name
        if not pack_dir.is_dir():
            raise FileNotFoundError(
                f"Genre pack '{pack_name}' not found at {pack_dir}"
            )
        scenario_dir = pack_dir / "scenarios" / scenario_name
        if not scenario_dir.is_dir():
            raise FileNotFoundError(
                f"Scenario '{scenario_name}' not found in genre pack '{pack_name}' "
                f"at {scenario_dir}"
            )

        scenario_raw = yaml.safe_load(
            (scenario_dir / "scenario.yaml").read_text(encoding="utf-8")
        )
        matrix_raw = yaml.safe_load(
            (scenario_dir / "assignment_matrix.yaml").read_text(encoding="utf-8")
        )
        clue_raw = yaml.safe_load(
            (scenario_dir / "clue_graph.yaml").read_text(encoding="utf-8")
        )
        atm_raw = yaml.safe_load(
            (scenario_dir / "atmosphere_matrix.yaml").read_text(encoding="utf-8")
        )
        npcs_raw = yaml.safe_load(
            (scenario_dir / "npcs.yaml").read_text(encoding="utf-8")
        )

        return ScenarioPack(
            meta=ScenarioMeta(
                name=scenario_raw["name"],
                version=scenario_raw["version"],
                description=scenario_raw["description"],
                duration_minutes=scenario_raw["duration_minutes"],
                max_players=scenario_raw["max_players"],
            ),
            assignment_matrix=AssignmentMatrix.model_validate(matrix_raw),
            clue_graph=ClueGraph.model_validate(clue_raw),
            atmosphere=AtmosphereMatrix.model_validate(atm_raw),
            pacing=PacingClock.model_validate(scenario_raw["pacing"]),
            npcs=[ScenarioNpc.model_validate(n) for n in npcs_raw],
            player_roles=[
                PlayerRole.model_validate(r)
                for r in scenario_raw.get("player_roles", [])
            ],
        )

    def list_worlds(self, pack_name: str) -> list[str]:
        """Return names of available worlds within a genre pack."""
        worlds_dir = self.base_dir / pack_name / "worlds"
        if not worlds_dir.is_dir():
            return []
        return sorted(
            d.name
            for d in worlds_dir.iterdir()
            if d.is_dir() and _VALID_PACK_NAME.match(d.name)
        )

    def load_world(self, pack_name: str, world_name: str) -> WorldConfig:
        """Load a single world from a genre pack's worlds/ subdirectory."""
        world_dir = self.base_dir / pack_name / "worlds" / world_name
        if not world_dir.is_dir():
            raise FileNotFoundError(
                f"World '{world_name}' not found in genre pack '{pack_name}' "
                f"at {world_dir}"
            )

        data = _load_files(
            world_dir,
            _WORLD_FILE_MAP,
            f"world '{world_name}' in genre pack '{pack_name}'",
        )

        world = WorldConfig.model_validate(data)

        # Validate corpus file references in world cultures
        # Check world corpus/ first, then genre corpus/
        if world.cultures:
            world_corpus_dir = world_dir / "corpus"
            genre_corpus_dir = self.base_dir / pack_name / "corpus"
            for culture in world.cultures:
                for slot_name, slot in culture.slots.items():
                    for ref in slot.corpora:
                        world_path = world_corpus_dir / ref.corpus
                        genre_path = genre_corpus_dir / ref.corpus
                        if not world_path.exists() and not genre_path.exists():
                            raise FileNotFoundError(
                                f"Corpus file '{ref.corpus}' referenced by "
                                f"culture '{culture.name}' slot '{slot_name}' "
                                f"not found in world or genre corpus directories"
                            )

        # Discover world map if present
        world_map_file = world_dir / "maps" / "world_map.png"
        if world_map_file.exists():
            world._world_map_path = world_map_file

        return world

    def load(
        self, pack_name: str, world: str | None = None
    ) -> GenrePack:
        """Load and validate a genre pack, optionally with a world.

        Args:
            pack_name: Name of the genre pack directory.
            world: Optional world name within the pack's worlds/ subdirectory.
                   If None and the pack has a flat layout (no worlds/ dir),
                   loads the pack as-is (backward compat).

        Returns:
            A GenrePack instance. If a world was loaded, genre + world are
            merged via resolve() into a single GenrePack-compatible view.
        """
        if not _VALID_PACK_NAME.match(pack_name):
            raise ValueError(
                f"Invalid pack name '{pack_name}': must contain only alphanumeric, hyphens, underscores"
            )

        pack_dir = self.base_dir / pack_name
        if not pack_dir.is_dir():
            raise FileNotFoundError(f"Genre pack '{pack_name}' not found at {pack_dir}")

        # Check if pack.yaml is a monolith (contains nested 'meta' key)
        pack_yaml_path = pack_dir / "pack.yaml"
        if pack_yaml_path.exists():
            try:
                raw_pack = yaml.safe_load(pack_yaml_path.read_text())
            except yaml.YAMLError as e:
                raise ValueError(
                    f"Invalid YAML in 'pack.yaml' of genre pack '{pack_name}': {e}"
                ) from e
            if isinstance(raw_pack, dict) and "meta" in raw_pack:
                # Monolith format — the entire GenrePack is in pack.yaml
                try:
                    pack = GenrePack.model_validate(raw_pack)
                except ValidationError as e:
                    raise ValueError(
                        f"Validation error in 'pack.yaml' of genre pack '{pack_name}': {e}"
                    ) from e
                return pack

        # Load genre-level files using shared helper
        pack_data = _load_files(
            pack_dir,
            _FILE_MAP,
            f"genre pack '{pack_name}'",
        )

        # Extract top-level GenrePack fields from the already-parsed pack.yaml
        pack_yaml_path = pack_dir / "pack.yaml"
        if pack_yaml_path.exists():
            try:
                raw_pack_yaml = yaml.safe_load(pack_yaml_path.read_text())
            except yaml.YAMLError:
                raw_pack_yaml = {}
            if isinstance(raw_pack_yaml, dict) and "refine_hooks" in raw_pack_yaml:
                pack_data["refine_hooks"] = raw_pack_yaml["refine_hooks"]

        # Discover world map if present (genre-level fallback)
        world_map_file = pack_dir / "maps" / "world_map.png"
        if world_map_file.exists():
            pack_data["world_map_path"] = world_map_file

        # Load power_tiers.yaml as raw dict (keyed by class name) if present
        power_tiers_path = pack_dir / "power_tiers.yaml"
        if power_tiers_path.exists():
            try:
                pack_data["power_tiers"] = yaml.safe_load(power_tiers_path.read_text()) or {}
            except yaml.YAMLError as e:
                logger.warning("Failed to load power_tiers.yaml for '%s': %s", pack_name, e)

        genre_pack = GenrePack.model_validate(pack_data)
        genre_pack.pack_dir = pack_dir  # type: ignore[attr-defined]

        # Cross-validate inventory references after full pack is assembled
        if genre_pack.inventory is not None:
            try:
                genre_pack.inventory.validate_references()
            except ValueError as e:
                raise ValueError(
                    f"Validation error in 'inventory.yaml' of genre pack '{pack_name}': {e}"
                ) from e

        # Cross-validate cartography references after full pack is assembled
        if genre_pack.cartography is not None:
            try:
                char_creation_ids = {scene.id for scene in genre_pack.char_creation}
                genre_pack.cartography.validate_references(
                    char_creation_ids=char_creation_ids if char_creation_ids else None
                )
            except ValueError as e:
                raise ValueError(
                    f"Validation error in 'cartography.yaml' of genre pack '{pack_name}': {e}"
                ) from e

        # Validate corpus file references in cultures
        if genre_pack.cultures:
            corpus_dir = pack_dir / "corpus"
            for culture in genre_pack.cultures:
                for slot_name, slot in culture.slots.items():
                    for ref in slot.corpora:
                        corpus_path = corpus_dir / ref.corpus
                        if not corpus_path.exists():
                            raise FileNotFoundError(
                                f"Corpus file '{ref.corpus}' referenced by "
                                f"culture '{culture.name}' slot '{slot_name}' "
                                f"not found at {corpus_path}"
                            )

        # Validate variation file paths exist on disk
        for theme in genre_pack.audio.themes:
            for variation in theme.variations:
                variation_path = pack_dir / variation.path
                if not variation_path.exists():
                    raise FileNotFoundError(
                        f"Variation path '{variation.path}' in theme '{theme.name}' "
                        f"not found at {variation_path}"
                    )

        # If a world is specified, load and resolve it
        if world is not None:
            world_config = self.load_world(pack_name, world)

            # Cross-validate world cartography against genre char_creation
            if world_config.cartography is not None:
                try:
                    char_creation_ids = {scene.id for scene in genre_pack.char_creation}
                    world_config.cartography.validate_references(
                        char_creation_ids=char_creation_ids if char_creation_ids else None
                    )
                except ValueError as e:
                    raise ValueError(
                        f"Validation error in cartography of world '{world}': {e}"
                    ) from e

            # Discover world map (world-level overrides genre-level)
            world_map = self.base_dir / pack_name / "worlds" / world / "maps" / "world_map.png"
            if world_map.exists():
                pack_data["world_map_path"] = world_map

            resolved = resolve(genre_pack, world_config)
            resolved.pack_dir = pack_dir  # type: ignore[attr-defined]
            return resolved

        return genre_pack
