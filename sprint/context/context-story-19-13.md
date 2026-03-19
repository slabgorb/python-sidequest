---
parent: context-epic-19.md
workflow: tdd
---

# Story 19-13: Pass player input + intent route to SlashCommandRouter

## Business Context

Discord slash commands (`/start`, `/save`, `/map`) are registered on the bot via nextcord decorators (story 19-4), but there is no mechanism to intercept `/`-prefixed input arriving as plain text in the game channel. When a player types `/save` as a regular message instead of using Discord's slash command UI, the input flows through `IntentRouter.classify()` and gets routed to an LLM agent as if it were narrative input. This wastes an LLM call and returns a confused narrative response instead of executing the command.

A `SlashCommandRouter` must sit between raw player input and the `IntentRouter` in `handle_player_input()`, short-circuiting `/`-prefixed text to the correct command handler without LLM classification.

## Technical Guardrails

- **No new dependencies.** SlashCommandRouter is pure Python routing logic, no LLM calls.
- **Orchestrator is the integration point.** The router must be invoked inside `Orchestrator.handle_player_input()` before `self._route(player_input)` is called (line 632).
- **Return type contract.** `handle_player_input()` returns `str`. Slash command results must also return `str` so callers (Discord bot `on_message`, CLI game loop) are unaffected.
- **IntentRoute compatibility.** When a slash command is matched, the router should produce a result directly; it should NOT return an `IntentRoute`. The `IntentRoute` path is only for LLM-classified narrative input.
- **Command registry pattern.** The router should accept registered command handlers, not hardcode commands. This allows future commands to register without modifying the router.
- **Discord bot slash commands remain.** The nextcord decorator-based slash commands in `_register_slash_commands()` (bot.py:99-134) stay as-is for Discord's native slash command UI. The `SlashCommandRouter` handles the text-input path only.

## Scope Boundaries

### In Scope

- Create `sidequest/slash_commands/router.py` with `SlashCommandRouter` class
- SlashCommandRouter: register command handlers, match `/`-prefixed input, dispatch to handler
- Wire into `Orchestrator.handle_player_input()` as an early return before `self._route()`
- Register existing commands (`/start`, `/save`, `/map`) on the router at orchestrator init
- TDD: tests first, then implementation

### Out of Scope

- Modifying the Discord bot's nextcord slash command registration (bot.py:99-134)
- Adding new slash commands beyond the three already built
- Changing `IntentRouter` or `IntentRoute` models
- Async command handlers (keep sync unless existing handlers require async)
- Permission checks or rate limiting on slash commands
- Help/usage text for commands (future story)

## AC Context

### AC-1: SlashCommandRouter exists and can register command handlers

The class should support a `register(name, handler)` interface where `name` is the command string (without `/` prefix) and `handler` is a callable that accepts relevant context (at minimum the orchestrator state and any arguments). A `match(player_input)` method should return `(command_name, args)` if the input starts with `/`, or `None` if it does not.

### AC-2: handle_player_input short-circuits for slash commands

At the top of `Orchestrator.handle_player_input()` (currently line 630), check `SlashCommandRouter.match(player_input)`. If matched, dispatch to the registered handler and return the result string directly. The `IntentRouter.classify()` call, agent dispatch, and all post-response pipelines (render, audio, voice) are skipped entirely.

### AC-3: Existing /start, /save, /map commands are registered

The three commands from `sidequest/discord/commands/` must be registered on the `SlashCommandRouter` during orchestrator initialization. The handlers can be thin wrappers that call the existing command logic with orchestrator state.

### AC-4: Non-slash input passes through unchanged

Any input that does not start with `/` must flow to `IntentRouter.classify()` exactly as it does today. No behavioral change to narrative input routing.

## Assumptions

- The `SlashCommandRouter` is instantiated by the `Orchestrator`, not by `SidequestBot`. The bot continues to use nextcord decorators for Discord-native slash commands; the router handles text-based `/command` input in the orchestrator layer.
- Command handlers receive the orchestrator's `GameState` and a parsed argument string. The exact signature should be determined during TDD based on what `/start`, `/save`, `/map` need.
- The router uses simple string prefix matching (`/` + command name), not regex. Arguments are everything after the command name, whitespace-split.
- `/save` and `/start` require `orchestrator.save_dir` to be set. If it is `None`, the handler should return an error string (mirroring bot.py behavior).
- The `SlashCommandRouter` is optional on the orchestrator (default `None`). CLI mode and Discord mode can both use it, but it is not required for the orchestrator to function.

## Key Files

| File | Role |
|------|------|
| `sidequest/orchestrator.py` | Integration point: early return in `handle_player_input()` (line 630) |
| `sidequest/agents/intent_router.py` | `IntentRouter.classify()`, `IntentRoute` model -- not modified, but context for understanding the routing chain |
| `sidequest/discord/bot.py` | Existing nextcord slash commands (lines 99-134) -- not modified |
| `sidequest/discord/commands/start.py` | Existing `/start` handler |
| `sidequest/discord/commands/save.py` | Existing `/save` handler |
| `sidequest/discord/commands/map.py` | Existing `/map` handler |
| `sidequest/slash_commands/router.py` | **New file** -- `SlashCommandRouter` class |
| `tests/test_slash_command_router.py` | **New file** -- TDD tests |

## Data Flow (After Wiring)

```
Player input arrives
        |
        v
Orchestrator.handle_player_input(player_input)
        |
        v
SlashCommandRouter.match(player_input)
        |
   +---------+-----------+
   | matched             | not matched
   v                     v
dispatch handler    IntentRouter.classify()
return str result   (existing flow unchanged)
```
