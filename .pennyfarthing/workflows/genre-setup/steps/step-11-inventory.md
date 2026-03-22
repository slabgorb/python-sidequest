# Step 11: Inventory & Currency

<purpose>
Define the genre's economy: currency system, item catalog, starting equipment per class/origin, and inventory philosophy. Items should feel genre-native and support the tone established in prior steps.
</purpose>

<instructions>
1. Review genre vision, rules, and archetypes from prior steps
2. Define currency name and denominations
3. Create an item catalog with 8-15 genre-specific items
4. Define starting equipment per class/origin
5. Set starting gold per class
6. Configure inventory philosophy (carry limits, restrictions)
7. Write inventory.yaml to `genre_packs/{slug}/inventory.yaml`
</instructions>

<output>
- Currency system defined
- Item catalog with 8-15 items across categories
- Starting equipment mapped to classes/origins
- Starting gold set per class
- Inventory philosophy configured
- `genre_packs/{slug}/inventory.yaml` written
</output>

## Reference: low_fantasy inventory.yaml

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
    description: A common iron dagger, reliable if unimpressive.
    category: weapon
    value: 10
    weight: 0.5
    rarity: common
    power_level: 1
    tags: [melee, blade, one-handed]
    lore: Crafted by competent blacksmiths throughout the realm.
    narrative_weight: 0.1

  - id: healing_poultice
    name: Healing Poultice
    description: A pouch of dried herbs and moss that speeds natural healing.
    category: consumable
    value: 8
    weight: 0.2
    rarity: common
    power_level: 1
    tags: [healing, herbal]
    lore: Any village herbalist can prepare these.
    narrative_weight: 0.1

starting_equipment:
  fighter:
    - sword_iron
    - leather_armor_worn
    - healing_poultice
  wizard:
    - staff_oak
    - spellbook_apprentice
    - torch

starting_gold:
  fighter: 50
  wizard: 30
  rogue: 40

philosophy:
  carry_limit: 30
  restricted_categories: []
  progression_gates: {}
```

## Elicitation Questions

### 1. Currency

> What is money called in this genre?
> - **Name** — the base currency (gold, credits, caps, shells, etc.)
> - **Denominations** — 2-3 tiers (e.g., copper/silver/gold, credits/kilocredits)
>
> Does the genre even USE traditional currency? (Barter economies, reputation-based, etc.)

### 2. Item Catalog

> Design 8-15 items that define this genre's material culture. Cover these categories:
>
> | Category | Examples | Count |
> |----------|----------|-------|
> | weapon | Swords, guns, channeling foci | 3-4 |
> | armor | Protection, shields, barriers | 2-3 |
> | consumable | Healing items, buffs, food | 2-3 |
> | tool | Utility items (rope, torch, scanner) | 2-3 |
> | treasure | Valuable/mysterious items | 1-2 |
>
> For each item:
> - **id** — snake_case unique identifier
> - **name** — display name
> - **description** — 1 sentence, genre-flavored
> - **category** — weapon, armor, consumable, tool, treasure
> - **value** — price in base currency
> - **weight** — in arbitrary units
> - **rarity** — common, uncommon, rare, legendary
> - **power_level** — 0-5 scale
> - **tags** — searchable tags
> - **lore** — 1 sentence of world-building flavor
> - **narrative_weight** — 0.0-1.0, how much the narrator should mention this item

### 3. Starting Equipment

> For each class/origin from rules.yaml, what items do they start with?
> Reference item IDs from the catalog.

### 4. Starting Gold

> How much currency does each class start with?

### 5. Inventory Philosophy

> - **carry_limit** — max weight a character can carry (0 = unlimited)
> - **restricted_categories** — any item categories that require special access?
> - **progression_gates** — items locked behind progression levels?

## Item Design Tips

- **Items tell stories** — "A common iron dagger" is fine. "A pitted iron dagger with someone else's initials" is better.
- **Lore connects to the world** — every item's lore should reference something from the genre's setting.
- **Narrative weight controls attention** — 0.0 means the narrator never mentions it. 0.6+ means it becomes a plot element.
- **Power level scales with rarity** — common items are 0-1, rare items are 3-4, legendary is 5.
- **Tags enable searching** — use consistent tags across items.

## Output: inventory.yaml

```yaml
currency:
  name: {currency_name}
  denominations:
    - {denom1}
    - {denom2}
    - {denom3}

item_catalog:
  - id: {item_id}
    name: {Item Name}
    description: {1 sentence}
    category: {weapon|armor|consumable|tool|treasure}
    value: {N}
    weight: {N}
    rarity: {common|uncommon|rare|legendary}
    power_level: {0-5}
    tags: [{tag1}, {tag2}]
    lore: {1 sentence}
    narrative_weight: {0.0-1.0}

starting_equipment:
  {class}: [{item_id}, {item_id}]

starting_gold:
  {class}: {N}

philosophy:
  carry_limit: {N}
  restricted_categories: []
  progression_gates: {}
```

Save to: `genre_packs/{slug}/inventory.yaml`

## SUCCESS CRITERIA

- Currency system fits the genre (no "gold pieces" in a sci-fi setting)
- 8-15 items covering all major categories
- Every item has genre-appropriate lore
- Starting equipment defined for every class in rules.yaml
- Starting gold balanced (not too rich, not too poor)
- inventory.yaml written and valid YAML

<switch tool="AskUserQuestion">
  <case value="confirm-and-continue-to-prompts" next="step-12-prompts">
    Inventory locked in — continue to Agent Prompts
  </case>
  <case value="edit" next="LOOP">
    Edit — I want to adjust items or economy
  </case>
  <case value="back-to-progression" next="step-10-progression">
    Back — the economy changes progression design
  </case>
</switch>
