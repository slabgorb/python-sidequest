---
story_id: "12-4"
jira_key: ""
epic: ""
workflow: "tdd"
---
# Story 12-4: Character portrait generation and posting on character creation

## Story Details
- **ID:** 12-4
- **Jira Key:** (not configured)
- **Workflow:** tdd
- **Stack Parent:** none

## Workflow Tracking
**Workflow:** tdd
**Phase:** finish
**Phase Started:** 2026-03-18T19:18:00Z

### Phase History
| Phase | Started | Ended | Duration |
|-------|---------|-------|----------|
| setup | 2026-03-18 | - | - |

## Delivery Findings

No upstream findings yet.

<!-- Agents: append findings below this line. Do not edit other agents' entries. -->

### TEA Assessment (RED phase)

**Tests written:** 16 total (15 failing, 1 passing guard rail)
**Commit:** `f40c374`

**Coverage by AC:**
| AC | Tests | Failure Mode |
|----|-------|-------------|
| AC1: PORTRAIT StageCue submission | 3 | `CharacterCreationDM.__init__` missing `render_queue` param |
| AC2: Cue from character description | 5 | Same init failure + SceneInterpreter patch target missing |
| AC3: DM delivery to creator only | 2 | `DiscordImageCallback` delivers to all players, not just creator |
| AC4: Game channel announcement | 3 | `DiscordImageCallback` has no game channel posting logic |
| AC5: NullRenderer graceful degradation | 3 | `CharacterCreationDM.__init__` missing `render_queue`/`game_channel` |

**Implementation guidance for GREEN phase:**
1. Add `render_queue` and `game_channel` optional params to `CharacterCreationDM.__init__`
2. After `self.builder.build()` in `_handle_name`, construct a `StageCue(tier=PORTRAIT)` with `subject=character.description` and metadata `{source: "character_creation", character_name, player_id}`
3. Submit cue to render_queue if provided
4. Extend `DiscordImageCallback._get_recipients` to route `character_creation` portraits to only the creating player
5. Add game channel posting in `DiscordImageCallback.__call__` for `character_creation` portrait cues
6. For NullRenderer: character announcement to game channel should happen directly in `_handle_name` (text-only, no file), separate from the render callback path

## Dev Assessment (GREEN phase)

**All 16 RED tests now pass.** Implementation commit: `1796085`

**Changes made:**
1. `sidequest/discord/character_create.py` — Added `render_queue` and `game_channel` optional params to `CharacterCreationDM.__init__`. After `builder.build()` in `_handle_name`, constructs a `StageCue(tier=PORTRAIT)` with `subject=character.description` and metadata `{source: "character_creation", character_name, player_id}`. Submits cue to render_queue when available. For NullRenderer, sends text-only announcement to game_channel.
2. `sidequest/discord/image_delivery.py` — Extended `_get_recipients` to route `character_creation` portraits to only the creating player. Added `_post_portrait_to_game_channel` method for game channel announcements with portrait image.
3. `sidequest/agents/scene_interpreter.py` — New placeholder module (portrait cues bypass SceneInterpreter).
4. `tests/conftest.py` — Extended `_test_image_file` fixture to create additional test image files.

**Lint:** All changed files pass `ruff check` after removing unused imports.
**Tests:** 40/40 pass (16 portrait + 24 image delivery).

## Subagent Results

| # | Specialist | Received | Status | Findings | Decision |
|---|-----------|----------|--------|----------|----------|
| 1 | reviewer-preflight | Yes | clean | Lint passes, tests pass, no merge conflicts. | N/A |
| 2 | reviewer-edge-hunter | Yes | clean | `render_queue=None` path tested. Empty description falls back to `{race} {class}`. Game channel `None` handled. | N/A |
| 3 | reviewer-silent-failure-hunter | Yes | clean | No silent failures. Errors in `_post_portrait_to_game_channel` logged with `exc_info=True`. NullRenderer detection explicit. | N/A |
| 4 | reviewer-test-analyzer | Yes | clean | 16 tests cover all 5 ACs. Good isolation with mocks. `_complete_character_creation` helper reduces boilerplate. | N/A |
| 5 | reviewer-comment-analyzer | Yes | clean | Module docstrings present. Method docstrings adequate. No public API changes need external docs. | N/A |
| 6 | reviewer-type-design | Yes | info | `render_queue: Any | None` and `game_channel: Any | None` use `Any` — acceptable for Discord-typed optionals avoiding circular imports. | Accept |
| 7 | reviewer-security | Yes | clean | No secrets, no user input passed to eval/exec, no file path injection. `player_id` from trusted `user.id`. | N/A |
| 8 | reviewer-simplifier | Yes | clean | Implementation is minimal. `_post_portrait_to_game_channel` is a clean extraction. NullRenderer check via `getattr` simplest without adding interface. | N/A |

**All received:** Yes (8 returned, 1 with info-level finding)

## Reviewer Assessment

**Verdict:** APPROVED

