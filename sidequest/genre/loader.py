"""Genre pack loader — discovers and validates genre pack directories."""

from pathlib import Path

import yaml
from pydantic import ValidationError

from sidequest.genre.models import (
    CharCreationScene,
    GenrePack,
    Lore,
    NpcArchetype,
    PackMeta,
    PromptExtensions,
    RulesConfig,
    VisualStyle,
    VoicePresets,
)

# Maps YAML filename to (model_class, genre_pack_field, is_required)
_FILE_MAP = {
    "pack.yaml": (PackMeta, "meta", True),
    "lore.yaml": (Lore, "lore", True),
    "rules.yaml": (RulesConfig, "rules", True),
    "prompts.yaml": (PromptExtensions, "prompts", True),
    "archetypes.yaml": (list[NpcArchetype], "archetypes", False),
    "char_creation.yaml": (list[CharCreationScene], "char_creation", False),
    "visual_style.yaml": (VisualStyle, "visual_style", False),
    "voice_presets.yaml": (VoicePresets, "voice_presets", False),
}


class GenrePackLoader:
    """Loads and validates genre packs from a directory of YAML files."""

    REQUIRED_FILES = ["pack.yaml", "lore.yaml", "rules.yaml", "prompts.yaml"]
    OPTIONAL_FILES = [
        "archetypes.yaml",
        "char_creation.yaml",
        "visual_style.yaml",
        "voice_presets.yaml",
    ]

    def __init__(self, genre_packs_dir: Path | None = None):
        if genre_packs_dir is None:
            genre_packs_dir = Path.cwd() / "genre_packs"
        self.base_dir = genre_packs_dir

    def list_packs(self) -> list[str]:
        """Return names of available genre packs."""
        if not self.base_dir.is_dir():
            return []
        return sorted(
            d.name for d in self.base_dir.iterdir() if d.is_dir()
        )

    def load(self, pack_name: str) -> GenrePack:
        """Load and validate a genre pack by name."""
        pack_dir = self.base_dir / pack_name
        if not pack_dir.is_dir():
            raise FileNotFoundError(
                f"Genre pack '{pack_name}' not found at {pack_dir}"
            )

        # Check required files exist
        for filename in self.REQUIRED_FILES:
            filepath = pack_dir / filename
            if not filepath.exists():
                raise FileNotFoundError(
                    f"Required file '{filename}' missing from genre pack '{pack_name}'"
                )

        # Load each file
        pack_data: dict = {}
        for filename, (model_cls, field_name, _required) in _FILE_MAP.items():
            filepath = pack_dir / filename
            if not filepath.exists():
                continue

            try:
                raw = yaml.safe_load(filepath.read_text())
            except yaml.YAMLError as e:
                raise ValueError(
                    f"Invalid YAML in '{filename}' of genre pack '{pack_name}': {e}"
                ) from e

            if raw is None:
                raw = {} if not isinstance(model_cls, type) or not issubclass(model_cls, list) else []

            # Validate individual file content
            try:
                if field_name in ("archetypes", "char_creation"):
                    # These are list fields — raw should be a list
                    if isinstance(raw, list):
                        item_cls = NpcArchetype if field_name == "archetypes" else CharCreationScene
                        pack_data[field_name] = [item_cls.model_validate(item) for item in raw]
                    else:
                        pack_data[field_name] = raw
                else:
                    if isinstance(raw, dict):
                        validated = model_cls.model_validate(raw)
                        pack_data[field_name] = validated
                    else:
                        pack_data[field_name] = raw
            except ValidationError as e:
                raise ValueError(
                    f"Validation error in '{filename}' of genre pack '{pack_name}': {e}"
                ) from e

        return GenrePack.model_validate(pack_data)
