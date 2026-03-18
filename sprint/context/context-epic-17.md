# Epic 17: Inventory System

## Overview

The Inventory System epic delivers persistent, genre-configurable inventory management across the full gameplay loop -- from character creation (starting equipment) through exploration (item acquisition, ad-hoc promotion) to social interaction (merchant shopping as dialogue). The system uses a dual-representation model where items exist as either bare unstructured strings (coal) or fully structured Item objects (diamonds), enabling a progression feel where narratively significant items gain mechanical weight without burdening every picked-up trinket with stats. Currency, item catalogs, per-character targeting, and narrative weight injection into the narrator's prompt complete the picture.

**Priority:** P1
**Repo:** sidequest
**Stories:** 10 (31 points)

| Story | Title | Points | Status | Workflow |
|-------|-------|--------|--------|----------|
| 17-1 | Item model and Inventory container | 3 | done | tdd |
| 17-2 | Character and NPC inventory migration | 5 | done | tdd |
| 17-3 | Genre pack inventory configuration | 3 | backlog | tdd |
| 17-4 | Per-character inventory targeting | 2 | backlog | tdd |
| 17-5 | Item catalog and NPC archetype integration | 3 | backlog | tdd |
| 17-6 | Starting equipment from character creation | 3 | backlog | tdd |
| 17-7 | Orchestrator item context and narrative weight | 2 | backlog | tdd |
| 17-8 | Merchant shopping flow | 5 | backlog | tdd |
| 17-9 | Inventory philosophy enforcement | 2 | backlog | tdd |
| 17-10 | Ad-hoc item promotion | 3 | backlog | tdd |

## Planning Documents

| Document | Relevant Sections |
|----------|-------------------|
| **Architecture** (`docs/architecture.md`) | Game State section (character.py, state.py), Agents section (world_state, narrator), Genre System (models.py, loader.py), Character Creation Flow |
| **PRD** (`docs/prd.md`) | State Management -- "State includes: characters, location, time, quest log, NPC relationships, inventory, session history" |
| **Epic YAML** (`sprint/epic-MSSCI-16551.yaml`) | Full story breakdown, priorities, workflows, completion status for 17-1 and 17-2 |
| **Genre Pack Reference** (`docs/genre-packs.md`) | Genre pack format -- archetypes.yaml (inventory_hints), char_creation.yaml (mechanical_effects) |

## Background

### The Problem: Items Without Identity

Before this epic, SideQuest treated inventory as a flat list of strings stored on each character. The world state agent could add or remove string entries via `inventory_add` and `inventory_remove` patch fields, but items had no structure -- no categories, no rarity, no weight, no value, no narrative significance signal. A "rusty sword" and "the Blade of Aldric III" were stored identically. The narrator had no way to know which items mattered to the story and which were scenery.

This created three concrete problems:

1. **No progression feel.** Players could not distinguish between a common dagger and a legendary artifact in mechanical terms. Loot felt flat because every item was just a string.
2. **No economy.** Without item values, currency, or merchant interactions, the entire commercial aspect of a fantasy world was absent. Players could not buy, sell, or trade.
3. **No genre configurability.** The inventory system had no hooks for genre packs to define item catalogs, starting equipment, or inventory philosophy (e.g., a survival horror pack might enforce strict carry limits while a power fantasy pack might allow infinite hoarding).

### What the Inventory System Provides

The epic introduces a layered inventory architecture built on the coal-to-diamond pattern: items start as unstructured strings (lightweight, zero-ceremony acquisition) and can be promoted to structured Item objects when they become narratively significant. This preserves the fast-paced feel of narrated gameplay while enabling mechanical depth when it matters.

The system spans the full item lifecycle:

- **Definition:** Structured Item model with category, rarity, power level, value, weight, tags, lore, and narrative weight (17-1, done)
- **Storage:** Inventory container on Character and NPC with dual-mode items plus currency (17-1 and 17-2, done)
- **Configuration:** Genre packs define item catalogs, currency names, starting equipment tables, carry limits, and inventory philosophy (17-3)
- **Targeting:** World state patches target specific characters' inventories instead of always modifying the first character (17-4)
- **Catalogs:** Item catalog system integrated with NPC archetypes so merchants and quest-givers have genre-appropriate stock (17-5)
- **Creation:** Character creation scenes can grant starting equipment based on class/background choices (17-6)
- **Narration:** Orchestrator injects item context into narrator prompts, weighted by narrative significance (17-7)
- **Commerce:** Shopping-as-dialogue flow where merchant NPCs present wares, negotiate prices, and complete transactions within the existing NPC agent conversation model (17-8)
- **Philosophy:** Genre-level enforcement of inventory rules (carry limits, restricted categories, progression gates) (17-9)
- **Promotion:** Player or narrator can promote unstructured strings to full Items mid-game, enabling the coal-to-diamond pattern at runtime (17-10)

### Current State

Stories 17-1 and 17-2 are complete. The Item model (`sidequest/game/item.py`) and Inventory container are in place. Character and NPC models have been migrated from `list[str]` to `Inventory` with backward-compatible validators that auto-migrate legacy list data. The remaining 8 stories build on this foundation.

## Technical Architecture

### Component Structure