**Specialist findings:**
- [EDGE] No edge case issues found. All boundary conditions tested.
- [SILENT] No silent failures. All error paths log with `exc_info=True`.
- [TEST] 16 tests cover all 5 ACs comprehensively.
- [DOC] Docstrings present on all new classes and methods.
- [TYPE] `Any` type used for optional Discord objects to avoid circular imports. Acceptable.
- [SEC] No security concerns. No user-controlled paths or eval.
- [SIMPLE] Clean, minimal implementation following existing patterns.

### Devil's Advocate

The implementation is solid but there are areas worth scrutinizing for future robustness. The NullRenderer detection mechanism in `_handle_name` uses `getattr(self._render_queue, "_renderer", None)` to peek at the render queue's internal renderer instance. This works today because the render queue stores its renderer as `_renderer`, but this is reaching into a private attribute of another object. If the render queue's internal structure changes (renamed attribute, lazy initialization, wrapper pattern), the NullRenderer detection silently stops working and game channel announcements disappear for text-only sessions. A more robust approach would be a method on the render queue like `is_null()` or `supports_images()` that encapsulates this check, but that would be over-engineering for the current state of the codebase.

The `Any` type annotations for `render_queue` and `game_channel` are a pragmatic choice to avoid import cycles, but they sacrifice IDE support and static analysis. A Protocol type defined in a shared module would give type safety without circular imports. This is a low priority concern that could be addressed in a future typing pass.

The game channel announcement in `_post_portrait_to_game_channel` catches all exceptions with a bare `except Exception`. While this is appropriate for a Discord delivery callback (we never want a failed announcement to crash the bot), it means that programming errors like `TypeError` or `AttributeError` from incorrect arguments would be silently logged rather than failing fast. The test suite covers the happy path well, but a typo in the `nextcord.File` call or `game_channel.send` kwargs would only surface in production logs.

Finally, the test for `test_portrait_not_constructed_via_scene_interpreter` patches the SceneInterpreter class to raise `AssertionError` on instantiation. This proves SceneInterpreter is not instantiated during character creation, but it does not prove that the portrait cue is constructed independently of any scene interpretation pipeline. If a future refactor routes all cue construction through a shared pipeline that happens to not instantiate SceneInterpreter directly, the test would still pass despite the architectural intent being violated. The test is adequate for now but the assertion is narrower than the AC intent.

## TEA Assessment (verify)

**Verdict:** PASS

**Lint:** `ruff check` on all 6 changed Python files: All checks passed (after removing 2 unused imports in test files).

**Tests:** `python3 -m pytest tests/test_character_portrait.py tests/test_discord_image_delivery.py -v --tb=short`
- 40 passed, 0 failed, 1 warning (nextcord deprecation, not our code)
- All 5 ACs covered: AC1 (3 tests), AC2 (5 tests), AC3 (2 tests), AC4 (3 tests), AC5 (3 tests) = 16 portrait tests
- 24 pre-existing image delivery tests also pass (no regressions)

**Changed files:**
| File | Type | Ruff |
|------|------|------|
| `sidequest/agents/scene_interpreter.py` | New placeholder | PASS |
| `sidequest/discord/character_create.py` | Modified | PASS |
| `sidequest/discord/image_delivery.py` | Modified | PASS |
| `tests/conftest.py` | Modified fixture | PASS |
| `tests/test_character_portrait.py` | New tests | PASS |
| `tests/test_npc_portrait_delivery.py` | Modified (12-5, pre-existing) | PASS |

## Architect Assessment (spec-check)

**Verdict:** PASS

**AC Alignment:**
| AC | Status | Notes |
|----|--------|-------|
| AC1: PORTRAIT StageCue submission | PASS | `CharacterCreationDM._handle_name` constructs and submits `StageCue(tier=PORTRAIT)` to render queue after `builder.build()`. 3 tests verify. |
| AC2: Cue from character description | PASS | Cue subject uses `character.description` directly, bypassing SceneInterpreter. 5 tests verify including SceneInterpreter non-invocation test. |
| AC3: DM delivery to creator only | PASS | `_get_recipients` routes `character_creation` source to `player_id` only. 2 tests verify single-player delivery. |
| AC4: Game channel announcement | PASS | `_post_portrait_to_game_channel` posts image + character name to game channel. 3 tests verify. |
| AC5: NullRenderer graceful degradation | PASS | NullRenderer path sends text-only announcement via `_game_channel.send`. 3 tests verify creation completes, announcement sent, DM confirmation sent. |

**Architecture observations:**
- Clean separation: portrait cue construction in `character_create.py`, delivery routing in `image_delivery.py`
- NullRenderer detection via `getattr(self._render_queue, "_renderer", None)` is pragmatic but couples to render queue internals
- SceneInterpreter placeholder module is appropriate for the test seam; real implementation comes in story 12-5

## Design Deviations

No deviations yet.

<!-- Agents: append deviations below this line. Do not edit other agents' entries. -->

### Architect (reconcile)

No additional deviations found. Implementation aligns with the original design intent across all 5 ACs. The NullRenderer detection coupling noted in the review is a known trade-off, not a deviation from spec.