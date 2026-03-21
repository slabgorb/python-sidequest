# ADR: TDD Workflow with Architectural Enforcement Tests

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

SideQuest has a complex architecture with strict conventions: no Anthropic SDK imports, agency rules in all agent prompts, specific subprocess patterns. These conventions are easy to violate — a new contributor (human or AI) might import `anthropic` out of habit, or forget to include the agency rule in a new agent.

Code review catches some violations, but the codebase needs self-enforcing rules.

## Decision

**The test suite includes architectural enforcement tests that scan the codebase for convention violations. The project follows a TDD RED-GREEN workflow where tests are written before implementation.**

### Enforcement Tests

**1. No Anthropic SDK (`tests/test_music_director_subprocess.py`)**

```python
def test_no_anthropic_imports():
    """Scan the entire codebase for forbidden anthropic SDK imports."""
    for path in Path("sidequest").rglob("*.py"):
        content = path.read_text()
        assert "from anthropic import" not in content, f"SDK import in {path}"
        assert "import anthropic" not in content, f"SDK import in {path}"
```

This test fails the suite if ANY file imports the Anthropic SDK. It enforces the Claude CLI-only rule (see ADR: Claude CLI Only).

**2. Agency Rule Presence (`tests/test_agency_rules.py`)**

```python
def test_all_agents_contain_agency_rule():
    """Verify all agent system prompts include the agency rule."""
    for agent_name in ["narrator", "combat", "npc", "world_state"]:
        prompt = get_system_prompt(agent_name)
        assert "player controls their character" in prompt.lower()
```

This ensures the most critical SOUL.md principle — player agency — is present in every agent's system prompt. If a new agent is added without the rule, the test fails.

### TDD RED-GREEN Workflow

Test files document their TDD phase:

```python
"""
Story: 23-4 — Wire cartography context to world state agent
Phase: RED (failing tests written before implementation)
Acceptance criteria:
  - World state agent receives topology context
  - Cartography config validates at load time
"""
```

The workflow:
1. **RED:** Test Engineer writes failing tests from acceptance criteria
2. **GREEN:** Developer implements the minimum code to make tests pass
3. **VERIFY:** Test Engineer confirms tests pass and coverage is adequate

### Test Fixture Patterns

**Game state fixtures** (`conftest.py`):
- `game_state()` — standard two-character party for general tests
- `combat_game_state()` — extends game_state with active combat
- `world_at_every_maturity()` — parametrized fixture testing FRESH/EARLY/MID/VETERAN maturity levels
- `veteran_world()` — dense late-game state for feature testing

**Mock patterns:**
- Claude agent calls are mocked via `AsyncMock` on the subprocess layer
- `mock_orchestrator()` provides a fully mocked orchestrator for UI tests
- Genre pack fixtures use the real `low_fantasy` pack data for integration tests

### Test Scale

- **223 test files** across root, tests/game/, tests/discord/, tests/agents/, tests/renderer/, tests/media/
- **172 test files** explicitly reference TDD RED phase in docstrings
- Tests organized by story/feature, not by module — mirrors the sprint workflow

## Consequences

**Positive:**
- Architectural rules are self-enforcing — violations fail CI
- TDD ensures acceptance criteria are testable before implementation starts
- Genre pack fixtures use real data — tests validate actual pack structure
- Mock patterns are consistent across the test suite
- Large test surface (223 files) provides high confidence

**Negative:**
- Enforcement tests can be brittle — scanning source text is a blunt instrument
- TDD RED-GREEN workflow has overhead — tests must be written before features
- Story-organized tests can be hard to find when debugging a specific module
- No property-based testing or fuzzing (yet)
