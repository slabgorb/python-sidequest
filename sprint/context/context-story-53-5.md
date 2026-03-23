---
parent: context-epic-53.md
workflow: tdd
---
# Story 53-5: Auto-chunk genre pack lore fields into fragments at load time

## Business Context

The `EmbeddingLoreRetriever` (53-4) needs fragments to index — but currently, genre pack lore lives as monolithic multi-paragraph strings in the `Lore` model (`sidequest/genre/models.py`, line 96). A single `history` field might span 300 words covering three distinct historical periods. Embedding the entire field as one fragment produces a noisy vector that matches everything weakly and nothing strongly.

Paragraph-level chunking solves this: each distinct idea in the lore gets its own embedding, its own id, and its own retrieval score. The Sundering paragraph retrieves when players mention civil war; the Iron Accord paragraph retrieves when players mention treaties. Factions already map naturally to one fragment each.

This story builds the `LoreChunker` that auto-generates `LoreFragment` objects from any `Lore` model at load time — no manual tagging required, no changes to existing genre pack YAML files. It is the bridge between the genre pack authoring format and the RAG retrieval system.

## Technical Guardrails

- **Create:** `sidequest/lore/chunker.py` — `LoreChunker` class (or module-level function)
- **Depends on:** `LoreFragment` from 53-1 (`sidequest/lore/models.py`)
- **Reads:** `Lore` model from `sidequest/genre/models.py` line 96 — fields `history`, `cosmology`, `geography` (all `str`), `factions` (list of `Faction` with `name`, `description`, `disposition`)

**Chunking rules:**

1. **Paragraph split for text fields:** Split `history`, `cosmology`, `geography` on double-newline (`\n\n`) or single newline followed by a blank line. Strip each chunk. Skip empty chunks.

2. **Minimum chunk length:** Chunks shorter than 20 characters are merged into the previous chunk (avoids embedding one-word headings as standalone fragments).

3. **Fragment IDs for text fields:** `"genre:{field}:{index}"` where `field` is `"history"`, `"cosmology"`, or `"geography"` and `index` is the 0-based position within that field's chunks.
   - Examples: `"genre:history:0"`, `"genre:history:1"`, `"genre:cosmology:0"`, `"genre:geography:0"`

4. **Fragment IDs for factions:** `"genre:faction:{slug}"` where `slug` is `faction.name.lower()` with spaces replaced by hyphens and non-alphanumeric characters removed.
   - Examples: `"genre:faction:merchant-consortium"`, `"genre:faction:order-of-the-ashen-veil"`

5. **Faction fragment content:** `f"{faction.name}: {faction.description} (disposition: {faction.disposition})"` — same format as `format_factions_context()` in `sidequest/genre/lore.py` line 40

6. **Source field:** `'genre_pack'` for all chunks

7. **Token estimation:** `max(1, len(content.split()) * 4 // 3)` — the same heuristic used by `StaticLoreRetriever` (53-2). This gives roughly 1.33 tokens per word, a standard approximation.

8. **Score:** `0.0` — fragments start with no relevance score; the retriever assigns scores at query time

9. **Metadata:** Include `{"field": field_name}` for text chunks (e.g. `{"field": "history"}`). Include `{"field": "faction", "disposition": faction.disposition}` for faction chunks.

**Chunker API:**
```python
class LoreChunker:
    def chunk(self, lore: Lore) -> list[LoreFragment]: ...
```

Or as a module-level function:
```python
def chunk_lore(lore: Lore) -> list[LoreFragment]: ...
```

Either form is acceptable; the function form is simpler and preferred unless the implementer has a reason to use a class (e.g., configurable chunk settings).

**Ordering:** Text field chunks come first (history, then cosmology, then geography), each in paragraph order. Faction chunks follow. This ordering is stable and deterministic.

**Do not touch:**
- `sidequest/genre/lore.py` — `format_lore_context()` and `format_factions_context()` are not modified
- `sidequest/genre/models.py` — `Lore` model is not modified; `Lore.model_config = ConfigDict(extra="allow")` means the model already accepts unknown fields, but this story does not add any
- `sidequest/genre/loader.py` — genre pack loading logic is not modified in this story (wiring to auto-index at load time is a separate integration story)
- Any retriever files (53-1 through 53-4)

## Scope Boundaries

