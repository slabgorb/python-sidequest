# E2 Story-Level Technical Context

Reference: [E2-context.md](E2-context.md) for epic overview, design decisions, and open questions.

---

## E2-1: Genre Pack Schema and Loader (5pts)

### Acceptance Criteria

- A `GenrePack` Pydantic model validates a genre pack directory containing `pack.yaml`, `lore.yaml`, `rules.yaml`, `prompts.yaml`, `archetypes.yaml`, `char_creation.yaml` (plus optional `visual_style.yaml`, `voice_presets.yaml`).
- `GenrePackLoader.load("low_fantasy")` returns a validated `GenrePack` instance or raises a clear error naming the missing/invalid file and field.
- Missing optional files (`visual_style.yaml`, `voice_presets.yaml`) do not cause failure; their model sections default to empty/stub values.
- Extra/unknown keys in any YAML file are preserved, not rejected (`model_config = ConfigDict(extra="allow")`).
- `pack.yaml` requires `name`, `version` (semver string), `description`, and `min_sidequest_version`.
- A `--genre` CLI flag in `main.py` selects the pack directory. Defaults to `low_fantasy`.
- The loader discovers packs from a configurable `genre_packs_dir` (default: `genre_packs/` relative to project root).

### Technical Design

**New files:**

| Path | Contents |
|---|---|
| `sidequest/genre/__init__.py` | Package init, re-export `GenrePack`, `GenrePackLoader` |
| `sidequest/genre/models.py` | All Pydantic models (see below) |
| `sidequest/genre/loader.py` | `GenrePackLoader` class |
| `genre_packs/` | Top-level directory (empty until E2-2) |

**Pydantic models in `models.py`:**

```python
class PackMeta(BaseModel):          # pack.yaml
    name: str
    version: str
    description: str
    min_sidequest_version: str = "0.1.0"

class Lore(BaseModel):              # lore.yaml
    world_name: str
    history: str = ""
    factions: list[Faction] = []
    cosmology: str = ""
    geography: str = ""

class Faction(BaseModel):
    name: str
    description: str
    disposition: str = "neutral"     # toward players by default

class StatGenMethod(str, Enum):
    POINT_BUY = "point_buy"
    FOUR_D6_DROP = "4d6_drop_lowest"
    STANDARD_ARRAY = "standard_array"

class RulesConfig(BaseModel):       # rules.yaml
    stat_generation: StatGenMethod = StatGenMethod.POINT_BUY
    point_buy_budget: int = 27
    allowed_classes: list[str] = []  # empty = all allowed
    allowed_races: list[str] = []
    banned_spells: list[str] = []
    magic_level: str = "low"         # "none", "low", "standard", "high"
    hp_formula: str = "class_base * level"
    custom_rules: dict[str, str] = {}

class PromptExtensions(BaseModel):  # prompts.yaml
    narrator: str = ""
    combat: str = ""
    npc: str = ""
    world_state: str = ""

class NpcArchetype(BaseModel):      # One entry in archetypes.yaml
    name: str
    description: str
    personality_traits: list[str] = []
    typical_classes: list[str] = []
    typical_races: list[str] = []
    stat_ranges: dict[str, tuple[int, int]] = {}
    inventory_hints: list[str] = []
    dialogue_quirks: list[str] = []
    disposition_default: int = 0     # -100 to +100

class CharCreationChoice(BaseModel):
    label: str
    description: str
    mechanical_effects: dict[str, Any] = {}  # e.g. {"class_hint": "Ranger", "background": "Outlander"}

class CharCreationScene(BaseModel):
    id: str
    title: str
    narration: str                   # The prose the narrator reads
    choices: list[CharCreationChoice] = []
    allows_freeform: bool = True

class VisualStyle(BaseModel):       # Stub for E3
    model_config = ConfigDict(extra="allow")

class VoicePresets(BaseModel):      # Stub for E6
    model_config = ConfigDict(extra="allow")

class GenrePack(BaseModel):
    meta: PackMeta
    lore: Lore
    rules: RulesConfig
    prompts: PromptExtensions
    archetypes: list[NpcArchetype] = []
    char_creation: list[CharCreationScene] = []
    visual_style: VisualStyle = VisualStyle()
    voice_presets: VoicePresets = VoicePresets()
    model_config = ConfigDict(extra="allow")
```

**`GenrePackLoader` in `loader.py`:**

```python
class GenrePackLoader:
    REQUIRED_FILES = ["pack.yaml", "lore.yaml", "rules.yaml", "prompts.yaml"]
    OPTIONAL_FILES = ["archetypes.yaml", "char_creation.yaml", "visual_style.yaml", "voice_presets.yaml"]

    def __init__(self, genre_packs_dir: Path):
        self.base_dir = genre_packs_dir

    def list_packs(self) -> list[str]:
        """Return names of available genre packs."""

    def load(self, pack_name: str) -> GenrePack:
        """Load and validate a genre pack by name."""
```

The loader reads each YAML file individually, builds a merged dict, and passes it to `GenrePack.model_validate()`. File-level errors should report which file failed and why.

**Dependency:** Add `pyyaml>=6.0` to `pyproject.toml` dependencies.

### Test Strategy

- **TDD anchor:** `test_load_valid_pack` -- create a minimal fixture pack in `tests/fixtures/genre_packs/test_pack/`, load it, assert all fields populated.
- `test_missing_required_file` -- remove `rules.yaml` from fixture, assert `FileNotFoundError` with filename in message.
- `test_invalid_yaml_content` -- put garbage in `lore.yaml`, assert `ValidationError` with field path.
- `test_extra_keys_preserved` -- add `custom_block: {foo: bar}` to `pack.yaml`, assert it survives round-trip.
- `test_optional_files_default` -- fixture with no `visual_style.yaml`, assert `pack.visual_style` is default `VisualStyle()`.
- `test_list_packs` -- create two pack dirs, assert both returned.

### Dependencies

None. This is the foundation story.

### Implementation Notes

- Use `yaml.safe_load()`, not `yaml.load()`. No custom constructors needed.
- The `CharCreationScene.narration` field will contain multiline YAML strings. Use YAML block scalars (`|` or `>`) in the data files -- make sure the loader preserves them as plain strings.
- Do not over-engineer versioning. A string field in `PackMeta` is enough for E2. Schema migration is a future problem.
- The `genre_packs/` directory lives at the project root, not inside `sidequest/`. It is data, not code. Do not put it in the Python package.

---

