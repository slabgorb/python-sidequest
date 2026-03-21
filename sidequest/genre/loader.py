"""Genre pack loader — discovers and validates genre pack directories."""

import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from sidequest.genre.models import (
    AudioConfig,
    AxisConfig,
    CartographyConfig,
    CharCreationScene,
    GenrePack,
    GenreTheme,
    InventoryConfig,
    NpcArchetype,
    PackMeta,
    Lore,
    ProgressionConfig,
    PromptExtensions,
    RulesConfig,
    TropeDefinition,
    VisualStyle,
    VoicePresets,
    WorldHistory,
)

# Maps YAML filename to (model_class, genre_pack_field, is_required, is_list, item_class)
_FILE_MAP: dict[str, tuple] = {
    "pack.yaml": (PackMeta, "meta", True, False, None),
    "lore.yaml": (Lore, "lore", True, False, None),
    "rules.yaml": (RulesConfig, "rules", True, False, None),
    "prompts.yaml": (PromptExtensions, "prompts", True, False, None),
    "archetypes.yaml": (None, "archetypes", False, True, NpcArchetype),
    "char_creation.yaml": (None, "char_creation", False, True, CharCreationScene),
    "visual_style.yaml": (VisualStyle, "visual_style", False, False, None),
    "voice_presets.yaml": (VoicePresets, "voice_presets", False, False, None),
    "theme.yaml": (GenreTheme, "theme", False, False, None),
    "audio.yaml": (AudioConfig, "audio", False, False, None),
    "tropes.yaml": (None, "tropes", False, True, TropeDefinition),
    "inventory.yaml": (InventoryConfig, "inventory", False, False, None),
    "progression.yaml": (ProgressionConfig, "progression", False, False, None),
    "cartography.yaml": (CartographyConfig, "cartography", False, False, None),
    "history.yaml": (WorldHistory, "history", False, False, None),
    "axes.yaml": (AxisConfig, "axes", False, False, None),
}

_VALID_PACK_NAME = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")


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

    def load(self, pack_name: str) -> GenrePack:
        """Load and validate a genre pack by name."""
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

        # Check required files exist (multi-file format)
        for filename, (_, _, is_required, _, _) in _FILE_MAP.items():
            if is_required and not (pack_dir / filename).exists():
                raise FileNotFoundError(
                    f"Required file '{filename}' missing from genre pack '{pack_name}'"
                )

        # Load each file
        pack_data: dict = {}
        raw_pack_yaml: dict = {}
        for filename, (
            model_cls,
            field_name,
            _,
            is_list,
            item_cls,
        ) in _FILE_MAP.items():
            filepath = pack_dir / filename
            if not filepath.exists():
                continue

            try:
                raw = yaml.safe_load(filepath.read_text(encoding="utf-8"))
            except yaml.YAMLError as e:
                raise ValueError(
                    f"Invalid YAML in '{filename}' of genre pack '{pack_name}': {e}"
                ) from e

            if raw is None:
                raw = [] if is_list else {}

            # Capture raw pack.yaml for top-level GenrePack fields
            if filename == "pack.yaml" and isinstance(raw, dict):
                raw_pack_yaml = raw

            try:
                if is_list:
                    if isinstance(raw, list):
                        pack_data[field_name] = [
                            item_cls.model_validate(item) for item in raw
                        ]
                    else:
                        pack_data[field_name] = raw
                else:
                    if isinstance(raw, dict):
                        pack_data[field_name] = model_cls.model_validate(raw)
                    else:
                        pack_data[field_name] = raw
            except ValidationError as e:
                raise ValueError(
                    f"Validation error in '{filename}' of genre pack '{pack_name}': {e}"
                ) from e

        # Extract top-level GenrePack fields from the already-parsed pack.yaml
        if "refine_hooks" in raw_pack_yaml:
            pack_data["refine_hooks"] = raw_pack_yaml["refine_hooks"]

        # Discover world map if present
        world_map_file = pack_dir / "maps" / "world_map.png"
        if world_map_file.exists():
            pack_data["world_map_path"] = world_map_file

        pack = GenrePack.model_validate(pack_data)

        # Cross-validate inventory references after full pack is assembled
        if pack.inventory is not None:
            try:
                pack.inventory.validate_references()
            except ValueError as e:
                raise ValueError(
                    f"Validation error in 'inventory.yaml' of genre pack '{pack_name}': {e}"
                ) from e

        # Cross-validate cartography references after full pack is assembled
        if pack.cartography is not None:
            try:
                char_creation_ids = {scene.id for scene in pack.char_creation}
                pack.cartography.validate_references(
                    char_creation_ids=char_creation_ids if char_creation_ids else None
                )
            except ValueError as e:
                raise ValueError(
                    f"Validation error in 'cartography.yaml' of genre pack '{pack_name}': {e}"
                ) from e

        # Validate variation file paths exist on disk
        for theme in pack.audio.themes:
            for variation in theme.variations:
                variation_path = pack_dir / variation.path
                if not variation_path.exists():
                    raise FileNotFoundError(
                        f"Variation path '{variation.path}' in theme '{theme.name}' "
                        f"not found at {variation_path}"
                    )

        return pack
