---
story_id: "17-3"
jira_key: "no-jira"
epic: "17"
workflow: "tdd"
---
# Story 17-3: Genre pack inventory configuration

## Story Details
- **ID:** 17-3
- **Title:** Genre pack inventory configuration
- **Jira Key:** no-jira
- **Epic:** 17 (Inventory System)
- **Points:** 3
- **Workflow:** tdd
- **Repo:** sidequest
- **Stack Parent:** none (standard workflow)

## Story Context

This story implements genre pack inventory configuration, which provides the data layer for the Inventory System (Epic 17). The system enables genre packs to define item catalogs, currency configuration, starting equipment tables, and inventory philosophy (carry limits, restrictions).

**Acceptance Criteria:**
1. New `inventory.yaml` file in genre packs defines: item_catalog, currency_config, starting_equipment, philosophy
2. GenrePack Pydantic model updated with inventory configuration fields
3. GenrePackLoader loads inventory.yaml and validates structure
4. Low fantasy genre pack includes complete inventory configuration
5. Config validates correctly with pyproject.toml constraints (e.g., rarity, categories)
6. Backward compatibility: genre packs without inventory.yaml work with sensible defaults

**Success Metrics:**
- Tests verify inventory config loading and schema validation
- Low fantasy pack is fully configured with items, currency (gold), starting tables
- No breaking changes to existing game logic

## Technical Architecture

### Components to Modify

From context-epic-17.md:

```
sidequest/genre/
├── models.py              # GenrePack — add inventory config fields (17-3)
└── loader.py             # Load inventory.yaml from genre pack (17-3)

genre_packs/low_fantasy/
└── inventory.yaml         # NEW — item catalog, currency, philosophy (17-3)
```

### Related Components (Read-Only)

- `sidequest/game/item.py` — Item model already defined (17-1)
- `sidequest/game/character.py` — Uses Inventory container (17-2 complete)
- `sidequest/genre/models.py` — NpcArchetype already has `inventory_hints`

### Data Structures

**GenrePack inventory config fields (new):**
- `inventory: InventoryConfig | None` (optional for backward compat)

**InventoryConfig model (new):**
```python
class CurrencyConfig(BaseModel):
    name: str  # e.g., "gold"
    denominations: list[str]  # e.g., ["copper", "silver", "gold"]

class ItemCatalogEntry(BaseModel):
    id: str
    name: str
    description: str
    category: str  # weapon, armor, consumable, tool, treasure, quest, misc
    value: int
    weight: float
    rarity: str  # common, uncommon, rare, legendary
    power_level: int  # 0-10
    tags: list[str]
    lore: str
    narrative_weight: float  # 0.0-1.0

class StartingEquipmentTable(BaseModel):
    # Key: class/background identifier
    # Value: list of item IDs to grant

class InventoryPhilosophy(BaseModel):
    carry_limit: int | None  # None = unlimited
    restricted_categories: list[str]  # Categories not allowed
    progression_gates: dict[str, str]  # Item ID -> condition to unlock

class InventoryConfig(BaseModel):
    currency: CurrencyConfig
    item_catalog: list[ItemCatalogEntry]
    starting_equipment: dict[str, list[str]]  # class -> item IDs
    philosophy: InventoryPhilosophy
```

### Genre Pack YAML Structure

Low fantasy `inventory.yaml`:
```yaml
currency:
  name: gold
  denominations:
    - copper
    - silver
    - gold

item_catalog:
  - id: dagger_iron
    name: Iron Dagger
    description: A common iron dagger
    category: weapon
    value: 10
    weight: 0.5
    rarity: common
    power_level: 1
    tags: [melee, blade]
    lore: Crafted by competent blacksmiths
    narrative_weight: 0.1
  # ... more items ...

starting_equipment:
  fighter: [dagger_iron, leather_armor_worn]
  wizard: [staff_oak, spellbook_apprentice]
  # ... more classes ...

philosophy:
  carry_limit: 30  # Total weight
  restricted_categories: []
  progression_gates: {}
```

### Loader Logic

GenrePackLoader.load(pack_path) will:
1. Check for `inventory.yaml` in pack directory
2. If missing, return GenrePack with `inventory=None`
3. If present, parse YAML and instantiate InventoryConfig
4. Validate: all item_catalog references in starting_equipment exist
5. Return GenrePack with populated inventory field

## Workflow Tracking

**Workflow:** tdd
**Phase:** setup
**Phase Started:** 2026-03-19T09:25:50Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-19T09:25:50Z | - | - |

## Delivery Findings

No upstream findings at setup time.

## Design Deviations

No design deviations logged at setup time.