## E2-2: Low Fantasy Genre Pack -- Lore and Rules (3pts)

### Acceptance Criteria

- `genre_packs/low_fantasy/` directory exists with all required YAML files.
- `pack.yaml`: name "Low Fantasy", version "1.0.0".
- `lore.yaml`: world name, 2-3 paragraph history, at least 3 factions with descriptions and default dispositions, cosmology paragraph, geography overview.
- `rules.yaml`: `stat_generation: point_buy`, `point_buy_budget: 27`, `magic_level: low`, `allowed_classes` includes Fighter/Ranger/Rogue/Cleric/Druid/Bard/Barbarian/Monk (no Wizard/Sorcerer/Warlock), `allowed_races` includes Human/Dwarf/Elf/Halfling (no exotic races), `banned_spells` lists flashy high-magic spells (Fireball, Wish, etc.).
- `prompts.yaml`: non-empty prompt extensions for all four agents (narrator, combat, npc, world_state) that reinforce the low fantasy tone.
- `archetypes.yaml`: at least 6 NPC archetypes (e.g., "grizzled veteran", "nervous fence", "hedge witch", "traveling merchant", "zealous inquisitor", "weary innkeeper").
- `char_creation.yaml`: stub with at least scene IDs and titles (full content in E2-5).
- `visual_style.yaml` and `voice_presets.yaml`: valid stubs with placeholder structure documented in comments.
- The pack loads and validates via `GenrePackLoader.load("low_fantasy")`.

### Technical Design

This is primarily creative content work, not code. The dev writes YAML files that conform to the schema from E2-1.

**File structure:**
```
genre_packs/low_fantasy/
  pack.yaml
  lore.yaml
  rules.yaml
  prompts.yaml
  archetypes.yaml
  char_creation.yaml
  visual_style.yaml
  voice_presets.yaml
```

**Key content decisions:**

- The world should feel like a grittier Witcher or Game of Thrones, not Tolkien. Magic is feared, not celebrated.
- Factions should create tension: a merchant guild vs. a religious order vs. a crown loyalist militia gives the DM built-in conflict.
- Prompt extensions should be 3-8 sentences each, not paragraphs. They supplement the base prompts, not replace them.
- NPC archetypes need enough personality detail for the Claude agent to voice them distinctly. Each archetype should have 3+ personality traits and 2+ dialogue quirks.

### Test Strategy

- `test_low_fantasy_pack_loads` -- `GenrePackLoader.load("low_fantasy")` succeeds and returns a `GenrePack`.
- `test_low_fantasy_rules_constraints` -- assert `magic_level == "low"`, Wizard not in `allowed_classes`, Human in `allowed_races`.
- `test_low_fantasy_has_archetypes` -- assert `len(pack.archetypes) >= 6`.
- `test_prompt_extensions_non_empty` -- assert all four prompt extension strings are non-empty.

### Dependencies

- **E2-1** (schema and loader must exist to validate the pack).

### Implementation Notes

- Write lore that is specific enough to be interesting but generic enough to not constrain the DM agent. Avoid proper nouns that lock the world into a single geography -- use evocative names that suggest a tone ("The Ashen Marches", "The Pale").
- The prompt extensions are the most mechanically important part. They must be compatible with the existing base prompts in `narrator.py`, `combat.py`, `npc.py`, `world_state.py`. Read those prompts carefully before writing extensions.
- Archetypes in `archetypes.yaml` should use the `NpcArchetype` schema exactly. The `stat_ranges` field uses string keys for ability scores and tuple values for min/max: `{"strength": [8, 14], "charisma": [12, 18]}`.

---

## E2-3: Agent Prompt Composition from Genre Pack (3pts)

### Acceptance Criteria

- Given an active `GenrePack`, each agent's system prompt is the base prompt + the genre pack's prompt extension for that agent role.
- The `Orchestrator` constructor accepts an optional `genre_pack: GenrePack | None` parameter. When provided, it composes prompts before creating `ClaudeSession` instances.
- Each agent module (`narrator.py`, `combat.py`, `npc.py`, `world_state.py`) exports a `compose_prompt(base: str, extension: str) -> str` function.
- Prompt composition appends the extension under a `[GENRE CONTEXT]` header after the base prompt.
- When no genre pack is provided, agents use their existing base prompts unchanged (backward compatible).
- The hardcoded "Low fantasy" setting text in the base prompts remains as a fallback default. The genre pack extension overrides the tone, not the role instructions.

### Technical Design

**Changes to each agent file:**

```python
# In narrator.py (same pattern for combat.py, npc.py, world_state.py)

def compose_prompt(base: str, genre_extension: str) -> str:
    """Append genre-specific context to the base system prompt."""
    if not genre_extension:
        return base
    return f"{base}\n\n[GENRE CONTEXT]\n{genre_extension}"
```

**Changes to `orchestrator.py`:**

```python
class Orchestrator:
    def __init__(self, state: GameState, genre_pack: GenrePack | None = None) -> None:
        self.state = state
        self.genre_pack = genre_pack
        # ... existing setup ...

        # Compose prompts
        narrator_prompt = NARRATOR_SYSTEM_PROMPT
        combat_prompt = COMBAT_SYSTEM_PROMPT
        npc_prompt = NPC_SYSTEM_PROMPT
        ws_prompt = WORLD_STATE_SYSTEM_PROMPT

        if genre_pack:
            narrator_prompt = compose_prompt(narrator_prompt, genre_pack.prompts.narrator)
            combat_prompt = compose_prompt(combat_prompt, genre_pack.prompts.combat)
            npc_prompt = compose_prompt(npc_prompt, genre_pack.prompts.npc)
            ws_prompt = compose_prompt(ws_prompt, genre_pack.prompts.world_state)

        self.sessions = {
            "narrator": ClaudeSession("narrator", narrator_prompt, self.workdir),
            # ... etc
        }
```

**Changes to `main.py`:**

```python
# Add --genre argument parsing (argparse or click)
# Load genre pack before creating Orchestrator
genre_pack = GenrePackLoader(genre_packs_dir).load(args.genre)
orchestrator = Orchestrator(state=state, genre_pack=genre_pack)
```

### Test Strategy

- **TDD anchor:** `test_compose_prompt_appends_extension` -- call `compose_prompt(base, ext)`, assert result contains both base and `[GENRE CONTEXT]` header.
- `test_compose_prompt_empty_extension` -- pass empty string, assert result equals base prompt unchanged.
- `test_orchestrator_uses_genre_prompts` -- create `Orchestrator` with a mock `GenrePack`, inspect the session system prompts to verify extensions are present.
- `test_orchestrator_no_genre_pack` -- create `Orchestrator` without genre pack, verify original prompts used.

