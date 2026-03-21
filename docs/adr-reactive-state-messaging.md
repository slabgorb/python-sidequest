# ADR: Reactive State Messaging — GameState Emits Typed Events to UI

**Status:** Accepted
**Date:** 2026-03-20 (retrospective)

## Context

The TUI has multiple widgets that need to update when game state changes: party status shows HP bars, quest log shows active quests, turn order shows combat initiative, audio status shows the current track. These widgets can't poll GameState every frame — that's wasteful and introduces lag.

The orchestrator can't directly update widgets either — it doesn't know about the UI layer (see ADR: Illustrated Book TUI — agent-agnostic orchestrator).

## Decision

**GameState has an `on_message` callback. When state changes, it emits typed event messages. TUI widgets listen for these events and refresh reactively.**

### Event Types

| Event | Trigger | Consumed By |
|-------|---------|-------------|
| `CombatStateChanged` | Combat starts/ends, turn advances, HP changes | Turn Order, Action Bar, Party Status |
| `CharacterStatsChanged` | HP, level, stat changes | Party Status, Character Sheet |
| `QuestLogChanged` | Quest added, updated, or completed | Quest Log |
| `RenderResultReady` | Image generation complete | Image Panel, Narrative Panel (inline) |

### Callback Pattern

```python
class GameState(BaseModel):
    _on_message: Callable | None = None

    def apply_patch(self, patch: dict, genre_pack=None) -> None:
        # ... apply changes ...

        if self._on_message:
            if "hp_changes" in patch or "combat" in patch:
                self._on_message(CombatStateChanged(self.combat))
            if any(k in patch for k in ("hp_changes", "level", "stats")):
                self._on_message(CharacterStatsChanged(self.characters))
            if "quest_updates" in patch:
                self._on_message(QuestLogChanged(self.quest_log))
```

### TUI Wiring

```python
# In SidequestApp.on_mount()
self.game_state._on_message = self._handle_state_message

def _handle_state_message(self, event):
    if isinstance(event, CombatStateChanged):
        self.query_one("#turn-order").refresh()
        self.query_one("#action-bar").refresh()
    elif isinstance(event, CharacterStatsChanged):
        self.query_one("#party-status").refresh_party()
    elif isinstance(event, QuestLogChanged):
        self.query_one("#quest-log").refresh_quests()
```

### Why Not Textual's Native Reactivity

Textual has built-in reactive properties, but:
1. GameState is a Pydantic model, not a Textual widget — it can't use `reactive` decorators
2. The state changes come from background tasks (world_state agent), not from user interactions
3. The callback pattern is simpler and doesn't couple GameState to Textual

### Discord Equivalent

The Discord bot doesn't use this pattern — it refreshes by re-reading state after each turn. The callback pattern is TUI-specific because TUI widgets need real-time updates during a turn (e.g., HP changes during combat).

## Consequences

**Positive:**
- Widgets update immediately when state changes — no polling, no lag
- GameState doesn't know about UI — just calls a callback
- Event types are explicit — widgets know exactly what changed
- Background tasks (world_state agent) trigger UI updates naturally

**Negative:**
- The callback is a single function — no event bus with multiple listeners (could add if needed)
- Event granularity is coarse — CharacterStatsChanged doesn't say WHICH character changed
- The callback runs in the background task's context — needs thread safety for Textual's event loop
- Adding new event types requires updating both GameState and the TUI handler
