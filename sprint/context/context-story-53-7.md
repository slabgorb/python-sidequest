---
parent: context-epic-53.md
workflow: tdd
---
# Story 53-7: Wire retriever into GamePromptComposer lore section — replace static _get_lore()

## Business Context

Every agent prompt currently injects all lore statically via `_get_lore()` in `GamePromptComposer`. As documented in `docs/adr-rag-lore-retrieval.md`, this wastes ~185-265 tokens per agent per turn on lore that is irrelevant to the current scene. More importantly, the irrelevant content sits in the attention valley, competing with genuinely useful context.

This story replaces the static injection with a `LoreRetriever` interface, making the lore section dynamic. The default `StaticLoreRetriever` preserves current behavior exactly — no genre pack breaks, no test changes required for callers that don't opt in. When a `KeywordLoreRetriever` or `EmbeddingLoreRetriever` is injected, the composer automatically retrieves only the relevant fragments.

This is a refactor story with a behavioral preservation requirement: all existing tests pass unchanged with the default `StaticLoreRetriever`.

## Technical Guardrails

- **Modify:** `sidequest/prompt_composer.py` — the only file changed in this story.
- **`GamePromptComposer.__init__` (line 376-388):** Add `lore_retriever: LoreRetriever | None = None` parameter. Store as `self._lore_retriever`. If `None`, construct `StaticLoreRetriever(genre_pack)` as the default. This preserves all existing call sites that pass no retriever.
- **`_get_lore()` (line 740-745):** Change signature to `_get_lore(self, player_input: str = "", game_state: GameState | None = None) -> str`. Call `self._lore_retriever.retrieve(player_input=player_input, game_state=game_state, agent_name=..., budget_tokens=200)` and format the returned fragments.
- **`compose_system_prompt()` lore section (line 572-579):** Pass `player_input` and `game_state` through to `_get_lore()`. The exact arguments available depend on what the method receives — check the full signature and thread the values through.
- **Lore section in compose_system_prompt (line 574-578):** Change `content=self._get_lore() if lore_enabled else ""` to `content=self._get_lore(player_input, game_state) if lore_enabled else ""`.
- **`LoreRetriever` ABC and `StaticLoreRetriever`:** Define both in `sidequest/lore/retriever.py` (new file, part of the `sidequest/lore/` package created in 53-6). The ADR defines the interface exactly — see `docs/adr-rag-lore-retrieval.md` "Retriever Interface" section:
  ```python
  class LoreRetriever(ABC):
      @abstractmethod
      def retrieve(self, player_input: str, game_state: GameState,
                   agent_name: str, budget_tokens: int = 200) -> list[LoreFragment]: ...

  class StaticLoreRetriever(LoreRetriever):
      def retrieve(self, player_input, game_state, agent_name, budget_tokens=200):
          return self._all_fragments  # same as today
  ```
- **StaticLoreRetriever wraps current behavior:** It must call `format_lore_context(genre_pack.lore)` internally and return the result as a single `LoreFragment` (or call `_format_lore_fragments()` directly). The output of the lore section must be byte-for-byte identical to the current output when `StaticLoreRetriever` is used.
- **`_format_lore_fragments()` helper:** Add to `GamePromptComposer` — takes `list[LoreFragment]` and produces the string content for the lore section. This is what makes the retriever output composable.
- **ADR reference:** `docs/adr-rag-lore-retrieval.md` "Composer Integration" section shows the exact pattern for the dynamic lore slot.
- **Do not touch:** geography, factions, or any other section. Only the `lore` section (line 574-578) changes. Geography and factions stay static for now.
- **Do not touch:** Any agent file, orchestrator, or caller of `GamePromptComposer`. This story is purely internal to `prompt_composer.py` and the new `sidequest/lore/retriever.py`.

## Scope Boundaries

**In scope:**
- `sidequest/prompt_composer.py` — modified `__init__`, `_get_lore()`, and lore section in `compose_system_prompt()`
- `sidequest/lore/retriever.py` — `LoreRetriever` ABC, `StaticLoreRetriever`, `_format_lore_fragments()` helper (or inline in composer)
- TDD test suite: `tests/lore/test_retriever.py` and updated `tests/test_prompt_composer.py`

**Out of scope:**
- `KeywordLoreRetriever` implementation (future story)
- `EmbeddingLoreRetriever` (ADR Phase 3 — future)
- Wiring a non-static retriever into any real game session (opt-in path only)
- Geography and factions sections — they remain static
- Any changes to orchestrator, agents, or game init
- Feature flag infrastructure (retriever is injected at construction time — no flags needed)

## AC Context

**AC1: Existing tests pass unchanged**
- All tests in `tests/test_prompt_composer.py` pass without modification after this refactor.
- The lore section content in prompts is byte-for-byte identical when no `lore_retriever` is passed to `GamePromptComposer`.
- Test: run the existing test suite and assert zero failures.

**AC2: StaticLoreRetriever is the default**
- `GamePromptComposer(genre_pack=pack)` (no `lore_retriever` arg) uses `StaticLoreRetriever` internally.
- Assert `isinstance(composer._lore_retriever, StaticLoreRetriever)`.

**AC3: Custom retriever is used when injected**
- Construct a mock `LoreRetriever` that returns a known `LoreFragment`.
- Inject it: `GamePromptComposer(genre_pack=pack, lore_retriever=mock_retriever)`.
- Call `compose_system_prompt(agent_name="narrator", player_input="test input", game_state=state)`.
- Assert: `mock_retriever.retrieve` was called with `player_input="test input"` and `game_state=state`.
- Assert: the lore section content contains the mock fragment's text.

**AC4: player_input and game_state are passed to _get_lore()**
- `_get_lore("the sundering happened here", game_state)` passes both args to `self._lore_retriever.retrieve()`.
- Test with a spy retriever and assert kwargs match.

**AC5: Empty retriever result produces empty lore section**
- A retriever that returns `[]` causes the lore section content to be `""` (not a header with no body).
- Test: inject a retriever returning `[]`, assert lore section is absent or empty in the composed prompt.

**AC6: LoreRetriever ABC cannot be instantiated directly**
- `LoreRetriever()` raises `TypeError`. `StaticLoreRetriever(genre_pack)` constructs successfully.

**AC7: budget_tokens is honored**
- `StaticLoreRetriever.retrieve(..., budget_tokens=200)` returns content within 200 tokens. For V1 static retriever, this is best-effort (log a warning if over budget, don't truncate arbitrarily).

## Assumptions

- `sidequest/lore/` package exists (created in 53-6). If 53-6 is not yet merged, create the package here.
- `LoreFragment` is importable from `sidequest.lore.worker` or `sidequest.lore.models` (per 53-6).
- `compose_system_prompt()` already receives `game_state` as an argument — confirm at line ~480 before assuming.
- `player_input` may not currently flow into `compose_system_prompt()`. If not, add it as a keyword arg with default `""` — callers that don't pass it get static behavior.
- The existing `format_lore_context()` in `sidequest/genre/lore.py` remains unchanged — `StaticLoreRetriever` calls it internally.