**In scope:**
- `sidequest/lore/chunker.py` with chunking logic for `history`, `cosmology`, `geography`, and `factions`
- Paragraph-level splitting on double-newline
- Minimum chunk length enforcement (merge short chunks)
- Fragment ID generation following the `"genre:{field}:{index}"` and `"genre:faction:{slug}"` conventions
- Token estimation heuristic
- Metadata dict population
- Unit tests: verify chunk count for multi-paragraph inputs, verify IDs, verify empty fields produce no chunks, verify faction slugs, verify minimum-length merging

**Out of scope:**
- Wiring the chunker into the genre pack loader (`sidequest/genre/loader.py`) — that is an integration story
- Wiring into `EmbeddingLoreRetriever.index()` calls at session start — separate story
- Sentence-level splitting (paragraph is the granularity for V1)
- Support for tagged fragments (`fragments:` key in `lore.yaml`) — that is the `KeywordLoreRetriever` path, a separate story
- Any changes to YAML format or genre pack files

## AC Context

**AC1: chunk() returns LoreFragment list from a fully-populated Lore.**
Test: Build a `Lore` with `history` containing 3 paragraphs, `cosmology` with 1 paragraph, `geography` with 2 paragraphs, and 2 factions. `chunk_lore(lore)` returns exactly 8 fragments (3 + 1 + 2 + 2). All have `source == 'genre_pack'`.

**AC2: Fragment IDs follow the convention.**
Test: With `history` having 2 paragraphs, verify fragment IDs are exactly `"genre:history:0"` and `"genre:history:1"`. With a faction named `"Merchant Consortium"`, verify ID is `"genre:faction:merchant-consortium"`.

**AC3: Empty lore fields produce no fragments.**
Test: `Lore(world_name="X", history="", cosmology="", geography="", factions=[])` → `chunk_lore(lore)` returns `[]`. `Lore(world_name="X", history="one paragraph")` with no other fields → exactly 1 fragment.

**AC4: Minimum chunk length — short chunks are merged into the previous.**
Test: `history = "A long first paragraph with real content.\n\nOK"` — the `"OK"` chunk (2 chars) should be merged into the first paragraph. Result: 1 fragment, not 2. Verify the merged fragment's content contains both parts.

**AC5: Token estimate is positive and proportional to content length.**
Test: A fragment with content `"Three generations ago the kingdom shattered"` (7 words) has `token_estimate == max(1, 7 * 4 // 3)` = `max(1, 9)` = 9. Verify the formula is applied consistently.

**AC6: Faction fragment content format.**
Test: `Faction(name="Ashen Veil", description="Hunted mages", disposition="hostile")` → fragment content is `"Ashen Veil: Hunted mages (disposition: hostile)"`. The exact format matches `format_factions_context()` in `sidequest/genre/lore.py` line 40.

**AC7: Faction slug handles special characters.**
Test: `Faction(name="Order of the Ashen Veil")` → ID is `"genre:faction:order-of-the-ashen-veil"`. `Faction(name="The Iron-Guard")` → ID is `"genre:faction:the-iron-guard"` (hyphens preserved). `Faction(name="St. Crispin's")` → ID is `"genre:faction:st-crispins"` (apostrophes and periods removed).

**AC8: Ordering is deterministic.**
Test: Call `chunk_lore()` twice on the same input — verify the fragment list is identical (same order, same IDs). Ordering: history chunks first (ascending index), then cosmology, then geography, then factions (in original list order).

**AC9: Metadata dict is populated correctly.**
Test: History chunk 0 has `metadata == {"field": "history"}`. Faction chunk has `metadata == {"field": "faction", "disposition": "neutral"}` (or the faction's actual disposition).

## Assumptions

- Paragraph splitting on `\n\n` is sufficient for V1; genre pack YAML authors use blank lines between paragraphs (standard YAML multi-line block scalar behavior preserves newlines)
- The minimum chunk length of 20 characters is a safe threshold to avoid embedding section headings or YAML artifacts as standalone fragments; this can be made configurable later
- Token estimation at 1.33 tokens/word is an approximation; the actual tokenizer (Claude's BPE) may vary, but this is consistent with the `StaticLoreRetriever` heuristic from 53-2 and is good enough for budget enforcement
- 53-1 is merged before this story begins; 53-5 can be developed in parallel with 53-2, 53-3, and 53-4 since it only depends on 53-1
- The `Lore` model at `sidequest/genre/models.py` line 96 has `extra="allow"` — the chunker should only process the known fields (`history`, `cosmology`, `geography`, `factions`) and ignore extra fields
