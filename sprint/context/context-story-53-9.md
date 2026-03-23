---
parent: context-epic-53.md
workflow: trivial
---
# Story 53-9: Add setting_anchor field to Lore model with auto-generation fallback

## Business Context

The ADR (`docs/adr-rag-lore-retrieval.md`) establishes that ~75 tokens of identity-defining lore must remain in the system prompt at all times — even when RAG retrieves nothing. This "setting anchor" orients agents to the world's name and essential tone without injecting the full history/cosmology/geography dump.

Currently, the `Lore` model has no `setting_anchor` field. Authors who write rich fragments for the `KeywordLoreRetriever` still need a compact, always-present anchor. This story adds the optional field and provides an auto-generation fallback so existing genre packs (including `elemental_harmony` and `low_fantasy`) work without any YAML changes.

This is a low-risk, one-file Pydantic model change with no behavioral impact on existing code paths.

## Technical Guardrails

- **Modify:** `sidequest/genre/models.py` — the `Lore` class at line 96.
- **Current `Lore` class (lines 96-103):**
  ```python
  class Lore(BaseModel):
      model_config = ConfigDict(extra="allow")
      world_name: str
      history: str = ""
      factions: list[Faction] = []
      cosmology: str = ""
      geography: str = ""
  ```
- **Add field:** `setting_anchor: str = ""` — placed after `world_name`, before `history`. The field is optional and defaults to `""`.
- **Auto-generation:** Add a Pydantic `model_validator(mode="after")` that, if `setting_anchor` is empty after construction, auto-generates it from `world_name` + the first sentence of `history`. If `history` is also empty, use only `world_name`.
  ```python
  @model_validator(mode="after")
  def _auto_setting_anchor(self) -> "Lore":
      if not self.setting_anchor:
          first_sentence = self.history.split(".")[0].strip() if self.history else ""
          if first_sentence:
              self.setting_anchor = f"{self.world_name}. {first_sentence}."
          else:
              self.setting_anchor = self.world_name
      return self
  ```
- **Target size:** The auto-generated anchor should be ~20-30 tokens. The first sentence of `history` is typically 1-2 sentences. If the auto-generated value exceeds 50 tokens, log a warning (don't truncate).
- **ADR reference:** `docs/adr-rag-lore-retrieval.md` "What Stays Static vs. What Moves to RAG" table specifies: `1-2 sentence setting summary` anchors tone and genre truth, est. 20 tokens. The `setting_anchor` field is the implementation of this.
- **Backwards compatible:** Existing YAML files without `setting_anchor` construct `Lore` successfully. The validator fills the field automatically. No `ValidationError` is raised.
- **Used by prompt composer (future):** The `setting_anchor` is not yet wired into `GamePromptComposer` in this story. The field exists so 53-7 (composer wiring) can reference it. Do not modify `prompt_composer.py` here.
- **Do not touch:** `format_lore_context()` in `sidequest/genre/lore.py`. That function remains static lore formatting. The anchor field is consumed by the retriever/composer layer.

## Scope Boundaries

**In scope:**
- `sidequest/genre/models.py` — `setting_anchor` field and `_auto_setting_anchor` validator on `Lore`
- Unit tests: `tests/genre/test_lore_model.py` (or equivalent)

**Out of scope:**
- Wiring `setting_anchor` into `GamePromptComposer` (deferred — depends on 53-7)
- Changes to `lore.yaml` files in any genre pack (auto-generation means none are required)
- Changes to `format_lore_context()` in `sidequest/genre/lore.py`
- Changes to `GenrePackLoader` — no new file discovery needed
- Token counting or truncation of the anchor value

## AC Context

**AC1: Field exists and defaults to auto-generated value**
- `Lore(world_name="Jade Kingdoms")` — `lore.setting_anchor` is `"Jade Kingdoms"` (no history available).
- `Lore(world_name="The Shattered Reach", history="Three generations ago, the kingdom shattered in civil war. The Iron Accord ended it.")` — `lore.setting_anchor` is `"The Shattered Reach. Three generations ago, the kingdom shattered in civil war."`.

**AC2: Explicit setting_anchor is preserved**
- `Lore(world_name="Jade Kingdoms", setting_anchor="A world of elemental spirits and warring kingdoms.")` — `lore.setting_anchor` is `"A world of elemental spirits and warring kingdoms."`. The validator does not overwrite an explicitly set value.

**AC3: Existing genre packs load without setting_anchor in YAML**
- Load `genre_packs/elemental_harmony/lore.yaml` via `GenrePackLoader`. Assert `genre_pack.lore.setting_anchor` is non-empty and contains `world_name` or history content.
- Load `genre_packs/low_fantasy/lore.yaml`. Same assertion.

**AC4: Serialization round-trip includes the field**
- `lore.model_dump()` includes `"setting_anchor"` key with the auto-generated value.
- `Lore.model_validate(lore.model_dump())` produces a `Lore` with the same `setting_anchor` (not re-auto-generated, since the field is now non-empty in the dict).

**AC5: Empty history uses world_name only**
- `Lore(world_name="Neon Dystopia", history="")` — `lore.setting_anchor == "Neon Dystopia"`.

**AC6: All existing Lore tests still pass**
- Any existing test that constructs `Lore(...)` continues to pass. The new field has a default and does not break positional or keyword construction.

## Assumptions

- The `Lore` class uses `ConfigDict(extra="allow")`, so existing genre pack YAML fields that are not in the model (e.g., `fragments`) pass through without errors.
- `model_validator(mode="after")` is the correct Pydantic v2 validator pattern — this project uses Pydantic v2 (confirmed by usage of `ConfigDict` and `Field` from `pydantic`).
- The first sentence heuristic (split on `.`) is sufficient for V1 — no NLP library needed.
- `setting_anchor` in YAML is a future authoring option; no genre pack YAML files need to be updated for this story.
