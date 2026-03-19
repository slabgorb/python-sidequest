---
parent: context-epic-19.md
workflow: tdd
---

# Story 19-7: Logging cleanup and source labeling

## Business Context

SideQuest's logging is inconsistent across modules, making it hard to trace issues during Discord game sessions. Three problems compound: (1) duplicate FileHandler attachment on bot restart causes repeated log lines, (2) some modules use hardcoded `"sidequest"` logger names instead of `__name__`, hiding which module produced a message, and (3) the log formatter doesn't visually distinguish source modules in output. This is a cross-cutting housekeeping story — no new features, just making the existing logging infrastructure reliable and readable.

## Technical Guardrails

- **No behavioral changes.** Log messages should contain the same information; only formatting and handler management change.
- **Preserve the `sidequest` logger hierarchy.** All `__name__`-based loggers (e.g., `sidequest.orchestrator`, `sidequest.discord.bot`) are children of the root `sidequest` logger. Handler attachment on the root logger propagates to children automatically.
- **Do not change log levels.** The file handler is already set to WARNING (see recent commit `1c49286`). Story 19-12 already isolated test logging — do not duplicate that work.
- **Guard idempotency.** The duplicate-handler guard must survive multiple calls to `run_discord()` (e.g., supervisor restarts, test harness re-entry).

## Scope Boundaries

### In scope
- Guard against duplicate FileHandler attachment in `run_discord()` (main.py:87-97)
- Audit and fix modules that use hardcoded logger names instead of `logging.getLogger(__name__)`
- Update the log format string to bracket logger names for readability
- Tests proving the guard, the format, and the `__name__` convention

### Out of scope
- Changing log levels or adding new log statements
- Structured/JSON logging
- Log rotation or retention policy
- Test log isolation (already done in 19-12)
- Any changes to the `sidequest.ui` module's inline `getLogger("sidequest")` calls (TUI logging is a separate concern)

## AC Context

### AC 1: Guard against duplicate FileHandler attachment

**Current state:** `main.py:90` already has a guard:
```python
if not any(isinstance(h, logging.FileHandler) for h in sq_logger.handlers):
```
This works for the first restart but needs a test to prove it. The guard is on `sq_logger` (`logging.getLogger("sidequest")`), which is correct since the file handler belongs on the root package logger.

**What to do:** Write a test that calls the handler-setup logic twice and asserts only one FileHandler is attached. Verify the existing guard is sufficient or tighten it if needed.

### AC 2: Verify all modules use `logging.getLogger(__name__)`

**Current state from audit:**

Modules correctly using `__name__`:
- `sidequest/orchestrator.py` — `log = logging.getLogger(__name__)`
- `sidequest/discord/bot.py` — `logger = logging.getLogger(__name__)`
- `sidequest/audio/queue.py` — `logger = logging.getLogger(__name__)`
- `sidequest/renderer/queue.py` — `log = logging.getLogger(__name__)`
- `sidequest/voice/digest.py` — `log = logging.getLogger(__name__)`
- `sidequest/media/renderer_factory.py`, `gpu_detect.py`, `worker.py`
- `sidequest/discord/commands/map.py`, `save.py`, `start.py`
- `sidequest/discord/voice_adapter.py`, `session_recovery.py`, `character_create.py`, `perception.py`, `image_delivery.py`
- `sidequest/agents/music_director.py`

Modules using hardcoded `"sidequest"` (need fixing):
- `sidequest/main.py:24` — `log = logging.getLogger("sidequest")` (this is the entry point, so `"sidequest"` is intentional as the root package logger — **do not change**)
- `sidequest/ui/app.py:256,291,355,426` — inline `logging.getLogger("sidequest")` calls (out of scope per boundaries above)
- `sidequest/testing/harness.py:147` — `logging.getLogger("sidequest")` (test infrastructure, intentionally targets root)

**What to do:** Confirm no production modules outside `main.py` and `ui/` use hardcoded names. If any are found during implementation, fix them. Write a test or linting check that validates the convention.

### AC 3: Update log format to show bracketed source names

**Current state:** `main.py:93` format is:
```python
"%(asctime)s [%(name)s] %(levelname)s %(message)s"
```
This already brackets logger names. The format is only applied to the Discord file handler. Console output uses Rich's default.

**What to do:** Verify the format string is correct and produces readable output like `2026-03-19 14:30:00 [sidequest.orchestrator] WARNING ...`. If the format needs adjustment (e.g., truncating the `sidequest.` prefix for brevity), do it. Write a test that captures formatted output and asserts the bracketed pattern.

### AC 4: Separate test logging from production logging

**Status:** Already completed by story 19-12. No work needed here. Tests should verify that the 19-12 isolation is not regressed by changes in this story.

## Assumptions

- The variable naming inconsistency (`log` vs `logger`) across modules is a style issue, not a bug. This story does not mandate renaming — only that `getLogger(__name__)` is used.
- The `run_discord()` function in `main.py` is the only place that attaches a FileHandler. No other module adds file handlers.
- The `sidequest/main.py:89` local re-import of `logging` inside `run_discord()` is intentional (shadows the module-level import) and should be left alone.

## Key Files

| File | Role |
|------|------|
| `sidequest/main.py` | Logging setup in `run_discord()` (lines 86-97), module-level logger (line 24) |
| `sidequest/orchestrator.py` | Heaviest log producer, correctly uses `__name__` |
| `sidequest/discord/bot.py` | Discord event logging, correctly uses `__name__` |
| `sidequest/agents/narrator.py` | No logging — pure prompt module |
| `sidequest/ui/app.py` | Uses hardcoded `"sidequest"` — out of scope |
| `sidequest/testing/harness.py` | Test infrastructure — intentionally targets root logger |

## Workflow: TDD

1. **Red:** Write tests for duplicate-handler guard, bracketed format output, and `__name__` convention compliance
2. **Green:** Fix any modules that fail the convention check; tighten guard if tests reveal gaps
3. **Refactor:** Clean up format string if needed for readability
4. **Review:** Code review before merge