```
sidequest/
├── game/
│   ├── item.py              # Item model, Inventory container (DONE - 17-1)
│   ├── character.py          # Character.inventory: Inventory (DONE - 17-2)
│   ├── validators.py         # migrate_inventory() helper (DONE - 17-2)
│   ├── state.py              # GameState.apply_patch() — inventory_add/remove (NEEDS UPDATE - 17-4)
│   ├── character_builder.py  # Starting equipment hook point (17-6)
│   └── npc.py                # NPC.inventory: Inventory (DONE - 17-2)
├── agents/
│   ├── world_state.py        # StatePatch — inventory_add/remove fields (NEEDS UPDATE - 17-4)
│   ├── intent_router.py      # Intent.INVENTORY routes to world_state (EXISTS)
│   ├── narrator.py           # Narrative weight injection point (17-7)
│   ├── npc.py                # Merchant shopping dialogue (17-8)
│   └── combat.py             # Item-aware combat (future, not this epic)
├── genre/
│   ├── models.py             # GenrePack — needs inventory config fields (17-3)
│   └── loader.py             # Load inventory.yaml from genre pack (17-3)
├── orchestrator.py           # Item context composition for narrator (17-7)
└── ui/
    └── character_sheet.py    # Inventory display (may need updates)

genre_packs/
└── low_fantasy/
    ├── archetypes.yaml       # inventory_hints per NPC archetype (EXISTS)
    ├── char_creation.yaml    # mechanical_effects — starting equipment hook (17-6)
    └── inventory.yaml        # NEW — item catalog, currency, philosophy (17-3)
```

### Key Data Models (Existing)

**Item** (`sidequest/game/item.py`): Pydantic model with `id`, `name`, `description`, `category` (weapon/armor/consumable/tool/treasure/quest/misc), `value`, `weight`, `rarity` (common/uncommon/rare/legendary), `power_level` (0-10), `tags`, `lore`, `narrative_weight` (0.0-1.0). Uses `extra="allow"` for genre-specific extensions.

**Inventory** (`sidequest/game/item.py`): Container with `items: list[Item]`, `unstructured: list[str]`, `gold: int`. Provides `add_item()`, `remove_item()`, `find_by_name()`, `find_by_tag()`, `items_by_category()`, `total_weight()`, `promote_unstructured()` (coal-to-diamond), and collection protocols (`__len__`, `__contains__`, `__iter__`).

**NpcArchetype** (`sidequest/genre/models.py`): Already has `inventory_hints: list[str]` used during `instantiate()` to populate NPC inventory as unstructured strings.

### Data Flow

```
Genre Pack (YAML)                    Character Creation
    │                                       │
    ├── inventory.yaml ──> GenrePack ──────>│ starting equipment (17-6)
    │     item_catalog                      │
    │     currency_config                   v
    │     philosophy                   Character.inventory
    │                                       │
    ├── archetypes.yaml ──> NpcArchetype ──>│ NPC.inventory (17-5)
    │     inventory_hints                   │
    │                                       v
    │                                  GameState
    │                                       │
    │                              ┌────────┴────────┐
    │                              v                  v
    │                     World State Agent    Orchestrator
    │                     (inventory patches   (item context
    │                      per-character)       for narrator)
    │                         17-4                17-7
    │                              │                  │
    │                              v                  v
    │                        StatePatch         Narrator Agent
    │                     inventory_add/remove  (narrative weight
    │                     + target_character     shapes detail)
    │                              │
    │                              v
    │                     Merchant Flow (17-8)
    │                     NPC agent dialogue
    │                     with buy/sell actions
    │
    └── philosophy (17-9)
        carry_limits, restrictions
        enforced at Inventory level
```

### Key Interfaces

**StatePatch extension (17-4):** The current `StatePatch` in `world_state.py` has `inventory_add: list[str]` and `inventory_remove: list[str]` which always target `characters[0]`. Story 17-4 adds a `target_character` field so patches can target any character by name. `GameState.apply_patch()` in `state.py` must be updated to resolve the target.

**Genre pack inventory config (17-3):** A new `inventory.yaml` file in genre packs will define item catalogs (structured Item definitions), currency configuration (name, denominations), starting equipment tables (keyed by class/background), and inventory philosophy (carry limits, restricted categories). This requires new Pydantic models in `genre/models.py` and loader support in `genre/loader.py`.

**Narrative weight injection (17-7):** The orchestrator composes prompts for the narrator. Story 17-7 adds item context — high narrative_weight items get prominent mention, low-weight items are summarized or omitted. This follows the existing `compose_prompt(base, extension)` pattern used by genre pack prompt extensions.

**Merchant shopping (17-8):** Shopping happens within the NPC agent's dialogue system. When a merchant NPC is in conversation, the NPC agent can present inventory, negotiate, and execute buy/sell transactions that produce StatePatch updates. This is the largest story at 5 points because it bridges the NPC agent, world state agent, and inventory system.

## Cross-Epic Dependencies

**Depends on:**
- Epic 11 (Perception & Asymmetric Information) -- perception rewrites may need to account for item visibility (e.g., a blinded character cannot see item details). Soft dependency; inventory system works without it but should not contradict perception rules.

**Depended on by:**
- Epic 16 (Narrative Trope Engine) -- trope progression may reference item acquisition events (e.g., "The Legendary Weapon" trope activates when a player acquires a legendary-rarity item). The inventory system's Item model and narrative_weight field provide the hooks.
- Discord epics (12, 13, 14) -- inventory display in Discord embeds will consume the structured Item model. No direct code dependency but the Item model's serialization must be Discord-embed-friendly.