### Dependencies

- **E2-1** (GenrePack model must exist).
- **E2-2** is nice-to-have (for realistic test data) but not required; tests can use synthetic fixture packs.

### Implementation Notes

- Do NOT factor out the hardcoded "Low fantasy" text from the base prompts yet. That is a refactor for later. The genre extension appends additional context; it does not replace the base.
- The `compose_prompt` function is intentionally simple. Do not add template rendering, Jinja, or variable substitution. The extension is plain text appended verbatim.
- Import `compose_prompt` from each agent module in the orchestrator. Do not create a single generic `compose_prompt` in a shared utils module -- each agent may diverge later (e.g., NPC agent may need archetype injection too).
- Be aware that prompt length matters. Log the total composed prompt length and warn if it exceeds 4000 tokens (rough estimate: 3 chars per token).

---

## E2-4: CharacterBuilder Model and State Machine (5pts)

### Acceptance Criteria

- `CharacterBuilder` is a state machine with states: `IDLE -> SCENE_1 -> SCENE_2 -> ... -> SCENE_N -> CONFIRMATION -> COMPLETE`.
- `CharacterBuilder(genre_pack)` initializes from a genre pack, loading the character creation scenes.
- `builder.current_scene` returns the current `CharCreationScene`.
- `builder.apply_choice(choice_index: int)` applies a structured choice's mechanical effects to the builder's intermediate state and advances to the next scene.
- `builder.apply_freeform(text: str) -> dict` stores freeform text for later LLM interpretation and returns the raw text (does NOT call Claude -- that is E2-7's job).
- `builder.build() -> Character` produces a validated `Character` from accumulated choices. Raises `BuilderIncompleteError` if required fields are missing.
- The builder enforces genre pack rules: if the player picks a class not in `allowed_classes`, `apply_choice` raises `InvalidChoiceError`.
- Stat generation follows the method from `rules.yaml` (point buy allocates points, 4d6-drop uses `rules.roll()`).
- `builder.to_dict()` and `CharacterBuilder.from_dict()` support serialization for session save/load mid-creation.

### Technical Design

**New file:** `sidequest/game/character_builder.py`

```python
from enum import Enum, auto

class BuilderState(Enum):
    IDLE = auto()
    IN_PROGRESS = auto()
    CONFIRMATION = auto()
    COMPLETE = auto()

class CharacterBuilder:
    def __init__(self, genre_pack: GenrePack):
        self.genre_pack = genre_pack
        self.scenes = genre_pack.char_creation
        self.current_scene_index = 0
        self.state = BuilderState.IDLE
        self.choices_made: list[dict] = []        # Accumulated mechanical effects
        self.freeform_inputs: list[str] = []      # Raw freeform text per scene

        # Intermediate character fields
        self.name: str = ""
        self.race: str = ""
        self.char_class: str = ""
        self.backstory_fragments: list[str] = []
        self.personality_fragments: list[str] = []
        self.relationships: list[dict] = []
        self.goals: list[str] = []
        self.stats: dict[str, int] = {}           # Ability scores

    @property
    def current_scene(self) -> CharCreationScene | None: ...

    def start(self) -> CharCreationScene: ...
    def apply_choice(self, choice_index: int) -> CharCreationScene | None: ...
    def apply_freeform(self, text: str) -> dict: ...
    def set_name(self, name: str) -> None: ...
    def generate_stats(self) -> dict[str, int]: ...
    def build(self) -> Character: ...
    def to_dict(self) -> dict: ...

    @classmethod
    def from_dict(cls, data: dict, genre_pack: GenrePack) -> CharacterBuilder: ...
```

**Stat generation methods (private helpers):**

```python
def _point_buy(self, allocations: dict[str, int]) -> dict[str, int]: ...
def _four_d6_drop_lowest(self) -> dict[str, int]: ...
def _standard_array(self, assignments: dict[str, int]) -> dict[str, int]: ...
```

The `generate_stats` method delegates to the appropriate private method based on `self.genre_pack.rules.stat_generation`.

**Mechanical effects accumulation:** Each `CharCreationChoice.mechanical_effects` dict can contain keys like `class_hint`, `race_hint`, `background`, `personality_trait`, `relationship`, `goal`. The builder merges these as scenes progress. `class_hint` and `race_hint` are suggestions, not final -- the confirmation step lets the player override.

### Test Strategy

- **TDD anchor:** `test_builder_produces_valid_character` -- walk through all scenes with apply_choice, call build(), assert result is a valid `Character`.
- `test_builder_state_transitions` -- start -> scene1 -> scene2 -> ... -> confirmation -> complete. Assert state at each step.
- `test_invalid_class_rejected` -- genre pack allows only ["Fighter", "Ranger"], player choice maps to "Wizard", assert `InvalidChoiceError`.
- `test_point_buy_stat_generation` -- allocate points, assert total equals budget, all scores in valid range (8-15 before racial bonuses).
- `test_4d6_drop_lowest` -- generate stats, assert 6 scores, each between 3 and 18.
- `test_serialization_roundtrip` -- `from_dict(builder.to_dict())` produces equivalent builder state.
- `test_build_incomplete_raises` -- call `build()` before setting name, assert `BuilderIncompleteError`.
- `test_freeform_stores_text` -- call `apply_freeform("raised by wolves")`, assert text stored, scene advances.

### Dependencies

- **E2-1** (needs `GenrePack`, `CharCreationScene`, `RulesConfig` models).

### Implementation Notes

- This is pure logic, no LLM calls. The freeform interpretation (turning "raised by wolves" into mechanical choices) is E2-7's responsibility. The builder just stores the raw text.
- Keep the state machine simple. Do not use a state machine library. A `current_scene_index` integer and a `BuilderState` enum are sufficient.
- The `mechanical_effects` dict is intentionally loosely typed. Different scenes map to different character fields. Use `dict[str, Any]` and handle known keys explicitly in `apply_choice`.
- Point buy implementation: start all scores at 8, player allocates points. Costs: 8-13 = 1 point each, 14 = 2 points, 15 = 2 points. Max 15 before racial bonuses. This matches 5e PHB.
- The `build()` method should fill in defaults for any fields the player did not explicitly set. A character with no class hint defaults to "Fighter". No race hint defaults to "Human". This prevents incomplete characters from blocking the game.

---

## E2-5: Character Creation Scene Definitions -- Low Fantasy (3pts)

### Acceptance Criteria

- `genre_packs/low_fantasy/char_creation.yaml` contains 5 scenes: Origins, Crucible, Companion, The Road, Confirmation.
- Each scene has: `id`, `title`, `narration` (2-4 paragraphs of evocative prose), `choices` (3-4 per scene), and `allows_freeform: true`.
- Each choice has a `label`, `description` (1-2 sentences the player reads), and `mechanical_effects` dict with specific mappings.
- Origins scene choices map to `race_hint` and `background` (e.g., "Dockside brat" -> Human, Urchin).
- Crucible scene choices map to `class_hint` and `personality_trait` (e.g., "I fought back" -> Fighter, "brave").
- Companion scene choices create a `relationship` entry and `personality_trait`.
- The Road scene choices set `goals` and `emotional_state`.
- Confirmation scene has no choices -- it is a template for the narrative summary.
- All mechanical effects use values from `rules.yaml` `allowed_classes` and `allowed_races` only.
- The YAML validates against the `CharCreationScene` schema from E2-1.

### Technical Design

This is a YAML content story. The file structure follows the `CharCreationScene` model:

```yaml
# char_creation.yaml
- id: origins
  title: "Origins"
  narration: |
    A child runs through cobblestone streets as twilight settles
    over the city. The smell of woodsmoke and horse dung hangs
    in the evening air. This is your earliest memory -- the place
    that shaped you before you knew you were being shaped.

    Where did you grow up?
  choices:
    - label: "The Docks"
      description: "Salt air and rope burns. You learned to count coin before you learned to read."
      mechanical_effects:
        race_hint: "Human"
        background: "Urchin"
        personality_trait: "streetwise and suspicious"
    - label: "The Academy"
      description: "Dusty books and cold stone halls. Knowledge was the only currency that mattered."
      mechanical_effects:
        race_hint: "Elf"
        background: "Sage"
        personality_trait: "curious and methodical"
    # ... more choices
  allows_freeform: true
```

### Test Strategy

- `test_char_creation_scenes_load` -- load the low fantasy pack, assert `len(pack.char_creation) == 5`.
- `test_all_scenes_have_narration` -- assert every scene has non-empty narration.
- `test_mechanical_effects_use_allowed_values` -- for every choice, assert `race_hint` is in `pack.rules.allowed_races` and `class_hint` is in `pack.rules.allowed_classes`.
- `test_confirmation_scene_has_no_choices` -- assert the last scene's `choices` list is empty.

### Dependencies

- **E2-1** (schema), **E2-2** (rules.yaml must exist so mechanical mappings can reference valid classes/races), **E2-4** (builder must exist to consume the scenes).

### Implementation Notes

- The narration text is the most important part. It sets the tone for the entire game. Write it as if you are narrating the opening of a novel, not filling out a form.
- Each choice should feel like a meaningful narrative fork, not a menu. "The Docks" vs. "The Academy" is a life story, not a dropdown.
- The `mechanical_effects` should be hints, not mandates. The builder uses `class_hint`, not `class`. The confirmation step lets the player change their mind.
- Keep choices to 3-4 per scene. More than 4 creates decision paralysis. Fewer than 3 feels railroaded.
- The Confirmation scene narration should be a template with placeholders like `{name}`, `{race}`, `{class}`. The CLI flow (E2-6) fills these in.

---

## E2-6: Character Creation CLI Flow (5pts)

### Acceptance Criteria

- Running `sidequest` (or `sidequest --genre low_fantasy`) presents the character creation flow before the game loop.
- Each scene displays the narration text (Rich formatted), then presents choices as a numbered list.
- The player can type a number to pick a choice, or type freeform text.
- After all scenes, a confirmation screen shows the assembled character (narrative summary + stat block).
- The player can accept, manually tweak individual stats, or restart creation.
- On acceptance, the `Character` is added to `GameState` and the game loop begins.
- The flow uses a Claude agent session to narrate scene transitions and interpret context (the narration from `char_creation.yaml` is the seed, but Claude embellishes based on previous choices).
- `Ctrl+C` during creation exits cleanly without crashing.
- The existing `character_setup()` function in `main.py` is replaced by this flow.

### Technical Design

**Changes to `main.py`:**

Replace `character_setup()` with a new `character_creation_flow()` function:

```python
def character_creation_flow(genre_pack: GenrePack) -> list[Character]:
    """Scene-based character creation driven by genre pack."""
    characters = []
    while True:
        builder = CharacterBuilder(genre_pack)
        character = run_single_creation(builder, genre_pack)
        if character:
            characters.append(character)
        if not Confirm.ask("Add another player?"):
            break
    return characters

def run_single_creation(builder: CharacterBuilder, genre_pack: GenrePack) -> Character | None:
    """Run the creation flow for one character."""
    # 1. Ask for name
    name = Prompt.ask("[cyan]What is your character's name?[/cyan]")
    builder.set_name(name)
    builder.start()

    # 2. Walk through scenes
    while builder.current_scene:
        scene = builder.current_scene
        display_scene(scene)
        response = Prompt.ask("[green]Your choice[/green]")

        if response.isdigit() and 1 <= int(response) <= len(scene.choices):
            builder.apply_choice(int(response) - 1)
        else:
            builder.apply_freeform(response)

    # 3. Generate stats
    builder.generate_stats()

    # 4. Confirmation
    character = builder.build()
    display_character_summary(character)

    if Confirm.ask("Accept this character?"):
        return character
    return None
```

**New helper functions:**

- `display_scene(scene: CharCreationScene)` -- Rich panel with narration + numbered choices.
- `display_character_summary(character: Character)` -- Rich table with narrative fields + stat block.
- `display_stat_tweaker(character: Character) -> Character` -- interactive stat adjustment (optional, triggered from confirmation).

**Claude agent integration:** The scene narration from YAML is the baseline. Optionally spawn a Claude session to embellish transitions based on the player's previous choices. This is a stretch goal -- the flow should work without it (just reading YAML narration verbatim).

**Argument parsing:** Add `argparse` to `main()`:

```python
parser = argparse.ArgumentParser()
parser.add_argument("--genre", default="low_fantasy")
args = parser.parse_args()
```

### Test Strategy

- These are mostly integration/manual tests due to CLI interaction. Focus unit tests on the display helpers.
- `test_display_scene_output` -- capture Rich console output, assert scene title and choices appear.
- `test_creation_flow_produces_character` -- mock `Prompt.ask` to return predetermined choices, assert a valid `Character` is returned.
- `test_freeform_input_accepted` -- mock input with non-numeric text, assert builder receives it.
- `test_ctrl_c_exits_cleanly` -- raise `KeyboardInterrupt` during flow, assert no traceback.
- Manual test: run through the full flow interactively and verify it feels good.

### Dependencies

- **E2-1** (loader), **E2-4** (builder), **E2-5** (scene definitions).

### Implementation Notes

- The existing `character_setup()` in `main.py` is a simple name/class/race prompt. Replace it entirely, but keep the function signature compatible (`-> list[Character]`).
- Use `rich.prompt.Prompt` and `rich.prompt.Confirm` for input (already imported in `main.py`).
- Use `rich.panel.Panel` for scene narration and `rich.table.Table` for the stat block.
- The Claude agent embellishment is optional for this story. If it is easy to wire up (E1-7 is done), do it. If not, the YAML narration read verbatim is the MVP.
- Handle the case where `genre_packs/low_fantasy/` does not exist gracefully -- print an error and fall back to the old `character_setup()` flow.

---

## E2-7: Freeform Character Escape Hatch (3pts)

### Acceptance Criteria

- At any scene during creation, typing a full character description (e.g., "I am Kael, a scarred ranger who was raised by wolves in the northern wastes") produces a mechanically complete `Character`.
- A standalone `parse_freeform_character(text: str, genre_pack: GenrePack) -> Character` function exists and can be called outside the creation flow.
- The function uses a Claude agent call to interpret the prose and extract: name, race, class, backstory, personality, relationships, goals, emotional state.
- Extracted class and race are validated against `genre_pack.rules.allowed_classes` and `allowed_races`. If the LLM suggests a banned option, it picks the closest allowed alternative.
- Stats are generated using the genre pack's stat generation method, with ability score priorities inferred from class (e.g., Ranger gets high DEX/WIS).
- The function returns a `Character` that passes Pydantic validation.
- If Claude is unavailable (no session, timeout), fall back to a regex/keyword parser that extracts what it can and defaults the rest.

### Technical Design

**New file:** `sidequest/game/freeform_parser.py`

```python
import json
from sidequest.genre.models import GenrePack
from sidequest.game.character import Character
from sidequest.game.character_builder import CharacterBuilder

FREEFORM_PARSE_PROMPT = """\
You are a character creation assistant for a {genre_name} RPG.

The player has described their character in freeform text. Extract the following fields as JSON:
{
  "name": "...",
  "race": "one of: {allowed_races}",
  "char_class": "one of: {allowed_classes}",
  "backstory": "2-3 sentences",
  "personality": "2-3 adjectives or a short phrase",
  "relationships": [{"target": "name", "description": "relationship"}],
  "goals": ["goal1", "goal2"],
  "emotional_state": "one phrase"
}

Player's description:
{text}

Respond ONLY with valid JSON. No markdown fences.
"""

def parse_freeform_character(
    text: str,
    genre_pack: GenrePack,
    claude_session: ClaudeSession | None = None,
) -> Character:
    """Parse freeform text into a complete Character."""

def _fallback_keyword_parse(text: str, genre_pack: GenrePack) -> dict:
    """Regex/keyword extraction when Claude is unavailable."""
```

**Integration with `CharacterBuilder`:** When `builder.apply_freeform()` is called with text that looks like a full character description (heuristic: contains a name-like pattern + class/race keywords + > 20 words), the CLI flow in E2-6 should offer to skip remaining scenes and use `parse_freeform_character` instead.

### Test Strategy

- **TDD anchor:** `test_freeform_parses_basic_description` -- mock Claude response with valid JSON, assert `Character` fields match.
- `test_freeform_validates_against_genre_rules` -- mock response with "Wizard", assert it gets remapped to an allowed class.
- `test_freeform_fallback_parser` -- call `_fallback_keyword_parse` directly, assert it extracts name and class keywords from "Kael the ranger".
- `test_freeform_generates_valid_stats` -- assert returned Character has non-zero stats appropriate to class.
- `test_freeform_handles_claude_timeout` -- mock session timeout, assert fallback parser runs.
- `test_freeform_minimal_input` -- "a dwarf fighter" should produce a valid character with defaults for all other fields.

### Dependencies

- **E2-1** (genre pack), **E2-4** (builder for stat generation), **E1-7** (Claude session for LLM parsing -- or mock it).

### Implementation Notes

- The Claude prompt must be structured to return JSON. Use the same pattern as the world_state agent: explicit "respond ONLY with JSON" instruction.
- The fallback keyword parser is important. Do not skip it. In testing and development, Claude sessions may not be available. The fallback should handle: name extraction (capitalized words), class keyword matching against `allowed_classes`, race keyword matching against `allowed_races`.
- Stat priority by class: Fighter -> STR/CON, Ranger -> DEX/WIS, Rogue -> DEX/CHA, Cleric -> WIS/CON, etc. Hardcode a `CLASS_STAT_PRIORITY` dict.
- Keep the `FREEFORM_PARSE_PROMPT` in the same file, not in a separate prompt template. It is specific to this function.

---

## E2-8: NPC Registry and Persistence (5pts)

### Acceptance Criteria

- `NpcRegistry` class provides CRUD operations for NPC `Character` instances.
- NPCs are stored in `npcs.json` in the session directory (separate from `state.json`).
- Each NPC entry includes the full `Character` model data plus a `disposition` dict mapping PC names to integer scores (-100 to +100).
- `registry.get(name: str) -> NpcEntry | None` retrieves an NPC by name (case-insensitive).
- `registry.upsert(npc: NpcEntry) -> None` creates or updates an NPC.
- `registry.update_disposition(npc_name: str, pc_name: str, delta: int) -> int` adjusts disposition and returns new value, clamped to [-100, +100].
- `registry.search(query: str) -> list[NpcEntry]` fuzzy-searches by name, description, or archetype.
- `SessionManager.load()` also loads the NPC registry. `SessionManager.save()` persists it.
- The `Orchestrator` holds a reference to the `NpcRegistry` and passes it to the NPC agent.

### Technical Design

**New file:** `sidequest/game/npc_registry.py`

```python
from pydantic import BaseModel
from sidequest.game.character import Character

class NpcEntry(BaseModel):
    character: Character
    archetype: str = ""                    # Which genre pack archetype seeded this NPC
    disposition: dict[str, int] = {}       # PC name -> score
    first_encountered: str = ""            # ISO timestamp
    last_encountered: str = ""             # ISO timestamp
    encounter_count: int = 0

class NpcRegistry:
    def __init__(self, path: Path):
        self.path = path
        self._npcs: dict[str, NpcEntry] = {}
        self._load()

    def _load(self) -> None: ...
    def save(self) -> None: ...
    def get(self, name: str) -> NpcEntry | None: ...
    def upsert(self, entry: NpcEntry) -> None: ...
    def remove(self, name: str) -> bool: ...
    def list_all(self) -> list[NpcEntry]: ...
    def update_disposition(self, npc_name: str, pc_name: str, delta: int) -> int: ...
    def search(self, query: str) -> list[NpcEntry]: ...
    def get_disposition(self, npc_name: str, pc_name: str) -> int: ...
```

**Changes to `session.py`:**

```python
class SessionManager:
    def load(self) -> SessionResult:
        # ... existing code ...
        registry = NpcRegistry(self.session_dir / "npcs.json")
        return SessionResult(state=state, narrative_entries=entries, recap=recap, npc_registry=registry)

    def save(self, state: GameState, registry: NpcRegistry) -> None:
        state.save(self.session_dir / "state.json")
        registry.save()
```

**Changes to `orchestrator.py`:** Add `npc_registry: NpcRegistry | None = None` parameter. When routing to the NPC agent, include relevant NPC disposition in the context.

### Test Strategy

- **TDD anchor:** `test_registry_crud` -- upsert, get, remove, list_all.
- `test_disposition_clamping` -- update disposition to +150, assert clamped to +100. Same for -150 -> -100.
- `test_disposition_update_delta` -- start at 0, apply +20, assert 20. Apply -50, assert -30.
- `test_case_insensitive_lookup` -- upsert "Barkeep", get "barkeep", assert found.
- `test_search_by_description` -- upsert NPC with description "nervous fence", search "fence", assert found.
- `test_persistence_roundtrip` -- upsert NPCs, save, create new registry from same path, assert same data.
- `test_empty_registry_loads` -- path does not exist, registry initializes empty.
- `test_session_manager_loads_registry` -- create session dir with npcs.json, load via SessionManager, assert registry populated.

### Dependencies

- **E2-1** (for archetype reference), but functionally independent. Can be developed in parallel with Phase 2 stories.

### Implementation Notes

- The internal `_npcs` dict should use lowercased names as keys for case-insensitive lookup, but preserve original casing in the `NpcEntry.character.name` field.
- `npcs.json` is a single JSON file (not JSONL). It will contain at most dozens of NPCs per session -- a list or dict serialized with `indent=2` for readability.
- The `search()` method should be simple substring matching on `name + description + archetype`. Do not add fuzzy matching libraries. If needed later, that is a future enhancement.
- Disposition defaults to 0 (neutral) for any PC not in the dict. `get_disposition()` should return 0 for unknown PCs, not raise.
- The `encounter_count` field is incremented by the world_state agent whenever it tags a narrative log entry with this NPC (E2-10). The registry itself does not auto-increment.

---

## E2-9: NPC Archetype System (3pts)

### Acceptance Criteria

- `generate_npc_from_archetype(archetype: NpcArchetype, genre_pack: GenrePack) -> NpcEntry` creates a fully realized NPC from an archetype template.
- Generated NPCs have randomized but bounded stats within the archetype's `stat_ranges`.
- Generated NPCs have a name (randomly chosen or Claude-generated), a personality composed from the archetype's `personality_traits` (pick 2-3), and dialogue quirks.
- Generated NPCs have appropriate inventory based on `inventory_hints`.
- The NPC agent can request a new NPC by archetype name (e.g., "I need a nervous fence for this scene").
- Generated NPCs are automatically registered in the `NpcRegistry`.
- If no specific archetype is requested, a random one is selected from the genre pack.

### Technical Design

**New file:** `sidequest/game/npc_generator.py`

```python
import random
from sidequest.genre.models import NpcArchetype, GenrePack
from sidequest.game.npc_registry import NpcEntry
from sidequest.game.character import Character
from sidequest.game.narrative_character import NarrativeState, Relationship

# Name pools per race (simple)
NAME_POOLS: dict[str, list[str]] = {
    "Human": ["Aldric", "Bren", "Calla", "Dara", ...],
    "Dwarf": ["Thrain", "Hilda", "Borin", ...],
    # ...
}

def generate_npc_from_archetype(
    archetype: NpcArchetype,
    genre_pack: GenrePack,
    name: str | None = None,
) -> NpcEntry:
    """Generate a fully realized NPC from an archetype template."""
    # 1. Pick race from archetype.typical_races (random)
    # 2. Pick class from archetype.typical_classes (random)
    # 3. Generate stats within stat_ranges
    # 4. Pick 2-3 personality traits
    # 5. Build inventory from hints
    # 6. Generate name if not provided
    # 7. Set disposition to archetype default

def pick_archetype(genre_pack: GenrePack, hint: str | None = None) -> NpcArchetype:
    """Pick an archetype by name hint or random selection."""
```

**Integration with NPC agent:** The NPC agent prompt (extended via genre pack) should instruct the agent to output a structured request when it needs a new NPC: `[NEW_NPC: archetype="nervous fence"]`. The orchestrator intercepts this, calls `generate_npc_from_archetype`, registers the NPC, and feeds the NPC data back to the agent.

### Test Strategy

- **TDD anchor:** `test_generate_npc_has_valid_stats` -- generate from archetype with `stat_ranges: {"strength": [10, 16]}`, assert strength in range.
- `test_generate_npc_uses_archetype_traits` -- assert generated NPC's personality contains traits from the archetype.
- `test_generate_npc_has_name` -- assert non-empty name.
- `test_generate_npc_respects_genre_rules` -- archetype says "Wizard" but genre rules ban it, assert class falls back to allowed option.
- `test_pick_archetype_by_hint` -- `pick_archetype(pack, "fence")` returns the "nervous fence" archetype.
- `test_pick_archetype_random` -- `pick_archetype(pack, None)` returns any archetype (test it doesn't crash, not which one).
- `test_generated_npc_registers` -- generate NPC, assert it appears in registry.

### Dependencies

- **E2-1** (archetype model), **E2-2** (archetypes.yaml content), **E2-8** (NPC registry for registration).

### Implementation Notes

- Name generation is the weakest link. Hardcoded name pools are fine for E2. A Claude-generated name is better but adds latency. Recommendation: use hardcoded pools as default, add an optional `claude_session` parameter for richer generation.
- Stat generation within ranges: for each stat, `random.randint(min, max)`. If the archetype does not specify a range for a stat, default to `[8, 12]`.
- Personality composition: pick 2-3 traits from the archetype's list and join them into a sentence: "Gruff but fair, with a dry sense of humor."
- The `[NEW_NPC: ...]` protocol in the agent output is a stretch goal. For MVP, the orchestrator explicitly calls `generate_npc_from_archetype` when the game state indicates a new NPC is needed. The agent integration can come in E2-11 or later.

---

## E2-10: Encounter Tagging in Narrative Log (2pts)

### Acceptance Criteria

- Narrative log entries support an optional `npcs` field: a list of NPC names involved in the entry.
- The world_state agent's output format includes `npcs_involved: ["barkeep", "guard_captain"]` in the `narrative_log_entry` dict.
- `NarrativeLog.query_by_npc(name: str) -> list[dict]` returns all entries tagged with the given NPC name (case-insensitive).
- `NarrativeLog.query_by_npc(name, limit=N)` returns the N most recent entries.
- The world_state agent's system prompt (base or genre extension) documents the `npcs_involved` field.
- Existing entries without the `npcs` field do not break `query_by_npc` (backward compatible).

### Technical Design

**Changes to `persistence.py`:**

```python
class NarrativeLog:
    # ... existing methods ...

    def query_by_npc(self, name: str, limit: int | None = None) -> list[dict]:
        """Return entries tagged with the given NPC name."""
        name_lower = name.lower()
        entries = self.load()
        matched = [
            e for e in entries
            if name_lower in [n.lower() for n in e.get("npcs", [])]
        ]
        if limit:
            matched = matched[-limit:]  # Most recent N
        return matched
```

**Changes to `world_state.py` system prompt:**

Add to the output format documentation:

```
"narrative_log_entry": {
    "timestamp": "...",
    "description": "...",
    "npcs": ["barkeep", "guard_captain"]  // NPCs involved in this event
}
```

**Changes to `state.py` `apply_patch`:**

The existing `narrative_log_entry` handling already appends the whole dict. No code change needed -- the `npcs` field is just another key in the entry dict. But add an explicit comment acknowledging the field.

### Test Strategy

- **TDD anchor:** `test_query_by_npc_returns_tagged_entries` -- append 3 entries (2 with "barkeep" tag, 1 without), query "barkeep", assert 2 results.
- `test_query_by_npc_case_insensitive` -- tag with "Barkeep", query "barkeep", assert found.
- `test_query_by_npc_with_limit` -- 5 tagged entries, query with limit=2, assert 2 most recent.
- `test_query_by_npc_no_matches` -- query for unknown NPC, assert empty list.
- `test_entries_without_npcs_field` -- old entries without `npcs` key, assert no crash.

### Dependencies

- None for the `NarrativeLog` changes. The world_state prompt change should coordinate with **E2-3** if prompt composition is live.

### Implementation Notes

- This is the simplest story in the epic. Do not over-engineer it.
- The `npcs` field is a plain list of strings, not NPC IDs or references. Name matching is sufficient for E2. Deduplication and canonicalization are future problems.
- The world_state agent may not always include `npcs_involved` -- that depends on the LLM following instructions. The code must handle its absence gracefully.
- Consider adding `query_by_npc` as a method on `NarrativeLog` rather than building a separate query layer. Keep it close to the data.

---

## E2-11: Disposition-Aware NPC Dialogue (3pts)

### Acceptance Criteria

- The NPC agent receives disposition score and encounter history as part of its context when generating dialogue.
- Disposition score is presented as a labeled sentiment: "hostile" (-100 to -51), "unfriendly" (-50 to -11), "neutral" (-10 to +10), "friendly" (+11 to +50), "loyal" (+51 to +100).
- The NPC agent's prompt includes instructions to modulate behavior based on disposition:
  - Hostile: refuses to deal, may attack or call guards, terse and threatening.
  - Unfriendly: overcharges, withholds information, body language closed.
  - Neutral: standard interaction, professional but not warm.
  - Friendly: discounts, rumors, helpful tips, warmer body language.
  - Loyal: goes out of their way to help, warns of danger, offers favors.
- Encounter history is summarized (last 3 entries) and included in NPC context.
- The world_state agent adjusts disposition after NPC interactions by including `npc_disposition_changes: {"barkeep": +5}` in its state patch.
- `GameState.apply_patch` handles `npc_disposition_changes` by updating the `NpcRegistry`.

### Technical Design

**Changes to `npc.py`:**

```python
def format_npc_context(
    npc: Character,
    *,
    game_state: GameState | None = None,
    disposition: int = 0,
    encounter_history: list[dict] | None = None,
) -> str:
    """Format NPC context with disposition and history."""
    # ... existing lines ...

    # Disposition
    sentiment = disposition_to_sentiment(disposition)
    lines.append(f"Disposition toward party: {sentiment} ({disposition})")

    # Encounter history
    if encounter_history:
        lines.append("Recent encounters:")
        for entry in encounter_history[-3:]:
            lines.append(f"  - {entry.get('description', '')}")

    return "\n".join(lines)

def disposition_to_sentiment(score: int) -> str:
    if score <= -51: return "hostile"
    if score <= -11: return "unfriendly"
    if score <= 10:  return "neutral"
    if score <= 50:  return "friendly"
    return "loyal"
```

**Changes to `orchestrator.py` `handle_player_input`:**

When routing to the NPC agent, look up the relevant NPC in the registry, get their disposition, query encounter history from the narrative log, and include it in the context message.

**Changes to `state.py` `apply_patch`:**

```python
def apply_patch(self, patch: dict, npc_registry: NpcRegistry | None = None) -> None:
    # ... existing code ...

    # NPC disposition changes
    if npc_registry and "npc_disposition_changes" in patch:
        for npc_name, delta in patch["npc_disposition_changes"].items():
            # Apply to all PCs (simplified) or specific PC if specified
            for char in self.characters:
                npc_registry.update_disposition(npc_name, char.name, delta)
```

**Changes to `world_state.py` system prompt:**

Add `npc_disposition_changes` to the output format:

```
"npc_disposition_changes": {"barkeep": +5, "guard_captain": -10}
```

### Test Strategy

- **TDD anchor:** `test_disposition_to_sentiment` -- assert all five brackets map correctly.
- `test_npc_context_includes_disposition` -- format context with disposition=+30, assert "friendly" appears in output.
- `test_npc_context_includes_history` -- pass 5 history entries, assert only last 3 appear.
- `test_apply_patch_disposition_changes` -- apply patch with `npc_disposition_changes`, assert registry updated.
- `test_npc_context_without_disposition` -- call with defaults, assert "neutral" appears.
- Integration test: mock NPC agent response, verify disposition was included in the prompt sent to it.

### Dependencies

- **E2-8** (NPC registry for disposition lookup), **E2-10** (narrative log query for encounter history).

### Implementation Notes

- The `disposition_to_sentiment` function uses asymmetric brackets intentionally. The hostile range (-100 to -51) is wider than the friendly range (+11 to +50) because it is harder to regain trust than to lose it. The neutral band (-10 to +10) is narrow so that even small interactions push the NPC toward a stance.
- The disposition change values from the world_state agent will be noisy. Consider adding change magnitude guidelines to the world_state prompt extension: "Small interaction (buying a drink, polite greeting): +/- 1-3. Medium interaction (completing a favor, insult): +/- 5-10. Major interaction (betrayal, saving their life): +/- 15-30."
- The `apply_patch` signature change (adding `npc_registry`) is a breaking change. The orchestrator must pass the registry. Update `_apply_state_update` in the orchestrator accordingly.
- For the encounter history summary, use raw entries for now. Summarization (mentioned in E2-context.md as an open question) is a future optimization.

---

## E2-12: End-to-End Genre Pack Integration Test (3pts)

### Acceptance Criteria

- A single integration test (`test_e2_integration.py`) exercises the full E2 surface:
  1. Load the low fantasy genre pack.
  2. Create a character using the builder (programmatic, not CLI).
  3. Verify the character's class and race are valid per genre rules.
  4. Generate an NPC from an archetype. Register it.
  5. Simulate a narrative log entry tagged with the NPC.
  6. Query the log by NPC name, verify the entry is returned.
  7. Update NPC disposition toward the PC.
  8. Format NPC context with disposition and history, verify it contains expected sentiment.
  9. Save session (state + registry). Reload. Verify NPC persists with correct disposition.
- The test runs without a live Claude session (all LLM calls mocked).
- The test runs in < 5 seconds.
- The test is in `tests/test_e2_integration.py`, not mixed with unit tests.

### Technical Design

```python
# tests/test_e2_integration.py

def test_full_e2_flow(tmp_path: Path):
    # 1. Load genre pack
    loader = GenrePackLoader(Path("genre_packs"))
    pack = loader.load("low_fantasy")

    # 2. Create character via builder
    builder = CharacterBuilder(pack)
    builder.set_name("Kael")
    builder.start()
    for i, scene in enumerate(pack.char_creation[:-1]):  # Skip confirmation
        builder.apply_choice(0)  # Pick first choice each time
    builder.generate_stats()
    character = builder.build()

    assert character.char_class in pack.rules.allowed_classes
    assert character.race in pack.rules.allowed_races

    # 3. Generate NPC
    archetype = pack.archetypes[0]
    npc_entry = generate_npc_from_archetype(archetype, pack)
    registry = NpcRegistry(tmp_path / "npcs.json")
    registry.upsert(npc_entry)

    # 4. Narrative log with NPC tag
    log = NarrativeLog(tmp_path / "narrative_log.jsonl")
    log.append({
        "timestamp": "2026-03-15T12:00:00Z",
        "description": f"Party met {npc_entry.character.name} at the tavern",
        "npcs": [npc_entry.character.name],
    })

    # 5. Query by NPC
    entries = log.query_by_npc(npc_entry.character.name)
    assert len(entries) == 1

    # 6. Update disposition
    registry.update_disposition(npc_entry.character.name, "Kael", 15)
    assert registry.get_disposition(npc_entry.character.name, "Kael") == 15

    # 7. Format NPC context
    context = format_npc_context(
        npc_entry.character,
        disposition=15,
        encounter_history=entries,
    )
    assert "friendly" in context.lower()

    # 8. Save and reload
    registry.save()
    state = GameState(characters=[character])
    state.save(tmp_path / "state.json")

    # Reload
    reloaded_registry = NpcRegistry(tmp_path / "npcs.json")
    reloaded_npc = reloaded_registry.get(npc_entry.character.name)
    assert reloaded_npc is not None
    assert reloaded_npc.disposition.get("Kael") == 15
```

### Test Strategy

This IS the test. The story is the test. Focus on:

- All assertions pass with real data from the low fantasy pack.
- No live Claude calls required.
- Clean tmp_path isolation -- no file system side effects.
- Test serves as living documentation of how E2 components fit together.

### Dependencies

- **All other E2 stories.** This is the capstone. It should be the last story completed.

### Implementation Notes

- Do not stub the genre pack loader -- use the real low fantasy pack. This validates that the pack data actually works end-to-end.
- Mock Claude sessions where needed (freeform parser). Use `unittest.mock.patch` or pytest fixtures.
- If any story's API changed during development, this test will catch the mismatch. It is explicitly a regression safety net.
- Keep the test in a single function. It tells a story: load, create, interact, save, reload, verify. Splitting it into multiple tests loses the narrative.
- Add a second, shorter test: `test_genre_pack_swap` that loads a minimal fixture pack (not low fantasy) and verifies the system works with different content. This ensures the architecture is truly genre-agnostic, not hard-coded to low fantasy.

---

## Dependency Graph

```
E2-1 (Schema & Loader)
 ├── E2-2 (Low Fantasy Pack)
 │    └── E2-5 (Char Creation Scenes)
 ├── E2-3 (Prompt Composition)
 ├── E2-4 (CharacterBuilder)
 │    ├── E2-5 (Char Creation Scenes)
 │    ├── E2-6 (CLI Flow) ← E2-5
 │    └── E2-7 (Freeform Escape Hatch)
 ├── E2-8 (NPC Registry) [parallel with Phase 2]
 │    ├── E2-9 (Archetype System) ← E2-2
 │    ├── E2-10 (Encounter Tagging)
 │    └── E2-11 (Disposition Dialogue) ← E2-10
 └── E2-12 (Integration Test) ← ALL
```

**Critical path:** E2-1 -> E2-2 -> E2-5 -> E2-6 (character creation playable)

**Parallel track:** E2-1 -> E2-8 -> E2-10 -> E2-11 (NPC persistence playable)

Stories E2-4, E2-7, and E2-9 can be developed in parallel once their dependencies land.
